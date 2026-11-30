#!/usr/bin/env python3
"""Tier 1 check for a manufacturer before a first email (capture/PARTNER_VETTING.md).

For a supplier (not a similarly-situated teaming partner) Tier 1 is:
  - SAM.gov exclusions: no ACTIVE exclusion whose name matches the firm (public search, no key).
  - A real published address: the contact email is printed on the firm's own site (recorded
    source URL) and its domain matches the firm's website domain or the source page's domain.
A check that cannot run is UNVERIFIED and blocks the send.
Usage: python3 capture/oem/tier1.py [N]   # checks the top-N ranked rows with an email, writes vetting into manufacturers.json
"""
import csv, json, os, re, sys, time
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "tools"))
import vet_partner as vp  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
SUFFIX = re.compile(r"\b(inc|incorporated|llc|l\.l\.c|corp|corporation|co|company|ltd|limited|lp|llp|the|usa|us|america|group|holdings)\b\.?", re.I)

def norm(s):
    return re.sub(r"[^a-z0-9]", "", SUFFIX.sub("", (s or "").lower()))

def dom(u):
    u = re.sub(r"^https?://", "", (u or "").lower()).split("/")[0]
    return u[4:] if u.startswith("www.") else u

def check(m):
    out = {"date": time.strftime("%Y-%m-%d"), "checks": []}
    name = m["manufacturer"]
    try:
        hits = vp.sam_search("ei", '"%s"' % SUFFIX.sub("", name).strip(" ,.&"), size=25)
        exc = [h.get("title") for h in hits if h.get("_type") == "exclusion" and h.get("isActive")
               and norm(h.get("title")) == norm(name)]
        out["checks"].append({"check": "SAM exclusions (sam.gov public search)", "result": "FLAG" if exc else "CLEAR",
                              "detail": exc or "no active exclusion matching the firm name"})
    except Exception as e:  # noqa: BLE001
        out["checks"].append({"check": "SAM exclusions", "result": "UNVERIFIED", "detail": str(e)[:200]})
    em, src = m.get("contact_email"), m.get("contact_email_source_url")
    if not em or not src:
        out["checks"].append({"check": "published address", "result": "UNVERIFIED", "detail": "no email with a source page"})
    else:
        ed = em.split("@")[-1].lower(); wd = dom(m.get("website")); sd = dom(src)
        ok = ed == wd or ed.endswith("." + wd) or wd.endswith("." + ed) or ed == sd or sd.endswith(ed)
        out["checks"].append({"check": "published address", "result": "CLEAR" if ok else "FLAG",
                              "detail": f"{em} printed at {src}" + ("" if ok else f" — email domain {ed} != site {wd}")})
    rs = [c["result"] for c in out["checks"]]
    out["result"] = "FLAG" if "FLAG" in rs else ("UNVERIFIED" if "UNVERIFIED" in rs else "CLEAR")
    return out

def main(n):
    M = json.load(open(os.path.join(HERE, "manufacturers.json")))
    by = {m["manufacturer"]: m for m in M}
    ranked = list(csv.DictReader(open(os.path.join(HERE, "PRG_Global_Manufacturer_Distributor_Database.csv"))))
    done = 0
    for r in ranked:
        m = by.get(r["Manufacturer"])
        if not m or not m.get("contact_email") or m.get("do_not_contact"):
            continue
        m["tier1"] = check(m); done += 1
        print(f"{r['Profitability rank']:>4} {m['tier1']['result']:10} {m['manufacturer'][:40]:40} {m['contact_email']}")
        time.sleep(0.5)
        if done >= n:
            break
    json.dump(M, open(os.path.join(HERE, "manufacturers.json"), "w"), indent=1)

if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 60)
