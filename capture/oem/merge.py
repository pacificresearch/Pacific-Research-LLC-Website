#!/usr/bin/env python3
"""Merge research slices into manufacturers.json, deduped by web domain. Existing records keep
their outreach/vetting fields; research fields are refreshed. Usage: merge.py slice.json [...]"""
import json, os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__))
P = os.path.join(HERE, "manufacturers.json")
KEEP = ("do_not_contact", "outreach_hold", "tier1", "active_opps", "next_action")
# Holds set by research findings (recorded with the reason; reviewed by a person before lifting)
HOLDS = {
  "skytron": "has an exclusive SDVOSB federal partner (Maness Veteran Medical) — closed to PRG",
  "hillyard": "confirmed AbilityOne partner (co-brands SKILCRAFT) — mandatory-source overlap",
  "matthews": "competitor: holds VA cemetery bronze marker work; large (~4,700 staff)",
  "protective packaging": "veteran-owned GSA holder — competitor/teaming candidate, not a supplier",
  "ge healthcare": "Trillamed is GE's sole authorized SDVOSB distributor (GE letter cited in VA notices)",
  "arjo": "exclusive SDVOSB agreements with Alliant and Veteran Healthcare Supply Solutions (2019)",
  "vocera": "single SDVOSB distributor per vehicle (GMP on GSA, Alvarez on SEWP)",
  "welch allyn": "Janz named sole federal distributor (2021)",
  "mindray": "Alliant named government distributor; products China-made (TAA/BAA risk)",
  "olympus": "3-year federal distribution deal with First Nation Group signed May 2026",
  "rauland": "dealers hold exclusive territories",
}
def dom(u):
    u = re.sub(r"^https?://", "", (u or "").lower()).split("/")[0]
    return u[4:] if u.startswith("www.") else u
def key(m):
    # domain + first word of the name: parent domains host several brands (stryker.com hosts Vocera,
    # baxter.com hosts Hill-Rom, Liko, Welch Allyn), and those are separate partnerships.
    w = re.sub(r"[^a-z0-9 ]", " ", m["manufacturer"].lower()).split()
    return (dom(m.get("website")) or "") + "|" + (w[0] if w else "")

def main(files):
    M = json.load(open(P)) if os.path.exists(P) else []
    by = {key(m): m for m in M}
    added = 0
    for f in files:
        tag = os.path.basename(f).split(".")[0]
        for r in json.load(open(f)):
            k = key(r)
            if not k:
                continue
            old = by.get(k)
            if old:
                for x in KEEP:
                    if x in old: r[x] = old[x]
                r["psc_codes"] = list(dict.fromkeys((old.get("psc_codes") or []) + (r.get("psc_codes") or [])))
                r["slice"] = old.get("slice", tag)
            else:
                added += 1; r["slice"] = tag
            for hk, why in HOLDS.items():
                if hk in r["manufacturer"].lower():
                    r["outreach_hold"] = why
            # Standing corrections (survive re-merges)
            if (r.get("contact_email") or "").lower().endswith("@testmart.com"):
                r["contact_email"] = None; r["contact_email_source_url"] = None
                r["notes"] = (r.get("notes") or "") + " | Email removed 11/30: the testmart.com address belongs to reseller TestMart, not the maker."
            if "umf medical" in r["manufacturer"].lower():
                r["notes"] = (r.get("notes") or "") + " | Already lists an SDVOSB partner (Altamira, Ltd.) — ask whether it takes a second."
            by[k] = r
    out = sorted(by.values(), key=lambda m: m["manufacturer"].lower())
    json.dump(out, open(P, "w"), indent=1, ensure_ascii=False)
    print(f"{len(out)} manufacturers ({added} new)")
if __name__ == "__main__":
    main(sys.argv[1:])
