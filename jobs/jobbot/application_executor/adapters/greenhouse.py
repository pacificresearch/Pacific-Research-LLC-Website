"""Greenhouse hosted application form (job-boards.greenhouse.io / boards.greenhouse.io / embeds)."""
import re

from .base import run_form



def form_url(url: str, job: dict | None = None) -> str:
    m = re.search(r"greenhouse\.io/(?:embed/job_app\?for=)?([\w-]+)/jobs/(\d+)", url)
    if m:
        return f"https://job-boards.greenhouse.io/{m.group(1)}/jobs/{m.group(2)}"
    # company careers page that embeds Greenhouse (?gh_jid=...): go to the hosted form directly
    jid = re.search(r"gh_jid=(\d+)", url)
    src = (job or {}).get("source") or ""
    if jid and src.startswith("greenhouse:"):
        # embed form: renders the application itself (the hosted board may redirect to the company site)
        return f"https://boards.greenhouse.io/embed/job_app?for={src.split(':', 1)[1]}&token={jid.group(1)}"
    return url


def open_and_fill(page, url, job, pr, app_row, evid, wait_human_seconds=0):
    target = form_url(url, job)
    page.goto(target, wait_until="domcontentloaded", timeout=45000)
    page.wait_for_timeout(2500)
    # 12/08 (Tarsus): some boards redirect the hosted job page to the company's own careers page, where the form
    # lives in a cross-origin iframe; the embed form renders the same application directly.
    m = re.search(r"greenhouse\.io/([\w-]+)/jobs/(\d+)", target)
    if m and "greenhouse.io" not in page.url:
        page.goto(f"https://job-boards.greenhouse.io/embed/job_app?for={m.group(1)}&token={m.group(2)}",
                  wait_until="domcontentloaded", timeout=45000)
        page.wait_for_timeout(2500)
    # A closed Greenhouse job redirects to the company board with ?error=true
    from .. import Blocked
    if re.search(r"[?&]error=true", page.url) and not page.locator("input[type=file]").count():
        raise Blocked(["POSTING CLOSED: Greenhouse redirected to the job board (job no longer open)"])
    btn = page.locator("button:has-text('Apply'), a:has-text('Apply for this job')")
    if btn.count() and not page.locator("input[type=file]").count():
        btn.first.click()
        page.wait_for_timeout(1500)
    return run_form(page, job, pr, app_row, evid, wait_human_seconds)


def submit(page):
    page.locator("button[type=submit]:has-text('Submit'), input[type=submit], button:has-text('Submit application')").first.click()
