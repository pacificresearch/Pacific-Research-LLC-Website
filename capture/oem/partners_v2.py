#!/usr/bin/env python3
"""All-industry partner database (Andrew, 2026-12-05).

Merges the federal-supply manufacturer list (manufacturers.json + the scored CSV) with the
all-industry research batches (research/*.json), dedupes by web domain, scores with Andrew's
12-05 weights, and writes PARTNERS.csv / PARTNERS.json / PARTNERS.xlsx.

Weights: gross profit 25, demand 20, low capital 15, direct fulfillment/scalability 15,
approval probability 10, differentiation incl. SDVOSB 10, recurring 5.

Nothing is invented. A sub-score with no evidence is scored neutral (50, or 40 for profit and
demand) and the row says which sub-scores were UNEVIDENCED.
"""
import csv, glob, json, math, os, re, urllib.parse

HERE = os.path.dirname(os.path.abspath(__file__))
W = dict(profit=25, demand=20, capital=15, fulfil=15, approval=10, diff=10, recur=5)

FIELDS = ["rank", "score", "company", "industry", "products", "partnership_type", "website",
          "application_url", "contact_name", "contact_title", "contact_email", "contact_phone",
          "contact_source_url", "government_sales", "wholesale_pricing", "minimum_opening_order",
          "annual_purchase_requirement", "drop_ship", "inventory_required", "credit_terms",
          "authorization_letter", "country_of_manufacture", "size", "demand_evidence",
          "est_gross_profit_yr", "compliance", "recurring", "application_status", "next_action",
          "follow_up", "do_not_contact", "unevidenced", "subscores", "source_batch", "sources"]


def dom(u):
    u = (u or "").strip()
    if not u:
        return ""
    if "://" not in u:
        u = "https://" + u
    d = urllib.parse.urlparse(u).netloc.lower()
    return d[4:] if d.startswith("www.") else d


def unk(v):
    v = (v or "").strip() if isinstance(v, str) else v
    return (not v) or (isinstance(v, str) and v.upper().startswith("UNKNOWN"))


def yes(v):
    return isinstance(v, str) and v.strip().lower().startswith("yes")


def no(v):
    return isinstance(v, str) and v.strip().lower().startswith("no")


def money(v):
    try:
        return float(re.sub(r"[^0-9.]", "", str(v)) or "nan")
    except ValueError:
        return float("nan")


