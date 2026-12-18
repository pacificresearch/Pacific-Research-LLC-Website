"""Outcome analytics: treat every submitted application as a data point (Andrew 12/18).

Classifies each application that actually reached an employer by career track, seniority,
posted pay, employer type and resume version, then reports interview conversion per slice.
Pure read-only over the tracker DB; run `python3 -m jobbot.outcomes` for the text report or
call `report()` / `rows()` from other code (daily summary, track selection).
"""
from __future__ import annotations

import datetime as dt
import json
import re
import sqlite3
from collections import defaultdict

from .config import path

# Order matters: first match wins.
TRACKS = [
    ("htm", r"biomedical|\bhtm\b|healthcare technology|clinical engineering|medical equipment"),
    ("cra_monitor", r"\bcra\b|clinical research associate|clinical monitor|site monitor|monitoring associate"),
    ("pm_manager", r"project manager|program manager|trial manager|\bmanager\b|director|\bhead of\b|administrator|"
                   r"program lead|portfolio"),
    ("supervisor_lead", r"supervisor|team lead|\blead\b|chief|principal"),
    ("regulatory_quality", r"regulatory|quality|compliance|auditor"),
    ("data_analyst", r"data manager|data coordinator|analyst|informatics|statistic"),
    ("crc_senior", r"(senior|\bsr\.?|\biii\b|\biv\b|\b[34]\b|\bc\b|specialist).{0,40}(coordinator|crc)|"
                   r"(coordinator|crc).{0,40}(senior|\biii\b|\biv\b|\b[34]\b|\bc\b)|research nurse"),
    ("crc_routine", r"coordinator|\bcrc\b|research assistant|study assistant|research associate|"
                    r"research technician|research specialist"),
    ("program_other", r"program|project|operations|strategy|consult|specialist|officer|associate"),
]
CROS = ("iqvia", "icon", "parexel", "syneos", "fortrea", "ppd", "medpace", "worldwide clinical", "premier research",
        "precision", "labcorp", "thermo fisher", "allucent", "novotech", "cti clinical", "psi cro", "advanced clinical")
ACADEMIC = re.compile(r"universit|college|school of medicine|\bucla\b|\bucsf\b|\bucsd\b|\buc |institute|"
                      r"children'?s|cancer center|medical center|\bmayo\b|cleveland clinic|cedars|mount sinai|"
                      r"\bnyu\b|\bmsk\b|memorial sloan|dana-farber|fred hutch|city of hope|kaiser|health system|"
                      r"health\b|hospital|clinic\b|medicine")


def track(title: str) -> str:
    t = (title or "").lower()
    for name, rx in TRACKS:
        if re.search(rx, t):
            return name
    return "other"


def employer_type(employer: str) -> str:
    e = (employer or "").lower()
    if any(re.search(rf"\b{re.escape(c)}\b", e) for c in CROS):
        return "cro"
    if re.search(r"veterans|\bva\b|usajobs|department of|federal|\bdha\b|army|navy|air force", e):
        return "federal"
    if ACADEMIC.search(e):
        return "amc_health_system"
    return "industry_other"


def pay_band(job: dict) -> str:
    hi = job.get("salary_max") or job.get("salary_min")
    if not hi:
        return "unposted"
    if (job.get("salary_period") or "").lower().startswith("hour") or hi < 500:
        hi = hi * 2080
    if hi < 80_000:
        return "<80K"
    if hi < 100_000:
        return "80-100K"
    if hi < 130_000:
        return "100-130K"
    return "130K+"


