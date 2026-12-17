"""Oracle Recruiting Cloud (HCM Candidate Experience) — Stanford, UCSF, Mayo, Providence, Cedars-Sinai,
Mount Sinai, Vanderbilt (Andrew 11/18: "we need ROI" — the academic medical centers were packets only).

Flow: /job/<id>/apply/email -> email (+ terms) -> section 1..N (contact/address, application questions,
education/documents/veteran, diversity, e-signature) -> Submit.

Email: Oracle asks a returning email for a one-time PIN that does not reach the Gmail connector, so each
application uses a Gmail plus-alias of the application inbox (local+<site><app>@gmail.com). Mail to the alias
lands in the same inbox; nothing about the candidate changes.

Answers follow the same policy as the Workday adapter: approved answers and Andrew's overrides first, then
evidence-only answers; optional voluntary disclosures skipped; required disclosures -> a decline option
(or the approved forced answer); anything required without an approved answer -> Blocked.
"""
from __future__ import annotations

import re

from ..guards import classify, match_option, salary_answer, scope_work_auth
from .base import DECLINE_KEYS, DECLINE_RX, captcha_visible
from .workday import _override, _value_for

ROWS_JS = r"""
() => { document.querySelectorAll('[data-jobbot-or]').forEach(e => e.removeAttribute('data-jobbot-or'));
  return [...document.querySelectorAll('.input-row')].filter(r => r.offsetParent).map((r, i) => {
  r.setAttribute('data-jobbot-or', String(i));
  const lab = r.querySelector('label.input-row__label, legend, .input-row__label');
  const label = lab ? lab.innerText.replace(/\s+/g, ' ').trim() : '';
  const required = !!(lab && lab.className.includes('--required')) || !!r.querySelector('[aria-required=true]');
  let pills = [...r.querySelectorAll('button[role=radio], button[role=checkbox]')];
  // Mount Sinai (12/16): hidden <input type=radio> + styled <label class=apply-flow-input-radio> groups
  const radios = [...r.querySelectorAll('input[type=radio]')];
  if (!pills.length && radios.length) pills = radios.map(x => document.querySelector(`label[for='${x.id}']`) || x);
  const combo = r.querySelector('input[role=combobox]');
  const cbs = [...r.querySelectorAll('input[type=checkbox]')];
  const ta = r.querySelector('textarea');
  const inp = r.querySelector('input[type=text]:not([role=combobox]), input[type=email], input[type=tel], input[type=url], input[type=number], input:not([type])');
  const date = r.querySelector('input[placeholder*="/"], .input-row--date, oj-input-date');
  let type = pills.length ? 'pills' : combo ? 'combo' : cbs.length ? 'checkbox' : ta ? 'textarea' : inp ? 'text' : 'other';
  const options = pills.length ? pills.map(b => b.innerText.trim()) : cbs.map(c => { const l = document.querySelector(`label[for='${c.id}']`); return l ? l.innerText.trim() : c.value; });
  const chosen = radios.length && !r.querySelector('button[role=radio]')
      ? radios.filter(x => x.checked).map(x => { const l = document.querySelector(`label[for='${x.id}']`); return l ? l.innerText.trim() : x.value; })
      : pills.filter(b => b.getAttribute('aria-checked') === 'true').map(b => b.innerText.trim());
  const value = combo ? combo.value : ta ? ta.value : inp ? inp.value : chosen.join('|');
  return {i, label, required, type, options, value, multi: !!r.querySelector('button[role=checkbox]'),
          contact: !!r.querySelector('input[type=tel], input[name=email], input[name=firstName], input[name=lastName]'),
          name: (combo || inp || ta || {}).name || ''};
}); }
"""

NUM = re.compile(r"^\d+\.\s*")


class OracleError(Exception):
    pass


def _row(page, f):
    return page.locator(f"[data-jobbot-or='{f['i']}']")


def _alias(pr: dict, job: dict, app_row) -> str:
    # Oracle folds Gmail "+" aliases into the base address (and its PIN mail never reaches the Gmail connector),
    # so applications use a plus-alias on the PRG domain, whose mailbox the session can read for PINs/replies.
    base = pr.get("oracle_email_base") or "andrew@pacificresearchllc.com"
    local, dom = base.split("@")
    site = re.sub(r"[^a-z]", "", (job.get("employer") or "x").lower())[:10]
    return f"{local}+{site}{job['id']}@{dom}"


def _wait_pin(seconds: int) -> str | None:
    """Same hand-off as the Greenhouse code: the session reads the PIN from the PRG mailbox and writes it."""
    import time
    from ...config import path
    want, got = path("waiting_for_code.txt"), path("verification_code.txt")
    got.unlink(missing_ok=True)
    want.write_text("oracle PIN\n")
    end = time.time() + max(seconds, 0)
    while time.time() < end:
        if got.exists() and got.read_text().strip():
            c = re.sub(r"\D", "", got.read_text())
            got.unlink(missing_ok=True)
            want.unlink(missing_ok=True)
            return c
        time.sleep(5)
    want.unlink(missing_ok=True)
    return None


