"""Avature career portals (UCLA Health: uclahealth.avature.net).

Flow (guest apply): /careers/ApplicationMethods?jobId=<id>
  1 Select your Resume   upload resumeFile, then #uploadFileResume ("Continue"; rendered off-screen, so it is
                         clicked through the DOM)              -> /careers/Register?jobId=<id>
  2 Personal Information "currently an employee?", legal/lived name, contact + address, résumé, Work history and
                         Education History rows pre-filled by Avature's résumé parser, SMS consent, Create
                         Password (this step creates the candidate account), privacy acknowledgement
  3 Voluntary Disclosures
  4 Job Specific Questions
  5 Review & Submit      -> submit()

A returning candidate (credential on file for the host) signs in at /careers/Login first.

Work-history and education rows are rewritten from profile.yaml (experience / education_structured / education):
company, title, dates and duties come from the CV only; a parsed row that matches no CV entry is removed, a CV
entry the parser missed is added. Every question goes through guards.classify: sensitive ones only from
approved_answers (else Blocked -> NEEDS_HUMAN_ACTION), required voluntary disclosures -> the decline option,
optional questions skipped, consents only per is_plain_consent / approved_attestations, salary via salary_answer.
CAPTCHAs / human verification are never bypassed.
"""
from __future__ import annotations

import html as _html
import re
from urllib.parse import urlparse

from ..guards import attestation_id, classify, is_plain_consent, match_option, salary_answer, scope_work_auth
from .base import DECLINE_KEYS, DECLINE_RX, captcha_visible, neutral_source_option

DUTIES_MAX = 4000  # used when the field states no maxlength

SCAN_JS = r"""
() => {
  const txt = e => (e ? (e.innerText || e.textContent || '') : '').replace(/\s+/g, ' ').trim();
  const form = document.querySelector('form.tpt_wizard') || document.querySelector('form');
  if (!form) return [];
  const out = [], seen = {};
  for (const el of form.querySelectorAll('input, select, textarea')) {
    const name = el.name || '';
    const type = (el.tagName === 'SELECT' ? 'select' : el.tagName === 'TEXTAREA' ? 'textarea' : (el.type || 'text')).toLowerCase();
    if (!name || /sample/.test(name) || /_hidden$|_unselectedIndicator$|^file_\d+_fileNumber$/.test(name)) continue;
    if (['submit', 'button', 'image', 'reset', 'search'].includes(type)) continue;
    if (type === 'hidden' && el.dataset.hiddentype !== 'month') continue;
    const box = el.closest('[id^=fieldSpecContainer]') || el.closest('fieldset') || el.parentElement;
    if (!box || box.closest('[hidden]') || box.offsetParent === null) continue;
    const fs = el.closest('fieldset');
    let lab = '';
    const lfor = el.id ? document.querySelector(`label[for="${CSS.escape(el.id)}"]`) : null;
    const q = box.querySelector('legend, .WizardFieldLabel');
    if (type === 'radio' || type === 'checkbox') lab = txt(fs && fs.querySelector('legend')) || txt(q) || txt(lfor);
    else lab = txt(lfor) || txt(q);
    lab = lab.replace(/\s+\*(\s.*)?$/, '').trim();
    const desc = txt(box.querySelector('.WizardFieldDescription, .description'));
    const required = el.required || el.dataset.required === 'true' || el.getAttribute('aria-required') === 'true' ||
                     !!box.querySelector('.labelRequiredIcon');
    const m = name.match(/^(\d+)-(\d+)-(\d+)$/);
    if (type === 'radio' || type === 'checkbox') {
      const optLab = txt(lfor) || el.value;
      if (seen[name] !== undefined) { out[seen[name]].options.push(optLab); out[seen[name]].values.push(el.value);
        if (el.checked) out[seen[name]].checked.push(optLab); continue; }
      seen[name] = out.length;
      out.push({name, id: el.id, type, label: lab, desc, required, options: [optLab], values: [el.value],
                checked: el.checked ? [optLab] : [], value: ''});
      continue;
    }
    const f = {name, id: el.id, type, label: lab, desc, required, options: [], values: [],
               value: type === 'file' ? '' : (el.value || ''), maxlength: el.maxLength > 0 ? el.maxLength : 0,
               select2: el.classList.contains('select2-hidden-accessible'),
               tinymce: el.classList.contains('ParagraphWithFormatTextArea')};
    if (type === 'select') { f.options = [...el.options].map(o => o.text.trim()); f.values = [...el.options].map(o => o.value);
                             f.value = el.selectedIndex >= 0 && el.value ? el.options[el.selectedIndex].text.trim() : ''; }
    if (m) { f.dataset = m[1]; f.col = +m[2]; f.row = +m[3]; }
    out.push(f);
  }
  return out;
}
"""

SET_SELECT_JS = r"""
([name, value]) => { const el = document.querySelector(`select[name="${name}"]`); if (!el) return false;
  el.value = value; el.dispatchEvent(new Event('input', {bubbles: true})); el.dispatchEvent(new Event('change', {bubbles: true}));
  if (window.jQuery) { try { window.jQuery(el).trigger('change.select2'); } catch (e) {} }
  return el.value === value; }
"""

SET_VALUE_JS = r"""
([name, value]) => { const el = document.querySelector(`[name="${name}"]`); if (!el) return false;
  el.value = value; el.dispatchEvent(new Event('input', {bubbles: true})); el.dispatchEvent(new Event('change', {bubbles: true}));
  el.dispatchEvent(new Event('blur', {bubbles: true})); return el.value === value; }
"""

