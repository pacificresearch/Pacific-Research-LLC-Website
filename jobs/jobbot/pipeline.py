"""Phases 2-3: qualify (screen + score + rank) and prepare materials. Idempotent."""
from __future__ import annotations

import json
import re
import logging

from . import application_tracker as db
from . import cover_letter_builder, eligibility, job_scoring, resume_builder, semantic, strategy
from .config import load_config, load_yaml
from .evidence import evidence_lines, lexicon, profile

log = logging.getLogger("jobbot.pipeline")


def _tiers() -> dict:
    return {e["name"]: e.get("tier", 3) for e in (load_yaml("employers.yaml", {}) or {}).get("employers", [])}


# Andrew 11/18 ("too narrow on my background"): research-coordinator / health-science-specialist roles are his
# core experience, so they qualify at 55 like federal roles.
CORE_RX = re.compile(r"research (study )?coordinator|study coordinator|health science specialist|clinical trials? "
                     r"(associate|coordinator|specialist)", re.I)


LEVELED_RX = re.compile(r"\b(ii|iii|iv|2|3|4|senior|sr\.?|lead|supervis\w*|manager|director|principal|head)\b", re.I)
COORD_RX = re.compile(r"(research|study|trial)s? coordinator", re.I)
FLOOR_EXCLUDE_RX = re.compile(r"\bmobile (research )?unit\b|\bcontract\b|\bcontractor\b|community[- ]based", re.I)


def below_floor(job: dict, cfg: dict) -> bool:
    """Andrew 11/20: GAP 'Mobile Unit Clinical Research Coordinator' is the absolute lowest acceptable — and
    borderline. An un-levelled coordinator title passes only with posted pay reaching $85K at a hospital/AMC
    (or $100K elsewhere); mobile-unit / contract coordinator roles never pass."""
    t = job.get("title") or ""
    if COORD_RX.search(t):  # Andrew 12/08 supersedes 11/20: every CRC II / coordinator role, any posted pay
        return False
    if not COORD_RX.search(t) or LEVELED_RX.search(t):
        return False
    if FLOOR_EXCLUDE_RX.search(t):
        return True
    top = job.get("salary_max") or job.get("salary_min")
    hs = job_scoring.is_health_system(job, cfg)
    need = 85000 if hs else 100000
    return not (top and top >= need)


def _group(sc: dict, v3: bool) -> str:
    return sc["v3"]["lane"] if v3 and sc.get("v3") else sc["category"]


def _bar(cfg: dict, cat: str) -> float:
    """Score bar per category. Andrew 11/12: international (C) needs only 55; everything else min_score (60).
    v3 lanes use min_score_v3."""
    if cat in strategy.LANES or cat == "other":
        return float(cfg.get("min_score_v3", 60))
    per = cfg.get("min_score_by_category") or {"C": 55, "F": 55}
    return float(per.get(cat, cfg["min_score"]))


