#!/usr/bin/env python3
"""Partner team-up flags: which open notices PRG could team on with each partner.

Andrew, 12-16: "create a place on each of our potential partners ... when you
search SAM daily you flag ones that burnbot and PRG can team on ... State and
Local as well. Do that for all the companies we've met so far."

The registry is capture/partners/partners.json (one block per partner, SAM
identity pulled from the SAM entity API). This module:

  * matches any notice against every partner's NAICS / PSC / keywords
    (match_notice), with a one-line reason and the team structure;
  * pulls federal notices from SAM.gov for the partners' codes
    (sweep_sam), so a partner's trade is covered even when it is outside
    PRG's own NAICS list (BurnBot's prescribed burning, Penflex's hose);
  * pulls state/local bids that are reachable keyless (LA County today;
    see SLED_SOURCES for what is and is not covered);
  * writes capture/partners/reports/PARTNER_FIT_<date>.md and .json.

samgov_opportunity_matcher.py imports this module and adds a
"Partner team-ups" section to every run (cloud and Andrew's PC).

Usage:
  python3 capture/partners/partner_fit.py --days 1
  python3 capture/partners/partner_fit.py --days 4 --no-sled
  python3 capture/partners/partner_fit.py --selftest

Rules kept from the rest of the system: nothing here sends email or names a
partner to the Government. A flag is a lead for Andrew, not a commitment.
"""
import argparse
import datetime as dt
import html
import json
import os
import re
import ssl
import sys
import urllib.parse
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
REGISTRY = os.path.join(HERE, "partners.json")
REPORT_DIR = os.path.join(HERE, "reports")

_CA = "/root/.ccr/ca-bundle.crt"
CTX = (ssl.create_default_context(cafile=_CA) if os.path.exists(_CA)
       else ssl.create_default_context())

SAM_SEARCH = "https://api.sam.gov/opportunities/v2/search"

# State and local sources. "live" ones are pulled every run; the others are
# listed in the report so a partial sweep never reads as a complete one.
SLED_SOURCES = [
    ("LA County (LACoBids open solicitations)", "live",
     "https://camisvr.co.la.ca.us/LACoBids/BidLookUp/OpenBidList"),
    ("California state (Cal eProcure)", "not reachable",
     "https://caleprocure.ca.gov/ refuses this environment's network (HTTP 403)."
     " CAL FIRE fuels work posts here; check by hand for BurnBot."),
    ("City/county portals on PlanetBids, OpenGov, Bonfire", "not pulled",
     "JavaScript portals with no keyless API; register per agency."),
]

# SAM set-aside codes -> short label, and which ones PRG can prime.
SETASIDE_LABEL = {
    "SDVOSBC": "SDVOSB set-aside", "SDVOSBS": "SDVOSB sole source",
    "VSA": "VOSB set-aside (VA)", "VSS": "VOSB sole source (VA)",
    "SBA": "Total small business", "SBP": "Partial small business",
    "8A": "8(a)", "8AN": "8(a) sole source", "HZC": "HUBZone", "HZS": "HUBZone sole source",
    "WOSB": "WOSB", "WOSBSS": "WOSB sole source", "EDWOSB": "EDWOSB", "EDWOSBSS": "EDWOSB sole source",
    "IEE": "Indian economic enterprise", "ISBEE": "Indian small business",
}
PRG_CAN_PRIME = {"SDVOSBC", "SDVOSBS", "VSA", "VSS", "SBA", "SBP", ""}
PRG_INELIGIBLE = {"8A", "8AN", "HZC", "HZS", "WOSB", "WOSBSS", "EDWOSB", "EDWOSBSS"}


# --------------------------------------------------------------------------
# Registry
# --------------------------------------------------------------------------

def load_partners(path=REGISTRY):
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)["partners"]


def query_codes(partners):
    """NAICS and PSC codes to pull from SAM so every partner's trade is swept."""
    naics, psc = set(), set()
    for p in partners:
        m = p.get("match", {})
        naics.update(m.get("naics_alone", []))
        naics.update(m.get("naics_with_keyword", []))
        psc.update(m.get("psc_alone", []))
        psc.update(m.get("psc_with_keyword", []))
    return sorted(naics), sorted(psc)


# --------------------------------------------------------------------------
# Matching
# --------------------------------------------------------------------------

def _norm(text):
    return " " + re.sub(r"\s+", " ", str(text or "").lower()) + " "


def _hits(haystack, phrases):
    return [k for k in phrases if k and k.lower() in haystack]


_NSN_TITLE = re.compile(r"^\s*\d{2}--")


def is_nsn_part(n):
    """DLA-style part-numbered buys: '47--HOSE ASSEMBLY,METALLIC', SPE/SPM numbers."""
    num = str(n.get("number") or "").upper()
    return bool(_NSN_TITLE.match(n.get("title") or "")) or num.startswith(("SPE", "SPM"))