def _dismiss_cookies(page):
    btn = page.locator(".cookie-consent-modal button:visible:has-text('Decline'), "
                       ".cookie-consent-modal button:visible:has-text('Reject')")
    if btn.count():
        btn.first.click()
        page.wait_for_timeout(800)


def _combo_pick(page, row, value: str) -> bool:
    inp = row.locator("input[role=combobox]").first
    inp.click()
    inp.fill("")
    inp.press_sequentially(value, delay=90)
    page.wait_for_timeout(2500)
    opts = row.locator("[role=gridcell], [role=option]")
    if not opts.count():
        page.wait_for_timeout(2500)
    texts = [t.strip() for t in opts.all_inner_texts()]
    if not texts:
        return False
    pick = match_option(value, texts)
    if pick is None:
        low = value.lower()
        pick = next((t for t in texts if t.lower().startswith(low)), None) or \
            next((t for t in texts if low in t.lower()), None)
    if pick is None:
        page.keyboard.press("Escape")
        return False
    opts.nth(texts.index(pick)).click()
    page.wait_for_timeout(1200)
    return True


def _combo_options(page, row) -> list[str]:
    tog = row.locator("button[id$='-toggle-button']:visible")
    if tog.count():
        tog.first.click(timeout=5000)
        page.wait_for_timeout(1500)
    else:
        inp = row.locator("input[role=combobox]:visible")
        if not inp.count():
            return []
        inp.first.click(timeout=5000)
        page.wait_for_timeout(1500)
    texts = [t.strip() for t in row.locator("[role=gridcell], [role=option]").all_inner_texts()]
    page.keyboard.press("Escape")
    page.wait_for_timeout(300)
    return texts


def _combo_choose(page, row, option: str) -> bool:
    tog = row.locator("button[id$='-toggle-button']:visible")
    if tog.count():
        tog.first.click(timeout=5000)
        page.wait_for_timeout(1500)
    opts = row.locator("[role=gridcell], [role=option]")
    texts = [t.strip() for t in opts.all_inner_texts()]
    if option in texts:
        opts.nth(texts.index(option)).click()
        page.wait_for_timeout(1000)
        return True
    return _combo_pick(page, row, option)


def _answer(label: str, options: list[str], job: dict, pr: dict, kind: str):
    """Return (answer, source) or (None, reason)."""
    ans = pr.get("approved_answers", {}) or {}
    ov = _override(label)
    if ov is not None:
        return ov, "override"
    low = label.lower()
    if re.search(r"work permit.*under (the )?age (of )?18|under 18", low):
        na = next((o for o in options if re.match(r"not applicable", o, re.I)), None)
        return (na or "No"), "age"
    if re.search(r"salary.*negotiable|negotiable", low):
        return "Yes", "salary_negotiable"
    if re.search(r"desired (salary|pay)|salary (range|expectation)|expected (salary|compensation)", low):
        return salary_answer(ans.get("salary_expectation_rule"), job), "salary_rule"
    m = re.search(r"(?:current or former|former or current|previously (?:an? )?)\s*employee of (.+?)(\?|$| \()", low)
    if m or re.search(r"previously (worked|been employed)|ever (worked|been employed) (for|at|by)", low):
        org = (m.group(1) if m else job["employer"]).lower()
        prior = [p.lower() for p in pr.get("prior_employers", [])]
        # only the exact organization: Stanford University != Stanford Health Care
        hit = any(p in org and not re.search(r"health care|hospital|packard|\bshc\b|lpch", org) for p in prior)
        return ("Yes" if hit else "No"), "prior_employers"
    if re.search(r"sunet|email address ending in stanford\.edu", low):
        return ("Yes" if any("stanford" in p.lower() for p in pr.get("prior_employers", [])) else "No"), "prior_employers"
    _, key = classify(label)
    key = scope_work_auth(key, label, job) if key else key
    if key in DECLINE_KEYS:
        dec = next((o for o in options if DECLINE_RX.search(o)), None)
        return (dec, "decline") if dec else (None, f"disclosure:{key}")
    if key:
        val = _value_for(key, label, {"type": kind, "id": ""}, job, pr)
        if val not in (None, ""):
            return str(val), key
    from ...evidence_answers import answer as ev_answer
    val = ev_answer(label, options, job)
    if val:
        return val, "evidence"
    return None, f"no approved answer ({key or 'unclassified'})"


def _zip_committed(inp) -> bool:
    """A cx-select ZIP whose model is really set shows a reset (×) button; typed-but-uncommitted text does not
    (Northwell 1826-1828, 12/17: input showed '92867', model empty, ZIP blank at submit)."""
    try:
        return bool(inp.evaluate(
            "e => { const r = e.closest('.input-row') || e.parentElement.parentElement;"
            " if (!r.querySelector('.cx-select-container')) return !!e.value.trim();"  # plain input: text is the value
            " return !!r.querySelector('button.icon-clear, button[id$=reset-button]'); }"))
    except Exception:
        return bool(inp.input_value().strip())