def qualify(rescore: bool = False, use_semantic: bool | None = None) -> dict:
    """Screen + score every DISCOVERED (or, with rescore, every pre-materials) application."""
    cfg = load_config()
    terms = load_yaml("search.yaml", {})
    pr = profile()
    facts, lex, tiers = pr["facts"], lexicon(pr), _tiers()
    statuses = ("DISCOVERED", "SCREENED", "QUALIFIED") if rescore else ("DISCOVERED",)
    rows = db.connect().execute(
        f"SELECT a.id app_id, a.status, j.* FROM applications a JOIN jobs j ON j.id=a.job_id "
        f"WHERE a.status IN ({','.join('?' * len(statuses))}) AND j.active=1", statuses).fetchall()
    stats = {"screened": 0, "qualified": 0, "failed_eligibility": 0, "below_threshold": 0, "semantic": 0}
    scored = []
    for r in rows:
        job = dict(r)
        el = eligibility.screen(job, facts)
        sc = job_scoring.score(job, el, cfg, terms, tiers, lex)
        scored.append((r["app_id"], r["status"], job, el, sc))
    # semantic refinement for the top N per category that passed deterministic screening
    use_semantic = cfg["semantic"]["enabled"] if use_semantic is None else use_semantic
    if use_semantic and semantic.available():
        # Review until every job that could make today's shortlist has been reviewed (review can lower a
        # score, which promotes unreviewed jobs; keep going until the top 2x quota is all reviewed).
        from concurrent.futures import ThreadPoolExecutor
        ev = evidence_lines(pr)
        cap = cfg["semantic"].get("max_calls_per_category", 60)
        prior = {r["job_id"]: json.loads(r["semantic"]) for r in db.connect().execute(
            "SELECT job_id, semantic FROM assessments WHERE semantic IS NOT NULL")}
        v3 = cfg.get("strategy", "v3") == "v3"
        groups = strategy.allocate(cfg.get("daily_total", 20)) if v3 else \
            {c: cfg["quotas"].get(c, 10) for c in ("A", "B", "C", "D", "E", "F")}
        for cat, quota in groups.items():
            need = 2 * max(quota, 2)
            calls = 0
            while calls < cap:
                live = sorted([x for x in scored if _group(x[4], v3) == cat and x[3]["eligibility"] != "fail"
                               and (not v3 or strategy.gate(x[2], x[4]["v3"])[0] in ("qualify", "review"))
                               and x[4]["score"] >= _bar(cfg, cat) - 5], key=lambda x: -x[4]["score"])[:need]
                todo = [x for x in live if not x[4].get("semantic")]
                if not todo:
                    break
                todo = todo[: min(len(todo), cap - calls, 10)]
                cached = [x for x in todo if x[2]["id"] in prior]
                fresh = [x for x in todo if x[2]["id"] not in prior]
                with ThreadPoolExecutor(max_workers=cfg["semantic"].get("workers", 5)) as ex:
                    sems = list(ex.map(lambda x: semantic.assess(x[2], ev, cfg["semantic"]["timeout_seconds"]), fresh))
                calls += len(fresh)
                for item, sem in list(zip(fresh, sems)) + [(x, prior[x[2]["id"]]) for x in cached]:
                    aid, st, job, el, sc = item
                    if not sem:
                        sem = {"qualifications_fit": sc["subscores"]["fit"], "interview_likelihood":
                               sc["subscores"]["interview"], "mandatory_requirements": [], "emphasize": [],
                               "one_line_rationale": "semantic review unavailable", "failed": True}
                    sc2, el2 = semantic.blend(sc, sem, el) if not sem.get("failed") else (dict(sc), el)
                    sc2["semantic"] = sem
                    scored[scored.index(item)] = (aid, st, job, el2, sc2)
                    stats["semantic"] += 0 if sem.get("failed") else 1
    for aid, st, job, el, sc in scored:
        db.save_assessment(job["id"], {**sc, **el, "semantic": sc.get("semantic")})
        if st == "DISCOVERED":
            db.transition(aid, "SCREENED", "screened")
            st = "SCREENED"
        stats["screened"] += 1
        if sc.get("v3") and el["eligibility"] != "fail":
            _qualify_v3(aid, st, job, sc, cfg, stats)
            continue
        if el["eligibility"] == "fail":
            fails = "; ".join(r["detail"] for r in el["eligibility_reasons"] if r["outcome"] == "fail")
            db.transition(aid, "REJECTED", f"screen: {fails}"[:500])
            stats["failed_eligibility"] += 1
        elif below_floor(job, cfg):
            db.transition(aid, "REJECTED", "screen: below Andrew's CRC floor (11/20) — bare coordinator title without "
                          "pay >= $85K at a hospital/AMC")
            stats["failed_eligibility"] += 1
        elif sc["score"] < (min(_bar(cfg, sc["category"]), 55.0) if job.get("ats") == "usajobs" or CORE_RX.search(job["title"])
                            else _bar(cfg, sc["category"])):
            # Andrew 11/17: federal (VA/NIH/DHA/CDC) roles qualify at 55 — veterans' preference offsets the score
            if st == "QUALIFIED":
                db.transition(aid, "SCREENED", f"rescored below threshold ({sc['score']})")
            stats["below_threshold"] += 1
        else:
            if st != "QUALIFIED":
                db.transition(aid, "QUALIFIED", f"score {sc['score']} ({el['eligibility']})")
            stats["qualified"] += 1
    return stats


