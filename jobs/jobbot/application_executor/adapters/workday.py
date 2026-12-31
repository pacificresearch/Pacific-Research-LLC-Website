"""Workday (myworkdayjobs.com / myworkdaysite.com) multi-step application.

Flow: Apply Manually -> Create Account / Sign In -> My Information -> My Experience ->
Application Questions -> Voluntary Disclosures -> Self Identify -> Review -> Submit.

Built against live Workday markup (data-automation-id attributes are Workday's stable test hooks).
Account: one per tenant host, email = profile.account_email, Chrome-strength password from
credentials.py (saved before it is typed). The "I Accept" applicant-privacy box on account creation is
accepted under Andrew's standing instruction to create portal logins; its text is logged.

Every other field goes through the same policy as the other adapters: optional -> skipped; required
voluntary disclosure -> "I don't wish to answer"; anything else required that has no approved answer ->
Blocked (NEEDS_HUMAN_ACTION). Review mode stops on the Review step; submit mode clicks Submit there.
"""
from __future__ import annotations

import os
import re
from datetime import date

from ... import credentials
from ..guards import FACT_CLAIM_RX, years_option, job_in_us, attestation_id, classify, is_plain_consent, match_option, salary_answer, scope_work_auth
from .base import CORE_FIELDS, DECLINE_KEYS, DECLINE_RX, captcha_visible

A = lambda aid: f"[data-automation-id='{aid}']"  # noqa: E731

FIELDS_JS = r"""
() => [...document.querySelectorAll("[data-automation-id^='formField-']")].filter(e => e.offsetParent).map((e, i) => {
  e.setAttribute('data-jobbot-wd', String(i));
  const lab = e.querySelector('label, legend');
  const label = (lab ? lab.innerText : e.innerText.split('\n')[0] || '').replace(/\s+/g, ' ').trim();
  const radios = [...e.querySelectorAll("input[type=radio]")];
  const cb = e.querySelectorAll("input[type=checkbox]");
  const btn = e.querySelector("button[aria-haspopup='listbox']");
  const multi = e.querySelector("[data-automation-id='multiselectInputContainer']");
  const date = e.querySelector("[data-automation-id*='dateSection']");
  const ta = e.querySelector('textarea'); const inp = e.querySelector("input[type=text], input:not([type]), input[type=tel], input[type=email], input[type=number]");
  let type = radios.length ? 'radio' : cb.length ? 'checkbox' : btn ? 'select' : multi ? 'multiselect' : date ? 'date' : ta ? 'textarea' : inp ? 'text' : 'other';
  const opts = (radios.length ? radios : (cb.length > 1 ? [...cb] : [])).map(r => { const l = document.querySelector(`label[for='${r.id}']`); return l ? l.innerText.trim() : r.value; });
  const sel = e.querySelector("[data-automation-id='selectedItem']");
  const value = btn ? btn.innerText.trim() : multi ? (sel ? sel.innerText.trim() : '') : (inp ? inp.value : ta ? ta.value : '');
  return {i, id: e.getAttribute('data-automation-id').slice(10), label, required: /\*\s*$/.test(label) || !!e.querySelector('[aria-required=true],[required]'),
          type, options: opts, value, checked: cb.length ? cb[0].checked : null};
})
"""


class WorkdayError(Exception):
    pass


def _step(page) -> str:
    loc = page.locator(A("progressBarActiveStep"))
    return re.sub(r"^current step \d+ of \d+\s*", "", loc.inner_text().strip()) if loc.count() else "?"


def _accept_cookies(page):
    for sel in (A("legalNoticeAcceptButton"),):
        if page.locator(sel).count():
            page.click(sel)


def sign_in_or_create(page, url, pr, log):
    email = pr.get("account_email") or pr["contact"]["email"]
    cred, new = credentials.get_or_create(url, email)
    if new and not page.locator(A("createAccountSubmitButton")).count():
        # first visit lands on Sign In: switch to Create Account instead of signing in with a fresh password
        link = page.locator(A("createAccountLink"))
        if not link.count():
            link = page.get_by_role("button", name=re.compile(r"^create account$", re.I))
        if link.count():
            link.first.click()
            page.wait_for_timeout(2500)
    if page.locator(A("createAccountSubmitButton")).count() and new:
        page.fill(A("email"), email)
        page.fill(A("password"), cred["password"])
        page.fill(A("verifyPassword"), cred["password"])
        box = page.locator(A("createAccountCheckbox"))
        if box.count():
            log.append({"label": "Create-account applicant privacy notice", "key": "account_terms",
                        "value": "accepted (standing instruction: create portal logins)", "ok": True})
            try:
                _tick(page, box.first.locator("xpath=.."))
            except Exception:
                box.first.check(force=True)
        btn = A("click_filter") if page.locator(A("click_filter")).count() else A("createAccountSubmitButton")
        page.click(btn)
    else:
        if page.locator(A("signInLink")).count():
            page.click(A("signInLink"))
            page.wait_for_timeout(1500)
        page.fill(A("email"), email)
        page.fill(A("password"), cred["password"])
        btn = A("click_filter") if page.locator(A("click_filter")).count() else A("signInSubmitButton")
        page.click(btn)
    page.wait_for_timeout(6000)
    for _ in range(3):  # slow tenants: Create Account can take >6 s to clear (NCH/OSU/Lurie 12/09)
        if not (new and page.locator(A("createAccountSubmitButton")).count()) or page.locator(A("errorMessage")).count():
            break
        page.wait_for_timeout(5000)
    body = page.inner_text("body").lower()
    if "verify your account" in body or "verification email" in body:
        credentials.set_status(url, "needs_email_verification")
        raise WorkdayError("account created — Workday sent a verification email to "
                           f"{email}; click it (or let a Claude session read it) and re-run")
    if page.locator(A("errorMessage")).count() and (_step(page).startswith(("Create Account", "Sign In"))
                                                    or page.locator(A("password")).count()):
        if new:
            credentials.set_status(url, "pending_signup")
        raise WorkdayError("sign-in failed: " + page.locator(A("errorMessage")).first.inner_text()[:200])
    if new and page.locator(A("createAccountSubmitButton")).count():
        credentials.set_status(url, "pending_signup")
        raise WorkdayError("account creation did not complete (still on Create Account) — retry")
    credentials.set_status(url, "active")
    log.append({"label": "portal account", "key": "account", "value": f"{email} @ {credentials.site_key(url)}",
                "ok": True})


def _all_listbox_texts(page) -> list[str]:
    """Workday listboxes are virtualized: scroll the open list to collect every option."""
    seen: list[str] = []
    lb = page.locator("[role='listbox']:visible").last
    for _ in range(80):
        for t in page.locator("[role='option']:visible").all_inner_texts():
            t = t.strip()
            if t and t not in seen:
                seen.append(t)
        try:
            # scroll the element that actually scrolls (often an ancestor of the listbox, not the listbox itself)
            at_end = lb.evaluate("""e => { let n = e.querySelector("[role='option']") || e;
                while (n && n !== document.body && !(n.scrollHeight > n.clientHeight + 4 &&
                       /auto|scroll/.test(getComputedStyle(n).overflowY))) n = n.parentElement;
                if (!n || n === document.body) n = e;
                const b = n.scrollTop; n.scrollTop += Math.max(200, n.clientHeight * 0.8);
                return n.scrollTop === b; }""")
        except Exception:
            break
        page.wait_for_timeout(200)
        if at_end:
            break
    try:
        lb.evaluate("""e => { let n = e.querySelector("[role='option']") || e;
            while (n && n !== document.body) { if (n.scrollTop) n.scrollTop = 0; n = n.parentElement; } }""")
    except Exception:
        pass
    return seen


MINOR_RX = re.compile(r"\bi am (under|younger than) (the age of )?18|\bi am a minor\b", re.I)


def _choose_listbox(page, field, option_text, _retry=True):
    page.keyboard.press("Escape")  # close any listbox left open by the previous field
    page.wait_for_timeout(200)
    field.locator("button[aria-haspopup='listbox']").click()
    page.wait_for_timeout(600)
    texts = _all_listbox_texts(page)
    if _retry and not (option_text in texts or match_option(option_text, texts)):
        # a stale popup from another field can be the one read: close, reopen, read again
        page.keyboard.press("Escape")
        page.wait_for_timeout(500)
        return _choose_listbox(page, field, option_text, _retry=False)
    pick = option_text if option_text in texts else match_option(option_text, texts)
    if pick and MINOR_RX.search(pick) and not MINOR_RX.search(option_text):
        pick = None  # 12/09 backstop: a fuzzy 'Yes'/'No' must never land on an option that says the applicant is a minor
    if pick:  # bring it into view in the virtualized list before clicking
        lb = page.locator("[role='listbox']:visible").last
        for _ in range(25):
            o = page.get_by_role("option", name=pick, exact=True)
            if o.count() and o.first.is_visible():
                break
            try:
                lb.evaluate("""e => { let n = e.querySelector("[role='option']") || e;
                    while (n && n !== document.body && !(n.scrollHeight > n.clientHeight + 4 &&
                           /auto|scroll/.test(getComputedStyle(n).overflowY))) n = n.parentElement;
                    if (!n || n === document.body) n = e; n.scrollTop += Math.max(200, n.clientHeight * 0.8); }""")
            except Exception:
                break
            page.wait_for_timeout(150)
    if not pick:
        page.keyboard.press("Escape")
        return None, texts
    exact = page.get_by_role("option", name=pick, exact=True)
    (exact.first if exact.count() else page.locator("[role='option']", has_text=pick).first).click()
    page.wait_for_timeout(400)
    return pick, texts


OPT = "[data-automation-id='activeListContainer'] [data-automation-id='promptOption']"


def _open_options(page):
    loc = page.locator(OPT)
    seen, texts = set(), []
    for k in range(min(loc.count(), 80)):
        t = loc.nth(k).inner_text().strip()
        if t and t not in seen and loc.nth(k).is_visible():
            seen.add(t)
            texts.append(t)
    return texts


# acceptable field-of-study picks for an MA in International Studies
FOS_OK = re.compile(r"^\s*(international|global)\b.*(stud|relation|affair)|^\s*other\s*$", re.I)


_SCROLL_JS = """(e, d) => { let n = e.querySelector("[role='option']") || e;
    while (n && n !== document.body && !(n.scrollHeight > n.clientHeight + 4 &&
           /auto|scroll/.test(getComputedStyle(n).overflowY))) n = n.parentElement;
    if (!n || n === document.body) n = e; n.scrollTop += d * Math.max(200, n.clientHeight * 0.8); }"""


