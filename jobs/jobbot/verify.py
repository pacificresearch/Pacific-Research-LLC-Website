"""Vacancy verification on the employer's official site (Andrew 12/30 quality control).

check(job) -> (live, detail)
  True   the posting is live on the employer's own ATS or careers site
  False  the posting is gone, OR the only URL is a job aggregator (not the employer's site)
  None   could not tell (network error or bot wall). Never treated as dead.
Greenhouse, Lever and Ashby are checked through their public posting APIs; other hosts by page status and
"no longer available" text. The result is stamped on jobs.last_verified / jobs.verified_status.
"""
from __future__ import annotations

import re
from datetime import datetime, timezone

AGGREGATOR_RX = re.compile(r"(ziprecruiter|indeed|linkedin|glassdoor|simplyhired|monster|careerbuilder|talent\.com|"
                           r"adzuna|jooble|dice\.com|lensa|jobright|jobgether|getro\.com|consider\.com|"
                           r"jobs\.a16z\.com|jobs\.sequoiacap|workatastartup|wellfound|builtin|themuse|"
                           r"remoterocketship|himalayas\.app|levels\.fyi)", re.I)
GONE_RX = re.compile(r"no longer (available|accepting|open|active)|position has been filled|job (is )?(not found|"
                     r"has expired|closed)|posting (has )?(expired|closed)|this job is closed|page not found|"
                     r"the job you are looking for", re.I)


def _get(url: str, timeout: int = 20):
    import requests
    from .job_discovery.base import http
    try:
        return http("GET", url, min_interval=0.5, retries=1, timeout=timeout, allow_redirects=True)
    except requests.HTTPError as ex:   # 404/410 is an answer, not an error
        return ex.response


def classify(url: str) -> str:
    u = url or ""
    if re.search(r"greenhouse\.io", u):
        return "greenhouse"
    if "jobs.ashbyhq.com" in u:
        return "ashby"
    if "jobs.lever.co" in u:
        return "lever"
    if "myworkday" in u:
        return "workday"
    if AGGREGATOR_RX.search(u):
        return "aggregator"
    return "site"


def _api(url: str) -> tuple[bool | None, str]:
    kind = classify(url)
    if kind == "greenhouse":
        m = re.search(r"greenhouse\.io/(?:embed/job_app\?for=)?([\w-]+)/jobs/(\d+)", url) or \
            re.search(r"for=([\w-]+).*token=(\d+)", url)
        if m:
            r = _get(f"https://boards-api.greenhouse.io/v1/boards/{m.group(1)}/jobs/{m.group(2)}")
            return (r.status_code == 200, f"greenhouse api {r.status_code}")
    if kind == "lever":
        m = re.search(r"jobs\.lever\.co/([\w-]+)/([0-9a-f-]{36})", url)
        if m:
            r = _get(f"https://api.lever.co/v0/postings/{m.group(1)}/{m.group(2)}")
            return (r.status_code == 200, f"lever api {r.status_code}")
    if kind == "ashby":
        m = re.search(r"jobs\.ashbyhq\.com/([^/?#]+)/([0-9a-f-]{36})", url)
        if m:
            r = _get(f"https://api.ashbyhq.com/posting-api/job-board/{m.group(1)}")
            if r.status_code == 200:
                ids = {j.get("id") for j in (r.json().get("jobs") or [])}
                return (m.group(2) in ids, "ashby board" + ("" if m.group(2) in ids else ": posting not listed"))
            return (None, f"ashby api {r.status_code}")
    r = _get(url)
    if r.status_code in (404, 410):
        return (False, f"HTTP {r.status_code}")
    if r.status_code >= 400:
        return (None, f"HTTP {r.status_code}")
    if GONE_RX.search(r.text[:200000]) and kind != "workday":
        return (False, "page says the posting is closed")
    return (True, f"{kind} page {r.status_code}")


def check(job: dict, stamp: bool = True) -> tuple[bool | None, str]:
    urls = [u for u in (job.get("apply_url"), job.get("job_url")) if u]
    official = [u for u in urls if classify(u) != "aggregator"]
    if urls and not official:
        live, detail = False, "only an aggregator URL; apply on the employer's own site"
    elif not urls:
        live, detail = None, "no URL"
    else:
        try:
            live, detail = _api(official[0])
        except Exception as ex:   # network trouble never kills a job
            live, detail = None, f"check failed: {ex.__class__.__name__}"
    if stamp and job.get("id"):
        from . import application_tracker as db
        with db.tx() as con:
            con.execute("UPDATE jobs SET last_verified=?, verified_status=? WHERE id=?",
                        (datetime.now(timezone.utc).isoformat(timespec="seconds"),
                         {True: "live", False: "gone", None: "unknown"}[live] + f": {detail}"[:200], job["id"]))
            if live is False and "aggregator" not in detail:
                con.execute("UPDATE jobs SET active=0 WHERE id=?", (job["id"],))
    return live, detail