def _qualify_v3(aid: int, st: str, job: dict, sc: dict, cfg: dict, stats: dict) -> None:
    """Andrew 12/30: seniority / comp-floor / lane gate, then the v3 score bar. Below-floor exceptional
    international-affairs roles go to a separate review queue instead of the main shortlist."""
    for k in ("rejected_v3", "review_queue", "held_other"):
        stats.setdefault(k, 0)
    decision, why = strategy.gate(job, sc["v3"])
    if decision == "reject":
        db.transition(aid, "REJECTED", f"screen: {why}"[:500])
        stats["rejected_v3"] += 1
        return
    if decision == "hold" or sc["score"] < _bar(cfg, sc["v3"]["lane"]) - (10 if decision == "review" else 0):
        if st == "QUALIFIED":
            db.transition(aid, "SCREENED", f"v3: {why if decision == 'hold' else 'below v3 bar'} ({sc['score']})")
        stats["held_other" if decision == "hold" else "below_threshold"] += 1
        return
    db.update_app(aid, review_queue=strategy.REVIEW_QUEUE_IR if decision == "review" else None)
    if st != "QUALIFIED":
        db.transition(aid, "QUALIFIED", why[:300])
    stats["review_queue" if decision == "review" else "qualified"] += 1


def _emp_key(e: str) -> str:
    """'Anduril Industries' == 'Anduril'; 'Scale' == 'Scale AI' (VC boards and ATS feeds name firms differently)."""
    e = re.sub(r"\b(industries|labs?|technologies|technology|ai|inc|llc|corp(oration)?|co|company|the|hq)\b", " ",
               (e or "").lower())
    return re.sub(r"[^a-z0-9]+", "", e)


def restamp_v3(reject: bool = True) -> dict:
    """Migration helper: stamp lane / resume version / comp / equity on prepared work, and send unapproved
    AWAITING_APPROVAL items that fail the v3 gate back as REJECTED (never touches anything you approved).
    NEEDS_HUMAN_ACTION items (hand-apply packets in flight) are stamped only."""
    cfg, terms, pr = load_config(), load_yaml("search.yaml", {}), profile()
    lex, tiers = lexicon(pr), _tiers()
    stats = {"stamped": 0, "rejected": 0}
    rows = db.connect().execute("SELECT a.id app_id, a.status, a.approved_at, j.* FROM applications a JOIN jobs j "
                                "ON j.id=a.job_id WHERE a.status IN ('AWAITING_APPROVAL','NEEDS_HUMAN_ACTION',"
                                "'MATERIALS_READY') AND a.submitted_at IS NULL").fetchall()
    for r in rows:
        job = dict(r)
        el = eligibility.screen(job, pr["facts"])
        sc = job_scoring.score(job, el, cfg, terms, tiers, lex)
        if not sc.get("v3"):
            continue
        prior = db.connect().execute("SELECT semantic FROM assessments WHERE job_id=?", (job["id"],)).fetchone()
        sem = json.loads(prior["semantic"]) if prior and prior["semantic"] else None
        if sem and not sem.get("failed"):
            sc, el = semantic.blend(sc, sem, el)
            sc["semantic"] = sem
        db.save_assessment(job["id"], {**sc, **el, "semantic": sc.get("semantic")})
        stats["stamped"] += 1
        decision, why = strategy.gate(job, sc["v3"])
        if reject and decision == "reject" and r["status"] == "AWAITING_APPROVAL" and not r["approved_at"]:
            db.transition(r["app_id"], "REJECTED", f"screen: {why}"[:500])
            stats["rejected"] += 1
    return stats