SET_RICH_JS = r"""
([name, htmlText, plain]) => { const el = document.querySelector(`textarea[name="${name}"]`); if (!el) return 'missing';
  const ed = window.tinymce && (window.tinymce.get(el.id) || window.tinymce.get(name));
  if (ed) { ed.setContent(htmlText); ed.save(); ed.fire('change'); }
  if (!el.value) el.value = ed ? htmlText : plain;
  el.dispatchEvent(new Event('change', {bubbles: true}));
  return ed ? 'tinymce' : 'textarea'; }
"""

INVALID_JS = r"""
(names) => names.map(n => { const els = [...document.querySelectorAll(`[name="${n}"]`)];
  const bad = els.length && els.every(e => e.willValidate && !e.checkValidity());
  return bad ? n : null; }).filter(Boolean)
"""

ERRORS_JS = r"""
() => [...document.querySelectorAll('.WizardFieldErrorMessage, .fieldSpecErrorMessage, .error, .form__error, .errorMessage, ' +
       '[class*=ErrorMessage], [role=alert], .notification--error, .message--error')]
  .filter(e => e.offsetParent !== null).map(e => (e.innerText || '').replace(/\s+/g, ' ').trim()).filter(t => t && t.length < 400)
"""


class AvatureError(Exception):
    pass


# ----------------------------------------------------------------------------------------------- helpers
def job_id(url: str) -> str | None:
    m = re.search(r"[?&]jobId=(\d+)", url) or re.search(r"/JobDetail/(?:[^/?#]+/)?(\d+)(?:[/?#]|$)", url)
    return m.group(1) if m else None


def apply_url(url: str) -> str:
    """JobDetail/<slug>/<id> or ApplicationMethods?jobId=<id> -> the guest apply entry point."""
    u = urlparse(url)
    jid = job_id(url)
    if not jid:
        return url
    return f"{u.scheme or 'https'}://{u.netloc}/careers/ApplicationMethods?jobId={jid}"


