"""End-of-day job report (Andrew 11/13: due 8 pm Pacific).

Usage: python3 scripts/daily_summary.py [YYYY-MM-DD]   (default: today, Pacific time)
Writes data/reports/daily_<date>.md (gitignored with the rest of jobs/data) and prints it.
Counts only employer-confirmed submissions.
"""
from __future__ import annotations

import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from jobbot import application_tracker as db  # noqa: E402
from jobbot.config import home  # noqa: E402

PT = timezone(timedelta(hours=-8))
import re  # noqa: E402


def _aware(ts: str) -> datetime:
    """Rows rebuilt from email history (12/04) carry naive timestamps; treat them as UTC."""
    d = datetime.fromisoformat(ts)
    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)

# Andrew 11/20 lanes (25/day). Lane is derived from employer + title here; the DB 'category' is the older scheme.
LANES = {"A": "A · Clinical research", "B": "B · CRO/sponsor clinical PM", "C": "C · eClinical / health-tech",
         "D": "D · Health program / ops", "E": "E · International scope"}
TARGET = {"A": 9, "B": 6, "C": 2, "D": 2, "E": 6}  # Andrew 11/30: lean on MA International Studies
_E = re.compile(r"international|global health|\bPATH\b|FHI ?360|jhpiego|clinton health|\bCHAI\b|\bRTI\b|rescue committee|"
                r"usaid|\bUN(DP|ICEF|OPS|HCR)?\b|world health|WHO\b|hoover institution", re.I)
_C = re.compile(r"veeva|eclinical|suvoda|florence|science 37|medable|medidata|signant|yprime|clario|oracle health sciences|"
                r"advarra|wcg|greenphire|castor|openclinica|bioclinica", re.I)
_A_COORD = re.compile(r"research coordinator|\bCRC\b|translational research coordinator|research supervisor", re.I)
_B = re.compile(r"syneos|\bICON\b|iqvia|parexel|fortrea|medpace|worldwide clinical|\bPPD\b|thermo fisher|johnson & johnson|"
                r"amgen|pfizer|bristol|\bBMS\b|gilead|regeneron|moderna|lilly|\bGSK\b|novartis|sanofi|astrazeneca|merck|"
                r"abbvie|eisai|takeda|genentech|roche|biogen|vertex|bayer|novo nordisk|labcorp|premier research|precision", re.I)
_A = re.compile(r"clinical research|clinical trial|research (project|program|operations)? ?manager|scientific research|"
                r"research program|site director|research site|translational", re.I)


def lane(r) -> str:
    emp, title = r["employer"] or "", r["title"] or ""
    if _E.search(emp) or _E.search(title):
        return "E"
    if _C.search(emp):
        return "C"
    if _A_COORD.search(title):
        return "A"
    if _B.search(emp):
        return "B"
    if _A.search(title):
        return "A"
    return "D"


def pt_day(ts: str | None) -> str | None:
    return datetime.fromisoformat(ts).astimezone(PT).date().isoformat() if ts else None