def _dbg(msg):
    import os
    if os.environ.get("JOBBOT_WD_DEBUG"):
        with open(os.environ["JOBBOT_WD_DEBUG"], "a") as fh:
            fh.write(msg + "\n")


def _scroll_pick(page, loc, cands, ok_rx=None, max_steps=80):
    """Open a virtualized Workday listbox and scroll through it, clicking the first option that matches a
    candidate exactly (case-insensitive) or ok_rx. Prefers earlier candidates; 'Other' only if nothing better."""
    btn = loc.locator("button[aria-haspopup='listbox']").first
    try:
        page.keyboard.press("Escape")
        btn.click()
        page.wait_for_timeout(500)
    except Exception as ex:
        _dbg(f"scroll_pick open failed: {ex}")
        return None
    _dbg(f"scroll_pick start cands={cands} listboxes={page.locator('[role=listbox]:visible').count()}")
    want = [c.strip().lower() for c in cands]
    best = None  # (rank, text)
    seen = set()
    for _ in range(max_steps):
        opts = page.locator("[role='listbox']:visible [role='option']")
        texts = [t.strip() for t in opts.all_inner_texts()]
        new = [t for t in texts if t and t not in seen]
        for t in new:
            seen.add(t)
            low = t.lower()
            if low == "other":
                rank = len(want) + 1  # last resort only
            elif low in want:
                rank = want.index(low)
            elif ok_rx and ok_rx.search(t):
                rank = len(want)
            else:
                rank = None
            if rank is not None and (best is None or rank < best[0]):
                best = (rank, t)
        _dbg(f"scroll step: {len(texts)} visible, {len(new)} new, first={texts[:1]} last={texts[-1:]} best={best}")
        if best and best[0] == 0:
            break
        if not new:
            break
        try:
            page.locator("[role='listbox']:visible").last.evaluate(_SCROLL_JS, 1)
        except Exception:
            break
        page.wait_for_timeout(250)
    if not best:
        page.keyboard.press("Escape")
        return None
    target = best[1]
    for _ in range(max_steps):  # the chosen option may have scrolled out of the DOM: bring it back and click it
        o = page.locator("[role='listbox']:visible [role='option']").filter(has_text=re.compile(rf"^\s*{re.escape(target)}\s*$"))
        if o.count():
            o.first.click()
            page.wait_for_timeout(500)
            return target
        try:
            page.locator("[role='listbox']:visible").last.evaluate(_SCROLL_JS, -1)
        except Exception:
            break
        page.wait_for_timeout(200)
    page.keyboard.press("Escape")
    return None


def _unselect(page, field, text):
    chips = field.locator("[data-automation-id='selectedItem']", has_text=text)
    for i in range(chips.count() - 1, -1, -1):
        x = chips.nth(i).locator("[data-automation-id='DELETE_charm'], [aria-label*='elete' i], [aria-label*='emove' i]")
        if x.count():
            x.first.click(force=True)
            page.wait_for_timeout(600)


def _fill_full_date(page, loc, d) -> bool:
    """Workday MM/DD/YYYY widget: click the month display layer, type MMDDYYYY (auto-advances), verify."""
    mi = loc.locator("[data-automation-id='dateSectionMonth-input']")
    want = (str(d.month), str(d.day), str(d.year))

    def cur():
        try:
            return tuple(str(int(loc.locator(f"[data-automation-id='dateSection{p}-input']").first.input_value() or 0))
                         for p in ("Month", "Day", "Year"))
        except Exception:
            return ()
    for _ in range(3):
        if not mi.count() or cur() == want:
            break
        disp = loc.locator("[data-automation-id='dateSectionMonth-display']")
        try:
            (disp.first if disp.count() else mi.first).scroll_into_view_if_needed(timeout=5000)
            (disp.first if disp.count() else mi.first).click(timeout=5000)
        except Exception:
            mi.first.evaluate("e => { e.scrollIntoView({block: 'center'}); e.focus(); }")
        page.keyboard.type(f"{d.month:02d}{d.day:02d}{d.year}", delay=80)
        page.keyboard.press("Tab")
        page.wait_for_timeout(500)
    return cur() == want


def _tick(page, loc) -> None:
    """Tick a Workday checkbox (native input, styled role=checkbox, or its label) and VERIFY it stuck:
    a forced check() on a styled box can leave React state unchecked (MGB 'I certify' box)."""
    def checked():
        try:
            box = loc.locator("input[type=checkbox]")
            if box.count() and box.first.is_checked():
                return True
            rb = loc.locator("[role=checkbox]")
            return bool(rb.count() and (rb.first.get_attribute("aria-checked") or "") == "true")
        except Exception:
            return False
    if checked():
        return
    for sel in ("input[type=checkbox]", "[role=checkbox]", "label", "[data-automation-id*='checkbox' i]"):
        el = loc.locator(sel)
        if not el.count():
            continue
        el = el.first
        for how in ("click", "space", "force"):
            try:
                if how == "click":
                    el.scroll_into_view_if_needed(timeout=3000)
                    el.click(timeout=4000)
                elif how == "space":
                    el.focus()
                    page.keyboard.press("Space")
                else:
                    el.check(force=True, timeout=4000) if sel == "input[type=checkbox]" else el.click(force=True, timeout=4000)
            except Exception:
                pass
            page.wait_for_timeout(300)
            if checked():
                return
    raise RuntimeError("could not tick the checkbox")


def _choose_exact(page, inp, text):
    for attempt in (None, text):
        if attempt:
            inp.fill(attempt)
            inp.press("Enter")
            page.wait_for_timeout(1500)
        texts = _open_options(page)
        pick = next((t for t in texts if t.strip().lower() == text.lower()), None)
        if pick:
            page.locator(OPT).filter(has_text=re.compile(rf"^\s*{re.escape(pick)}\s*$")).first.click()
            page.wait_for_timeout(1200)
            page.keyboard.press("Escape")
            return pick, texts
    page.keyboard.press("Escape")
    return None, texts


def _choose_multiselect(page, field, text, exact=False):
    inp = field.locator("input").first
    try:
        inp.click(timeout=5000)
    except Exception:  # a leftover search popup from a previous try can cover the input
        page.keyboard.press("Escape")
        inp.click(force=True, timeout=5000)
    try:
        if inp.input_value(timeout=3000):
            inp.fill("", timeout=5000)  # clear a previous search term so the full list comes back
    except Exception:
        try:
            inp.press("Control+a", timeout=3000)
            inp.press("Backspace", timeout=3000)
        except Exception:
            pass
    page.wait_for_timeout(1200)
    texts = _open_options(page)  # options shown for THIS field only (scoped to the active popup)
    texts = [t for t in texts if not re.fullmatch(r"\s*no items\.?\s*", t, re.I)]  # empty search-first prompt
    if exact:  # e.g. "Other": never let it match "Mgmt & Business Admin - Other"
        return _choose_exact(page, inp, text)
    pick = match_option(text, texts) or (texts[0] if len(texts) == 1 else None)
    if not pick and not re.search(r"website|career", text, re.I):  # long lists (field of study, skills): type to filter
        inp.fill(text)
        inp.press("Enter")
        page.wait_for_timeout(1500)
        chips = [c.strip() for c in field.locator("[data-automation-id='selectedItem']").all_inner_texts()]
        auto = next((c for c in chips if text.lower() in c.lower() or c.lower() in text.lower()), None)
        if auto:  # a single exact search hit is auto-selected on Enter (no list shown)
            _dbg(f"MULTI typed={text!r} auto-selected {auto!r}")
            page.keyboard.press("Escape")
            return auto, [auto]
        more = _open_options(page)
        _dbg(f"MULTI typed={text!r} -> {more[:12]}")
        more = [t for t in more if not re.fullmatch(r"\s*no items\.?\s*", t, re.I)]
        if more:
            texts = more
            pick = match_option(text, texts) or next((t for t in texts if text.lower() in t.lower()), None) \
                or (texts[0] if len(texts) == 1 else None)
    if not pick and re.search(r"website|career", text, re.I) and not any(
            re.search(r"(company|corporate|career).*(site|website|page)|careers? (site|page|website)|website", t, re.I)
            for t in texts):
        for term in ("website", "career", "company", "linkedin", "indeed", "job board"):  # long, virtualized lists: filter by typing
            inp.fill(term)
            inp.press("Enter")
            page.wait_for_timeout(1500)
            more = [t for t in _open_options(page) if not re.fullmatch(r"\s*no (items|results)( found)?\.?\s*", t, re.I)]
            if more:
                texts = more
                break
    if not pick and re.search(r"website|career", text, re.I) and not texts:
        page.keyboard.press("Escape")
        return None, texts
    if not pick and re.search(r"website|career", text, re.I):
        # Andrew 11/6: source "can be anything — click whatever is easiest". Prefer site/job-board wording; never an
        # option that asserts something untrue (referral, recruiter contact, current worker) or needs follow-ups.
        unsafe = re.compile(r"referr|employee|recruiter|contingent|worker|agency|campus|university|fair|event|"
                            r"intern|former|current|other \(please|specify|alliance|association|society|hispanic|latin|black|women|veteran|military|"
                            r"diversity|affinity|network|organization|professional|club|chapter|conference|magazine|publication", re.I)
        prefs = [r"(company|corporate|career).*(site|website|page)|careers? (site|page|website)|website",
                 r"job board|indeed|linkedin|internet|online|search engine|glassdoor|social"]
        for rx in prefs:
            pick = next((t for t in texts if re.search(rx, t, re.I) and not unsafe.search(t)), None)
            if pick:
                break
        if not pick:
            pick = next((t for t in texts if not unsafe.search(t)), None)
    if False:  # legacy branch kept for readability
        pass
    if not pick and re.search(r"website|career", text, re.I):  # "How did you hear": company site wording varies
        pick = next((t for t in texts if re.search(r"(company|corporate|career).*(site|website|page)|careers? (site|page|website)|"
                                                    r"^website$|company website", t, re.I)), None)
    if not pick:
        page.keyboard.press("Escape")
        return None, texts
    exact = page.locator(OPT).filter(has_text=re.compile(rf"^\s*{re.escape(pick)}\s*$"))
    target = exact.first if exact.count() else page.locator(OPT, has_text=pick).first
    target.click()
    page.wait_for_timeout(1500)
    selected = field.locator("[data-automation-id='selectedItem']").count() > 0
    if not selected:  # option rendered with its own checkbox (e.g. Thermo Fisher citizenship): tick that box
        for sel in ("input[type=checkbox]", "[role=checkbox]", "[data-automation-id*='checkbox' i]"):
            try:
                box = target.locator(sel)
                if box.count():
                    box.first.click(force=True, timeout=3000)
                    page.wait_for_timeout(1200)
                    break
            except Exception:
                continue
    now = _open_options(page)
    selected = field.locator("[data-automation-id='selectedItem']").count() > 0
    for _ in range(3):  # nested prompts: a category opens a sub-list, sometimes with a same-named leaf
        if selected or not now or set(now) == set(texts):
            break
        leaf = next((t for t in now if t == pick), None) or (now[0] if len(now) == 1 else None)
        if not leaf:
            break
        page.locator(OPT).filter(has_text=re.compile(rf"^\s*{re.escape(leaf)}\s*$")).first.click()
        page.wait_for_timeout(1200)
        texts, now = now, _open_options(page)
        selected = field.locator("[data-automation-id='selectedItem']").count() > 0
    sub = [t for t in now if t != pick] if (now and set(now) != set(texts)) else []  # sub-menu only if the list CHANGED
    if sub and not selected:
        # hierarchical prompt (e.g. Website -> specific site): take the employer's own careers site
        nxt = next((t for t in sub if re.search(r"career|company|corporate|website", t, re.I)), sub[0] if len(sub) == 1 else None)
        if not nxt and re.search(r"website|career", text, re.I):  # e.g. Job Board -> [Glassdoor, ..., Other Job Board]
            from .base import neutral_source_option
            nxt = neutral_source_option(sub)
        if not nxt:
            page.keyboard.press("Escape")
            return None, sub
        page.locator(OPT, has_text=nxt).first.click()
        page.wait_for_timeout(800)
        pick = f"{pick} > {nxt}"
    page.keyboard.press("Escape")
    return pick, texts