def _postal(page, inp, value: str, log):
    """UCSF-style postal code: a type-ahead input whose suggestions render in a detached listbox."""
    if inp.input_value().strip() == value and _zip_committed(inp):
        return
    for attempt in range(3):
        _postal_once(page, inp, value, log)
        if _zip_committed(inp):
            return
        log.append({"field": "postalCode", "value": f"pick did not commit (try {attempt + 1}) — retrying"})
        page.wait_for_timeout(1500)


def _postal_once(page, inp, value: str, log):
    try:
        html = inp.evaluate("e => (e.closest('.input-row')||e.parentElement.parentElement).outerHTML.slice(0, 3000)")
        log.append({"field": "postal_dbg", "value": html})
    except Exception:
        pass
    inp.click(timeout=8000)
    inp.fill("")
    inp.press_sequentially(value, delay=90)
    page.wait_for_timeout(3000)
    opts = page.locator("[role=option]:visible, [role=gridcell]:visible, li.oj-listbox-result:visible")
    texts = [t.strip() for t in opts.all_inner_texts()]
    log.append({"field": "postal_options", "value": texts[:8]})
    pick = next((i for i, t in enumerate(texts) if t.startswith(value)), None)
    if pick is not None:
        # Northwell 1826-1828 (12/16): a mouse click on the gridcell leaves only typed text in the input — the
        # cx-select model stays empty and the ZIP is blank on the next page / at submit. Keyboard selection
        # (ArrowDown to the option, Enter) commits it; verified live on 1766.
        for _ in range(pick + 1):
            inp.press("ArrowDown")
            page.wait_for_timeout(250)
        inp.press("Enter")
        page.wait_for_timeout(1500)
    else:
        page.keyboard.press("Tab")
        page.wait_for_timeout(1500)


def _page_tab(page, n: int):
    return page.locator(":is(button,a,li):visible").filter(has_text=re.compile(rf"^\s*{n}\s*$"))


def _recheck_zip_from_last_page(page, pr, log):
    """Northwell 1826-1828 (12/16-17): the ZIP picked on page 1 is blank at submit, whatever we do on page 1.
    What persisted (1766, verified live, then CONFIRMED): from the last page jump back to page 1 with the page
    tab, pick the ZIP there, and jump forward again. Only acts when the ZIP on page 1 is not committed."""
    want = ((pr.get("address") or {}).get("postal_code") or "").strip()
    tabs = [n for n in range(2, 9) if _page_tab(page, n).count()]
    if not want or not tabs or not _page_tab(page, 1).count():
        return
    last = max(tabs)
    try:
        _page_tab(page, 1).first.click()
        page.wait_for_timeout(5000)
        z = page.locator("input[name=postalCode]:visible")
        if z.count() and not (z.first.input_value().strip() and _zip_committed(z.first)):
            _postal(page, z.first, want, log)
            page.wait_for_timeout(1500)
            log.append({"field": "postalCode", "value": "re-picked from page 1 after reaching the last page"})
        _page_tab(page, last).first.click()
        page.wait_for_timeout(5000)
    except Exception as e:
        log.append({"field": "postalCode", "value": f"page-1 ZIP recheck failed: {str(e)[:120]}"})
    if not page.locator("button:visible:has-text('Submit')").count():
        raise Blocked(["[Oracle] could not return to the submit page after the ZIP recheck — not submitting"])


def _fill_contact(page, pr, job, alias, log):
    c, addr = pr["contact"], pr.get("address") or {}
    first, last = c["name"].split()[0], c["name"].split()[-1]
    vals = {"firstName": first, "lastName": last, "addressLine1": addr.get("line1"),
            "email": alias}
    for name, v in vals.items():
        box = page.locator(f"input[name={name}]:visible")
        if box.count() and v and not box.first.input_value() and box.first.is_editable():
            box.first.fill(v)
            log.append({"field": name, "value": v})
    tel = page.locator("input[type=tel]:visible")
    if tel.count() and not tel.first.input_value():
        tel.first.fill(re.sub(r"\D", "", c["phone"]))
        log.append({"field": "phone", "value": "(on file)"})
    z = page.locator("input[name=postalCode]:visible")
    if z.count() and addr.get("postal_code") and (not z.first.input_value() or not _zip_committed(z.first)):
        # Northwell 1826 (12/16): a stale City combobox ("Los Angeles") constrains the geo hierarchy so the
        # ZIP lookup returns no options; clear a mismatched City/County combobox first so the ZIP drives them
        for name, v in (("city", addr.get("city")), ("region1", addr.get("county"))):
            box = page.locator(f"input[name={name}]:visible")
            cur = box.first.input_value().strip() if box.count() else ""
            if cur and v and cur.lower() != v.lower() and box.first.get_attribute("role") == "combobox":
                try:
                    box.first.click()
                    box.first.press("Control+A")
                    box.first.press("Backspace")
                    box.first.press("Tab")
                    page.wait_for_timeout(800)
                    log.append({"field": name, "value": f"cleared stale '{cur}' before ZIP lookup"})
                except Exception:
                    pass
        _postal(page, z.first, addr["postal_code"], log)
        # Northwell 1826 (12/17): when City was blank, the ZIP pick auto-fills City/County and that cascade
        # can reset the ZIP model (input still shows the text). Re-check once the cascade settles.
        page.wait_for_timeout(1500)
        if not _zip_committed(z.first):
            _postal(page, z.first, addr["postal_code"], log)
    for name, v in (("city", addr.get("city")), ("region2", addr.get("state")), ("region1", addr.get("county"))):
        box = page.locator(f"input[name={name}]:visible")
        cur = box.first.input_value().strip() if box.count() else ""
        if box.count() and v and cur and name in ("city", "region1") and cur.lower() != v.lower() \
                and box.first.get_attribute("role") != "combobox" and box.first.is_editable():
            # a ZIP lookup or résumé parse can leave the wrong city (UCSF 12/09: 92867 -> "Los Angeles")
            box.first.fill(v)
            log.append({"field": name, "value": f"{v} (replaced '{cur}')"})
            continue
        if box.count() and v and not cur:
            row = box.first.locator("xpath=ancestor::div[contains(@class,'input-row')][1]")
            if box.first.get_attribute("role") == "combobox":
                _combo_pick(page, row, v)
            else:
                box.first.fill(v)