def _norm(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", (s or "").lower()).strip()


def _ym(mon_year) -> str | None:
    return f"{mon_year[1]:04d}-{mon_year[0]:02d}" if mon_year else None


def _role_dates(role: dict):
    from .workday import parse_dates
    start, end, current = parse_dates(role.get("dates") or "")
    return _ym(start), _ym(end), current


def duties_text(role: dict, limit: int = DUTIES_MAX) -> str:
    """The role's CV bullets, verbatim, one per line, cut at a bullet boundary to fit the field."""
    out = ""
    for b in role.get("bullets") or []:
        t = (b.get("text") if isinstance(b, dict) else str(b) or "").strip()
        if not t:
            continue
        line = ("\n" if out else "") + "- " + t
        if len(out) + len(line) > limit:
            break
        out += line
    if not out:
        first = next((b.get("text") if isinstance(b, dict) else str(b) for b in role.get("bullets") or []), "")
        out = (first or "")[:limit]
    return out


def education_entries(pr: dict) -> list[dict]:
    """education_structured plus any free-text `education` line (e.g. a certificate) it does not cover."""
    out = [dict(e, completed=True) for e in pr.get("education_structured") or [] if isinstance(e, dict)]
    known = {_norm(e.get("school")) for e in out}
    for line in pr.get("education") or []:
        parts = [p.strip() for p in str(line).split("|")]
        if len(parts) < 2:
            continue
        school = parts[1].split(",")[0].strip()
        if _norm(school) in known:
            continue
        cred = parts[0]
        m = re.match(r"certificate in (.+?)(?: with (?:distinction|honou?rs).*)?$", cred, re.I)
        out.append({"school": school, "degree": None, "discipline": m.group(1).strip() if m else None,
                    "credential": cred})
    return out


def _same_org(a: str, b: str) -> bool:
    a, b = _norm(a), _norm(b)
    if not a or not b:
        return False
    if a == b or a in b or b in a:
        return True
    ta, tb = set(a.split()) - {"the", "of", "llc", "inc"}, set(b.split()) - {"the", "of", "llc", "inc"}
    return len(ta & tb) >= max(2, min(len(ta), len(tb)) - 1)


def match_role(company: str, title: str, roles: list[dict], used: set) -> int | None:
    for k, r in enumerate(roles):
        if k not in used and _same_org(company, r.get("org", "")):
            if not title or _same_org(title, r.get("title", "")) or \
                    sum(1 for x in roles if _same_org(company, x.get("org", ""))) == 1:
                return k
    for k, r in enumerate(roles):
        if k not in used and title and _norm(title) and _same_org(title, r.get("title", "")):
            return k
    return None


def match_school(school: str, entries: list[dict], used: set) -> int | None:
    for k, e in enumerate(entries):
        if k not in used and _same_org(school, e.get("school", "")):
            return k
    return None


def _contact(pr: dict) -> dict:
    c, addr = pr["contact"], pr.get("address") or {}
    parts = c["name"].split()
    return {"first": parts[0], "last": parts[-1], "name": c["name"], "phone": c["phone"],
            "email": pr.get("application_email") or c["email"], "line1": addr.get("line1"),
            "line2": addr.get("line2"), "city": addr.get("city"), "state": addr.get("state"),
            "zip": addr.get("postal_code"), "country": (pr.get("approved_answers") or {}).get("country") or "United States"}


# ----------------------------------------------------------------------------------------------- page ops
def _dismiss_cookies(page):
    # decline optional cookies when the banner offers it (as the Oracle adapter does), else accept to clear it
    btn = page.locator(".cookiesButtonReject:visible")
    if not btn.count():
        btn = page.locator(".cookiesButtonAccept:visible, button:visible:has-text('Accept all')")
    if btn.count():
        try:
            btn.first.click(timeout=4000)
            page.wait_for_timeout(600)
        except Exception:
            pass


def _step_name(page) -> str:
    loc = page.locator(".list--steps .list__item--current .list__item__text__title")
    try:
        return " ".join(loc.first.inner_text().split()) if loc.count() else ""
    except Exception:
        return ""


def _select(page, f: dict, option_text: str) -> bool:
    if option_text not in f["options"]:
        return False
    val = f["values"][f["options"].index(option_text)]
    return bool(page.evaluate(SET_SELECT_JS, [f["name"], val]))


def _fill(page, f: dict, value: str) -> bool:
    loc = page.locator(f"[name=\"{f['name']}\"]")
    if f["type"] in ("text", "email", "tel", "number", "url", "password", "month") and loc.first.is_visible():
        loc.first.fill(value)
        return loc.first.input_value() == value
    return bool(page.evaluate(SET_VALUE_JS, [f["name"], value]))


def _fill_rich(page, f: dict, text: str) -> str:
    limit = f.get("maxlength") or DUTIES_MAX
    text = text[:limit]
    body = "".join(f"<p>{_html.escape(line)}</p>" for line in text.split("\n") if line.strip())
    return page.evaluate(SET_RICH_JS, [f["name"], body, text])


def _check(page, f: dict, option_text: str | None = None) -> bool:
    k = f["options"].index(option_text) if option_text in f["options"] else 0
    sel = f"input[name=\"{f['name']}\"][value=\"{f['values'][k]}\"]"
    el = page.locator(sel).first
    try:
        el.check(force=True, timeout=5000)
    except Exception:
        el.evaluate("e => { (document.querySelector(`label[for='${e.id}']`) || e).click(); }")
    if not el.is_checked():
        el.evaluate("e => { e.checked = true; e.dispatchEvent(new Event('change', {bubbles: true})); }")
    return el.is_checked()


def _scan(page) -> list[dict]:
    return page.evaluate(SCAN_JS)


def _evidence(page, evid, tag: str):
    try:
        page.screenshot(path=str(evid / f"{tag}.png"), full_page=True)
        (evid / f"{tag}.html").write_text(page.content())
    except Exception:
        pass


# ----------------------------------------------------------------------------------------------- answers
def _answer(f: dict, job: dict, pr: dict, step: str) -> tuple[str, object, str]:
    """-> (action, value, source). action: 'select'|'fill'|'check'|'skip'|'block'."""
    ans = pr.get("approved_answers") or {}
    policy = pr.get("answer_policy") or {"skip_optional": True, "decline_disclosures": True}
    ct = _contact(pr)
    label = f["label"] or ""
    low = label.lower()
    req = bool(f["required"])
    opts = [o for o in f["options"] if o and not re.match(r"^(select (an option|a country|one)|please select|--)", o, re.I)]

    # ---- Avature personal-information fields (by label)
    if re.search(r"currently (an? )?employee of", low):
        prior = [p.lower() for p in pr.get("prior_employers", [])]
        hit = any(p in (job.get("employer") or "").lower() for p in prior)
        return "select", "Yes" if hit else "No", "current employer is his own LLC (profile)"
    if re.search(r"legal middle name", low):
        mid = ans.get("legal_middle_name")
        if f["type"] == "select":
            if mid is None:
                return ("block", f"[Avature] '{label}' — no approved answer (approved_answers.legal_middle_name: "
                                 f"the middle name, or \"No\")", "") if req or f["value"] else ("skip", None, "")
            has = str(mid).strip().lower() not in ("", "no", "none", "n/a")
            return ("select", "Yes", "legal_middle_name") if has else ("clear", None, "legal_middle_name: none")
        if mid is None or str(mid).strip().lower() in ("", "no", "none", "n/a"):
            return "skip", None, "the yes/no middle-name question carries the blocker"
        return "fill", str(mid).strip(), "legal_middle_name"
    if re.search(r"^(legal|lived|preferred)?\s*first name$", low):
        return "fill", ct["first"], "contact"
    if re.search(r"^(legal|lived|preferred)?\s*last name$", low):
        return "fill", ct["last"], "contact"
    if re.search(r"(lived|preferred) middle name|pronoun", low) and not req:
        return "skip", None, "optional"
    if re.search(r"^(mobile|cell|home|work|primary)?\s*phone( number)?$", low):
        # Avature rejects dots ("only numbers, spaces, parentheses, dashes, +"): 999.999.9999 -> 999-999-9999
        return "fill", re.sub(r"[^0-9()+ -]", "-", ct["phone"]), "contact (his only phone number)"
    if re.search(r"^e-?mail( address)?$", low):
        return "fill", ct["email"], "application_email"
    if re.search(r"^address( line)? ?1$|^street address$|^address$", low):
        return ("fill", ct["line1"], "address") if ct["line1"] else ("block", f"[Avature] no address for '{label}'", "")
    if re.search(r"^address( line)? ?2$", low):
        return ("fill", ct["line2"], "address") if ct["line2"] else ("skip", None, "")
    if re.search(r"^country$", low):
        return "select", ct["country"], "address"
    if re.search(r"^state(/province)?$|^province$", low):
        return "select", ct["state"], "address"
    if re.search(r"^city$", low):
        return "fill", ct["city"], "address"
    if re.search(r"^(zip|postal)( code)?$|^zip/postal", low):
        return "fill", ct["zip"], "address"
    if f["type"] == "password":
        return "password", None, "portal account"

    kind, key = classify(label)
    key = scope_work_auth(key, label, job) if key else key
    full = f"{label} {f.get('desc') or ''}".strip()

    # ---- consents / acknowledgements (checkbox, or a single-option "I acknowledge" select)
    if f["type"] == "checkbox" and len(f["options"]) == 1:
        kind2, key2 = classify(full)
        if key2 in ("truth_certification", "e_signature") and policy.get("e_sign_when_all_answers_from_profile"):
            return "check", None, key2
        aid = attestation_id(full)
        if aid in set(pr.get("approved_attestations") or []) or \
                (req and policy.get("accept_consents") and is_plain_consent(full)):
            return "check", None, f"consent [{aid}]"
        if req:
            return "block", f"[Avature] attestation needs your explicit approval [{aid}]: '{full[:200]}'", ""
        return "skip", None, "optional box left unchecked"
    if key == "sms_consent":
        v = ans.get("sms_consent")
        if v is None:
            return ("block", f"[Avature] sms consent not approved: '{label}'", "") if req else ("skip", None, "")
        return "select" if f["type"] in ("select", "radio") else "fill", str(v), "sms_consent"

    # ---- optional questions: skipped by policy
    if policy.get("skip_optional", True) and not req:
        return "skip", None, "optional"

    # ---- voluntary self-identification: the decline option
    if key in DECLINE_KEYS and policy.get("decline_disclosures", True):
        dec = next((o for o in opts if DECLINE_RX.search(o)), None)
        if dec:
            return "select", dec, "decline"
        forced = ans.get(f"{key.split('_')[0]}_forced") if key in ("gender", "hispanic_latino") else None
        if forced:
            return "select", forced, f"{key} (approved forced answer)"
        return "block", f"[Avature] required {key.replace('_', ' ')} has no 'decline' option: '{label[:150]}' {opts[:8]}", ""

    if key in ("truth_certification", "e_signature"):
        if policy.get("e_sign_when_all_answers_from_profile"):
            if f["type"] in ("text", "textarea"):
                return "fill", ct["name"], key
            yes = match_option("Yes", opts) or next((o for o in opts if re.search(r"agree|certify|accept|acknowledge", o, re.I)), None)
            return ("select", yes, key) if yes else ("block", f"[Avature] certification options unclear: '{label[:150]}'", "")
        return "block", f"[Avature] certification needs your approval: '{label[:150]}'", ""
    if key == "attestation":
        aid = attestation_id(full)
        if aid in set(pr.get("approved_attestations") or []) or (policy.get("accept_consents") and is_plain_consent(full)):
            yes = next((o for o in opts if re.search(r"^(yes|i agree|agree|i acknowledge|acknowledge|accept|i accept)\b", o, re.I)), None)
            if yes or f["type"] in ("text", "textarea"):
                return ("select", yes, f"consent [{aid}]") if yes else ("fill", ct["name"], f"consent [{aid}]")
        return "block", f"[Avature] attestation needs your explicit approval [{aid}]: '{full[:200]}'", ""

    # ---- everything else: overrides, approved answers, evidence (same policy as the Oracle adapter)
    from .oracle import _answer as oracle_answer
    if key == "salary_expectation":
        val, src = salary_answer(ans.get("salary_expectation_rule"), job), "salary_rule"
    else:
        val, src = oracle_answer(label, opts, job, pr, f["type"])
        if kind == "sensitive" and src == "evidence":
            val, src = None, ""  # sensitive questions: approved answers / Andrew's overrides only, never inferred
    if val is None:
        return "block", f"[Avature] required question needs your answer: '{label[:200]}'" + (f" {opts[:10]}" if opts else ""), ""
    if f["type"] in ("select", "radio"):
        pick = val if val in opts else match_option(str(val), opts)
        if pick is None and key == "how_did_you_hear":
            pick = neutral_source_option(opts)
        if pick is None:
            from ..guards import money_band, years_option
            pick = years_option(str(val), opts) or (money_band(str(val), opts) if key == "salary_expectation" else None)
        if pick is None:
            return "block", f"[Avature] answer '{val}' ({src}) matches no option for '{label[:150]}' {opts[:10]}", ""
        return "select", pick, src
    if f["type"] == "checkbox":
        pick = val if val in opts else match_option(str(val), opts)
        return ("check", pick, src) if pick else ("block", f"[Avature] checkbox group needs review: '{label[:150]}' {opts[:8]}", "")
    return "fill", str(val), src


# ----------------------------------------------------------------------------------------------- datasets
def _rows(fields: list[dict], ds: str) -> dict[int, dict[str, dict]]:
    rows: dict[int, dict[str, dict]] = {}
    for f in fields:
        if f.get("dataset") == ds:
            rows.setdefault(f["row"], {})[_norm(f["label"])] = f
    return rows


def _dataset_kind(fields: list[dict]) -> dict[str, str]:
    kinds = {}
    for f in fields:
        if not f.get("dataset"):
            continue
        lab = _norm(f["label"])
        if lab in ("position title", "job title", "job duties", "is current position"):
            kinds[f["dataset"]] = "work"
        elif lab in ("school or university", "field of study", "degree in progress"):
            kinds[f["dataset"]] = "education"
    return kinds


def _remove_row(page, ds: str, row: int) -> bool:
    link = page.locator(f"#multipleDatasetEntry_{ds}_{row} a.removeDatasetRow")
    if not link.count():
        return False
    link.first.click()
    page.wait_for_timeout(1200)
    ok = page.locator("button:visible, a:visible").filter(has_text=re.compile(r"^\s*(yes|ok|remove|delete|confirm)\s*$", re.I))
    if ok.count() and page.locator(f"#multipleDatasetEntry_{ds}_{row}").count():
        ok.first.click()
        page.wait_for_timeout(1000)
    return not page.locator(f"#multipleDatasetEntry_{ds}_{row}:visible").count()


def _add_row(page, ds: str) -> bool:
    link = page.locator(f"#addRowFor_{ds}")
    if not link.count():
        return False
    link.first.click()
    page.wait_for_timeout(1500)
    return True


def _col(row: dict, *names) -> dict | None:
    for n in names:
        if n in row:
            return row[n]
    return None


def fill_work_history(page, pr, ds, log) -> list[str]:
    roles = pr.get("experience") or []
    blocked: list[str] = []
    # 1) map parsed rows to CV roles; drop rows that are not on the CV
    for _ in range(12):
        rows = _rows(_scan(page), ds)
        used, extra = set(), None
        for r, cols in sorted(rows.items()):
            comp = (_col(cols, "company", "employer", "company name") or {}).get("value", "")
            title = (_col(cols, "position title", "job title", "title") or {}).get("value", "")
            k = match_role(comp, title, roles, used)
            if k is None:
                extra = (r, comp, title)
                break
            used.add(k)
        if extra:
            if not _remove_row(page, ds, extra[0]):
                return [f"[Avature] work-history row '{extra[2]} @ {extra[1]}' matches no CV role and could not be removed"]
            log.append({"field": "Work history", "value": f"removed parsed row not on the CV: '{extra[2]} @ {extra[1]}'"})
            continue
        missing = [k for k in range(len(roles)) if k not in used]
        if not missing:
            break
        before = len(rows)
        if not _add_row(page, ds) or len(_rows(_scan(page), ds)) <= before:
            return [f"[Avature] could not add a work-history row for {roles[missing[0]]['org']}"]
        new = max(_rows(_scan(page), ds))
        cols = _rows(_scan(page), ds)[new]
        role = roles[missing[0]]
        for names, v in ((("company", "employer", "company name"), role["org"]),
                         (("position title", "job title", "title"), role["title"])):
            c = _col(cols, *names)
            if c:
                _fill(page, c, v)
        log.append({"field": "Work history", "value": f"added CV role missing from the parse: {role['title']} @ {role['org']}"})
    # 2) write every row from its CV role
    rows = _rows(_scan(page), ds)
    used = set()
    for r, cols in sorted(rows.items()):
        comp_f = _col(cols, "company", "employer", "company name")
        title_f = _col(cols, "position title", "job title", "title")
        k = match_role((comp_f or {}).get("value", ""), (title_f or {}).get("value", ""), roles, used)
        if k is None:
            blocked.append(f"[Avature] work-history row {r + 1} could not be matched to a CV role")
            continue
        used.add(k)
        role = roles[k]
        start, end, current = _role_dates(role)
        if comp_f and comp_f["value"] != role["org"]:
            _fill(page, comp_f, role["org"])
        if title_f and title_f["value"] != role["title"]:
            _fill(page, title_f, role["title"])
        cur_f = _col(cols, "is current position", "current position", "currently work here")
        if cur_f:
            want = "Yes" if current else "No"
            if cur_f["value"] != want and not _select(page, cur_f, want):
                blocked.append(f"[Avature] could not set 'Is Current Position?' for {role['org']}")
            page.wait_for_timeout(700)
        cols = _rows(_scan(page), ds).get(r, cols)  # End Date appears once 'No' is chosen
        st_f = _col(cols, "start date", "from")
        if st_f and start and st_f["value"] != start:
            _fill(page, st_f, start)
        en_f = _col(cols, "end date", "to")
        if not current:
            if en_f and end:
                if en_f["value"] != end:
                    _fill(page, en_f, end)
            elif en_f and en_f["required"]:
                blocked.append(f"[Avature] no end date on the CV for {role['org']}")
        du_f = _col(cols, "job duties", "duties", "description", "responsibilities")
        if du_f:
            text = duties_text(role, du_f.get("maxlength") or DUTIES_MAX)
            if not text and du_f["required"]:
                blocked.append(f"[Avature] no CV bullets for the required Job Duties of {role['org']}")
            elif text:
                how = _fill_rich(page, du_f, text) if du_f.get("tinymce") else _fill(page, du_f, text)
                if how in (False, "missing"):
                    blocked.append(f"[Avature] could not fill Job Duties for {role['org']}")
        log.append({"field": "Work history", "value": f"{role['title']} @ {role['org']} ({role['dates']})",
                    "source": "profile.experience"})
    return blocked


def fill_education(page, pr, ds, log) -> list[str]:
    entries = education_entries(pr)
    for _ in range(8):
        rows = _rows(_scan(page), ds)
        used, extra = set(), None
        for r, cols in sorted(rows.items()):
            school = (_col(cols, "school or university", "school", "institution") or {}).get("value", "")
            k = match_school(school, entries, used)
            if k is None:
                extra = (r, school)
                break
            used.add(k)
        if not extra:
            break
        if not _remove_row(page, ds, extra[0]):
            return [f"[Avature] education row '{extra[1]}' matches no CV entry and could not be removed"]
        log.append({"field": "Education", "value": f"removed parsed row not on the CV: '{extra[1]}'"})
    blocked: list[str] = []
    rows = _rows(_scan(page), ds)
    used = set()
    for r, cols in sorted(rows.items()):
        sch_f = _col(cols, "school or university", "school", "institution")
        k = match_school((sch_f or {}).get("value", ""), entries, used)
        if k is None:
            continue
        used.add(k)
        e = entries[k]
        if sch_f and sch_f["value"] != e["school"]:
            _fill(page, sch_f, e["school"])
        fos = _col(cols, "field of study", "major", "discipline")
        if fos:
            if e.get("discipline"):
                if fos["value"] != e["discipline"]:
                    _fill(page, fos, e["discipline"])
            elif fos["required"]:
                blocked.append(f"[Avature] required Field of Study for {e['school']} is not on the CV")
        deg = _col(cols, "degree", "degree type")
        if deg and e.get("degree") and not deg["value"]:
            pick = match_option(e["degree"], deg["options"])
            if pick:
                _select(page, deg, pick)
        prog = _col(cols, "degree in progress")
        if prog and e.get("completed") and not prog["value"]:
            _select(page, prog, "No")
        for names, v in ((("start date",), e.get("start")), (("graduation date", "end date"), e.get("end"))):
            c = _col(cols, *names)
            if c and v and not c["value"]:
                _fill(page, c, str(v)[:7])
        log.append({"field": "Education", "value": f"{e.get('credential') or e.get('degree')} — {e.get('discipline')} @ {e['school']}",
                    "source": "profile.education"})
    for k, e in enumerate(entries):
        if k not in used:
            log.append({"field": "Education", "value": f"not entered (parser omitted it; résumé carries it): {e['school']}"})
    return blocked


# ----------------------------------------------------------------------------------------------- steps
def _password(page, f, url, pr, log, state):
    from ... import credentials
    if "cred" not in state:
        cred, new = credentials.get_or_create(url, _contact(pr)["email"])
        state["cred"], state["new"] = cred, new
        log.append({"field": "portal account", "value": f"{cred['username']} @ {credentials.site_key(url)}"
                    + (" (new)" if new else "")})
    page.locator(f"[name=\"{f['name']}\"]").first.fill(state["cred"]["password"])


def fill_step(page, url, job, pr, app_row, log, state) -> list[str]:
    blocked: list[str] = []
    step = _step_name(page)
    fields = _scan(page)
    # the "employee?" gate reveals the rest of the form
    for f in fields:
        if f["type"] == "select" and re.search(r"currently (an? )?employee of", f["label"], re.I) and not f["value"]:
            act, val, src = _answer(f, job, pr, step)
            if _select(page, f, val):
                log.append({"field": f["label"], "value": val, "source": src})
            page.wait_for_timeout(2500)
            fields = _scan(page)
            break
    # a middle-name select that hides/shows the middle-name box goes first too
    for f in fields:
        if f["type"] == "select" and re.search(r"legal middle name", f["label"], re.I):
            act, val, src = _answer(f, job, pr, step)
            if act == "block":
                blocked.append(val)
            elif act == "clear":
                page.evaluate(SET_SELECT_JS, [f["name"], ""])
                log.append({"field": f["label"], "value": "(cleared: no legal middle name)", "source": src})
            elif act == "select" and f["value"] != val:
                _select(page, f, val)
            page.wait_for_timeout(1200)
            fields = _scan(page)
            break
    kinds = _dataset_kind(_scan(page))
    for ds, kind in kinds.items():
        if kind == "work":
            blocked += fill_work_history(page, pr, ds, log)
        elif kind == "education":
            blocked += fill_education(page, pr, ds, log)
    fields = _scan(page)
    for f in fields:
        if f.get("dataset") in kinds:
            continue
        if re.search(r"currently (an? )?employee of|legal middle name\?", f["label"], re.I) and f["type"] == "select":
            continue
        if f["type"] == "file":
            if re.search(r"resume|\bcv\b", f["label"] + f["name"], re.I) or f["required"]:
                if re.search(r"cover", f["label"], re.I):
                    path = app_row["cover_path"]
                    if not path:
                        if f["required"]:
                            blocked.append(f"[Avature] required cover letter upload but none prepared: '{f['label']}'")
                        continue
                else:
                    path = app_row["resume_path"]
                page.locator(f"[name=\"{f['name']}\"]").first.set_input_files(path)
                page.wait_for_timeout(2500)
                log.append({"field": f["label"] or "upload", "value": path.split("/")[-1]})
            elif re.search(r"cover", f["label"], re.I) and app_row["cover_path"]:
                page.locator(f"[name=\"{f['name']}\"]").first.set_input_files(app_row["cover_path"])
                page.wait_for_timeout(2500)
                log.append({"field": f["label"], "value": app_row["cover_path"].split("/")[-1]})
            continue
        act, val, src = _answer(f, job, pr, step)
        if act == "skip":
            continue
        if act == "block":
            blocked.append(val)
            continue
        if act == "password":
            _password(page, f, url, pr, log, state)
            continue
        if act == "clear":
            continue
        ok = True
        if act == "check":
            if f["checked"] and (val is None or val in f["checked"]):
                continue
            ok = _check(page, f, val)
        elif act == "select":
            if f["type"] == "radio":
                ok = _check(page, f, val)
            else:
                if f["value"] == val:
                    continue
                ok = _select(page, f, val)
                if not ok and val is not None:
                    pick = match_option(str(val), f["options"])
                    ok = bool(pick) and _select(page, f, pick)
                    val = pick or val
        elif act == "fill":
            if val is None:
                if f["required"]:
                    blocked.append(f"[Avature] required field has no approved value: '{f['label']}'")
                continue
            if f["value"] == val:
                continue
            if f["type"] == "select":
                pick = match_option(str(val), f["options"])
                ok = bool(pick) and _select(page, f, pick)
            elif f.get("tinymce"):
                ok = _fill_rich(page, f, str(val)) not in (False, "missing")
            else:
                ok = _fill(page, f, str(val))
        if not ok:
            blocked.append(f"[Avature] could not set '{f['label'][:120]}' to '{str(val)[:60]}'")
            continue
        shown = "(on file)" if src.startswith("contact (his only phone") else str(val)[:200]
        log.append({"field": f["label"][:200], "value": shown, "source": src})
        page.wait_for_timeout(250)
    return blocked


def _sign_in(page, url, pr, log):
    """Returning candidate: sign in with the stored portal credential (never a guessed one)."""
    from ... import credentials
    cred = credentials.get(url)
    if not cred:
        return False
    u = urlparse(url)
    page.goto(f"{u.scheme or 'https'}://{u.netloc}/careers/Login", wait_until="domcontentloaded", timeout=60000)
    page.wait_for_timeout(2500)
    _dismiss_cookies(page)
    if not page.locator("input[name=password]").count():
        return True  # already signed in
    if captcha_visible(page):
        from .. import Blocked
        raise Blocked(["[Avature] human verification on the sign-in page — not bypassed"])
    page.fill("input[name=username]", cred["username"])
    page.fill("input[name=password]", cred["password"])
    page.locator("form button[type=submit]:visible").first.click()
    page.wait_for_load_state("domcontentloaded")
    page.wait_for_timeout(4000)
    if page.locator("input[name=password]:visible").count():
        errs = page.evaluate(ERRORS_JS)
        raise AvatureError(f"Avature sign-in failed for {cred['username']}: {errs[:2]}")
    log.append({"field": "portal account", "value": f"signed in as {cred['username']}"})
    return True


def _closed(page) -> bool:
    body = page.inner_text("body")
    return bool(re.search(r"no longer (available|accepting)|job (is )?(not found|unavailable|closed|expired)|"
                          r"position (has been )?(filled|closed)|this job (has|is) (closed|expired)|not accepting applications",
                          body, re.I)) and not page.locator("input[type=file], form.tpt_wizard select").count()


def _closed_reason(page, target: str) -> str | None:
    """The apply page errored (UCLA: HTTP 403 'Page not found'): read the public job page to tell a closed posting
    (gone, or no external 'Apply Now' left) from a transient error."""
    u, jid = urlparse(target), job_id(target)
    resp = page.goto(f"{u.scheme or 'https'}://{u.netloc}/careers/JobDetail/job/{jid}", wait_until="domcontentloaded",
                     timeout=60000)
    page.wait_for_timeout(2000)
    if (resp is not None and resp.status in (403, 404, 410)) or page.title().lower().startswith("error"):
        return "Avature job page no longer exists"
    external = page.locator("a[href*='ApplicationMethods'], a[href*='/careers/Apply']")
    if external.count():
        return None
    if page.locator("a[href*='/internalcareers/']").count():
        return "Avature posting is open to internal/current employees only (no external 'Apply Now')"
    return "Avature job page offers no 'Apply' link (applications closed)"


def _upload_resume_step(page, app_row, log):
    page.locator("input[type=file][name=resumeFile]").first.set_input_files(app_row["resume_path"])
    page.wait_for_timeout(3000)
    for attempt in range(3):
        # "Continue" is rendered off-screen (Playwright calls it not visible): click it through the DOM
        page.evaluate("() => { const b = document.getElementById('uploadFileResume'); if (b) b.click(); }")
        for _ in range(15):
            page.wait_for_timeout(1500)
            if "ApplicationMethods" not in page.url and page.locator("form.tpt_wizard").count():
                break
        if "ApplicationMethods" not in page.url:
            break
        page.wait_for_timeout(2000)
    page.wait_for_timeout(2500)
    log.append({"field": "Select your Resume", "value": app_row["resume_path"].split("/")[-1], "source": "upload (parsed by Avature)"})


def _submit_button(page):
    return page.locator("form.tpt_wizard button[type=submit]:visible").filter(has_text=re.compile(r"^\s*submit(\s+application)?\s*$", re.I))


def _save_and_continue(page, evid, step_no: int, log) -> None:
    from .. import Blocked
    names = [f["name"] for f in _scan(page)]
    invalid = page.evaluate(INVALID_JS, names)
    if invalid:
        labs = [f["label"] for f in _scan(page) if f["name"] in invalid]
        _evidence(page, evid, f"invalid_step{step_no}")
        raise Blocked([f"[Avature] fields still empty/invalid before Save and Continue: {labs[:8]}"])
    before = (_step_name(page), page.url, tuple(names))
    page.locator("form.tpt_wizard button[name=save]:visible, form.tpt_wizard button.saveButton:visible, form.tpt_wizard button[name=next]:visible, form.tpt_wizard button.nextButton:visible").first.click()
    page.wait_for_load_state("domcontentloaded")
    page.wait_for_timeout(5000)
    if captcha_visible(page):
        raise Blocked(["[Avature] human verification appeared — not bypassed"])
    after = (_step_name(page), page.url, tuple(f["name"] for f in _scan(page)))
    if after == before:
        errs = page.evaluate(ERRORS_JS)
        _evidence(page, evid, f"could_not_advance_step{step_no}")
        body = page.inner_text("body")
        if re.search(r"(e-?mail|account|user).{0,60}(already (exists|registered|in use)|is already)", body, re.I):
            raise Blocked(["[Avature] the application email already has a UCLA Health (Avature) account whose password "
                           "is not on file — reset it at the portal's 'Forgot your password?' and store it, then re-run"])
        raise Blocked([f"[Avature] could not advance past '{before[0]}': {errs[:5] or 'no error text shown'}"])


def open_and_fill(page, url, job, pr, app_row, evid, wait_human_seconds=0):
    from .. import Blocked
    target = apply_url(url)
    log: list[dict] = []
    state: dict = {}
    try:
        resp = page.goto(target, wait_until="domcontentloaded", timeout=60000)
        page.wait_for_timeout(3000)
        _dismiss_cookies(page)
        if (resp is not None and resp.status in (403, 404)) or page.title().lower().startswith("error"):
            why = _closed_reason(page, target)
            if why:
                raise Blocked([f"POSTING CLOSED: {why}"])
            raise AvatureError(f"Avature apply page returned an error (HTTP {resp.status if resp else '?'}) "
                               "although the job page still offers 'Apply Now' — retry later")
        if "Already have a profile" in page.inner_text("body") and _sign_in(page, target, pr, log):
            # 12/16: signed in, ApplicationMethods redirects to My Profile; a returning candidate applies through
            # ApplicationConfirmation?jobId=<id> -> "Apply" (HiddenPage?jobId=<id>) -> the wizard
            jid = re.search(r"jobId=(\d+)", target).group(1)
            u = urlparse(target)
            page.goto(f"{u.scheme}://{u.netloc}/careers/ApplicationConfirmation?jobId={jid}", wait_until="domcontentloaded", timeout=60000)
            page.wait_for_timeout(3000)
            _dismiss_cookies(page)
            btn = page.locator("a:has-text('Apply'), button:has-text('Apply')").filter(has_text=re.compile(r"^\s*Apply\s*$"))
            if not btn.count():
                _evidence(page, evid, "returning_no_apply")
                raise Blocked(["[Avature] signed in, but the job offers no external 'Apply' for this account "
                               "(an earlier draft/application may exist) - check My Applications"])
            btn.first.click()
            page.wait_for_load_state("domcontentloaded")
            page.wait_for_timeout(5000)
        if captcha_visible(page):
            if wait_human_seconds:
                page.wait_for_timeout(wait_human_seconds * 1000)
            if captcha_visible(page):
                raise Blocked(["[Avature] human verification (CAPTCHA) shown — not bypassed"])
        if _closed(page):
            raise Blocked(["POSTING CLOSED: Avature says the job is no longer available"])
        if re.search(r"already applied|you have applied", page.inner_text("body"), re.I):
            raise Blocked(["[Avature] the portal says an application to this job already exists — check before re-applying"])
        if not page.locator("form.tpt_wizard").count():
            try:  # the résumé picker is rendered by script after load
                page.wait_for_selector("input[type=file][name=resumeFile]", state="attached", timeout=20000)
            except Exception:
                pass
        if page.locator("input[type=file][name=resumeFile]").count():
            _upload_resume_step(page, app_row, log)
        if not page.locator("form.tpt_wizard").count():
            _evidence(page, evid, "no_form")
            raise Blocked(["[Avature] no application form found after the résumé step (posting closed or sign-in needed?)"])
        for step_no in range(2, 10):
            _dismiss_cookies(page)
            name = _step_name(page)
            _evidence(page, evid, f"step{step_no}")
            try:
                (evid / f"step{step_no}.txt").write_text(page.url + "\n" + name + "\n" + page.inner_text("body")[:8000])
            except Exception:
                pass
            if "/careers/Success" in page.url:
                raise AvatureError("reached the Success page before the Review step (unexpected) - check My Applications")
            if re.search(r"review", name, re.I) or "ApplicationReview" in page.url or (_submit_button(page).count() and not
                                                     page.locator("form.tpt_wizard button[name=save]:visible, form.tpt_wizard button[name=next]:visible").count()):
                if not _submit_button(page).count():
                    raise Blocked([f"[Avature] reached '{name}' but found no Submit button"])
                errs = page.evaluate(ERRORS_JS)
                if errs:
                    raise Blocked([f"[Avature] review page shows errors: {errs[:5]}"])
                log.append({"field": "step", "value": name or "Review & Submit"})
                return log
            blocked = fill_step(page, target, job, pr, app_row, log, state)
            if blocked:
                raise Blocked(blocked)
            log.append({"field": "step", "value": f"{name}: filled"})
            _save_and_continue(page, evid, step_no, log)
            if state.get("new") and not page.locator("input[type=password]:visible").count():
                from ... import credentials
                credentials.set_status(target, "active")
                state["new"] = False
        raise AvatureError("Avature flow did not reach Review & Submit")
    except Exception:
        _evidence(page, evid, "failure")
        try:
            import json
            (evid / "failure_log.json").write_text(json.dumps(log, indent=1, default=str))
        except Exception:
            pass
        raise


def submit(page):
    _submit_button(page).last.click()
    page.wait_for_timeout(8000)


CONFIRM_URL_RX = re.compile(r"/careers/(Success\b|ApplicationComplete|ApplicationSuccess|FinishApplication|"
                            r"ThankYou|Confirmation)", re.I)
CONFIRM_TEXT_RX = re.compile(r"thank(s| you) for (applying|your (application|interest))|your application (has been|was) "
                             r"(successfully )?(sent|received|submitted|completed)|application (successfully )?(submitted|sent|received)|"
                             r"you have (successfully )?applied", re.I)


def is_confirmation(page) -> str | None:
    """Avature success page: a confirmation URL, or confirmation text with the wizard's Submit button gone."""
    try:
        body = page.inner_text("body")[:20000]
    except Exception:
        return None
    if CONFIRM_URL_RX.search(page.url):
        m = CONFIRM_TEXT_RX.search(body)
        return (m.group(0) if m else "Avature confirmation page") + f" | url={page.url}"
    m = CONFIRM_TEXT_RX.search(body)
    if m and not _submit_button(page).count():
        return m.group(0) + f" | url={page.url}"
    return None