def _override(label):
    from ...evidence_answers import _norm, cache
    c, k = cache(), _norm(" ".join((label or "").replace("*", " ").split()))
    hit = (c.get(k) or {}).get("override")
    if hit is None and len(k) >= 60:  # truncated / extended copies of the same question
        hit = next((v["override"] for kk, v in c.items() if v.get("override") is not None and len(kk) >= 60
                    and (k.startswith(kk[:120]) or kk.startswith(k[:120]))), None)
    return hit


def _value_for(key, label, f, job, pr):
    c, ans = pr["contact"], pr.get("approved_answers", {}) or {}
    addr = pr.get("address") or {}
    first, last = c["name"].split()[0], c["name"].split()[-1]
    by_id = {"legalName--firstName": first, "legalName--lastName": last, "addressLine1": addr.get("line1"),
             "city": addr.get("city"), "postalCode": addr.get("postal_code"), "countryRegion": addr.get("state"),
             "phoneNumber": re.sub(r"\D", "", c["phone"]), "phoneType": "Mobile", "email": pr.get("account_email"),
             "source": "Website" if re.search(r"website|career", str(ans.get("how_did_you_hear")), re.I)
             else ans.get("how_did_you_hear"), "country": "United States of America",
             "countryPhoneCode": "United States of America (+1)"}
    edu = (pr.get("education_structured") or [{}])[0]
    by_id.update({"firstYearAttended": str(edu.get("start", ""))[:4] or None,
                  "lastYearAttended": str(edu.get("end", ""))[:4] or None})
    by_id.update({"school": edu.get("school"), "schoolName": edu.get("school"), "degree": edu.get("degree"),
                  "fieldOfStudy": edu.get("discipline"), "fieldsOfStudy": edu.get("discipline")})
    if f["id"] in by_id:
        return by_id[f["id"]]
    if f["type"] == "date" and re.fullmatch(r"to \(actual or expected\)\*?", label.strip(), re.I):
        return str(edu.get("end", ""))[:4] or None
    from ...evidence_answers import _norm, cache
    ov = _override(label)
    if ov is not None:  # Andrew's explicit answer for this exact question beats any classifier key
        return ov
    if key == "education_level":
        return edu.get("degree")
    if key in ("school", "degree", "discipline"):
        return {"school": edu.get("school"), "degree": edu.get("degree"), "discipline": edu.get("discipline")}[key]
    if key in ("first_name", "last_name", "full_name", "email", "phone"):
        return {"first_name": first, "last_name": last, "full_name": c["name"], "email": pr.get("account_email"),
                "phone": c["phone"]}[key]
    if key == "addr_county":
        return addr.get("county") or ("Orange" if (addr.get("city") or "").lower() == "orange" else None)
    if key == "citizenship_country" and str(ans.get("us_citizen", "")).lower().startswith("yes"):
        opts = [o.lower() for o in f.get("options", []) or []]
        if ("yes" in opts or not opts) and re.search(r"are you (one of the following|any of the following)\b.{0,20}u\.?s\.? citizen", label, re.I):
            return "Yes"  # 'Are you one of the following: 1. US Citizen 2. LPR ...?' -> Yes/No
        return "United States of America"
    if key == "salary_expectation":
        return salary_answer(ans.get("salary_expectation_rule"), job)
    if key == "age_under_18" and str(ans.get("age_18_or_over", "")).lower().startswith("yes"):
        # "If you are under 18, can you provide a work permit?" -- applicant is 18+; same rule as the Oracle adapter
        opts = f.get("options", []) or []
        na = next((o for o in opts if re.search(r"^n/?a\b|not applicable|18 (years )?(of age )?or older|over (the age of )?18|not under 18|i am 18", o, re.I)), None)
        if na:
            return na
        if any(re.search(r"under 18", o, re.I) for o in opts):
            return None  # every option claims he is under 18 -> never pick one; leave it for a human
        return "No"
    if key == "licensed_hcp" and f["type"] == "select" and re.search(r"\(\s*[ABC]\s*\)", label):
        hcp = pr.get("hcp_option_letter")  # employer-coded A/B/C answer sets, mapped once from the question text
        if hcp:
            return hcp
    if key == "previously_employed_here" or re.search(r"previously (worked|been employed)|worked for .* before", label, re.I):
        prior = [p.lower() for p in pr.get("prior_employers", [])]
        return "Yes" if any(p in job["employer"].lower() for p in prior) else ans.get("previously_employed_here")
    if key == "former_affiliate" and re.search(r"\bcurrently\b|as of today|active employee", label, re.I) \
            and not re.search(r"former|previous|ever", label, re.I):
        return "No"  # currently employed by / enrolled at the employer: his only current employer is his own LLC
    if key == "former_affiliate":  # 'former student, employee or affiliate of X?' -> his employers + schools
        mine = [p.lower() for p in pr.get("prior_employers", [])] + \
               [str(e.get("school", "")).lower() for e in (pr.get("education_structured") or []) if isinstance(e, dict)] + ["ucla"]
        emp = job["employer"].lower()
        return "Yes" if any(m and (m in emp or emp in m) for m in mine) else ans.get("employer_affiliation")
    return ans.get(key)


MONTHS = {m: i for i, m in enumerate(["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov",
                                      "dec"], 1)}


def parse_dates(dates: str) -> tuple[tuple[int, int] | None, tuple[int, int] | None, bool]:
    """'Nov 2021 - Feb 2026' -> ((11, 2021), (2, 2026), False); '... - Present' -> current=True."""
    parts = re.split(r"\s*[-–]\s*", dates.strip())

    def one(x):
        m = re.match(r"([A-Za-z]{3})[a-z]*\.?\s+(\d{4})", x.strip())
        return (MONTHS[m.group(1).lower()], int(m.group(2))) if m else None
    start = one(parts[0]) if parts else None
    current = len(parts) > 1 and parts[1].lower().startswith("present")
    end = None if current or len(parts) < 2 else one(parts[1])
    return start, end, current


def _date_value(sec) -> tuple[str, str]:
    mi = sec.locator("[data-automation-id='dateSectionMonth-input']")
    yi = sec.locator("[data-automation-id='dateSectionYear-input']")
    return (mi.first.get_attribute("aria-valuenow") or mi.first.input_value() if mi.count() else "",
            yi.first.get_attribute("aria-valuenow") or yi.first.input_value() if yi.count() else "")


def _fill_date(sec, mm_yy):
    """Workday MM/YYYY widget: focus the month and type MMYYYY (it auto-advances); retype if a wrong value is saved."""
    if not mm_yy or not sec.count():
        return
    m, y = mm_yy
    cur_m, cur_y = _date_value(sec)
    if cur_m and cur_y and int(cur_m) == m and int(cur_y) == y:
        return
    mi = sec.locator("[data-automation-id='dateSectionMonth-input']")
    target = mi.first if mi.count() else sec.locator("input").first
    disp = sec.locator("[data-automation-id='dateSectionMonth-display']")
    try:
        (disp.first if disp.count() else target).scroll_into_view_if_needed(timeout=5000)
        (disp.first if disp.count() else target).click(timeout=5000)
    except Exception:
        target.evaluate("e => { e.scrollIntoView({block: 'center'}); e.focus(); }")
    target.page.keyboard.type(f"{m:02d}{y}", delay=60)