def _upload(page, app_row, log):
    for lab, path in (("resume", app_row["resume_path"]), ("cover letter", app_row["cover_path"])):
        if not path:
            continue
        inp = page.locator(f"input[type=file][aria-label*='{lab.title()}' i], "
                           f"input[type=file][id^=attachment-upload]")
        # pick the input whose label mentions this document
        for k in range(inp.count()):
            el = inp.nth(k)
            lid = el.get_attribute("id") or ""
            ltxt = page.locator(f"label[for='{lid}']").all_inner_texts() if lid else []
            name = " ".join(ltxt + [el.get_attribute("aria-label") or ""]).lower()
            if lab in name:
                already = page.locator(f"button:has-text('REMOVE {lab.upper()}')").count()
                if not already:
                    el.set_input_files(path)
                    page.wait_for_timeout(4000)
                    log.append({"field": f"upload {lab}", "value": path.split("/")[-1]})
                break
        else:
            # no labelled input (UCSF: cover letter is a drop zone with an "Upload Cover Letter" link)
            link = page.locator(f"text=/Upload {lab}/i").first
            if lab == "cover letter" and link.count() and \
                    not page.locator("button:has-text('REMOVE COVER LETTER')").count():
                try:
                    with page.expect_file_chooser(timeout=8000) as fc:
                        link.click()
                    fc.value.set_files(path)
                    page.wait_for_timeout(4000)
                    log.append({"field": "upload cover letter", "value": path.split("/")[-1], "source": "drop zone"})
                except Exception as ex:
                    log.append({"field": "upload cover letter", "value": f"FAILED: {ex}"[:150]})


def _drop_unnamed_licenses(page, log, evid=None):
    """Oracle's résumé parser adds empty "Unnamed License" tiles that block Submit; remove them (UCSF 12/09;
    Northwell 1766 12/16: 13 tiles, target the tile's delete icon and wait for the confirm dialog)."""
    tiles = lambda: page.locator("[data-profile-item-tile][aria-label^='Unnamed License']")
    for n in range(40):
        t = tiles()
        if not t.count():
            lab = page.get_by_text(re.compile(r"^\s*Unnamed License\s*$", re.I))
            if not lab.count():
                return
            tile = lab.first.locator("xpath=ancestor::*[.//button][1]")
        else:
            tile = t.first
        if evid is not None and n == 0:
            try:
                (evid / "license_tile.html").write_text(tile.evaluate("e => e.outerHTML")[:6000])
            except Exception:
                pass
        btn = tile.locator("button.apply-flow-profile-item-tile__delete-icon, button[aria-label=Delete]")
        if not btn.count():
            btn = tile.locator("button").last
        if not btn.count():
            return
        before = max(tiles().count(), page.get_by_text(re.compile(r"^\s*Unnamed License\s*$", re.I)).count())
        btn.first.click(timeout=5000)
        page.wait_for_timeout(1500)
        dlg = page.locator("[role=dialog]:visible, [role=alertdialog]:visible, .oj-dialog:visible")
        if dlg.count():  # confirm only inside a dialog: page-level "Remove" buttons include the uploaded files
            yes = dlg.last.locator("button:visible").filter(has_text=re.compile(r"\b(yes|delete|remove|ok|confirm)\b", re.I))
            if yes.count():
                yes.last.click()
        page.wait_for_timeout(2000)
        after = max(tiles().count(), page.get_by_text(re.compile(r"^\s*Unnamed License\s*$", re.I)).count())
        if after >= before:
            if evid is not None:
                try:
                    page.screenshot(path=str(evid / "license_delete_failed.png"), full_page=True)
                except Exception:
                    pass
            return  # the click did not remove it; stop rather than loop
        log.append({"field": "licenses", "value": "removed an empty 'Unnamed License' tile from résumé parsing"})