def team_play(partner, setaside_code, source="federal", nsn_part=False):
    """One line: who primes, who performs, and the rule that bites."""
    sa = (setaside_code or "").upper()
    if sa == "NONE":
        sa = ""
    name = partner["name"].split(" (")[0]
    supplier = partner.get("status") == "supplier"
    if source != "federal":
        return (f"State/local buy: no federal set-aside rules. PRG bids as a "
                f"CA DVBE/SDVOSB if the agency gives a preference; {name} "
                f"{'supplies product' if supplier else 'performs'}.")
    if sa in PRG_INELIGIBLE:
        return (f"{SETASIDE_LABEL.get(sa, sa)}: PRG cannot prime. Only if "
                f"{name} holds that status and primes with PRG as sub.")
    if supplier:
        nsn = (f" Part-numbered (NSN) buy: only the listed part or an approved "
               f"source qualifies; send the NSN to {name} first." if nsn_part else "")
        if sa in ("", None):
            return f"Unrestricted supply buy: PRG quotes {name} product as dealer.{nsn}"
        return (f"{SETASIDE_LABEL.get(sa, sa)} supply buy: PRG quotes {name} "
                f"product. Nonmanufacturer rule: product must come from a "
                f"small US manufacturer; confirm {name}'s size first.{nsn}")
    both_sdvosb = bool(partner.get("sam_sdvosb"))
    if sa in ("SDVOSBC", "SDVOSBS", "VSA", "VSS"):
        if both_sdvosb:
            return (f"{SETASIDE_LABEL[sa]}: PRG or {name} primes; both SDVOSB "
                    f"(similarly situated), so the sub's share counts toward "
                    f"the 50% limit.")
        return (f"{SETASIDE_LABEL[sa]}: PRG primes, {name} subs. {name} is "
                f"not SDVOSB, so PRG must self-perform at least 50% of "
                f"services cost (W2 crews or similarly situated subs).")
    if sa in ("SBA", "SBP"):
        return (f"{SETASIDE_LABEL[sa]}: PRG or {name} primes (confirm {name} "
                f"is small under the notice NAICS). 50% limit applies to "
                f"the prime unless the sub is also small.")
    return (f"Unrestricted: the larger, more experienced firm primes; the "
            f"other subs. No set-aside advantage for PRG.")


def match_notice(n, partners):
    """Return partner fits for one normalised notice.

    n = {title, description, naics, psc, setaside_code, source, ...}
    A fit needs one of:
      * NAICS or PSC in the partner's *_alone list;
      * a keyword in the TITLE;
      * a keyword in the description AND NAICS/PSC in *_with_keyword.
    Any exclude phrase in title or description vetoes the fit.
    """
    title = _norm(n.get("title"))
    body = _norm(n.get("description"))
    both = title + body
    naics = str(n.get("naics") or "").strip()
    psc = str(n.get("psc") or "").strip().upper()
    fits = []
    for p in partners:
        m = p.get("match", {})
        if _hits(both, m.get("exclude", [])):
            continue
        why = []
        if naics and naics in m.get("naics_alone", []):
            why.append(f"NAICS {naics} is {p['name'].split(' (')[0]}'s trade")
        if psc and psc in m.get("psc_alone", []):
            why.append(f"PSC {psc} is {p['name'].split(' (')[0]}'s product line")
        t_hits = _hits(title, m.get("keywords", []))
        if t_hits:
            why.append("title: " + ", ".join(k.strip() for k in t_hits[:3]))
        code_ok = (naics in m.get("naics_with_keyword", [])
                   or psc in m.get("psc_with_keyword", []))
        if not t_hits and code_ok:
            b_hits = _hits(body, m.get("keywords", []))
            if b_hits:
                why.append(f"{'NAICS ' + naics if naics in m.get('naics_with_keyword', []) else 'PSC ' + psc}"
                           f" + scope: " + ", ".join(k.strip() for k in b_hits[:3]))
        if why:
            fits.append({
                "partner_id": p["id"],
                "partner": p["name"],
                "why": "; ".join(why),
                "team_play": team_play(p, n.get("setaside_code"), n.get("source", "federal"),
                                       nsn_part=is_nsn_part(n)),
            })
    return fits


# --------------------------------------------------------------------------
# SAM.gov (federal)
# --------------------------------------------------------------------------