def fill_work_experience(page, pr, log) -> list[str]:
    """Enter every role from the evidence library (title, employer, location, dates) — CV facts only.

    Live layout (Workday 2026): 'Work Experience [Add]', 'Education [Add]', 'Websites [Add]' in that order;
    the first add-button belongs to Work Experience. Each entry panel holds formField-jobTitle / companyName /
    location / currentlyWorkHere / startDate / endDate (endDate disappears when 'currently work here' is
    checked), so every field is located INSIDE its own entry panel, never by page-wide index.
    """
    roles = pr["experience"]
    titles = page.locator("[data-automation-id='formField-jobTitle']")
    # Some tenants (e.g. Dana-Farber) omit the Work Experience section entirely; the first add-button is then
    # Education's, so clicking it would add a blank education row. Skip — the résumé upload carries the history.
    if not titles.count() and not page.get_by_role("heading", name=re.compile(r"work experience", re.I)).count() \
            and not page.locator("text=/^\\s*Work Experience\\s*$/i").count():
        log.append({"label": "Work experience", "key": "experience", "value": "section absent on this tenant: skipped", "ok": True})
        return []
    for k, role in enumerate(roles):
        if titles.count() <= k:
            page.locator("[data-automation-id='add-button']").first.click()
            page.wait_for_timeout(1500)
            if titles.count() <= k:
                return [f"could not add work-experience entry for {role['org']}"]
        entry = titles.nth(k).locator("xpath=ancestor::div[.//*[@data-automation-id='formField-startDate']][1]")
        f = lambda fid: entry.locator(f"[data-automation-id='formField-{fid}']").first  # noqa: E731
        start, end, current = parse_dates(role["dates"])
        for fid, val in (("jobTitle", role["title"]), ("companyName", role["org"]), ("location", role.get("location", ""))):
            box = f(fid).locator("input")
            if box.count() and val and box.first.input_value() != val:
                box.first.fill(val)
        cw = f("currentlyWorkHere").locator("input[type=checkbox]")
        if cw.count() and cw.first.is_checked() != current:
            cw.first.set_checked(current, force=True)
            page.wait_for_timeout(500)
        _fill_date(f("startDate"), start)
        if not current:
            _fill_date(f("endDate"), end)
        rd = f("roleDescription")
        if rd.count() and "*" in (rd.inner_text() or ""):  # required on some tenants (Merck): CV bullets, verbatim
            box = rd.locator("textarea").first
            text = "\n".join("- " + b["text"] for b in role.get("bullets", []) if b.get("text"))[:1900]
            if box.count() and text and not box.input_value().strip():
                box.fill(text)
        log.append({"label": "Work experience", "key": "experience",
                    "value": f"{role['title']} @ {role['org']} ({role['dates']})", "ok": True})
    # the resume parse can leave extra entries; an EMPTY one has required fields and blocks the step -> delete it
    for k in range(titles.count() - 1, len(roles) - 1, -1):
        entry = titles.nth(k).locator("xpath=ancestor::div[.//*[@data-automation-id='formField-startDate']][1]")
        box = entry.locator("[data-automation-id='formField-jobTitle'] input")
        if box.count() and not box.first.input_value().strip():
            panel = titles.nth(k).locator("xpath=ancestor::div[.//button[contains(normalize-space(.), 'Delete')]][1]")
            btn = panel.get_by_role("button", name=re.compile(r"^delete", re.I))
            if btn.count():
                btn.last.click()
                page.wait_for_timeout(1000)
                log.append({"label": "Work experience", "key": "experience", "value": f"removed empty entry {k + 1}",
                            "ok": True})
    return []


def _settle(page, max_s: int = 25) -> None:
    """Workday renders grey skeleton placeholders first; wait until the field list stops changing."""
    stable, last = 0, -1
    for _ in range(max_s):
        n = page.locator("[data-automation-id^='formField-']").count()
        loading = page.locator("[data-automation-id*='loading'], [class*='skeleton' i], [data-automation-id='loadingSpinner']").count()
        stable = stable + 1 if (n == last and not loading) else 0
        if stable >= 2:
            return
        last = n
        page.wait_for_timeout(1000)


def _upload_via_chooser(page, path, log) -> bool:
    """Fallback when the hidden file input is absent or ignored (e.g. Penn): click 'Select files'."""
    btn = page.locator(A("select-files")).last
    if not btn.count():
        btn = page.get_by_text(re.compile(r"^\s*select files\s*$", re.I)).last
    if not btn.count():
        return False
    try:
        with page.expect_file_chooser(timeout=8000) as fc:
            btn.click()
        fc.value.set_files(path)
        page.wait_for_timeout(6000)
        ok = bool(page.locator(A("file-upload-successful")).count())
        log.append({"label": "Resume upload (chooser)", "key": "resume", "value": "<file:resume.pdf>", "ok": ok})
        return ok
    except Exception:
        return False


COVER_REQUIRED_RX = re.compile(r"cover letter (is )?required|required[^.]{0,60}cover letter|(must|please) "
                               r"(include|attach|submit|upload)[^.]{0,60}cover letter", re.I)

_SECTION_JS = ("e => { let n = e; for (let i = 0; i < 12 && n; i++) { n = n.parentElement;"
               " if (n && /resume|cv|curriculum|cover|attach|document/i.test(n.innerText || '') &&"
               " (n.innerText || '').length < 1500) return n.innerText; } return ''; }")


def _upload_cover(page, app_row, log) -> bool:
    """Attach the cover letter on My Experience. Many tenants (UW-Madison: 'the application has only one
    attachment field ... upload the cover letter and resume in that field') expose a single multi-file
    Resume/CV zone, so a missing cover letter there gets the application screened out. Prefer a dedicated
    cover-letter zone; otherwise add the file to the resume zone alongside the resume."""
    cover = app_row["cover_path"] if "cover_path" in app_row.keys() else None
    if not cover or not os.path.exists(cover):
        return False
    name = os.path.basename(cover)
    try:
        if page.get_by_text(name, exact=False).count():
            log.append({"label": "Cover letter upload", "key": "cover_letter", "value": "already attached", "ok": True})
            return True
        up = page.locator("input[type=file]")
        if not up.count():
            log.append({"label": "Cover letter upload", "key": "cover_letter", "value": "no upload input", "ok": False})
            return False
        idx, resume_idx = None, up.count() - 1
        for k in range(up.count()):
            sect = up.nth(k).evaluate(_SECTION_JS) or ""
            head = sect[:300]
            if re.search(r"cover", head, re.I) and not re.search(r"certification|licen[cs]e", head, re.I):
                idx = k
                break
            if re.search(r"resume|cv|curriculum", head, re.I) and not re.search(r"certification|licen[cs]e", head, re.I):
                resume_idx = k
        where = "cover zone" if idx is not None else "resume/attachments zone"
        before = page.locator(A("file-upload-successful")).count()
        up.nth(resume_idx if idx is None else idx).set_input_files(cover)
        page.wait_for_timeout(5000)
        ok = bool(page.get_by_text(name, exact=False).count()) or page.locator(A("file-upload-successful")).count() > before
        log.append({"label": "Cover letter upload", "key": "cover_letter", "value": f"<file:{name}> ({where})", "ok": ok})
        return ok
    except Exception as ex:
        log.append({"label": "Cover letter upload", "key": "cover_letter", "value": f"FAILED: {ex}"[:150], "ok": False})
        return False


