"""Workday candidate-account password reset (Andrew 12/04: every Workday tenant login was lost with the old container;
he OKs resets on his own career-site accounts).

  python3 scripts/workday_reset.py request <tenant login url> <email>
      e.g. https://icon.wd3.myworkdayjobs.com/broadbean_external/login  -> Workday emails <tenant>@otp.workday.com
  python3 scripts/workday_reset.py set <passwordreset link from that email> <email>
      saves a fresh password to data/credentials.json FIRST, then sets it on the tenant.
Then requeue the application (status NEEDS_HUMAN_ACTION is accepted by `jobbot submit`).
"""
import glob
import re
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from playwright.sync_api import sync_playwright  # noqa: E402

from jobbot import credentials as cr  # noqa: E402

A = lambda k: f'[data-automation-id="{k}"]'  # noqa: E731


def _ctx(p):
    exe = (glob.glob("/opt/pw-browsers/chromium-*/chrome-linux*/chrome") or [None])[0]
    return p.chromium.launch_persistent_context(tempfile.mkdtemp(), headless=True, executable_path=exe)


def request(login_url: str, email: str) -> None:
    with sync_playwright() as p:
        ctx = _ctx(p)
        pg = ctx.new_page()
        pg.goto(login_url, wait_until="networkidle", timeout=120000)
        pg.wait_for_timeout(5000)
        if pg.locator(A("utilityButtonSignIn")).count():
            pg.locator(A("utilityButtonSignIn")).first.click()
            pg.wait_for_timeout(3000)
        em = pg.get_by_role("button", name=re.compile(r"sign in with email", re.I))
        if em.count():
            em.first.click()
            pg.wait_for_timeout(2500)
        fl = pg.locator(A("forgotPasswordLink"))
        (fl.locator("visible=true") if fl.locator("visible=true").count() else fl).first.click(timeout=20000)
        pg.wait_for_timeout(2500)
        pg.locator(A("email")).first.fill(email)
        btn = pg.locator(A("click_filter") + '[aria-label="Reset Password"]')
        (btn.first if btn.count() else pg.get_by_role("button", name="Reset Password").first).click()
        pg.wait_for_timeout(5000)
        ctx.close()
    print(f"reset requested; open the newest email from the tenant's @otp.workday.com address")


def set_password(link: str, email: str) -> None:
    key = cr.site_key(link)
    d = cr._load()
    pw = cr.generate_password()
    d[key] = {"username": email, "url": f"https://{key}/", "status": "reset_pending", "password": pw}
    cr._save(d)  # saved before it is typed anywhere
    with sync_playwright() as p:
        ctx = _ctx(p)
        pg = ctx.new_page()
        pg.goto(link, wait_until="networkidle", timeout=120000)
        pg.wait_for_timeout(5000)
        boxes = pg.locator("input[type=password]")
        for i in range(boxes.count()):
            boxes.nth(i).fill(pw)
        btn = pg.locator(A("click_filter"))
        btn = btn.locator("visible=true") if btn.locator("visible=true").count() else \
            pg.get_by_role("button", name="Reset Password")
        btn.first.click()
        pg.wait_for_timeout(6000)
        body = pg.inner_text("body").lower()
        ok = "expired" not in body and "invalid" not in body[:400]
        cr.set_status(link, "created" if ok else "reset_failed")
        print(key, "reset ok" if ok else "reset FAILED", pg.url.split("?")[0])
        ctx.close()


if __name__ == "__main__":
    if len(sys.argv) != 4 or sys.argv[1] not in ("request", "set"):
        sys.exit(__doc__)
    (request if sys.argv[1] == "request" else set_password)(sys.argv[2], sys.argv[3])