def _drop_uncataloged_license_tiles(page, log, evid=None):
    """Providence 1726 (12/17): résumé parsing creates license tiles with a Title but an empty required
    'License or Certificate' catalog picklist ("Fields to fix: 1"). Choosing a catalog entry could misstate a
    credential, so remove only tiles whose sole invalid field is that picklist; the CV still lists them."""
    try:
        return _drop_uncataloged_license_tiles_inner(page, log, evid)
    except Exception as e:  # Mount Sinai 1099 (12/17): an Edit icon not clickable — leave it to the Blocked path
        log.append({"field": "licenses", "value": f"license tile fixer stopped: {str(e)[:120]}"})
        page.keyboard.press("Escape")
        return 0


def _drop_uncataloged_license_tiles_inner(page, log, evid=None):
    removed = 0
    for _ in range(25):
        marks = page.get_by_text(re.compile(r"Fields to fix", re.I))
        target = None
        for i in range(marks.count()):
            tile = marks.nth(i).locator("xpath=ancestor::*[@data-profile-item-tile][1]")
            if not tile.count():
                continue
            edit = tile.first.locator("button.apply-flow-profile-item-tile__edit-item-icon, button[aria-label=Edit]")
            if not edit.count():
                continue
            edit.first.click(timeout=5000)
            page.wait_for_timeout(2500)
            inv = page.evaluate("""() => [...document.querySelectorAll('.input-row--invalid')]
                .filter(e => e.offsetParent).map(e => (e.innerText || '').trim())""")
            page.keyboard.press("Escape")
            page.wait_for_timeout(800)
            cancel = page.locator("button:visible").filter(has_text=re.compile(r"^\s*cancel\s*$", re.I))
            if cancel.count():
                cancel.first.click()
                page.wait_for_timeout(1200)
            if inv and all(re.match(r"License or Certificate", t) for t in inv):
                target = tile.first
                break
        if target is None:
            break
        label = (target.get_attribute("aria-label") or "")[:80]
        before = page.get_by_text(re.compile(r"Fields to fix", re.I)).count()
        target.locator("button.apply-flow-profile-item-tile__delete-icon, button[aria-label=Delete]").first.click(timeout=5000)
        page.wait_for_timeout(1500)
        dlg = page.locator("[role=dialog]:visible, [role=alertdialog]:visible, .oj-dialog:visible")
        if dlg.count():
            yes = dlg.last.locator("button:visible").filter(has_text=re.compile(r"\b(yes|delete|remove|ok|confirm)\b", re.I))
            if yes.count():
                yes.last.click()
        page.wait_for_timeout(2000)
        if page.get_by_text(re.compile(r"Fields to fix", re.I)).count() >= before:
            if evid is not None:
                try:
                    page.screenshot(path=str(evid / "license_fix_failed.png"), full_page=True)
                except Exception:
                    pass
            break
        removed += 1
        log.append({"field": "licenses", "value": f"removed résumé-parsed license tile with no catalog entry: {label}"})
    return removed


def _type_name(box, name: str) -> None:
    """Mount Sinai 1099 (12/16): a pasted e-signature shows but knockout keeps it 'required'; type it key by key."""
    box.click()
    box.fill("")
    box.press_sequentially(name, delay=40)
    box.press("Tab")


def _click_pill(page, row, raw_label: str, idx: int, text: str) -> bool:
    """Answering one question can re-render the form (conditional rows), which drops our row markers; on a
    miss, re-mark the rows and find this question again by its label (UCSF 12/09)."""
    sel = "button[role=radio], button[role=checkbox], label.apply-flow-input-radio"
    try:
        row.locator(sel).nth(idx).click(timeout=6000)
        return True
    except Exception:
        pass
    for f in page.evaluate(ROWS_JS):
        if f["label"] == raw_label:
            r = _row(page, f)
            btn = r.locator(sel).filter(has_text=re.compile(rf"^\s*{re.escape(text)}\s*$"))
            try:
                (btn.first if btn.count() else r.locator(sel).nth(idx)).click(timeout=6000)
                return True
            except Exception:
                return False
    return False