def main(day: str) -> str:
    c = db.connect()
    rows = c.execute("""SELECT p.id, p.category, p.status, p.status_reason, p.submitted_at, p.updated_at,
                               p.confirmation, j.employer, j.title, j.location, j.ats
                        FROM applications p JOIN jobs j ON j.id = p.job_id""").fetchall()
    confirmed = [r for r in rows if r["confirmation"] and pt_day(r["submitted_at"]) == day]
    total_all = sum(1 for r in rows if r["confirmation"])
    target = sum(TARGET.values())
    # Andrew 12/20 mission: success = interviews, referrals, offers, contracts, revenue, hours recovered - not volume.
    from datetime import timedelta
    wk = (datetime.now(timezone.utc) - timedelta(days=7))
    allc = [r for r in rows if r["confirmation"]]
    ivw_all = [r for r in allc if r["status"] in ("INTERVIEW", "OFFER")]
    ivw_wk = [r for r in ivw_all if r["updated_at"] and _aware(r["updated_at"]) >= wk]
    offers = [r for r in allc if r["status"] == "OFFER"]
    notes = {x[0]: x[1] or "" for x in c.execute("SELECT id, notes FROM applications")}
    outreach = sum(1 for n in notes.values() if "OUTREACH" in n)
    auto = sum(1 for r in allc if (r["ats"] or "").lower() in ("workday", "greenhouse", "ashby", "oracle", "lever", "icims"))
    lines = [f"# Job applications — {day}", "",
             f"**{len(confirmed)} confirmed today** · **{total_all} confirmed all-time**", "",
             "## Scorecard (results, not volume)", "",
             f"- Interviews: {len(ivw_wk)} this week, {len(ivw_all)} all-time · offers: {len(offers)}",
             f"- Hiring-manager notes sent: {outreach}",
             f"- Hours recovered (estimate, ~45 min per auto-submitted application): ~{round(auto * 0.75)} h", "",
             "## Breakdown by lane", "", "| Lane | Today | Target |", "|---|---|---|"]
    for k, name in LANES.items():
        n = sum(1 for r in confirmed if lane(r) == k)
        lines.append(f"| {name} | {n} | {TARGET[k]} |")
    lines += ["", "## Applied today (employer-confirmed)", ""]
    for r in sorted(confirmed, key=lambda r: (lane(r), r["employer"])):
        lines.append(f"- [{LANES[lane(r)]}] **{r['employer']}** — {r['title']} ({r['location'] or 'n/a'})")
    if not confirmed:
        lines.append("- none")
    touched = [r for r in rows if pt_day(r["updated_at"]) == day and not r["confirmation"]]
    need = [r for r in touched if r["status"] == "NEEDS_HUMAN_ACTION"]
    pending = [r for r in touched if r["status"] in ("APPROVED", "SUBMITTING", "CONFIRMATION_PENDING")]
    lines += ["", f"## Pending ({len(pending)})", ""]
    lines += [f"- {r['employer']} — {r['title']}: {r['status']}" for r in pending] or ["- none"]
    lines += ["", f"## Needs you ({len(need)})", ""]
    lines += [f"- {r['employer']} — {r['title']}: {(r['status_reason'] or '')[:140]}" for r in need] or ["- nothing"]
    # --- Outcomes / hit rate (Andrew 11/17: litmus guide for where he can win) ---
    sub = [r for r in rows if r["confirmation"]]
    def fam(t):
        t = (t or "").lower()
        for k, rx in (("Clinical research coordinator/specialist", r"coordinator|specialist|associate"),
                      ("Clinical research / trial manager", r"clinical (research|trial|operations)|cra\b|study"),
                      ("Program / project manager", r"program|project|portfolio|operations"),):
            if __import__("re").search(rx, t):
                return k
        return "Other"
    ivw = [r for r in sub if r["status"] in ("INTERVIEW", "OFFER")]
    rej = [r for r in sub if r["status"] == "REJECTED"]
    aged = [r for r in sub if r["submitted_at"] and
            (datetime.now(timezone.utc) - _aware(r["submitted_at"])).days >= 14]
    lines += ["", "## Outcomes (hit rate)", "",
              f"All-time: {len(sub)} applications · {len(ivw)} interview(s) · {len(rej)} rejection(s) · "
              f"{len(sub) - len(ivw) - len(rej)} no answer yet",
              f"Interview rate: {100 * len(ivw) / len(sub):.1f}% of all; "
              f"{(100 * sum(1 for r in aged if r in ivw) / len(aged)) if aged else 0:.1f}% of {len(aged)} apps aged 14+ days "
              "(benchmark for cold online applications: ~2-5%; strong-fit targeted: 5-10%)", "",
              "| Title family | Applied | Interviews | Rejections |", "|---|---|---|---|"]
    groups = {}
    for r in sub:
        g = groups.setdefault(fam(r["title"]), [0, 0, 0])
        g[0] += 1; g[1] += r in ivw; g[2] += r in rej
    for k, (a, i, j) in sorted(groups.items(), key=lambda x: -x[1][0]):
        lines.append(f"| {k} | {a} | {i} | {j} |")
    if ivw:
        lines += ["", "Interviews:"] + [f"- **{r['employer']}** — {r['title']}" for r in ivw]
    # Andrew 12/18: every application is a data point - conversion by career track drives tomorrow's mix
    try:
        from jobbot import tracks
        lines += ["", "## Track performance and tomorrow's mix", "", "```", tracks.summary(), "```"]
    except Exception as ex:  # never let analytics break the report
        lines += ["", f"(track analytics unavailable: {ex})"]
    text = "\n".join(lines) + "\n"
    out = home() / "reports" / f"daily_{day}.md"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(text)
    return text


if __name__ == "__main__":
    d = sys.argv[1] if len(sys.argv) > 1 else datetime.now(PT).date().isoformat()
    print(main(d))