def shortlist_v3(total: int | None = None) -> dict[str, list]:
    """Lane-allocated shortlist (strategy.LANES). Unfilled lane slots spill only to roles at or above spill_bar;
    the below-floor international-affairs review queue is returned separately under 'review'."""
    from datetime import datetime, timedelta, timezone
    cfg = load_config()
    total = total or cfg.get("daily_total", 20)
    alloc = strategy.allocate(total)
    recent = (datetime.now(timezone.utc) - timedelta(days=3)).isoformat()
    rows = [r for r in db.pipeline_rows(limit=5000) if r["lane"] and not r["approved_at"]
            and (r["score"] or 0) >= _bar(cfg, r["lane"]) - (10 if r["review_queue"] else 0) and (
        r["status"] in ("QUALIFIED", "MATERIALS_READY", "AWAITING_APPROVAL")
        or (r["status"] == "NEEDS_HUMAN_ACTION" and r["updated_at"] >= recent))]
    # roles that already passed the requirement review outrank unreviewed ones (a passed review is evidence)
    main = sorted([r for r in rows if not r["review_queue"]],
                  key=lambda r: (r["status"] in ("AWAITING_APPROVAL", "MATERIALS_READY"), r["score"] or 0), reverse=True)
    out: dict[str, list] = {ln: [] for ln in alloc}
    per_emp: dict = {}
    used, seen_role = set(), set()
    from .job_normalization import norm_title
    cap = min(cfg["max_per_employer_per_day"], cfg.get("max_per_employer_per_lane", 2))

    def take(r, ln):
        emp = _emp_key(r["employer"])
        role = (emp, norm_title(re.sub(r"\s*[-–—,(|].*$", "", r["title"])))
        if per_emp.get((emp, ln), 0) >= cap or role in seen_role:
            return False   # v3: no single employer floods a lane; one requisition per role title
        per_emp[(emp, ln)] = per_emp.get((emp, ln), 0) + 1
        seen_role.add(role)
        out[ln].append(r)
        used.add(r["id"])
        return True

    for ln, n in alloc.items():
        for r in main:
            if len(out[ln]) >= n:
                break
            if r["lane"] == ln and r["id"] not in used:
                take(r, ln)
    spare = total - sum(len(v) for v in out.values())
    for r in main:   # spill: only clearly superior roles fill another lane's empty slots
        if spare <= 0 or (r["score"] or 0) < cfg.get("spill_bar", 75):
            break
        if r["id"] not in used and r["lane"] in out and take(r, r["lane"]):
            spare -= 1
    out["review"] = sorted([r for r in rows if r["review_queue"]], key=lambda r: -(r["score"] or 0))[:10]
    return out


def shortlist(quotas: dict | None = None) -> dict[str, list]:
    """Ranked per-category shortlist of QUALIFIED/ready applications, honoring employer caps."""
    cfg = load_config()
    if quotas is None and cfg.get("strategy", "v3") == "v3":
        return shortlist_v3()
    quotas = quotas or cfg["quotas"]
    out = {}
    for cat, n in quotas.items():
        from datetime import datetime, timedelta, timezone
        recent = (datetime.now(timezone.utc) - timedelta(days=3)).isoformat()
        # prepared work still in flight counts against today's quota (incl. manual Workday packets you
        # haven't filed yet), so parking an application never makes the system prepare more behind it
        rows = [r for r in db.pipeline_rows(category=cat, limit=2000)
                if r["status"] in ("QUALIFIED", "MATERIALS_READY", "AWAITING_APPROVAL")
                or (r["status"] == "NEEDS_HUMAN_ACTION" and r["updated_at"] >= recent)
                or (r["status"] in ("SUBMITTED", "CONFIRMATION_PENDING") and (r["submitted_at"] or r["updated_at"]) >= db.today())]
        # Andrew 11/6 "more remote and international": remote roles move up within each category
        def _rank(r):
            try:
                geo = (json.loads(r["subscores"] or "{}") or {}).get("geo", 80)
            except Exception:
                geo = 80
            loc = (r["location"] or "").lower() + " " + (r["country"] or "").lower()
            brazil = 8 if re.search(r"rio de janeiro|s[aã]o paulo|\bbrazil\b|\bbra[-\s]", loc) else 0
            return (r["score"] or 0) + max(0, geo - 80) * 0.3 + brazil  # remote +6, hybrid +3.6, Brazil +8 (Andrew 11/12)
        rows.sort(key=_rank, reverse=True)
        picked, per_emp = [], {}
        for r in rows:
            if per_emp.get(r["employer"], 0) >= cfg["max_per_employer_per_day"]:
                continue
            per_emp[r["employer"]] = per_emp.get(r["employer"], 0) + 1
            picked.append(r)
            if len(picked) >= n:
                break
        out[cat] = picked
    return out