def _get_json(url, timeout=60):
    req = urllib.request.Request(url, headers={"Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout, context=CTX) as r:
        return json.load(r)


def normalize_sam(opp):
    """SAM v2 opportunity dict -> the fields match_notice and the report use."""
    desc = opp.get("description") or ""
    if isinstance(desc, str) and desc.startswith("http"):
        desc = ""                       # un-hydrated: the body is a URL
    place = opp.get("placeOfPerformance") or {}
    state = ((place.get("state") or {}).get("code") or "") if isinstance(place, dict) else ""
    return {
        "source": "federal",
        "id": opp.get("noticeId") or opp.get("solicitationNumber") or "",
        "number": opp.get("solicitationNumber") or opp.get("noticeId") or "",
        "title": opp.get("title") or "",
        "description": desc,
        "naics": str(opp.get("naicsCode") or ""),
        "psc": str(opp.get("classificationCode") or ""),
        "setaside_code": (opp.get("typeOfSetAside") or "").upper(),
        "setaside": (opp.get("typeOfSetAsideDescription")
                     or SETASIDE_LABEL.get((opp.get("typeOfSetAside") or "").upper(), "")
                     or "None"),
        "type": opp.get("type") or "",
        "agency": (opp.get("fullParentPathName") or opp.get("department") or "").split(".")[0].title(),
        "office": (opp.get("fullParentPathName") or "").split(".")[-1].title(),
        "posted": (opp.get("postedDate") or "")[:10],
        "due": (opp.get("responseDeadLine") or "")[:10],
        "state": state,
        "link": opp.get("uiLink") or "",
        "_desc_url": opp.get("description") if str(opp.get("description") or "").startswith("http") else "",
    }


def sweep_sam(partners, days=1, limit=200, api_key=None, log=sys.stderr):
    """Pull active SAM notices for every partner code posted in the last N days."""
    naics, psc = query_codes(partners)
    today = dt.date.today()
    lo = (today - dt.timedelta(days=days)).strftime("%m/%d/%Y")
    hi = today.strftime("%m/%d/%Y")
    seen, out, failed = set(), [], []
    jobs = [("ncode", c) for c in naics] + [("ccode", c) for c in psc]
    for param, code in jobs:
        q = {param: code, "postedFrom": lo, "postedTo": hi, "limit": limit,
             "offset": 0, "ptype": "o,p,k,r"}
        if api_key:
            q["api_key"] = api_key
        try:
            data = _get_json(SAM_SEARCH + "?" + urllib.parse.urlencode(q))
        except Exception as exc:  # noqa: BLE001
            failed.append(f"{param}={code}")
            log.write(f"  partner sweep: {param} {code} failed: {str(exc)[:120]}\n")
            continue
        rows = data.get("opportunitiesData") or []
        log.write(f"  partner sweep: {param} {code}: {len(rows)}\n")
        for o in rows:
            if (o.get("active") or "Yes") != "Yes":
                continue
            key = o.get("noticeId")
            if key in seen:
                continue
            seen.add(key)
            out.append(o)
    return out, failed


# SAM.gov's public search (the one sam.gov's own site uses) needs no API key
# and does not count against the key's daily quota, so the partner sweep uses
# it first. The keyed API is the fallback for any code the public search fails.
PUBLIC_SEARCH = "https://sam.gov/api/prod/sgs/v1/search/"
PUBLIC_DETAIL = "https://sam.gov/api/prod/opps/v2/opportunities/"
_PUBLIC_FIELD = {"ncode": "naics", "ccode": "psc"}
_PUBLIC_TYPES = {"o", "p", "k", "r"}
_SA_DESC = {"SBA": "Total Small Business Set-Aside (FAR 19.5)",
            "SBP": "Partial Small Business Set-Aside (FAR 19.5)",
            "SDVOSBC": "SDVOSB Set-Aside (FAR 19.14)",
            "SDVOSBS": "SDVOSB Sole Source (FAR 19.14)",
            "VSA": "VOSB Set-Aside (VA)", "VSS": "VOSB Sole Source (VA)"}


def _hal(url, params=None, timeout=40):
    q = ("?" + urllib.parse.urlencode(params)) if params else ""
    req = urllib.request.Request(url + q, headers={"Accept": "application/hal+json",
                                                   "User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=timeout, context=CTX) as r:
        return json.load(r)


def public_to_notice(hit, detail):
    d2 = (detail or {}).get("data2") or {}
    sol = d2.get("solicitation") or {}
    sa = (sol.get("setAside") or "").strip().upper()
    naics = [c for n in (d2.get("naics") or []) for c in (n.get("code") or [])]
    orgs = hit.get("organizationHierarchy") or []
    desc = " ".join(re.sub(r"<[^>]+>", " ", x.get("body") or "")
                    for x in ((detail or {}).get("description") or []))
    nid = hit.get("_id")
    pop = (d2.get("placeOfPerformance") or {})
    return {
        "source": "federal",
        "id": nid or "",
        "number": hit.get("solicitationNumber") or d2.get("solicitationNumber") or nid or "",
        "title": hit.get("title") or d2.get("title") or "",
        "description": desc[:20000],
        "naics": naics[0] if naics else "",
        "psc": d2.get("classificationCode") or "",
        "setaside_code": sa,
        "setaside": _SA_DESC.get(sa) or SETASIDE_LABEL.get(sa) or ("None" if not sa else sa),
        "type": (hit.get("type") or {}).get("value") or "",
        "agency": ((orgs[0].get("name") if orgs else "") or "").title(),
        "office": ((orgs[-1].get("name") if orgs else "") or "").title(),
        "posted": (hit.get("publishDate") or "")[:10],
        "due": ((sol.get("deadlines") or {}).get("response")
                or hit.get("responseDate") or "")[:10],
        "state": ((pop.get("state") or {}).get("code") or "") if isinstance(pop, dict) else "",
        "link": f"https://sam.gov/opp/{nid}/view" if nid else "",
    }


def sweep_public(partners, days=1, log=sys.stderr, max_pages=20):
    """Keyless SAM sweep of every partner code. Returns (notices, failed codes)."""
    import concurrent.futures as cf
    naics, psc = query_codes(partners)
    lo = (dt.date.today() - dt.timedelta(days=days)).isoformat()
    hits, seen, failed = [], set(), []
    for param, code in [("ncode", c) for c in naics] + [("ccode", c) for c in psc]:
        n_code, page = 0, 0
        try:
            while page < max_pages:
                data = _hal(PUBLIC_SEARCH, {"index": "opp", "mode": "search",
                                            "is_active": "true", "sort": "-modifiedDate",
                                            "page": page, "size": 100,
                                            _PUBLIC_FIELD[param]: code})
                batch = (data.get("_embedded") or {}).get("results") or []
                stop = not batch
                for h in batch:
                    if (h.get("modifiedDate") or "")[:10] < lo:
                        stop = True
                        break
                    if (h.get("_type") == "opportunity"
                            and (h.get("publishDate") or "")[:10] >= lo
                            and (h.get("type") or {}).get("code") in _PUBLIC_TYPES
                            and h.get("_id") not in seen):
                        seen.add(h["_id"])
                        hits.append(h)
                        n_code += 1
                page += 1
                if stop or page >= ((data.get("page") or {}).get("totalPages") or 0):
                    break
        except Exception as exc:  # noqa: BLE001
            failed.append(f"{param}={code}")
            log.write(f"  partner sweep (public): {param} {code} failed: {str(exc)[:100]}\n")
            continue
        log.write(f"  partner sweep (public): {param} {code}: {n_code}\n")

    def _one(h):
        try:
            return public_to_notice(h, _hal(PUBLIC_DETAIL + h["_id"]))
        except Exception:  # noqa: BLE001  keep the notice, matched on its title
            return public_to_notice(h, None)

    with cf.ThreadPoolExecutor(max_workers=8) as ex:
        notices = list(ex.map(_one, hits))
    return notices, failed


def hydrate(notices, api_key=None, cap=150):
    """Fetch description text for notices that need it to decide a fit."""
    n = 0
    for x in notices:
        url = x.get("_desc_url")
        if not url or x.get("description") or n >= cap:
            continue
        sep = "&" if "?" in url else "?"
        full = url + (f"{sep}api_key={api_key}" if api_key else "")
        try:
            d = _get_json(full, timeout=40)
            x["description"] = re.sub(r"<[^>]+>", " ", d.get("description") or "")
        except Exception:  # noqa: BLE001
            pass
        n += 1
    return n


# --------------------------------------------------------------------------
# State and local
# --------------------------------------------------------------------------

LACO_URL = ("https://camisvr.co.la.ca.us/LACoBids/BidLookUp/OpenBidList?page=1"
            "&TextSearch=%7C%7C%7C&FieldSort=BidTitle&DirectionSort=Asc&PageSize=500")


def _txt(fragment):
    return html.unescape(re.sub(r"<[^>]+>", " ", fragment)).strip()


def parse_lacounty(page):
    rows = []
    body = page.split('id="searchTbl1"', 1)[-1]
    for tr in re.findall(r"<tr>(.*?)</tr>", body, flags=re.S):
        tds = re.findall(r"<td[^>]*>(.*?)</td>", tr, flags=re.S)
        if len(tds) < 5:
            continue
        num = _txt(re.sub(r"<span.*", "", tds[0], flags=re.S))
        title_m = re.search(r'id="LabelTitle\d+"[^>]*>(.*?)</label>', tds[1], flags=re.S)
        comm_m = re.search(r'id="LabelComm\d+"[^>]*>(.*?)</label>', tds[1], flags=re.S)
        title = _txt(title_m.group(1)) if title_m else _txt(tds[1])[:200]
        comm = _txt(comm_m.group(1)).replace("Commodity:", "").strip() if comm_m else ""
        due = _txt(tds[-1])
        if not num:
            continue
        rows.append({
            "source": "state_local",
            "id": "LACO-" + num,
            "number": num,
            "title": title,
            "description": comm,
            "naics": "", "psc": "",
            "setaside_code": "",
            "setaside": "LA County (local preference rules)",
            "type": _txt(tds[2]),
            "agency": "Los Angeles County",
            "office": _txt(tds[3]),
            "posted": "",
            "due": due,
            "state": "CA",
            "link": ("https://camisvr.co.la.ca.us/LACoBids/BidLookUp/OpenBidList?TextSearch="
                     + urllib.parse.quote(num)),
        })
    return rows


def sweep_lacounty(log=sys.stderr):
    try:
        req = urllib.request.Request(LACO_URL, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=90, context=CTX) as r:
            page = r.read().decode("utf-8", "replace")
    except Exception as exc:  # noqa: BLE001
        log.write(f"  LA County: FAILED ({str(exc)[:120]})\n")
        return None
    rows = parse_lacounty(page)
    log.write(f"  LA County: {len(rows)} open bid(s)\n")
    return rows


# --------------------------------------------------------------------------
# Run + report
# --------------------------------------------------------------------------

def _due_date(n):
    """Response date as a date, or None. SAM gives ISO; LA County gives M/D/Y."""
    raw = (n.get("due") or "").strip()
    for fmt, cut in (("%Y-%m-%d", 10), ("%m/%d/%Y", 10)):
        try:
            return dt.datetime.strptime(raw.split(" ")[0][:cut], fmt).date()
        except ValueError:
            continue
    return None


def deadline_status(n, today=None):
    """'' when fine; a short flag when the deadline is close; None when passed."""
    today = today or dt.date.today()
    d = _due_date(n)
    if d is None:
        return ""
    days = (d - today).days
    if days < 0:
        return None
    if days == 0:
        return "⏳ due today"
    pre_rfp = str(n.get("type") or "").lower().startswith(("sources", "presol", "special"))
    if days < 7 and not pre_rfp:
        return f"⏳ {days}d left (under the 7-day bid floor)"
    return ""


def dedupe(notices):
    """One row per solicitation number: keep the most recently posted version."""
    best = {}
    for n in notices:
        key = (n.get("source"), (n.get("number") or n.get("id") or "").upper())
        cur = best.get(key)
        if cur is None or (n.get("posted") or "") >= (cur.get("posted") or ""):
            best[key] = n
    return list(best.values())


def find_fits(notices, partners, today=None):
    """[(notice, [fits])] for every open notice with at least one partner fit."""
    out = []
    for n in dedupe(notices):
        kind = str(n.get("type") or "").lower()
        if kind.startswith(("award", "justification", "sale of surplus", "intent to bundle")):
            continue                    # nothing left to bid
        if "intent to sole source" in _norm(n.get("title")) or \
                "sole source award to" in _norm(n.get("title")):
            continue                    # a named firm already has it
        status = deadline_status(n, today)
        if status is None:              # deadline passed
            continue
        f = match_notice(n, partners)
        if f:
            n["status"] = status
            out.append((n, f))
    return out


def by_partner(found, partners):
    groups = {p["id"]: [] for p in partners}
    for n, fits in found:
        for f in fits:
            groups[f["partner_id"]].append((n, f))
    return groups


def source_line(p):
    """One line saying where a partner's match rules come from."""
    cs = p.get("capability_source") or {}
    if cs.get("type") == "capability_statement":
        return f"Matched against their capability statement ({cs.get('doc')}, received {cs.get('received')})."
    if cs.get("type") == "supplier_catalog":
        return f"Matched against their product line ({cs.get('doc')})."
    return "⚠ No capability statement on file: matched on SAM codes and our emails only. Ask them for one."


def render_markdown(found, partners, meta):
    groups = by_partner(found, partners)
    L = [f"# Partner team-ups: {meta['date']}", ""]
    L.append(f"Federal: SAM.gov notices posted in the last {meta['days']} day(s) "
             f"under the partners' codes ({meta['sam_count']} pulled"
             + (f"; {len(meta['sam_failed'])} code(s) FAILED: {', '.join(meta['sam_failed'])}"
                if meta.get("sam_failed") else "") + ").")
    L.append("State and local: " + "; ".join(
        f"{name} ({status})" for name, status, _ in SLED_SOURCES) + ".")
    if meta.get("sled_failed"):
        L.append("**LA County pull FAILED this run; state/local is not covered.**")
    L.append("")
    L.append("A flag is a lead to talk through with the partner. Nothing is sent and "
             "no partner is named to an agency without Andrew.")
    L.append("")
    total = sum(len(v) for v in groups.values())
    L.append(f"**{total} flag(s) across {sum(1 for v in groups.values() if v)} partner(s).**")
    L.append("")
    for p in partners:
        rows = groups[p["id"]]
        L.append(f"## {p['name']} ({len(rows)})")
        L.append(f"_{p.get('what_they_do', '')}_  ")
        L.append(f"Contact: {p.get('contact', '')}. {p.get('relationship', '')}  ")
        L.append(source_line(p))
        L.append("")
        if not rows:
            L.append("No matching notice this run.")
            L.append("")
            continue
        L.append("| Notice | Buyer | Set-aside | Due | Why it fits | Team play |")
        L.append("|---|---|---|---|---|---|")
        for n, f in sorted(rows, key=lambda x: _due_date(x[0]) or dt.date.max):
            title = n["title"].replace("|", "/")[:90]
            link = f"[{n['number']}]({n['link']})" if n.get("link") else n["number"]
            due = (n.get("due") or "n/a") + (f" {n['status']}" if n.get("status") else "")
            L.append(f"| {link} {title} | {n['agency']} | {n['setaside']} | "
                     f"{due} | {f['why']} | {f['team_play']} |")
        L.append("")
    return "\n".join(L) + "\n"


SHEET_COLS = [("Partner", "partner"), ("Notice #", "number"), ("Title", "title"),
              ("Buyer", "agency"), ("Set-aside", "setaside"), ("Due", "due"),
              ("Deadline flag", "status"), ("Why it fits", "why"),
              ("Team play", "team_play"), ("Source", "source"), ("Link", "link")]


def sheet_rows(found):
    """Flat rows (one per partner per notice) for the matcher's Excel tab."""
    rows = []
    for n, fits in found:
        for f in fits:
            rows.append({"partner": f["partner"], "number": n.get("number"),
                         "title": n.get("title"), "agency": n.get("agency"),
                         "setaside": n.get("setaside"), "due": n.get("due"),
                         "status": n.get("status", ""), "why": f["why"],
                         "team_play": f["team_play"],
                         "source": "SAM.gov" if n.get("source") == "federal" else "LA County",
                         "link": n.get("link")})
    rows.sort(key=lambda r: (r["partner"], r["due"] or "9999"))
    return rows


def render_html(found, partners, meta, esc=html.escape):
    """The 'Partner team-ups' section for the matcher's executive HTML report."""
    groups = by_partner(found, partners)
    total = sum(len(v) for v in groups.values())
    p = ['<section><h2>🤝 Partner Team-Ups: open notices PRG can team on</h2>']
    cover = ("SAM.gov notices in this run plus a pull of every partner's own "
             "codes; LA County open bids" + (" (pull FAILED this run)" if meta.get("sled_failed") else "")
             + ". Not covered: Cal eProcure (blocked) and PlanetBids/OpenGov/Bonfire portals.")
    p.append(f'<p class="muted" style="font-size:13px;margin:0 0 12px">'
             f'<b>{total} flag(s)</b> across {sum(1 for v in groups.values() if v)} of '
             f'{len(partners)} partners. {esc(cover)} A flag is a lead to raise with '
             f'the partner; nothing is sent and no partner is named to an agency '
             f'without Andrew.</p>')
    for prt in partners:
        rows = groups[prt["id"]]
        if not rows:
            continue
        p.append(f'<h3 style="margin:16px 0 4px">{esc(prt["name"])} ({len(rows)})</h3>'
                 f'<p class="muted" style="font-size:12px;margin:0 0 6px">'
                 f'{esc(prt.get("what_they_do", ""))} Contact: {esc(prt.get("contact", ""))}.<br>'
                 f'<i>{esc(source_line(prt))}</i></p>')
        p.append('<div class="scroll"><table><thead><tr><th>Notice</th><th>Buyer</th>'
                 '<th>Set-aside</th><th>Due</th><th>Why it fits</th><th>Team play</th>'
                 '</tr></thead><tbody>')
        for n, f in sorted(rows, key=lambda x: _due_date(x[0]) or dt.date.max):
            link = esc(n.get("link") or "")
            num = esc(n.get("number") or "")
            title = esc((n.get("title") or "")[:110])
            cell = f'<a href="{link}" target="_blank" rel="noopener">{num}</a> {title}' if link else f"{num} {title}"
            due = esc(n.get("due") or "n/a") + (f" <b>{esc(n['status'])}</b>" if n.get("status") else "")
            p.append(f"<tr><td>{cell}</td><td>{esc(n.get('agency') or '')}</td>"
                     f"<td>{esc(n.get('setaside') or '')}</td><td>{due}</td>"
                     f"<td>{esc(f['why'])}</td><td>{esc(f['team_play'])}</td></tr>")
        p.append('</tbody></table></div>')
    quiet = [prt["name"] for prt in partners if not groups[prt["id"]]]
    if quiet:
        p.append(f'<p class="muted" style="font-size:12px">No match this run: {esc(", ".join(quiet))}.</p>')
    p.append('</section>')
    return "".join(p)


def run(days=1, sled=True, api_key=None, write=True, log=sys.stderr):
    partners = load_partners()
    notices, failed = sweep_public(partners, days=days, log=log)
    pulled = len(notices)
    if failed:
        # Retry only the failed codes on the keyed API (counts against quota).
        retry = [dict(p, match={k: [c for c in v if f"ncode={c}" in failed or f"ccode={c}" in failed]
                                if isinstance(v, list) and k != "keywords" and k != "exclude" else v
                                for k, v in p.get("match", {}).items()}) for p in partners]
        raw, failed = sweep_sam(retry, days=days, api_key=api_key, log=log)
        extra = [normalize_sam(o) for o in raw]
        hydrate(extra, api_key=api_key)
        notices += extra
        pulled += len(extra)
    sled_rows = None
    if sled:
        sled_rows = sweep_lacounty(log=log)
        if sled_rows:
            notices += sled_rows
    found = find_fits(notices, partners)
    meta = {"date": dt.date.today().isoformat(), "days": days,
            "sam_count": pulled, "sam_failed": failed,
            "sled_failed": sled and sled_rows is None}
    md = render_markdown(found, partners, meta)
    paths = []
    if write:
        os.makedirs(REPORT_DIR, exist_ok=True)
        stem = os.path.join(REPORT_DIR, f"PARTNER_FIT_{meta['date']}")
        with open(stem + ".md", "w", encoding="utf-8") as fh:
            fh.write(md)
        with open(stem + ".json", "w", encoding="utf-8") as fh:
            json.dump({"meta": meta, "flags": [
                {"notice": {k: v for k, v in n.items() if not k.startswith("_") and k != "description"},
                 "fits": f} for n, f in found]}, fh, indent=1)
        paths = [stem + ".md", stem + ".json"]
    return found, meta, md, paths


# --------------------------------------------------------------------------
# Self-test (offline)
# --------------------------------------------------------------------------

AGENCY_WORDS = ("defense health agency", "military health system", "veterans affairs",
                "veterans health", "national institutes of health", "department of")


def selftest():
    partners = load_partners()
    ids = {p["id"] for p in partners}
    assert len(ids) == len(partners), "duplicate partner id"
    for p in partners:
        if p.get("sam_registered") is False:
            # Not in SAM (fine for a sub or supplier); prime-side needs it before first-tier reporting.
            assert p.get("uei") is None, p["id"] + ": sam_registered false but UEI set"
        else:
            assert p.get("uei") and len(p["uei"]) == 12, p["id"] + ": UEI missing"
        assert p.get("match", {}).get("keywords"), p["id"] + ": no keywords"
        assert (p.get("capability_source") or {}).get("type") in (
            "capability_statement", "supplier_catalog", "none"), p["id"] + ": no capability_source"
        # A keyword must name work the partner does, never a buyer: an agency
        # name in a notice says who is buying, not whether the partner fits.
        for k in p["match"]["keywords"]:
            assert not any(a in k for a in AGENCY_WORDS), f"{p['id']}: agency keyword {k!r}"

    def fits(**kw):
        n = {"title": "", "description": "", "naics": "", "psc": "",
             "setaside_code": "", "source": "federal"}
        n.update(kw)
        return {f["partner_id"]: f for f in match_notice(n, partners)}

    f = fits(title="Prescribed burn and hazardous fuels reduction, Los Padres NF",
             naics="115310", setaside_code="SBA")
    assert "burnbot" in f, "BurnBot should match a prescribed burn"
    assert "Total small business" in f["burnbot"]["team_play"]
    f = fits(title="Fire alarm inspection", naics="561730", description="vegetation management")
    assert "burnbot" not in f, "exclude list must veto fire alarms"
    f = fits(title="Corrugated metal hose assemblies", psc="4720", setaside_code="SDVOSBC")
    assert "penflex" in f and "Nonmanufacturer" in f["penflex"]["team_play"]
    f = fits(title="Hydraulic lift table, 4000 lb", psc="3920")
    assert "vestil" in f
    f = fits(title="Revenue cycle management support", naics="541611", setaside_code="SDVOSBC")
    assert "forrey" in f and "similarly situated" in f["forrey"]["team_play"]
    f = fits(title="Administrative support", naics="541611",
             description="general office support only")
    assert not f, "a broad NAICS alone must not flag anyone: %s" % list(f)
    f = fits(title="Clinical research coordinator support, WRNMMC", naics="541715")
    assert "microhealth" in f
    f = fits(title="NIDA Animal Care and Research Support Contract", naics="541715",
             description="research support services for the animal care program")
    assert "microhealth" not in f, "animal care is not MicroHealth's work"
    f = fits(title="Extremity Trauma Center of Excellence RFI", naics="541715",
             description="Defense Health Agency military health system requirement")
    assert "microhealth" not in f, "a DHA buyer alone is not a capability fit"
    f = fits(title="Digital twins for highway automation", naics="541715",
             description="interoperability of sensor systems")
    assert "microhealth" not in f, "generic interoperability is not health IT"
    f = fits(title="Modernized public health data services", psc="R499")
    assert "microhealth" in f
    f = fits(title="Joint Commission accreditation readiness", naics="541611")
    assert "osborne" not in f, "accreditation is not in Osborne's capability statement"
    f = fits(title="Program evaluation support", naics="541611")
    assert "osborne" in f
    f = fits(title="Purchased care referral management", naics="541611")
    assert "forrey" in f
    f = fits(title="Lean Six Sigma training", naics="611430", setaside_code="8A")
    assert "symmetric" in f and "cannot prime" in f["symmetric"]["team_play"]
    f = fits(title="Emergency management program advisory", naics="541618")
    assert "eastquarry" in f
    f = fits(title="IT disaster recovery services", naics="541618",
             description="backup and disaster recovery")
    assert "eastquarry" not in f
    f = fits(title="47--HOSE ASSEMBLY,NONMETAL", psc="4720")
    assert "penflex" not in f, "Penflex makes metal hose, not rubber"
    f = fits(title="47--HOSE ASSEMBLY,METALLIC", psc="4720")
    assert "penflex" in f
    f = fits(title="Lift truck (forklift)", psc="3930")
    assert "vestil" not in f, "Vestil makes no forklifts"
    f = fits(title="Tree planting", naics="115310")
    assert "burnbot" not in f, "115310 alone is too broad for BurnBot"
    f = fits(title="CyberArk software disaster recovery", naics="541618")
    assert "eastquarry" not in f
    f = fits(title="Steel bollards", psc="3990", setaside_code="NONE")
    assert "vestil" in f and f["vestil"]["team_play"].startswith("Unrestricted")
    day = dt.date(2026, 12, 16)
    base = {"source": "federal", "title": "Prescribed fire support", "naics": "115310",
            "description": "", "psc": "", "setaside_code": "SBA",
            "type": "Combined Synopsis/Solicitation"}
    old = dict(base, number="A1", due="2026-12-10", posted="2026-12-01")
    soon = dict(base, number="A2", due="2026-12-19", posted="2026-12-01")
    ss = dict(base, number="A3", due="2026-12-19", posted="2026-12-01", type="Sources Sought")
    v1 = dict(base, number="A4", due="2027-01-20", posted="2026-12-01", title="v1 prescribed burn")
    v2 = dict(base, number="A4", due="2027-01-20", posted="2026-12-12", title="v2 prescribed burn")
    got = {n["number"]: n for n, _ in find_fits([old, soon, ss, v1, v2], partners, today=day)}
    assert "A1" not in got, "expired notices must drop"
    assert got["A2"]["status"].startswith("⏳ 3d"), got["A2"]["status"]
    assert got["A3"]["status"] == "", "sources sought is exempt from the 7-day floor"
    assert got["A4"]["title"].startswith("v2"), "keep the latest amendment"
    sample = ('<tbody id="searchTbl1"><tr><td><a href="x">RFB-1</a></td><td>'
              '<label class="h" name="BidTitleEllipsis" id="LabelTitle1">Brush clearing and '
              'fuel reduction</label><label class="h" name="CommDescEllipsis" id="LabelComm1">'
              '<span>Commodity:</span>&nbsp;LANDSCAPING</label></td><td>Service</td>'
              '<td>Fire</td><td>12/30/2026 2:00 PM</td></tr></tbody>')
    rows = parse_lacounty(sample)
    assert rows and rows[0]["number"] == "RFB-1" and rows[0]["office"] == "Fire", rows
    found = find_fits(rows, partners)
    assert found and found[0][1][0]["partner_id"] == "burnbot"
    assert "State/local" in found[0][1][0]["team_play"]
    md = render_markdown(found, partners, {"date": "2026-12-16", "days": 1,
                                           "sam_count": 0, "sam_failed": []})
    assert "## BurnBot (1)" in md
    print(f"partner_fit selftest: OK ({len(partners)} partners)")
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--days", type=int, default=1)
    ap.add_argument("--no-sled", action="store_true", help="skip state/local pulls")
    ap.add_argument("--no-write", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args(argv)
    if a.selftest:
        return selftest()
    key = os.environ.get("SAM_API_KEY") or None
    found, meta, md, paths = run(days=a.days, sled=not a.no_sled, api_key=key,
                                 write=not a.no_write)
    sys.stdout.write(md)
    for p in paths:
        sys.stderr.write(f"wrote {p}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