def rows(con: sqlite3.Connection | None = None) -> list[dict]:
    """One dict per application that reached an employer, with its outcome."""
    con = con or sqlite3.connect(path("jobbot.sqlite"))
    con.row_factory = sqlite3.Row
    reached = {r[0] for r in con.execute(
        "select distinct application_id from events where to_status in ('SUBMITTED','CONFIRMATION_PENDING')")}
    reached |= {r[0] for r in con.execute("select id from applications where submitted_at is not null")}
    reached |= {r[0] for r in con.execute("select id from applications where status='INTERVIEW'")}
    out = []
    now = dt.datetime.now(dt.timezone.utc)
    for r in con.execute("select a.*, j.employer, j.title, j.salary_min, j.salary_max, j.salary_period "
                         "from applications a join jobs j on j.id=a.job_id"):
        if r["id"] not in reached:
            continue
        reason = (r["status_reason"] or "").lower()
        if r["status"] == "REJECTED" and re.search(r"andrew .*do not|withdr|cancel", reason):
            continue   # our own withdrawal / employer cancelled the req: not a hiring signal
        sub = r["submitted_at"] or r["created_at"]
        try:
            d = dt.datetime.fromisoformat(sub.replace("Z", "+00:00"))
            if d.tzinfo is None:
                d = d.replace(tzinfo=dt.timezone.utc)
            age = (now - d).days
        except Exception:
            age = None
        if r["status"] == "INTERVIEW":
            outcome = "interview"
        elif r["status"] == "REJECTED":
            outcome = "rejected"
        elif age is not None and age >= 21:
            outcome = "silent_21d"
        else:
            outcome = "pending"
        job = dict(r)
        out.append({"id": r["id"], "employer": r["employer"], "title": r["title"], "track": track(r["title"]),
                    "employer_type": employer_type(r["employer"]), "pay_band": pay_band(job),
                    "resume_family": r["resume_family"] or "unknown(manual/rebuilt)",
                    "resume_version": _resume_version(r["id"]), "age_days": age, "outcome": outcome})
    return out


def _resume_version(app_id: int) -> str:
    """The resume track that was sent: manifest 'track' if present (v2), else legacy family."""
    m = path("materials", f"app_{app_id:05d}", "resume_manifest.json")
    try:
        d = json.loads(m.read_text())
        return d.get("track") and f"v2:{d['track']}" or f"v1:{d.get('family')}"
    except Exception:
        return "none_on_file"


def table(data: list[dict], key: str, min_n: int = 1) -> list[tuple]:
    g = defaultdict(lambda: defaultdict(int))
    for x in data:
        g[x[key]][x["outcome"]] += 1
        g[x[key]]["n"] += 1
    res = []
    for k, v in g.items():
        if v["n"] < min_n:
            continue
        decided = v["interview"] + v["rejected"] + v["silent_21d"]
        res.append((k, v["n"], v["interview"], v["rejected"], v["silent_21d"], v["pending"],
                    (100.0 * v["interview"] / decided) if decided else None))
    return sorted(res, key=lambda t: (-(t[6] or 0), -t[1]))


def report(data: list[dict] | None = None) -> str:
    data = data if data is not None else rows()
    lines = [f"Applications that reached an employer: {len(data)}; "
             f"interviews {sum(x['outcome'] == 'interview' for x in data)}; "
             f"rejected {sum(x['outcome'] == 'rejected' for x in data)}; "
             f"silent 21d+ {sum(x['outcome'] == 'silent_21d' for x in data)}; "
             f"pending {sum(x['outcome'] == 'pending' for x in data)}",
             "Conversion = interviews / (interviews + rejected + silent 21d+). Small n: read as direction, not proof."]
    for key in ("track", "employer_type", "pay_band", "resume_version"):
        lines.append(f"\nBY {key.upper()}")
        lines.append(f"{'slice':28} {'n':>4} {'intv':>4} {'rej':>4} {'sil':>4} {'pend':>4} {'conv%':>6}")
        for k, n, i, rj, s, p, c in table(data, key):
            lines.append(f"{str(k)[:28]:28} {n:>4} {i:>4} {rj:>4} {s:>4} {p:>4} "
                         f"{('%.1f' % c) if c is not None else '-':>6}")
    emp = table(data, "employer", min_n=4)
    lines.append("\nEMPLOYERS WITH 4+ APPLICATIONS")
    for k, n, i, rj, s, p, c in emp[:40]:
        lines.append(f"{str(k)[:40]:40} n={n:<3} intv={i} rej={rj} silent={s} pend={p}")
    return "\n".join(lines)


if __name__ == "__main__":
    print(report())