def _norm_emp(e: str) -> str:
    e = re.sub(r"\b(plc|inc|llc|ltd|corp(oration)?|health|healthcare|medical center|the)\b", " ", (e or "").lower())
    return re.sub(r"[^a-z0-9]+", "", e)


def _canon_url(u: str) -> str:
    u = re.sub(r"[?#].*$", "", (u or "").lower().rstrip("/"))
    return re.sub(r"/application$|/apply$", "", re.sub(r"^https?://(www\.)?", "", u))


def _already_applied(job: dict) -> int | None:
    """Another application to the same employer + normalized title that was submitted, answered or packeted."""
    from .job_normalization import norm_title
    emp, title = _norm_emp(job["employer"]), norm_title(job["title"])
    rows = db.connect().execute(
        "SELECT a.id, j.employer, j.title, j.job_url, a.created_at, a.submitted_at FROM applications a JOIN jobs j ON j.id=a.job_id "
        "WHERE j.id!=? AND a.status IN "
        "('SUBMITTED','CONFIRMATION_PENDING','REJECTED','INTERVIEW','OFFER','NEEDS_HUMAN_ACTION','SUBMITTING')", (job["id"],))
    url = job.get("apply_url") or job.get("job_url")
    for r in rows:
        if url and r["job_url"] and _canon_url(r["job_url"]) == _canon_url(url):
            prior = db.app(r["id"])
            if not ("screen:" in (prior["status_reason"] or "") and prior["submitted_at"] is None):
                return r["id"]   # v3: the same posting reached through a different source
        if _norm_emp(r["employer"]) == emp and norm_title(r["title"]) == title:
            # Andrew 12/08 ("every CRC 2 role"): big centers post many separate requisitions under one generic title.
            # A different posting URL is a different job; a URL-less (Gmail-rebuilt) prior blocks only if recent.
            if job.get("job_url") and r["job_url"] and r["job_url"] != job["job_url"]:
                continue
            if not r["job_url"] and job.get("job_url") and job.get("ats") in ("workday", "greenhouse", "ashby"):
                continue  # the ATS itself refuses a true repeat of the same requisition
            if "screen:" in (db.app(r["id"])["status_reason"] or "") and db.app(r["id"])["submitted_at"] is None:
                continue  # rejected by our own screen, never actually applied
            return r["id"]
    return None


def _require_semantic(aid: int, job: dict) -> bool:
    """Run the mandatory-requirement review for one job; False (and REJECTED) if a required item is not met."""
    cfg = load_config()
    pr = profile()
    el = eligibility.screen(job, pr["facts"])
    sc = job_scoring.score(job, el, cfg, load_yaml("search.yaml", {}), _tiers(), lexicon(pr))
    sem = semantic.assess(job, evidence_lines(pr), cfg["semantic"]["timeout_seconds"]) if semantic.available() else None
    if sem:
        sc, el = semantic.blend(sc, sem, el)
        sc["semantic"] = sem
    db.save_assessment(job["id"], {**sc, **el, "semantic": sc.get("semantic")})
    if el["eligibility"] == "fail":
        fails = "; ".join(r["detail"] for r in el["eligibility_reasons"] if r["outcome"] == "fail")
        db.transition(aid, "REJECTED", f"screen: {fails}"[:500])
        return False
    return True