def fill_step(page, job, pr, app_row, log) -> list[str]:
    """Fill the current Workday step. Returns blockers (empty = step complete)."""
    _settle(page)
    blockers = []
    approved_att = set(pr.get("approved_attestations", []) or [])
    step = _step(page)
    # resume upload + work history live on My Experience
    if "Experience" in step:
        up = page.locator("input[type=file]")
        if up.count() and (up.count() > 1 or not page.locator(A("file-upload-successful")).count()):
            # several upload zones (certification attachments + Resume/CV): target the resume one
            idx = up.count() - 1
            for k in range(up.count()):
                sect = up.nth(k).evaluate("e => { let n = e; for (let i = 0; i < 12 && n; i++) { n = n.parentElement;"
                                          " if (n && /resume|cv|curriculum/i.test(n.innerText || '') &&"
                                          " (n.innerText || '').length < 1500) return n.innerText; } return ''; }")
                if sect and not re.search(r"certification|licen[cs]e", sect[:300], re.I):
                    idx = k
                    break
            done_here = up.nth(idx).evaluate("e => { let n = e; for (let i = 0; i < 8 && n; i++) { n = n.parentElement;"
                                             " if (n && n.querySelector(\"[data-automation-id='file-upload-successful']\"))"
                                             " return true; } return false; }")
            if not done_here:
                up.nth(idx).set_input_files(app_row["resume_path"])
            page.wait_for_timeout(6000)  # Workday parses the resume and may prefill work history
            log.append({"label": "Resume upload", "key": "resume", "value": "<file:resume.pdf>", "ok": True})
        if not page.locator(A("file-upload-successful")).count():
            # some tenants (Penn) 403 a given PDF at the attachments endpoint but accept the same resume as DOCX
            docx = re.sub(r"\.pdf$", ".docx", app_row["resume_path"] or "", flags=re.I)
            if docx.endswith(".docx") and os.path.exists(docx) and page.locator("input[type=file]").count():
                page.locator("input[type=file]").last.set_input_files(docx)
                page.wait_for_timeout(6000)
                log.append({"label": "Resume upload (docx fallback)", "key": "resume", "value": "<file:resume.docx>",
                            "ok": bool(page.locator(A("file-upload-successful")).count())})
        if not page.locator(A("file-upload-successful")).count():
            _upload_via_chooser(page, app_row["resume_path"], log)
        if not _upload_cover(page, app_row, log) and COVER_REQUIRED_RX.search(job.get("description") or ""):
            blockers.append("posting requires a cover letter but it could not be attached")
        blockers += fill_work_experience(page, pr, log)
    done_labels: set[str] = set()
    for _pass in range(3):  # conditional questions appear only after earlier answers: re-scan for new fields
        fields = [f for f in page.evaluate(FIELDS_JS) if f["label"] not in done_labels]
        if not fields:
            break
        if _pass:
            page.wait_for_timeout(500)
        for f in fields:
            done_labels.add(f["label"])
            label = f["label"].rstrip("*").strip()
            if "Experience" in step and (f["id"] in ("jobTitle", "companyName", "location", "startDate", "endDate",
                                                     "currentlyWorkHere", "roleDescription")
                                         or f["type"] == "other" and "upload" in label.lower()):
                continue  # handled by fill_work_experience / resume upload above
            kind, key = classify(label)
            key = scope_work_auth(key, label, job)
            req = f["required"]
            _dbg(f"FIELD id={f['id']} type={f['type']} label={label[:60]!r} value={str(f['value'])[:40]!r} key={key}")
            loc = page.locator(f"[data-jobbot-wd='{f['i']}']")
            if re.fullmatch(r"certifications?", label, re.I) and f["type"] == "multiselect" and req \
                    and f["value"] in ("", "0 items selected"):
                # required certification picker (WashU, CHOA): pick a credential he actually holds (profile certifications)
                held = [("ACRP", r"\bACRP\b|association of clinical research prof"),
                        ("Clinical Research Professional", r"ACRP|association of clinical research prof"),
                        ("Biomedical", r"\bCBET\b|certified biomedical equipment tech"),
                        ("CBET", r"\bCBET\b|certified biomedical equipment tech"),
                        ("NREMT", r"\bNREMT\b|national registry.{0,20}emergency medical"),
                        ("Emergency Medical", r"\bNREMT\b|national registry.{0,20}emergency medical")]
                got = None
                for term, ok in held:
                    try:
                        page.keyboard.press("Escape")
                        cand, texts = _choose_multiselect(page, loc, term)
                    except Exception:
                        cand, texts = None, []
                    if cand and re.search(ok, cand, re.I):
                        got = cand
                        break
                    if cand:  # picked something that is not his credential: undo it
                        _unselect(page, loc, cand)
                    hit = next((t for t in (texts or []) if re.search(ok, t, re.I)), None)
                    if hit:
                        page.keyboard.press("Escape")
                        cand, _t = _choose_multiselect(page, loc, hit, exact=True)
                        if cand:
                            got = cand
                            break
                page.keyboard.press("Escape")
                log.append({"label": label, "key": "certification", "value": got, "ok": bool(got)})
                if not got:
                    blockers.append(f"custom question needs your answer: '{label}' (no held credential in the list)")
                continue
            if f["type"] == "date" and req and re.search(r"today.?s date", label, re.I) \
                    and (pr.get("answer_policy") or {}).get("accept_consents") and is_plain_consent(label):
                import datetime as _dt  # 'enter today's date to acknowledge your acceptance' (Cleveland Clinic)
                ok = _fill_full_date(page, loc, _dt.date.today())
                log.append({"label": label, "key": "consent_date", "value": "today", "ok": ok})
                if not ok:
                    blockers.append(f"could not enter today's date for '{label[:80]}'")
                continue
            _opts = f.get("options") or []
            if not _opts and f["type"] == "select" and req and (
                    ((pr.get("answer_policy") or {}).get("accept_consents")
                     and re.search(r"notice|provision|release|policy|acknowledg|statement|authori[sz]ation", label[:200], re.I))
                    or re.search(r"under (the age of )?18|younger than 18", label, re.I)):
                try:
                    loc.locator("button[aria-haspopup='listbox']").click(timeout=5000)
                    page.wait_for_timeout(600)
                    _opts = _all_listbox_texts(page)
                    page.keyboard.press("Escape")
                except Exception:
                    _opts = []
                if _opts and not f.get("options"):
                    f["options"] = _opts  # lazily loaded choices feed _value_for too
            _yes = next((o for o in _opts if re.match(r"\s*(i agree|i have read|i acknowledge|i accept|i consent)\b", o, re.I)), None)
            if f["type"] == "select" and _yes and any(re.match(r"\s*i do not (agree|acknowledge|accept|consent)", o, re.I) for o in _opts) \
                    and (pr.get("answer_policy") or {}).get("accept_consents") and not FACT_CLAIM_RX.search(label[:250]):
                # notice / release acknowledged via an 'I agree' vs 'I do not agree' dropdown (Andrew 11/6: always consent)
                p2, _o = _choose_listbox(page, loc, _yes)
                log.append({"label": label, "key": "consent", "value": p2 or _yes, "ok": bool(p2)})
                if not p2:
                    blockers.append(f"could not select '{_yes}' for '{label[:80]}'")
                continue
            is_fos = f["id"] in ("fieldOfStudy", "fieldsOfStudy") or key == "discipline"
            if is_fos and f["type"] == "multiselect" and f["value"] not in ("", "0 items selected"):
                chips = loc.locator("[data-automation-id='selectedItem']")
                bad = [chips.nth(i) for i in range(chips.count()) if not FOS_OK.search(chips.nth(i).inner_text())]
                for chip in reversed(bad):  # a wrong field (parse or earlier mistake) is never left in place
                    x = chip.locator("[data-automation-id='DELETE_charm'], [aria-label*='elete' i], [aria-label*='emove' i]")
                    if x.count():
                        x.first.click(force=True)
                        page.wait_for_timeout(600)
                if bad:
                    f["value"] = "" if not loc.locator("[data-automation-id='selectedItem']").count() else f["value"]
            if f["value"] and f["type"] in ("select", "text", "multiselect") and f["value"] not in ("Select One",
                                                                                                   "0 items selected") \
                    and kind != "sensitive" and not re.search(r"authori|sponsor|citizen|visa|eligib", label, re.I):
                continue  # Workday prefilled it (from the account or resume parse)
            # sensitive answers are NEVER trusted from a saved draft or resume parse: always re-answered from the
            # approved profile (or blocked) - a stale 'Yes' to foreign work authorization went out this way (11/6)
            # voluntary disclosures -> decline when required
            if f["type"] == "checkbox" and ("Self Identify" in step or "Disclosure" in step):
                # disability / veteran self-ID as a checkbox group: tick the "I do not want to answer" box
                boxes = loc.locator("input[type=checkbox]")
                dec = None
                for b_i in range(boxes.count()):
                    bid = boxes.nth(b_i).get_attribute("id") or ""
                    lab = page.locator(f"label[for='{bid}']").first.inner_text().strip() if bid else ""
                    if DECLINE_RX.search(lab):
                        dec = (boxes.nth(b_i), lab)
                        break
                if dec:
                    if not dec[0].is_checked():
                        dec[0].check(force=True)
                    log.append({"label": label, "key": "self_identify", "value": dec[1], "ok": True})
                    continue
            if f["type"] in ("text", "textarea") and _override(label) is not None:
                loc.locator("input, textarea").first.fill(str(_override(label)))  # e.g. initials acknowledgement
                log.append({"label": label, "key": "override_text", "value": str(_override(label)), "ok": True})
                continue
            if key in DECLINE_KEYS or re.search(r"disabilit|veteran|gender|ethnic|race", label, re.I):
                if not req:
                    continue
                if f["type"] == "select":
                    loc.locator("button[aria-haspopup='listbox']").click()
                    page.wait_for_timeout(600)
                    opts = _all_listbox_texts(page)
                    page.keyboard.press("Escape")
                    pick = next((o for o in opts if DECLINE_RX.search(o)), None)
                    if not pick and re.search(r"veteran|armed forces", label, re.I) and pr.get("veteran_fallback"):
                        # required, no decline option: answer truthfully (service-disabled veteran -> protected veteran)
                        pick = next((o for o in opts if re.search(r"identify as (a |one or more )?.*protected veteran|^i am a protected veteran", o, re.I)), None)
                        if not pick and re.search(r"(are|were) you a (u\.?s\.? )?(military )?veteran|(were|are)(/(are|were))? you (ever )?a member of the (u\.?s\.? )?armed forces", label, re.I):
                            # plain 'Are you a US Military Veteran?' Yes/No, no decline: he is one (USAF) -> Yes
                            pick = next((o for o in opts if o.strip().lower() == "yes"), None)
                        if not pick:  # category list with no 'protected veteran' wording: service-disabled -> 'Disabled Veteran'
                            pick = next((o for o in opts if re.fullmatch(r"\s*(service[- ])?disabled veteran\s*", o, re.I)), None)
                    if not pick and re.search(r"hispanic|latino", label, re.I) and \
                            (pr.get("approved_answers") or {}).get("hispanic_forced"):
                        # Andrew 11/11: only when the form forces Yes/No with no decline option
                        pick = match_option(str(pr["approved_answers"]["hispanic_forced"]), opts)
                    if not pick and re.search(r"\bgender\b|\bsex\b", label, re.I) and \
                            (pr.get("approved_answers") or {}).get("gender_forced"):
                        # Andrew 11/14: only when the form forces a choice with no decline option
                        pick = match_option(str(pr["approved_answers"]["gender_forced"]), opts)
                    if not pick and _override(label) is not None:  # e.g. "Were/Are you a member of the U.S. Armed Forces?"
                        pick = match_option(str(_override(label)), opts) or years_option(str(_override(label)), opts)
                    if pick:
                        p2, _ = _choose_listbox(page, loc, pick)
                        log.append({"label": label, "key": key or "disclosure", "value": p2 or pick, "ok": bool(p2)})
                        if not p2:
                            blockers.append(f"could not select '{pick}' for '{label[:80]}'")
                    else:
                        blockers.append(f"required disclosure without a decline option: '{label[:80]}' {opts[:6]}")
                elif f["type"] in ("radio", "checkbox"):
                    pick = next((o for o in f["options"] if DECLINE_RX.search(o)), None)
                    if not pick and re.search(r"hispanic|latino", label, re.I) and \
                            (pr.get("approved_answers") or {}).get("hispanic_forced"):
                        pick = match_option(str(pr["approved_answers"]["hispanic_forced"]), f["options"])
                    if not pick and re.search(r"\bgender\b|\bsex\b", label, re.I) and \
                            (pr.get("approved_answers") or {}).get("gender_forced"):
                        pick = match_option(str(pr["approved_answers"]["gender_forced"]), f["options"])
                    if not pick and _override(label) is not None:
                        pick = match_option(str(_override(label)), f["options"]) or years_option(str(_override(label)), f["options"])
                    if pick:
                        loc.get_by_label(pick, exact=True).first.check(force=True)
                        log.append({"label": label, "key": key or "disclosure", "value": pick, "ok": True})
                    else:
                        blockers.append(f"required disclosure without a decline option: '{label[:80]}'")
                continue
            if not req:
                continue  # policy: optional -> blank (Workday marks required fields reliably)
            if key == "truth_certification" and pr.get("answer_policy", {}).get("e_sign_when_all_answers_from_profile"):
                if f["type"] in ("checkbox",):
                    _tick(page, loc)
                elif f["type"] == "select":
                    for _c in ("Yes", "I agree", "I certify", "Agree", "I acknowledge"):
                        if _choose_listbox(page, loc, _c)[0]:
                            break
                elif f["type"] in ("text", "textarea"):
                    loc.locator("input, textarea").first.fill(pr["contact"]["name"])
                log.append({"label": label, "key": "truth_certification", "value": "<certified (approved 11/4)>", "ok": True})
                continue
            if f["type"] == "checkbox" and key in ("us_citizen", "citizenship_country") and str((pr.get("approved_answers") or {}).get("us_citizen")).lower().startswith("yes"):
                # "Indicate which, if any, where you are a citizen" -> a country checklist: tick United States only
                boxes = loc.locator("input[type=checkbox]")
                us = None
                for b_i in range(boxes.count()):
                    bid = boxes.nth(b_i).get_attribute("id") or ""
                    lab = page.locator(f"label[for='{bid}']").first.inner_text().strip() if bid else ""
                    lab = lab or (boxes.nth(b_i).get_attribute("aria-label") or "")
                    if re.fullmatch(r"(the )?united states( of america)?|usa?|u\.s\.(a\.)?", lab.strip(), re.I):
                        us = boxes.nth(b_i)
                        break
                if us is None and str((pr.get("approved_answers") or {}).get("other_citizenships", "")).lower() == "none":
                    # country checklist without the US (export-control screens: Cuba/Iran/...): "None of these" is true
                    # only for a US-only citizen -> needs the approved other_citizenships: none
                    for b_i in range(boxes.count()):
                        bid = boxes.nth(b_i).get_attribute("id") or ""
                        lab = page.locator(f"label[for='{bid}']").first.inner_text().strip() if bid else ""
                        if re.fullmatch(r"none( of (these|the above))?|not applicable|n/?a", lab.strip(), re.I):
                            boxes.nth(b_i).check(force=True)
                            log.append({"label": label, "key": "us_citizen", "value": lab, "ok": True})
                            us = False
                            break
                if us is False:
                    pass
                elif us is not None:
                    us.check(force=True)
                    log.append({"label": label, "key": "us_citizen", "value": "United States", "ok": True})
                else:
                    blockers.append(f"citizenship checklist has no 'United States' box: '{label[:120]}'")
                continue
            if f["type"] == "checkbox" and loc.locator("input[type=checkbox]").count() > 1:
                # single-choice checklist ("Indicate which ... describes your relationship"): use Andrew's override
                from ...evidence_answers import _norm, cache
                ov = (cache().get(_norm(label)) or {}).get("override")
                if ov:
                    boxes = loc.locator("input[type=checkbox]")
                    labs = []
                    for b_i in range(boxes.count()):
                        bid = boxes.nth(b_i).get_attribute("id") or ""
                        lab = page.locator(f"label[for='{bid}']").first.inner_text().strip() if bid else ""
                        labs.append(lab or (boxes.nth(b_i).get_attribute("aria-label") or ""))
                    hit = match_option(ov, labs) or next((l for l in labs if re.search(
                        r"none of (the|these)|not applicable|no (prior |current )?(relationship|affiliation|employment)|external", l, re.I)
                        and re.match(r"none|n/?a|no\b", ov, re.I)), None)
                    if hit:
                        boxes.nth(labs.index(hit)).check(force=True)
                        log.append({"label": label, "key": "checklist_override", "value": hit, "ok": True})
                        continue
                    blockers.append(f"no checklist option matches '{ov}' for '{label[:100]}' (options: {labs[:6]})")
                    continue
            if kind == "sensitive" and key == "attestation" or f["type"] == "checkbox":
                aid = attestation_id(label)
                pol = pr.get("answer_policy") or {}
                if aid in approved_att or (req and pol.get("accept_consents") and is_plain_consent(label)):
                    try:
                        if f["type"] == "select":  # consent rendered as a Yes/No dropdown (BD)
                            pick = None
                            for cand in ("Yes", "I consent", "I agree", "Agree", "Accept", "I acknowledge", "Acknowledge", "I have read"):
                                pick, _o = _choose_listbox(page, loc, cand)
                                if pick:
                                    break
                            if not pick:
                                raise RuntimeError("no affirmative option")
                        elif loc.locator("[data-automation-id='dateSectionMonth-input']").count():
                            import datetime as _dt  # 'By entering today's date below, I acknowledge...' (CHOP)
                            if not _fill_full_date(page, loc, _dt.date.today()):
                                raise RuntimeError("date acknowledgement not set")
                        elif f["type"] in ("text", "textarea"):  # 'By entering your name below...' (CHOP)
                            loc.locator("input, textarea").first.fill(pr["contact"]["name"])
                        elif loc.locator("input[type=radio]").count():  # consent as a Yes / I agree radio group
                            rads, hit = loc.locator("input[type=radio]"), None
                            for r_i in range(rads.count()):
                                rid = rads.nth(r_i).get_attribute("id") or ""
                                lab = page.locator(f"label[for='{rid}']").first.inner_text().strip() if rid else ""
                                if re.match(r"\s*(yes|i (agree|accept|acknowledge|understand|consent)|agree|accept|acknowledged?)\b", lab, re.I):
                                    hit = rads.nth(r_i)
                                    break
                            if hit is None:
                                raise RuntimeError("no affirmative radio")
                            hit.check(force=True)
                        else:
                            ti = loc.locator("input[type=text], textarea")
                            if not loc.locator("input[type=checkbox], [role=checkbox]").count() and ti.count():
                                ti.first.fill(pr["contact"]["name"])  # typed-signature box under a checkbox-styled label
                            else:
                                _tick(page, loc)
                        log.append({"label": label, "key": "attestation", "value": f"<consented {aid}>", "ok": True})
                    except Exception:
                        blockers.append(f"could not tick approved box [{aid}]: '{label[:120]}'")
                else:
                    blockers.append(f"attestation needs your explicit approval [{aid}]: '{label[:200]}'")
                continue
            # self-identification form signature (CC-305): name + today's date, only alongside a decline answer
            if re.search(r"^name$|your name|full name|signature|sign here|signed", label, re.I) and \
                    ("Self Identify" in step or "Disclosure" in step) and f["type"] in ("text", "textarea", "other"):
                loc.locator("input").first.fill(pr["contact"]["name"])
                continue
            if f["type"] == "date" and ("Self Identify" in step or "Disclosure" in step):
                _fill_full_date(page, loc, date.today())  # signature date = today
                continue
            if f["type"] == "date" and key == "start_date" and \
                    re.search(r"two weeks|2 weeks", str((pr.get("approved_answers") or {}).get("start_date", "")), re.I):
                from datetime import timedelta
                _fill_full_date(page, loc, date.today() + timedelta(days=14))  # approved: within two weeks of offer
                log.append({"label": label, "key": "start_date", "value": str(date.today() + timedelta(days=14)), "ok": True})
                continue
            if f["id"] == "skills" or re.search(r"type to add skills|^skills$", label, re.I):
                if loc.locator("[data-automation-id='selectedItem']").count() >= 1:
                    continue  # already has skills (earlier pass or saved draft)
                added = 0
                for sk in ["Clinical Trials", "Project Management", "Good Clinical Practice", "REDCap", "Clinical Research"]:
                    try:
                        before = loc.locator("[data-automation-id='selectedItem']").count()
                        inp = loc.locator("input").first
                        inp.click()
                        inp.fill(sk)
                        inp.press("Enter")
                        page.wait_for_timeout(1800)
                        cands = _open_options(page)
                        pick = next((t for t in cands if t.lower() == sk.lower()), None) or \
                            next((t for t in cands if sk.lower() in t.lower()), None) or (cands[0] if cands else None)
                        if pick:
                            page.locator(OPT).filter(has_text=re.compile(rf"^\s*{re.escape(pick)}\s*$")).first.click()
                            page.wait_for_timeout(900)
                        page.keyboard.press("Escape")
                        if loc.locator("[data-automation-id='selectedItem']").count() > before:
                            added += 1
                            log.append({"label": "Skills", "key": "skills", "value": pick, "ok": True})
                    except Exception:
                        page.keyboard.press("Escape")
                    if added >= 3:
                        break
                if not added and req:
                    blockers.append("skills field: could not add any skill")
                continue
            val = _value_for(key, label, f, job, pr)
            if key == "salary_expectation" and val and re.search(r"currency", label, re.I) and "USD" not in str(val):
                val = f"{val} USD"
            if val in (None, "") and kind == "unknown":
                from ...evidence_answers import answer as evidence_answer
                opts_for_q = f.get("options", [])
                if f["type"] == "select" and not opts_for_q:  # read the listbox so choice questions get a listed option
                    try:
                        loc.locator("button[aria-haspopup='listbox']").click()
                        page.wait_for_timeout(500)
                        opts_for_q = [t for t in _all_listbox_texts(page) if t != "Select One"]
                        page.keyboard.press("Escape")
                    except Exception:
                        opts_for_q = []
                val = evidence_answer(label, opts_for_q, job)
            if val in (None, ""):
                blockers.append(f"{'custom question' if kind == 'unknown' else (key or 'field').replace('_', ' ')} "
                                f"needs your answer: '{label[:160]}'")
                continue
            try:
                if f["type"] == "select":
                    cands = [str(val)]
                    if f["id"] == "degree" or key in ("degree", "education_level"):
                        cands = ["Master of Arts", "Master's Degree", "Masters Degree", "Master Degree", "Masters", "Master's",
                                 "Master", "MA", "M.A.", "Graduate Degree", str(val)]
                    elif f["id"] in ("fieldOfStudy", "fieldsOfStudy") or key == "discipline":
                        # closest truthful entries for an MA in International Studies; "Other" is always true
                        cands = [str(val), "International Relations", "International Affairs", "Global Studies", "Other"]
                    if f["id"] == "phoneType" or re.search(r"phone device type", label, re.I):
                        cands += ["Cell Phone", "Cell", "Mobile Phone", "Mobile/Cell", "Personal Cell"]  # 12/31 Oregon
                    if key == "how_did_you_hear" or f["id"] == "source":
                        # 12/31 Fresenius: alphabetical job-board list with no "Website" entry
                        cands += ["Company Website", "Career Site", "Careers Website", "LinkedIn",
                                  "Indeed", "Internet", "Online Job Board", "Job Board"]
                    if key == "work_auth_type" and re.search(r"citizen", str(val), re.I):
                        cands += ["US Citizen", "U.S. Citizen", "United States Citizen", "Citizen", "USC",
                                  "US Citizen/National", "N/A - U.S. Citizen"]
                    pick = opts = None
                    for cand in cands:
                        pick, opts = _choose_listbox(page, loc, cand)
                        if pick:
                            break
                    if not pick and opts and key in ("requires_sponsorship", "legally_authorized_us") and job_in_us(job):
                        # combined auth+sponsorship question: the option asserting authorization with NO sponsorship need
                        alt = next((o for o in opts if re.search(r"^\s*yes\b.*authori[sz]ed", o, re.I)
                                    and re.search(r"(do not|don't|will not|won't)\s+(and will not\s+)?(need|require)", o, re.I)), None)
                        if alt and str((pr.get("approved_answers") or {}).get("us_citizen", "")).lower().startswith("yes"):
                            pick, opts = _choose_listbox(page, loc, alt)
                    if not pick and opts and re.search(r"citizenship", label, re.I) \
                            and str((pr.get("approved_answers") or {}).get("other_citizenships", "")).lower() == "none" \
                            and not any(re.search(r"united states|^usa?$", o, re.I) for o in opts):
                        # list of sanctioned/other countries only: Andrew holds US citizenship only (approved 11/6)
                        alt = next((o for o in opts if re.fullmatch(r"\s*none of the above\s*|\s*none\s*|\s*not applicable\s*", o, re.I)), None)
                        if alt:
                            pick, opts = _choose_listbox(page, loc, alt)
                    if not pick and opts and key == "salary_expectation":
                        from ..guards import money_band
                        band = money_band(str(val), opts)
                        if band:
                            pick, opts = _choose_listbox(page, loc, band)
                    if not pick and opts and re.search(r"travel", label, re.I):
                        from ..guards import travel_band
                        band = travel_band(str(val), opts)
                        if not band and re.search(r"up to\s*(\d+)", str(val), re.I):
                            from .base import travel_yes_no
                            band = travel_yes_no(str(val), label, opts) or (
                                next((o for o in opts if o.strip().lower() == "yes"), None)
                                if int(re.search(r"(\d+)", str(val)).group(1)) >= 50 and not re.search(r"\d+\s*%", label) else None)
                        if band:
                            pick, opts = _choose_listbox(page, loc, band)
                    if not pick and (key == "how_did_you_hear" or f["id"] == "source") and opts:
                        from .base import neutral_source_option
                        alt = neutral_source_option([o for o in opts if "(+" not in o])
                        if alt:
                            pick, opts = _choose_listbox(page, loc, alt)
                    if not pick:  # virtualized list: type-ahead with the keyboard, then confirm what it landed on
                        btn = loc.locator("button[aria-haspopup='listbox']").first
                        for cand in cands:
                            try:
                                page.keyboard.press("Escape")
                                btn.click()
                                page.wait_for_timeout(400)
                                page.keyboard.type(cand.split()[0][:6], delay=90)
                                page.wait_for_timeout(500)
                                if f["id"] in ("fieldOfStudy", "fieldsOfStudy") or key == "discipline":
                                    # type-ahead lands on the FIRST "Intern..." entry (e.g. International Business):
                                    # step down through neighbours until a truthful one (Int'l Studies/Relations/Affairs)
                                    for _ in range(15):
                                        act = page.locator("[role='option'][aria-selected='true'], [role='option']:focus, "
                                                           "[role='option'][data-focused='true']")
                                        cur = act.first.inner_text().strip() if act.count() else ""
                                        if FOS_OK.search(cur) or not cur.lower().startswith(cand.split()[0][:4].lower()):
                                            break
                                        page.keyboard.press("ArrowDown")
                                        page.wait_for_timeout(150)
                                page.keyboard.press("Enter")
                                page.wait_for_timeout(600)
                                shown = btn.inner_text().strip()
                                if shown and shown != "Select One" and (match_option(cand, [shown]) or (
                                        (f["id"] in ("fieldOfStudy", "fieldsOfStudy") or key == "discipline") and FOS_OK.search(shown))):
                                    pick = shown
                                    break
                            except Exception:
                                continue
                    if not pick and opts:  # virtualized list where type-ahead fails: scroll it, matching as we go
                        pick = _scroll_pick(page, loc, cands, FOS_OK if (f["id"] in ("fieldOfStudy", "fieldsOfStudy")
                                                                         or key == "discipline") else None)
                    if pick:  # verify the widget now shows the choice; Workday occasionally drops a click
                        ok_shown = False
                        for _ in range(3):
                            shown = loc.locator("button[aria-haspopup='listbox']").first.inner_text().strip()
                            if shown == pick or pick in shown:
                                ok_shown = True
                                break
                            page.wait_for_timeout(600)
                            btn = loc.locator("button[aria-haspopup='listbox']").first
                            btn.focus()
                            page.keyboard.press("Enter")  # keyboard path: open, type-ahead, confirm
                            page.wait_for_timeout(400)
                            page.keyboard.type(pick[:3], delay=80)
                            page.keyboard.press("Enter")
                            page.wait_for_timeout(500)
                        if not ok_shown:
                            blockers.append(f"selection did not stick for '{label[:80]}' (wanted '{pick}')")
                            continue
                    if not pick and not req and (f["id"] in ("fieldOfStudy", "fieldsOfStudy") or key == "discipline"):
                        page.keyboard.press("Escape")
                        log.append({"label": label, "key": "discipline", "value": "<optional, left blank>", "ok": True})
                        continue  # optional field of study: leave blank rather than block the application
                    if not pick:
                        full = loc.inner_text()[:1500].replace("\n", " ")
                        blockers.append(f"'{val}' matches no option for '{label[:80]}': {opts[:40]}"
                                        + (f" || FULL QUESTION: {full}" if all(len(o) <= 2 for o in opts if o != 'Select One') else ""))
                        continue
                elif f["type"] == "multiselect":
                    pick, opts = _choose_multiselect(page, loc, str(val))
                    _dbg(f"MS-RESULT label={label[:40]!r} val={str(val)[:40]!r} pick={pick!r} opts={(opts or [])[:10]}")
                    if not pick and (f["id"] in ("school", "schoolName") or key == "school"):
                        # tenant school lists word names differently or lack the school: search a distinctive word and
                        # accept only an option naming the same school; else the tenant's own 'Other - Not Found'
                        core = [w for w in re.findall(r"[A-Za-z]+", str(val))
                                if w.lower() not in ("university", "california", "state", "of", "the", "college")]
                        for term in core + ["Other"]:
                            try:
                                page.keyboard.press("Escape")
                                page.wait_for_timeout(500)
                                cand, texts = _choose_multiselect(page, loc, term)
                                texts = texts or []
                                _dbg(f"SCHOOL term={term!r} cand={cand!r} -> {texts[:10]}")
                                ok = (lambda t: bool(re.search(r"other.{0,5}not (found|listed)|not (found|listed)", t, re.I))) \
                                    if term == "Other" else (lambda t: all(w.lower() in t.lower() for w in core))
                                if cand and ok(cand):
                                    pick, opts = cand, texts
                                    break
                                if cand:
                                    _unselect(page, loc, cand)
                                hit = next((t for t in texts if ok(t)), None)
                                if hit:
                                    page.keyboard.press("Escape")
                                    page.wait_for_timeout(400)
                                    pick, opts = _choose_multiselect(page, loc, hit)
                                    if pick and ok(pick):
                                        break
                                    pick = None
                            except Exception as ex:
                                _dbg(f"SCHOOL term={term!r} error {ex}")
                                pick = None
                    if pick and is_fos and not FOS_OK.search(pick):
                        _unselect(page, loc, pick)
                        pick = None
                    if not pick and is_fos:
                        for alt in ("International Relations", "International Affairs", "Global Studies", "Other"):
                            page.keyboard.press("Escape")
                            page.wait_for_timeout(500)
                            try:
                                pick, _ = _choose_multiselect(page, loc, alt, exact=(alt == "Other"))
                                if pick and not FOS_OK.search(pick):
                                    _unselect(page, loc, pick)
                                    pick = None
                            except Exception:
                                pick = None
                            if pick:
                                break
                    if not pick and is_fos:  # tenant wording differs: search one word, take a truthful match
                        for term in ("International", "Global", "Other"):
                            try:
                                page.keyboard.press("Escape")
                                page.wait_for_timeout(400)
                                inp = loc.locator("input").first
                                inp.click(timeout=5000)
                                inp.fill(term)
                                inp.press("Enter")
                                page.wait_for_timeout(1500)
                                seen_opts = _open_options(page)
                                _dbg(f"fos search {term!r}: {seen_opts[:25]}")
                                cand = next((o for o in seen_opts if o.strip().lower() == str(val).strip().lower()), None) \
                                    or next((o for o in seen_opts if FOS_OK.search(o)), None)
                                if cand:
                                    pick, _ = _choose_multiselect(page, loc, cand, exact=True)
                                    if pick:
                                        break
                            except Exception as ex:
                                _dbg(f"fos search {term!r} failed: {ex}")
                    if not pick and not opts:  # popup opened empty (slow load): close, wait, try once more
                        page.keyboard.press("Escape")
                        page.wait_for_timeout(2500)
                        try:
                            pick, opts = _choose_multiselect(page, loc, str(val))
                        except Exception:
                            pick = None
                    if not pick and (key == "how_did_you_hear" or f["id"] == "source") and opts:
                        from .base import neutral_source_option
                        alt = neutral_source_option([o for o in opts if "(+" not in o])
                        if alt:
                            page.keyboard.press("Escape")
                            page.wait_for_timeout(500)
                            try:
                                pick, opts = _choose_multiselect(page, loc, alt)
                            except Exception:
                                pick = None
                    if not pick and not req and (is_fos or key == "discipline"):
                        page.keyboard.press("Escape")
                        log.append({"label": label, "key": "discipline", "value": "<optional, left blank>", "ok": True})
                        continue
                    if not pick:
                        blockers.append(f"'{val}' matches no option for '{label[:80]}': {opts[:6]}")
                        continue
                elif f["type"] == "radio":
                    pick = match_option(str(val), f["options"])
                    if not pick:
                        blockers.append(f"'{val}' matches no option for '{label[:80]}': {f['options'][:6]}")
                        continue
                    try:
                        loc.get_by_label(pick, exact=True).first.check(force=True, timeout=5000)
                    except Exception:  # Workday radios: the label is the clickable element
                        loc.locator("label").filter(has_text=re.compile(rf"^\s*{re.escape(pick)}\s*$")).first.click()
                        page.wait_for_timeout(400)
                elif f["type"] in ("text", "textarea"):
                    loc.locator("input, textarea").first.fill(str(val))
                elif f["type"] == "date" and re.fullmatch(r"(19|20)\d\d", str(val)):
                    # year-only box (education From / To (Actual or Expected)): click, type the year
                    done_y = False
                    for sel in ("[data-automation-id*='dateSectionYear-display']", "[data-automation-id*='dateSectionYear']",
                                "[data-automation-id*='dateSection']", "input"):
                        el = loc.locator(sel)
                        if not el.count():
                            continue
                        try:
                            el.first.click(timeout=5000)
                        except Exception:
                            try:
                                el.first.click(force=True, timeout=5000)
                            except Exception:
                                continue
                        page.keyboard.type(str(val), delay=60)
                        page.keyboard.press("Tab")
                        page.wait_for_timeout(300)
                        if str(val) in (loc.inner_text() + " " + " ".join(
                                loc.locator("input").evaluate_all("els => els.map(e => e.value)"))):
                            done_y = True
                            break
                    if not done_y:
                        raise RuntimeError(f"year box did not take {val}")
                elif f["type"] == "date" and str(val).upper() == "TODAY":
                    _fill_full_date(page, loc, date.today())  # acknowledgement signed by dating it today
                else:
                    blockers.append(f"unsupported Workday widget for '{label[:80]}'")
                    continue
                log.append({"label": label, "key": key or f["id"], "value": str(val)[:60], "ok": True})
            except Exception as ex:
                blockers.append(f"could not fill '{label[:80]}': {str(ex)[:100]}")
    return blockers