def load_existing():
    """Federal-supply lane: manufacturers.json joined to the scored CSV by name."""
    csvrows = {r["Manufacturer"]: r for r in
               csv.DictReader(open(os.path.join(HERE, "PRG_Global_Manufacturer_Distributor_Database.csv")))}
    sent = {}
    for s in json.load(open(os.path.join(HERE, "outreach.json"))):
        sent[s.get("manufacturer")] = s
    out = []
    for m in json.load(open(os.path.join(HERE, "manufacturers.json"))):
        c = csvrows.get(m["manufacturer"], {})
        s = sent.get(m["manufacturer"], {})
        gp = money(c.get("Est. gross profit"))
        sd = money(c.get("SDVOSB set-aside $/yr (primary PSC, FY24-25 avg)"))
        basis = c.get("Revenue basis (evidence)", "")
        out.append(dict(
            company=m["manufacturer"], industry=m.get("industry", ""),
            products=m.get("product_categories", ""),
            partnership_type="dealer/distributor program" if m.get("dealer_program") else "UNKNOWN",
            website=m.get("website", ""), application_url=m.get("partner_url") or "UNKNOWN",
            contact_name=m.get("contact_name", ""), contact_title=m.get("contact_title", ""),
            contact_email=m.get("contact_email", ""), contact_phone=m.get("phone", ""),
            contact_source_url=m.get("contact_email_source_url", ""),
            government_sales=m.get("federal_presence") or "UNKNOWN",
            wholesale_pricing=c.get("Wholesale pricing", "UNKNOWN"),
            minimum_opening_order="UNKNOWN", annual_purchase_requirement="UNKNOWN",
            drop_ship="yes" if "drop" in (m.get("gov_pricing_or_dropship") or "").lower() else "UNKNOWN",
            inventory_required="UNKNOWN", credit_terms=c.get("Payment terms", "UNKNOWN"),
            authorization_letter=c.get("Manufacturer authorization availability", "UNKNOWN"),
            country_of_manufacture=m.get("us_made") or "UNKNOWN", size=m.get("size_signal", ""),
            demand_evidence=(f"USAspending FY24-25: primary PSC SDVOSB set-aside ${sd:,.0f}/yr; {basis}"
                             if not math.isnan(sd) else "UNKNOWN"),
            est_gross_profit_yr=(round(gp) if not math.isnan(gp) else ""),
            compliance=c.get("Regulatory requirements", ""),
            recurring="yes" if re.search(r"consum|dispos|supplies|kit|dressing|glove|wipe|filter|battery|chemical",
                                         (m.get("product_categories") or "").lower()) else "no",
            application_status=("Contacted " + s["date"] if s else c.get("Partnership status", "Not contacted")) +
                               ((" | " + s["status"]) if s and s.get("status") != "Contacted" else ""),
            next_action=s.get("next_action", "") if s else "",
            follow_up=s.get("follow_up", "") if s else "",
            do_not_contact=c.get("Do not contact", ""),
            _gp=gp, _sd=sd, _evidenced="UNEVIDENCED" not in basis,
            source_batch="federal-supply lane 11-30",
            sources=m.get("sources") if isinstance(m.get("sources"), str) else " | ".join(m.get("sources") or []),
        ))
    return out


def drafts():
    """Rows waiting in Outlook Drafts (outreach/DAY_*.json with status DRAFT...)."""
    out = {}
    for f in sorted(glob.glob(os.path.join(HERE, "outreach", "DAY_*.json"))):
        for e in json.load(open(f)):
            if str(e.get("status", "")).startswith("DRAFT"):
                out[(e.get("manufacturer") or "").lower()] = e
    return out


def load_research():
    out = []
    for f in sorted(glob.glob(os.path.join(HERE, "research", "*.json"))):
        for r in json.load(open(f)):
            r = dict(r)
            r["contact_phone"] = r.get("contact_phone", "")
            r["source_batch"] = os.path.basename(f)
            r["sources"] = " | ".join(r.get("sources") or []) if isinstance(r.get("sources"), list) else r.get("sources", "")
            r["demand_evidence"] = r.get("demand_evidence", "UNKNOWN (no award data pulled yet)")
            r["est_gross_profit_yr"] = ""
            r["application_status"] = "Not contacted"
            r["_gp"] = float("nan"); r["_sd"] = float("nan"); r["_evidenced"] = False
            out.append(r)
    return out