def prepare(app_ids: list[int], polish: bool = False, regenerate: bool = False) -> dict:
    """Phase 3: build tailored resume (+ cover letter when warranted) -> MATERIALS_READY -> AWAITING_APPROVAL."""
    stats = {"prepared": 0, "errors": {}}
    for aid in app_ids:
        a = db.app(aid)
        ok = ("QUALIFIED", "MATERIALS_READY") + (("AWAITING_APPROVAL", "NEEDS_HUMAN_ACTION") if regenerate else ())
        if a["status"] not in ok or (regenerate and a["approved_at"]):
            continue  # never swap materials under an approval you already gave
        job = dict(db.job(a["job_id"]))
        prior = _already_applied(job)
        if prior:
            # 12/04: the DB was rebuilt from Gmail (no URLs/locations), so also match on employer + title
            db.transition(aid, "REJECTED", f"duplicate: already applied to the same employer/title (app {prior})")
            stats["errors"][aid] = f"duplicate of app {prior}"
            continue
        cfg = load_config()
        if cfg.get("verify_before_prepare", True):
            from . import verify
            live, detail = verify.check(job)
            if live is False:
                db.transition(aid, "REJECTED", f"screen: vacancy not live on the employer's site ({detail})"[:500])
                stats["errors"][aid] = f"not live: {detail}"
                continue
        s = db.connect().execute("SELECT * FROM assessments WHERE job_id=?", (job["id"],)).fetchone()
        if s is None or not s["semantic"]:
            # Andrew 12/03: never build materials without the line-by-line mandatory-requirement review (a hand-imported
            # batch skipped it and a role needing 5-10 yrs pediatric-neurology research went out as a packet).
            if not _require_semantic(aid, job):
                stats["errors"][aid] = "mandatory requirement not met (semantic review)"
                continue
            s = db.connect().execute("SELECT * FROM assessments WHERE job_id=?", (job["id"],)).fetchone()
        from .tracks import SPECS, track_for
        trk = track_for(job, a["category"])   # Andrew 12/18: distinct resume per career track
        if cfg.get("strategy", "v3") == "v3":
            ev = json.loads(s["v3"]) if "v3" in s.keys() and s["v3"] else None
            ev = ev or strategy.evaluate(job, 60, 60)
            trk = ev["resume_version"]   # Andrew 12/30: one of seven resume versions
            db.update_app(aid, resume_version=trk, lane=ev["lane"])
        fam = SPECS[trk]["family"]
        sem = json.loads(s["semantic"]) if s["semantic"] else {}
        emph = sem.get("emphasize", [])
        try:
            res = resume_builder.build(aid, job, fam, emph, track=trk)
            need, why = cover_letter_builder.needed(job, a["category"], s["score"] or 0)
            if not need and (db.app(aid)["lane"] or "") in ("ir", "defense", "ghs", "intl_bd"):
                need, why = True, "v3 international / national-security lane"
            cov = cover_letter_builder.build(aid, job, fam, emph, polish=polish) if need else None
        except Exception as ex:
            stats["errors"][aid] = str(ex)
            db.transition(aid, "NEEDS_HUMAN_ACTION", f"materials failed: {ex}"[:400])
            continue
        fields = {"resume_path": res["pdf"], "resume_sha": res["sha256"], "resume_family": fam}
        if cov:
            fields.update(cover_path=cov["pdf"], cover_sha=cov["sha256"])
        db.update_app(aid, **fields, notes=f"cover letter: {why}" + (f" ({cov['words']} words, {cov['method']})" if cov else ""))
        if a["status"] in ("AWAITING_APPROVAL", "NEEDS_HUMAN_ACTION"):
            stats["prepared"] += 1  # regenerated in place; status unchanged
            continue
        if a["status"] == "QUALIFIED":
            db.transition(aid, "MATERIALS_READY", f"resume track={trk} family={fam}; cover={'yes' if cov else 'no'}")
        db.transition(aid, "AWAITING_APPROVAL", "review mode: materials ready for your approval")
        stats["prepared"] += 1
    return stats