def _do_section(page, job, pr, log, _depth=0) -> list[str]:
    blocked = []
    fields = page.evaluate(ROWS_JS)
    for f in fields:
        label = NUM.sub("", f["label"])
        if not label or f["name"] in ("firstName", "lastName", "middleNames", "email", "addressLine1", "addressLine2",
                                      "addressLine3", "city", "postalCode", "region1", "region2", "country",
                                      "phoneNumber", "addlAddressAttribute4") or f["type"] == "other" or \
                re.search(r"^(phone|country code|address|city|state|zip|county|email|first name|last name|middle name|"
                          r"title|suffix|preferred name|known as)\b", label, re.I) or f.get("contact"):
            continue
        if re.search(r"full name", label, re.I) and f["type"] == "text":
            if True:  # always retype: a saved draft can hold a signature form-validation rejects (Providence 1726)
                _type_name(_row(page, f).locator("input").first, pr["contact"]["name"])
                log.append({"field": label, "value": pr["contact"]["name"], "source": "e-signature"})
            continue
        if f["type"] == "pills" and re.search(r"hear about", label, re.I) and _depth > 0:
            continue  # answered just before this re-read
        if f["value"] and f["type"] != "checkbox" and not (f["type"] == "combo" and f["value"].strip() == "Indeed") \
                and not (f["type"] == "pills" and re.search(r"hear about", label, re.I)):
            continue  # (an "Indeed" job source left by an earlier test run is re-answered truthfully)
        _, key = classify(label)
        if not f["required"] and (key in DECLINE_KEYS or f["type"] == "checkbox" or
                                  re.search(r"ethnic|race|legal sex|gender|veteran|disab|link \d|website", label, re.I)):
            continue  # optional voluntary disclosure / optional extras: skip
        if not f["required"] and re.search(r"length of willing|relocation reason|^comments$|consider (temporary|part time)|"
                                           r"flexible schedule|travel (domestically|internationally)|willing to relocate",
                                           label, re.I):
            continue  # optional Oracle "work preferences" block: leave blank (UCSF 12/09)
        row = _row(page, f)
        opts = f["options"]
        if f["type"] == "combo":
            opts = _combo_options(page, row)
        val, src = _answer(label, opts, job, pr, f["type"])
        if val is None and opts and any(re.search(r"linkedin|indeed|glassdoor|diversity link", o, re.I) for o in opts):
            # follow-up to "how did you hear": which site (UCSF 12/09) — employer careers site, else LinkedIn
            val = next((o for o in opts if re.search(r"(careers?|company|employer|ucsf|university).{0,15}(web)?site", o, re.I)),
                       None) or next((o for o in opts if re.search(r"linkedin", o, re.I)), None)
            src = "how_did_you_hear (closest listed source)"
        if val is None and f["type"] == "combo" and (re.search(r"select one of the below options", label, re.I) or (opts and
                any(re.search(r"diversity link|linkedin|indeed|glassdoor|ache|circa", o, re.I) for o in opts))):
            # long, virtualised job-source list: type to filter instead of reading every option
            for cand in ("UCSF", "Careers", "Company Website", "LinkedIn"):
                if _combo_pick(page, row, cand):
                    log.append({"field": label[:200], "value": cand, "source": "how_did_you_hear (closest listed source)"})
                    break
            else:
                cand = None
            if cand:
                page.wait_for_timeout(400)
                continue
        if val is None and key == "gender" and f["required"]:
            val, src = (pr.get("approved_answers") or {}).get("gender_forced"), "gender_forced"
        if val is None:
            if f["required"]:
                blocked.append(f"[Oracle] required question needs your answer: '{label[:200]}' {opts[:60]}")
            continue
        if f["type"] == "pills":
            pick = match_option(str(val), opts) or next((o for o in opts if o.lower().startswith(str(val).lower())), None)
            if pick is None and re.search(r"hear about|learn about|referral source|how did you find", label, re.I):
                # UCSF 12/09: "Advertisement/Job Posting Website" leads to a list without LinkedIn or the employer
                # site, so the truthful route there is Social Media -> LinkedIn
                pick = next((o for o in opts if re.search(r"careers? (web)?site|company website", o, re.I)), None) or \
                    next((o for o in opts if re.search(r"linkedin|social media", o, re.I)), None) or \
                    next((o for o in opts if re.search(r"job (posting|board)|website|online|internet", o, re.I)), None)
            if pick is None:
                blocked.append(f"[Oracle] answer '{val}' not among options for '{label[:150]}' {opts[:6]}")
                continue
            if not _click_pill(page, row, f["label"], opts.index(pick), pick):
                blocked.append(f"[Oracle] could not click '{pick}' for '{label[:150]}'")
                continue
            val = pick
            if re.search(r"hear about", label, re.I) and _depth < 2:
                # the answer swaps in a different follow-up question: re-read the form from here
                log.append({"field": label[:200], "value": str(val)[:200], "source": src})
                page.wait_for_timeout(1500)
                return blocked + _do_section(page, job, pr, log, _depth + 1)
        elif f["type"] == "combo":
            pick = match_option(str(val), opts) if opts else None
            if not _combo_choose(page, row, pick or str(val)):
                if f["required"]:
                    blocked.append(f"[Oracle] could not select '{val}' for '{label[:150]}'")
                continue
        elif f["type"] in ("text", "textarea"):
            row.locator("textarea, input").first.fill(str(val))
        elif f["type"] == "checkbox":
            if str(val).lower().startswith(("yes", "i agree", "agree", "true")):
                row.locator("input[type=checkbox]").first.check(force=True)
        log.append({"field": label[:200], "value": str(val)[:200], "source": src})
        page.wait_for_timeout(400)
    return blocked