def score(r):
    sub, unev = {}, []
    # profit 25: log scale, $1K -> 0, $1M -> 100
    if not math.isnan(r["_gp"]) and r["_gp"] > 0:
        sub["profit"] = max(0, min(100, (math.log10(r["_gp"]) - 3) / 3 * 100))
        if not r["_evidenced"]:
            sub["profit"] *= 0.6
    else:
        sub["profit"] = 40; unev.append("profit")
    # demand 20
    if not math.isnan(r["_sd"]) and r["_sd"] > 0:
        sub["demand"] = max(0, min(100, (math.log10(r["_sd"]) - 5) / 3.5 * 100))
    else:
        sub["demand"] = 40; unev.append("demand")
    # low capital 15
    c = 50
    if no(r.get("inventory_required")): c += 25
    if yes(r.get("inventory_required")): c -= 30
    mo = (r.get("minimum_opening_order") or "").lower()
    if re.search(r"\bno(ne)?\b|no minimum", mo): c += 15
    elif re.search(r"\$\s?\d", mo): c -= 15
    if re.search(r"\$\s?\d|minimum", (r.get("annual_purchase_requirement") or "").lower()) and \
            not re.search(r"no minimum|none", (r.get("annual_purchase_requirement") or "").lower()):
        c -= 15
    if unk(r.get("inventory_required")) and unk(r.get("minimum_opening_order")):
        unev.append("capital")
    sub["capital"] = max(0, min(100, c))
    # fulfilment 15
    ds = r.get("drop_ship", "")
    sub["fulfil"] = 90 if yes(ds) else 20 if no(ds) else 50
    if unk(ds): unev.append("fulfilment")
    # approval 10
    a = 30
    if not unk(r.get("application_url")): a += 30
    if r.get("contact_email") and "@" in r["contact_email"]: a += 15
    if r.get("contact_name"): a += 5
    if re.search(r"small|midsize|mid-size", (r.get("size") or "").lower()): a += 15
    if re.search(r"large", (r.get("size") or "").lower()): a -= 10
    sub["approval"] = max(0, min(100, a))
    # differentiation 10: small US maker is NMR-compliant on set-asides; a gov channel helps
    d = 40
    if re.search(r"\b(usa|u\.s\.|united states|yes)\b", (r.get("country_of_manufacture") or "").lower()): d += 25
    if re.search(r"small", (r.get("size") or "").lower()): d += 20
    if not unk(r.get("government_sales")): d += 15
    sub["diff"] = max(0, min(100, d))
    sub["recur"] = 85 if yes(r.get("recurring")) else 40
    total = sum(sub[k] * W[k] for k in W) / 100
    r["score"] = round(total, 1)
    r["subscores"] = " ".join(f"{k}={sub[k]:.0f}" for k in W)
    r["unevidenced"] = ", ".join(unev)
    return r


def main():
    rows, seen, dr = [], {}, drafts()
    for r in load_existing() + load_research():
        e = dr.get(r["company"].lower())
        if e and not str(r.get("application_status", "")).startswith("Contacted"):
            r["application_status"] = "Inquiry drafted, in Outlook Drafts"
            r["next_action"] = "Andrew sends the draft (" + e["subject"] + ")"
        d = dom(r.get("website")) or r["company"].lower()
        if d in seen:
            continue
        seen[d] = 1
        rows.append(score(r))
    rows = [r for r in rows if str(r.get("do_not_contact", "")).lower() not in ("true", "yes")] + \
           [r for r in rows if str(r.get("do_not_contact", "")).lower() in ("true", "yes")]
    rows.sort(key=lambda r: (str(r.get("do_not_contact", "")).lower() in ("true", "yes"), -r["score"]))
    for i, r in enumerate(rows, 1):
        r["rank"] = i
    clean = [{k: r.get(k, "") for k in FIELDS} for r in rows]
    with open(os.path.join(HERE, "PARTNERS.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS); w.writeheader(); w.writerows(clean)
    json.dump(clean, open(os.path.join(HERE, "PARTNERS.json"), "w"), indent=1)
    try:
        import openpyxl
        wb = openpyxl.Workbook(); ws = wb.active; ws.title = "Partners"
        ws.append(FIELDS)
        for r in clean:
            ws.append([r[k] if not isinstance(r[k], (list, dict)) else json.dumps(r[k]) for k in FIELDS])
        ws.freeze_panes = "D2"
        m = wb.create_sheet("Method"); m.append(["Weights"]); [m.append([k, v]) for k, v in W.items()]
        m.append(["Sub-scores with no evidence are neutral and listed in 'unevidenced'."])
        wb.save(os.path.join(HERE, "PARTNERS.xlsx"))
    except ImportError:
        pass
    print(len(clean), "rows;", sum(1 for r in clean if r["source_batch"].endswith(".json")), "from research batches")


if __name__ == "__main__":
    main()