def open_and_fill(page, url, job, pr, app_row, evid, wait_human_seconds=0):
    from .. import Blocked
    log: list[dict] = []
    page.goto(url, wait_until="domcontentloaded", timeout=90000)
    try:  # Workday keeps background requests open; wait for the apply/sign-in UI instead of network idle
        page.wait_for_selector(f"{A('applyManually')}, {A('adventureButton')}, {A('email')}, {A('progressBar')}",
                               timeout=60000)
    except Exception:
        pass
    page.wait_for_timeout(2000)
    body = page.inner_text("body").lower()
    if re.search(r"page you are looking for doesn.t exist|no longer (available|accepting)|position has been filled|"
                 r"job (posting )?(is )?(closed|expired)|this job is no longer", body):
        raise Blocked(["POSTING CLOSED: the employer page says this job no longer exists"])
    _accept_cookies(page)
    if not page.locator(A("applyManually")).count() and page.locator(A("adventureButton")).count():
        page.locator(A("adventureButton")).first.click()  # job page -> "Apply" -> start-your-application page
        page.wait_for_timeout(3000)
    if page.locator(A("applyManually")).count():
        page.click(A("applyManually"))
        page.wait_for_timeout(3500)
    if captcha_visible(page):
        raise Blocked(["human verification (CAPTCHA) on the Workday sign-in — not bypassed"])
    # some tenants first show "Sign in with Google / Sign in with email"
    em = page.get_by_role("button", name=re.compile(r"sign in with email", re.I))
    if em.count() and not page.locator(A("password")).count():
        em.first.click()
        page.wait_for_timeout(2500)
        if not credentials.get(url) and page.locator(A("createAccountLink")).count():
            page.click(A("createAccountLink"))
            page.wait_for_timeout(2500)
    if page.locator(A("email")).count() and page.locator(A("password")).count():
        try:
            sign_in_or_create(page, url, pr, log)
        except WorkdayError as ex:
            raise Blocked([str(ex)])
    retries = blank_reloads = 0
    for _ in range(12):
        if "something went wrong" in page.inner_text("body").lower():
            if retries >= 1:
                raise Blocked(["Workday returned 'Something went wrong' twice — paused to protect the account; "
                               "retry later from your Mac (home connection)"])
            retries += 1
            page.wait_for_timeout(15000)
            page.reload(wait_until="networkidle")
            page.wait_for_timeout(4000)
            continue
        # a slow tenant can show the sign-in interstitial only now (after the early check above ran)
        em2 = page.get_by_role("button", name=re.compile(r"sign in with email", re.I))
        if em2.count() and not page.locator(A("password")).count():
            em2.first.click()
            page.wait_for_timeout(2500)
            if not credentials.get(url) and page.locator(A("createAccountLink")).count():
                page.click(A("createAccountLink"))
                page.wait_for_timeout(2500)
        if page.locator(A("email")).count() and page.locator(A("password")).count() and \
                not page.locator(A("pageFooterNextButton")).count():
            try:
                sign_in_or_create(page, url, pr, log)
            except WorkdayError as ex:
                raise Blocked([str(ex)])
            page.wait_for_timeout(3000)
            continue
        step = _step(page)
        nxt = page.locator(A("pageFooterNextButton"))
        manual = page.locator(A("applyManually"))
        if not manual.count():
            manual = page.get_by_role("button", name=re.compile(r"^apply manually$", re.I))
        if step in ("", "?") and manual.count() and manual.first.is_visible():
            manual.first.click()  # "Start Your Application" chooser (Autofill / Apply Manually / Use Last)
            page.wait_for_timeout(4000)
            continue
        if step in ("", "?") and not (nxt.count() and nxt.first.is_visible()):
            body = ""
            try:
                body = page.inner_text("body", timeout=5000)
            except Exception:
                pass
            if re.search(r"you've already applied for this job|you have already applied", body, re.I):
                raise Blocked(["already applied: Workday says 'You've already applied for this job' — "
                               "check Candidate Home (My Applications) for the date submitted"])
            if re.search(r"the page you are looking for doesn't exist|job (posting )?is no longer available", body, re.I):
                raise Blocked(["posting closed: Workday says the page doesn't exist"])
            # blank SPA render (seen on MGB/UChicago after a restart): wait, then reload the apply page once
            try:
                page.wait_for_selector(A("pageFooterNextButton"), state="visible", timeout=30000)
            except Exception:
                if blank_reloads >= 2:
                    raise Blocked(["Workday page stayed blank after two reloads — retry later"])
                blank_reloads += 1
                page.goto(url, wait_until="networkidle", timeout=90000)
                page.wait_for_timeout(5000)
            continue
        if step not in ("", "?") and not step.startswith("Review"):
            # slow render: the step header is up but its fields are not yet (seen on Medtronic/Allina)
            try:
                page.wait_for_selector("[data-automation-id^='formField'], [data-automation-id*='upload' i], "
                                       "[data-automation-id*='drop' i], [data-automation-id='applyFlowPage'] input, "
                                       "main input:not([type=hidden]), [role='combobox']", state="visible", timeout=25000)
            except Exception:
                if blank_reloads >= 2:
                    raise Blocked([f"[{step}] Workday fields never rendered after two reloads — retry later"])
                blank_reloads += 1
                page.reload(wait_until="networkidle")
                page.wait_for_timeout(5000)
                continue
        if step.startswith("Review"):
            return log
        if step.startswith("Create Account") or step.startswith("Sign In"):
            try:
                page.wait_for_selector(A("password"), timeout=30000)
                sign_in_or_create(page, url, pr, log)
            except WorkdayError as ex:
                raise Blocked([str(ex)])
            except Exception:
                pass
            if _step(page).startswith(("Create Account", "Sign In")):
                raise Blocked(["could not get past Workday sign-in (see screenshot)"])
            continue
        import os
        if os.environ.get("JOBBOT_WD_DUMP"):
            dump = page.evaluate("()=>[...document.querySelectorAll('[data-automation-id]')].filter(e=>e.offsetParent||e.type==='file')"
                                 ".map(e=>e.getAttribute('data-automation-id')+'|'+e.tagName+'|'+(e.type||'')+'|'"
                                 "+(e.innerText||e.value||'').trim().slice(0,50).replace(/\\n/g,' '))")
            (evid / f"dump_{re.sub(r'[^A-Za-z]+', '_', step)}.txt").write_text("\n".join(dump))
        if page.locator(A("password")).first.is_visible() if page.locator(A("password")).count() else False:
            # an auth form is showing (session dropped mid-flow): sign in / create, never treat it as questions
            try:
                sign_in_or_create(page, url, pr, log)
            except WorkdayError as ex:
                raise Blocked([str(ex)])
            page.wait_for_timeout(3000)
            continue
        blockers = fill_step(page, job, pr, app_row, log)
        if not blockers:  # answers can reveal follow-up questions (e.g. "If yes, please specify"): second pass
            page.wait_for_timeout(800)
            blockers = fill_step(page, job, pr, app_row, log)
        page.screenshot(path=str(evid / f"wd_{re.sub(r'[^A-Za-z]+', '_', step)}.png"), full_page=True)
        if blockers:
            raise Blocked([f"[{step}] {b}" for b in blockers])
        if "something went wrong" in page.inner_text("body").lower():
            continue  # loop top reloads (once) or stops cleanly
        page.locator(A("pageFooterNextButton")).click(timeout=60000)
        page.wait_for_timeout(6000)
        errs = page.locator(A("errorMessage")).all_inner_texts()
        if not errs and "errors found" in page.inner_text("body").lower():
            try:  # expand the banner so Workday lists the offending fields
                page.locator("[data-automation-id='errorBanner'] button, button:has-text('Errors Found')").first.click(timeout=3000)
                page.wait_for_timeout(800)
                errs = [e for e in page.locator(A("errorMessage")).all_inner_texts() if e.strip()]
            except Exception:
                pass
            if not errs:
                errs = page.evaluate("""() => [...document.querySelectorAll('[aria-invalid="true"]')].map(el => {
                    const c = el.closest('[data-automation-id^="formField"]') || el.parentElement;
                    return 'invalid: ' + ((c && c.innerText) || el.name || el.id || '').slice(0, 120); })""") or []
        if not errs and "errors found" in page.inner_text("body").lower():
            errs = [e for e in page.locator("[data-automation-id='errorBanner'], [role='alert']").all_inner_texts() if e.strip()] \
                or ["Workday reported 'Errors Found' on this step"]
        errs = [e for e in errs if not re.search(r"successfully (uploaded|saved)", e, re.I)]
        if not errs and "errors found" in page.inner_text("body").lower():
            errs = ["Workday reported 'Errors Found' on this step (see screenshot)"]
        if errs and _step(page) == step:
            try:  # evidence for debugging: the invalid fields' surrounding section + a screenshot
                _dbg("INVALID SECTIONS: " + " || ".join(page.evaluate("""() => [...document.querySelectorAll('[aria-invalid="true"]')]
                    .map(el => { let n = el; for (let i = 0; i < 6 && n; i++) n = n.parentElement;
                                 return ((n && n.innerText) || '').replace(/\\s+/g, ' ').slice(0, 400); })""") or []))
                if os.environ.get("JOBBOT_WD_DEBUG"):
                    page.screenshot(path=os.environ["JOBBOT_WD_DEBUG"] + ".png", full_page=True)
            except Exception:
                pass
            raise Blocked([f"[{step}] Workday validation: {e[:160]}" for e in errs[:6]])
    raise Blocked(["Workday flow did not reach Review within 10 steps"])


def submit(page):
    page.click(A("pageFooterNextButton"))  # on Review, the footer button is "Submit"