def open_and_fill(page, url, job, pr, app_row, evid, wait_human_seconds=0):
    from .. import Blocked
    base = re.sub(r"(/job/\d+).*$", r"\1", url)
    page.goto(base + "/apply/email", wait_until="networkidle", timeout=90000)
    page.wait_for_timeout(3000)
    body = page.inner_text("body")
    if re.search(r"no longer (available|accepting)|job (has been )?(closed|filled)|not found", body, re.I) and \
            not page.locator("input[type=email]").count():
        raise Blocked(["POSTING CLOSED: Oracle page says the job is unavailable"])
    _dismiss_cookies(page)
    alias = _alias(pr, job, app_row)
    page.get_by_label(re.compile("Email", re.I)).first.fill(alias)
    terms = page.locator("label[for=legal-disclaimer-checkbox]")
    if terms.count():
        terms.first.click(position={"x": 5, "y": 5})
        page.wait_for_timeout(1200)
        agree = page.locator("button:visible:has-text('Agree')")
        if agree.count():
            agree.first.click()
            page.wait_for_timeout(800)
    page.locator("button:visible:has-text('Next')").first.click()
    page.wait_for_timeout(9000)
    if page.locator("#pin-code-1:visible").count():
        code = _wait_pin(wait_human_seconds)
        if not code:
            raise OracleError(f"Oracle emailed a PIN to {alias}; no code provided in time")
        for k, ch in enumerate(code[:6]):
            page.fill(f"#pin-code-{k + 1}", ch)
        page.locator("button:visible:has-text('Verify')").first.click()
        page.wait_for_timeout(9000)
    if captcha_visible(page):
        raise Blocked(["human verification on the Oracle sign-in page — not bypassed"])
    log: list[dict] = [{"field": "email (alias of application inbox)", "value": alias}]
    blocked: list[str] = []
    for step in range(8):
        _dismiss_cookies(page)
        if page.get_by_text(re.compile(r"you already applied for this job|you have already applied", re.I)).count():
            # UCSF 1443 (12/16): an earlier attempt already went through; no Next button exists on this page
            raise Blocked(["already applied: Oracle says 'You already applied for this job' — mark SUBMITTED"])
        try:
            page.screenshot(path=str(evid / f"step{step}.png"), full_page=True)
            (evid / f"step{step}.txt").write_text(page.url + "\n" + page.inner_text("body")[:6000])
        except Exception:
            pass
        if step == 0 or page.locator("input[name=postalCode]:visible").count():
            _fill_contact(page, pr, job, alias, log)
            for nm in ("city", "region2", "postalCode", "addressLine1", "lastName", "firstName"):
                box = page.locator(f"input[name={nm}]:visible")
                if box.count() and not box.first.input_value().strip():
                    raise Blocked([f"[Oracle] contact field '{nm}' did not fill — not submitting"])
        _upload(page, app_row, log)
        if page.locator("input[name=postalCode]:visible").count():
            # uploading the résumé re-imports the profile and can blank the address (UCSF 914, 12/09): refill
            page.wait_for_timeout(2000)
            _fill_contact(page, pr, job, alias, log)
        blocked += _do_section(page, job, pr, log)
        if blocked:
            raise Blocked(blocked)
        if page.locator("button:visible:has-text('Submit')").count():
            _recheck_zip_from_last_page(page, pr, log)
            _drop_unnamed_licenses(page, log, evid)
            for nm in ("addressLine1", "postalCode", "city", "lastName", "firstName"):
                box = page.locator(f"input[name={nm}]:visible")
                if box.count() and not box.first.input_value().strip():
                    _fill_contact(page, pr, job, alias, log)
                    page.wait_for_timeout(1500)
                    if not box.first.input_value().strip():
                        raise Blocked([f"[Oracle] contact field '{nm}' is empty at submit — not submitting"])
            want_city = ((pr.get("address") or {}).get("city") or "").strip().lower()
            cbox = page.locator("input[name=city]:visible")
            if want_city and cbox.count() and cbox.first.input_value().strip() and \
                    cbox.first.input_value().strip().lower() != want_city:
                raise Blocked([f"[Oracle] City shows '{cbox.first.input_value().strip()}' but profile address is "
                               f"'{want_city.title()}' — not submitting a wrong address"])
            if page.get_by_text(re.compile(r"Fields to fix", re.I)).count():
                _drop_uncataloged_license_tiles(page, log, evid)
            if page.get_by_text(re.compile(r"Fields to fix", re.I)).count():
                page.screenshot(path=str(evid / "fields_to_fix.png"), full_page=True)
                (evid / "fields_to_fix.txt").write_text(page.inner_text("body"))
                raise Blocked(["[Oracle] a profile block (license/experience/education) still has fields to fix"])
            errs = page.locator(".input-row--invalid:visible")
            for k in range(errs.count() - 1, -1, -1):
                # an optional field left invalid (e.g. "Length of Willing to Relocate" holding text): clear it
                e = errs.nth(k)
                lab = e.locator("label.input-row__label, legend").first
                if lab.count() and "--required" not in (lab.get_attribute("class") or ""):
                    box = e.locator("input:not([type=checkbox]):not([type=radio]), textarea")
                    if box.count():
                        log.append({"field": lab.inner_text()[:120], "value": f"cleared '{box.first.input_value()[:40]}'",
                                    "source": "optional field invalid"})
                        box.first.fill("")
                        box.first.press("Tab")
                        page.wait_for_timeout(600)
            errs = page.locator(".input-row--invalid:visible")
            if errs.count():
                raise Blocked([f"[Oracle] field still invalid before submit: "
                               f"{errs.first.inner_text()[:200]}"])
            return log
        zp = page.locator("input[name=postalCode]:visible")
        if zp.count():
            # Northwell 1827 (12/16): the résumé re-import blanks the ZIP a few seconds AFTER the post-upload refill;
            # re-check right before leaving the contact page
            page.wait_for_timeout(4000)
            want_zip = ((pr.get("address") or {}).get("postal_code") or "").strip()
            if want_zip and zp.first.evaluate(
                    "e => !!(e.closest('.input-row')||e.parentElement.parentElement).querySelector('.cx-select-container')"):
                # Northwell 1827 (12/17): a ZIP picked BEFORE the résumé upload looks committed (text + reset button)
                # yet is blank at submit; picked as the LAST action on the page it persists (verified live on 1766).
                # So: clear it and pick it again right before leaving the contact page.
                rb = zp.first.locator("xpath=ancestor::div[contains(@class,'input-row')][1]").locator(
                    "button.icon-clear, button[id$=reset-button]")
                if rb.count():
                    rb.first.click()
                    page.wait_for_timeout(1500)
                _postal(page, zp.first, want_zip, log)
                page.wait_for_timeout(1500)
                log.append({"field": "postalCode", "value": "re-picked as the last action before leaving the page"})
            if not zp.first.input_value().strip() or not _zip_committed(zp.first):
                _fill_contact(page, pr, job, alias, log)
                page.wait_for_timeout(1500)
                if not zp.first.input_value().strip() or not _zip_committed(zp.first):
                    raise Blocked(["[Oracle] ZIP code blanked by résumé re-import and would not refill — not submitting"])
                log.append({"field": "postalCode", "value": "refilled after résumé re-import blanked it"})
        page.keyboard.press("Escape")  # close any open dropdown that can cover NEXT (Mount Sinai 1103 diversity page)
        page.wait_for_timeout(400)
        page.locator("button:visible:has-text('Next')").first.click()
        page.wait_for_timeout(6000)
        inval = page.locator(".input-row--invalid:visible")
        if page.locator("button:visible:has-text('Submit')").count() or \
                not page.locator("button:visible:has-text('Next')").count():
            continue  # advanced to the review/submit step (Mount Sinai 1103): the loop top handles it
        if inval.count() and "section" in page.url and step > 0:
            # 12/16 Northwell: questions that render late (after contact/upload) were never scanned; answer the
            # rows that are now visible, then try Next once more before reporting
            reached_end = False
            for _retry in range(3):
                again = _do_section(page, job, pr, log)
                if again:
                    raise Blocked(again)
                fn = page.locator("input[name=fullName]:visible")
                for k in range(fn.count()):  # e-signature line rendered after the questions (Northwell 1828)
                    if not fn.nth(k).input_value().strip():
                        _type_name(fn.nth(k), pr["contact"]["name"])
                        log.append({"field": "Full Name", "value": pr["contact"]["name"], "source": "e-signature (late row)"})
                nxt = page.locator("button:visible:has-text('Next')")
                if not nxt.count() or page.locator("button:visible:has-text('Submit')").count():
                    reached_end = True
                    break
                nxt.first.click()
                page.wait_for_timeout(6000)
                inval = page.locator(".input-row--invalid:visible")
                if not (inval.count() and "section" in page.url):
                    break
            if reached_end:
                continue
        if inval.count() and "section" in page.url and step > 0:
            # Next did not advance: report what is invalid
            msgs = [t.replace("\n", " ")[:160] for t in inval.all_inner_texts()[:5]]
            try:  # 12/15 Northwell: keep the invalid rows' HTML + a screenshot to debug pills that do not register
                page.screenshot(path=str(evid / "could_not_advance.png"), full_page=True)
                (evid / "could_not_advance.html").write_text("\n\n".join(inval.nth(k).evaluate("e => e.outerHTML")
                                                                         for k in range(min(inval.count(), 5))))
                (evid / "could_not_advance.log.json").write_text(__import__("json").dumps(log[-30:], default=str))
            except Exception:
                pass
            raise Blocked([f"[Oracle] could not advance — invalid: {msgs}"])
    raise OracleError("Oracle flow did not reach the Submit step")


def submit(page):
    page.locator("button:visible:has-text('Submit')").last.click()
    page.wait_for_timeout(8000)
