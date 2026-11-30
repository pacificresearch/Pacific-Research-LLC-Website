#!/usr/bin/env python3
"""PRG Global Manufacturer & Distributor Database — scoring and export.

Inputs
  capture/oem/data/demand_by_psc.csv   verified USAspending demand (FY23-FY25)
  capture/oem/manufacturers.json       master records (one per manufacturer, deduped by domain)
  capture/oem/outreach.json            correspondence log (date, to, subject, status)
Outputs
  capture/oem/PRG_Global_Manufacturer_Distributor_Database.xlsx
  capture/oem/PRG_Global_Manufacturer_Distributor_Database.csv

Every number derived from an ASSUMPTION is labelled as such in the sheet. Replace an
assumption with a quoted figure (dealer discount, freight) the moment one arrives and rerun.
"""
import csv, json, math, os, re, sys
from datetime import date

HERE = os.path.dirname(os.path.abspath(__file__))

# ---- ASSUMPTIONS (labelled; replace with quoted figures as they arrive) -------------------
# Gross margin to PRG on a set-aside supply award, by PSC group. Anchored to CLAUDE.md's
# value-added supply band (10-20%); drop-ship commodity resale sits below it.
GM_BY_GROUP = {"65": 0.14, "66": 0.14, "71": 0.15, "72": 0.12, "75": 0.08, "81": 0.08,
               "53": 0.12, "56": 0.10, "41": 0.12, "46": 0.12, "61": 0.11, "59": 0.11,
               "62": 0.12, "42": 0.14, "63": 0.13, "58": 0.13, "68": 0.08, "99": 0.12,
               "17": 0.12, "39": 0.11, "25": 0.11, "49": 0.12, "48": 0.11, "43": 0.11,
               "47": 0.10, "31": 0.10, "30": 0.10, "51": 0.11, "84": 0.10, "79": 0.08,
               "85": 0.08, "73": 0.11, "36": 0.11, "67": 0.12}
GM_DEFAULT = 0.10
# Share of a PSC's annual SDVOSB set-aside dollars ONE manufacturer line can plausibly win
# for PRG in year 1-2 (new entrant, no past performance). SB set-aside dollars counted at 1/4
# that rate (bigger field). Small US maker = nonmanufacturer-rule compliant on every set-aside.
# A PSC's dollars are split evenly across the manufacturers in this database whose primary PSC
# it is (crude product-share proxy: a niche maker does not own the whole class), and PRG wins
# 10% of that slice's SDVOSB dollars and 2.5% of its SB set-aside dollars in years 1-2.
CAPTURE_SDV = 0.10
CAPTURE_SB = 0.025
PEERS = {}
SLICE_REV_CAP = 500000      # ASSUMPTION: one non-brand-evidenced line tops out at $500K/yr for a new entrant
LARGE_OEM_FACTOR = 0.35     # large OEM: only sub-SAT SB set-asides (13 CFR 121.406(c)) + unrestricted
OPEX_PER_LINE = 3000
BRAND_ENTRANT_SHARE = 0.30  # ASSUMPTION: new reseller vs incumbents of the same brand
GM_CAPITAL = 0.07           # ASSUMPTION: reseller margin on OEM capital equipment (OEM sets price)        # annual cost to carry a line: quoting time, registration, samples
PAYMENT_DAYS = 30           # Prompt Payment Act net-30; cost of carrying receivables
COST_OF_CAPITAL = 0.12
CONSUMABLE = re.compile(r"suppl|disposab|consumab|glove|wound|dressing|filter|paper|toner|label|"
                        r"tape|film|liner|chemical|gas|battery|batteries|cleaning|janitor|ppe|"
                        r"cartridge|sanit|wipes|packag", re.I)
HEAVY = re.compile(r"install|hazmat|freight|crane|assembly required|white.glove|ltl|oversize", re.I)

def load_demand():
    d = {}
    for r in csv.DictReader(open(os.path.join(HERE, "data", "demand_by_psc.csv"))):
        f = lambda k: float(r[k] or 0)
        d[r["psc"]] = dict(name=r["name"], fy23=f("fy23_obligated"), fy25=f("fy25_obligated"),
                           sdv=(f("sdvosb_setaside_fy24") + f("sdvosb_setaside_fy25")) / 2,
                           sb=f("sb_setaside_fy25"), awards=float(r["sdvosb_awards_fy24_25"] or 0),
                           winners=r["sdvosb_distinct_winners_fy24_25"], top=float(r["top_winner_share"] or 0))
    return d

def is_small(m):
    s = (m.get("size_signal") or "").lower()
    return s.startswith("small")

def likely_small(m):
    t = ((m.get("size_signal") or "") + " " + (m.get("notes") or "")).lower()
    return (not is_small(m) and not is_large(m)
            and re.search(r"family|privately|private,|employee-owned|esop|woman-owned|veteran-owned|small business", t) is not None)

def abilityone(m):
    g = re.search(r"AbilityOne overlap:\s*(\w+)", m.get("notes") or "", re.I)
    return g.group(1).upper() if g else ""

def is_large(m):
    return (m.get("size_signal") or "").lower().startswith("large")

BRAND = {}
UNNAMED_MULT = 3.0   # ASSUMPTION: most awards never name the brand; named awards are ~1/3 of a brand's real sales
NO_EVIDENCE_HAIRCUT = 0.5  # ASSUMPTION: a line with no brand-named award at all is discounted vs the PSC-slice estimate

def load_brand():
    p = os.path.join(HERE, "data", "brand_demand.json"); q = os.path.join(HERE, "data", "brand_demand_review.json")
    if not (os.path.exists(p) and os.path.exists(q)):
        return
    B, R = json.load(open(p)), json.load(open(q))
    for name, v in B.items():
        ok = name in R["accepted"] or any(name.startswith(x) for x in R["accepted_prefix"])
        BRAND[name] = dict(v, accepted=ok)

def econ(m, D):
    pscs = [p for p in (m.get("psc_codes") or []) if p in D] or []
    if not pscs:
        return None
    # A manufacturer competes for a slice of each PSC it makes; primary PSC full weight, others half.
    sh = lambda p: 1 / max(PEERS.get(p, 1), 1)
    sdv = sum(D[p]["sdv"] * sh(p) * (1 if i == 0 else 0.5) for i, p in enumerate(pscs))
    sb = sum(D[p]["sb"] * sh(p) * (1 if i == 0 else 0.5) for i, p in enumerate(pscs))
    fac = 1.0 if m.get("sdvosb_brand_dollars_fy24_25") else LARGE_OEM_FACTOR if is_large(m) else (1.0 if is_small(m) else (0.8 if likely_small(m) else 0.6))
    a1 = abilityone(m)
    fac *= 0.3 if a1 in ("HIGH", "CONFIRMED") else (0.7 if a1 == "MEDIUM" else 1.0)
    rev = min((sdv * CAPTURE_SDV + sb * CAPTURE_SB) * fac, SLICE_REV_CAP)
    gm_override = None
    ev = BRAND.get(m["manufacturer"])
    basis = "PSC slice (no brand-named award found — UNEVIDENCED)"
    if ev and ev.get("accepted") and ev.get("all"):
        a = ev["all"]
        # VERIFIED: brand-named award dollars FY24-25 that went to resellers (not the maker), /2 per year,
        # scaled for unnamed awards (ASSUMPTION), shared with existing resellers, entrant share.
        resold = max(a["to_others"], 0) / 2 * UNNAMED_MULT
        rev = resold / (a["resellers"] + 1) * BRAND_ENTRANT_SHARE
        rev = min(rev, SLICE_REV_CAP * 4)
        basis = f"brand-named awards: ${a['to_others']:,} resold FY24-25 by {a['resellers']} resellers (VERIFIED), x{UNNAMED_MULT} unnamed (ASSUMPTION)"
        if is_large(m):
            gm_override = GM_CAPITAL
    elif not m.get("sdvosb_brand_dollars_fy24_25"):
        rev *= NO_EVIDENCE_HAIRCUT
    gm = gm_override or GM_BY_GROUP.get(pscs[0][:2], GM_DEFAULT)
    bd = m.get("sdvosb_brand_dollars_fy24_25")
    if bd:
        # VERIFIED: this brand's own SDVOSB set-aside dollars (USAspending award descriptions,
        # FY24-25) — large OEMs DO reach SDVOSB set-asides through authorized SDVOSB resellers.
        # ASSUMPTION: a new authorized reseller takes 30% of an equal share in years 1-2, at a
        # capital-equipment reseller margin of 7%.
        n = len(m.get("existing_sdvosb_resellers") or []) or 1
        brand_rev = bd / 2 / (n + 1) * BRAND_ENTRANT_SHARE
        rev = brand_rev   # brand evidence replaces the PSC-slice estimate
        gm = GM_CAPITAL
    wc = rev * PAYMENT_DAYS / 365 * (1 - gm)          # receivables tied up
    net = rev * gm - OPEX_PER_LINE - wc * COST_OF_CAPITAL
    p0 = D[pscs[0]]
    avg_award = (p0["sdv"] * 2 / p0["awards"]) if p0["awards"] else None
    growth = (p0["fy25"] / p0["fy23"] - 1) if p0["fy23"] > 0 else 0
    if m.get("sdvosb_brand_dollars_fy24_25"):
        basis = f"brand SDVOSB set-aside awards ${m['sdvosb_brand_dollars_fy24_25']:,} FY24-25 (VERIFIED, brand named; floor)"
    return dict(rev=rev, gm=gm, net=net, wc=wc, avg_award=avg_award, growth=growth, p0=p0, pscs=pscs, basis=basis)

def clamp(x, a=0, b=100):
    return max(a, min(b, x))

def score(m, D):
    e = econ(m, D)
    if not e:
        return None, None
    s = {}
    s["profit"] = clamp(40 * math.log10(max(e["net"], 1) / 1000 + 1))             # $10K->42, $100K->80
    win = 50
    if m.get("sdvosb_brand_dollars_fy24_25"):
        win += 5   # proven SDVOSB channel for this brand; authorization is the gate, scored under ease
    else:
        win += 20 if is_small(m) else (-20 if is_large(m) else (10 if likely_small(m) else 0))
    win -= {"HIGH": 25, "CONFIRMED": 40, "MEDIUM": 10}.get(abilityone(m), 0)
    win -= 30 if m.get("outreach_hold") else 0
    win += 10 if (m.get("us_made") or "").lower().startswith("yes") else 0
    w = e["p0"]["winners"]
    nwin = int(re.sub(r"\D", "", w) or 0)
    win += 10 if nwin >= 40 or w.endswith("+") else (5 if nwin >= 15 else -5)   # open, fragmented field
    win -= 15 * max(0, e["p0"]["top"] - 0.4)                                     # incumbent concentration
    fp = (m.get("federal_presence") or "").lower()
    win += 5 if ("none" in fp or "no gsa" in fp) else (-5 if "gsa" in fp and "holder" in fp else 0)
    s["win"] = clamp(win)
    s["demand"] = clamp(12 * math.log10(max(e["p0"]["sdv"], 1)) - 40 + 40 * clamp(e["growth"], -0.5, 1.0))
    aa = e["avg_award"] or 150000
    wc = 70 - 20 * math.log10(max(aa, 1000) / 100000)
    gp = (m.get("gov_pricing_or_dropship") or "").lower()
    wc += 15 if "drop" in gp or "direct" in gp else 0
    wc -= 15 if re.search(r"minimum|moq|stocking", gp) and "no minimum" not in gp else 0
    s["wc"] = clamp(wc)
    ease = 20
    ease += 35 if (m.get("dealer_program") or "").lower().startswith("yes") else 0
    ease += 15 if m.get("partner_url") else 0
    ease += 20 if m.get("contact_email") else 0
    ease += 10 if m.get("contact_name") else 0
    s["ease"] = clamp(ease)
    s["recur"] = 85 if CONSUMABLE.search((m.get("product_categories") or "") + " " + (m.get("industry") or "")) else 40
    ob = 80 - (25 if HEAVY.search((m.get("notes") or "") + " " + gp) else 0) + (10 if "drop" in gp else 0)
    s["ops"] = clamp(ob)
    W = dict(profit=.35, win=.20, demand=.15, wc=.10, ease=.10, recur=.05, ops=.05)
    total = sum(s[k] * W[k] for k in W)
    return round(total, 1), dict(s, **e)

def domain(u):
    u = (u or "").lower()
    u = re.sub(r"^https?://", "", u).split("/")[0]
    return u[4:] if u.startswith("www.") else u

COLUMNS = ["Profitability rank", "Score (0-100)", "Manufacturer", "Industry", "Product categories",
  "Website", "Partnership application URL", "Contact name", "Contact title", "Contact email",
  "Email source URL", "Telephone", "Size / NMR status", "US-made", "Federal procurement spending (primary PSC, FY25 $)",
  "SDVOSB set-aside $/yr (primary PSC, FY24-25 avg)", "Historical awards (SDVOSB set-aside, FY24-25, primary PSC)",
  "Incumbent concentration (top winner share)", "Relevant PSC codes", "NAICS",
  "Est. annual revenue potential (ASSUMPTION-based)", "Revenue basis (evidence)", "Est. gross margin % (ASSUMPTION)", "Est. gross profit",
  "Est. net profit (ASSUMPTION-based)", "Competitive intensity", "Partnership requirements", "Working capital need (receivables, est.)",
  "Wholesale pricing", "Payment terms", "Direct shipping capability", "Manufacturer authorization availability",
  "Existing federal presence", "Regulatory requirements", "Active contract opportunities", "Date contacted", "Response received",
  "Follow-up date", "Partnership status", "Next action", "Do not contact", "Supporting sources",
  "Sub-scores profit/win/demand/wc/ease/recur/ops"]

def main():
    D = load_demand(); load_brand()
    M = json.load(open(os.path.join(HERE, "manufacturers.json")))
    for m in M:
        ps = [x for x in (m.get("psc_codes") or []) if x in D]
        if ps:
            PEERS[ps[0]] = PEERS.get(ps[0], 0) + 1
    O = {}
    p = os.path.join(HERE, "outreach.json")
    if os.path.exists(p):
        for r in json.load(open(p)):
            O.setdefault(domain(r["website"]), []).append(r)
    rows = []
    for m in M:
        sc, x = score(m, D)
        if sc is None:
            continue
        rows.append((sc, m, x))
    rows.sort(key=lambda r: -r[0])
    out = []
    for i, (sc, m, x) in enumerate(rows, 1):
        p0 = x["p0"]; o = O.get(domain(m["website"]), [])
        last = o[-1] if o else {}
        n = int(re.sub(r"\D", "", p0["winners"]) or 0)
        intensity = "Low" if (n < 15) else ("Medium" if n < 40 and not p0["winners"].endswith("+") else "High (fragmented — open field)")
        reg = []
        if any(c.startswith("65") for c in x["pscs"]): reg.append("FDA device establishment/listing (manufacturer's); VA may require FDA-cleared items")
        if (m.get("notes") or "").lower().find("berry") >= 0 or any(c.startswith("84") for c in x["pscs"]): reg.append("Berry Amendment (DoD textiles)")
        reg.append("Buy American Act / TAA origin; nonmanufacturer rule on set-asides > SAT (13 CFR 121.406)")
        out.append({
          "Profitability rank": i, "Score (0-100)": sc, "Manufacturer": m["manufacturer"], "Industry": m.get("industry"),
          "Product categories": m.get("product_categories"), "Website": m.get("website"),
          "Partnership application URL": m.get("partner_url"), "Contact name": m.get("contact_name"),
          "Contact title": m.get("contact_title"), "Contact email": m.get("contact_email"),
          "Email source URL": m.get("contact_email_source_url"), "Telephone": m.get("phone"),
          "Size / NMR status": (m.get("size_signal") or "unknown") + (" — NMR-compliant source if small & US-made" if is_small(m) else (" — NOT usable on set-asides > SAT without class waiver" if is_large(m) else (" — LIKELY small (ownership signal), headcount UNVERIFIED" if likely_small(m) else " — size UNVERIFIED"))),
          "US-made": m.get("us_made"), "Federal procurement spending (primary PSC, FY25 $)": round(p0["fy25"]),
          "SDVOSB set-aside $/yr (primary PSC, FY24-25 avg)": round(p0["sdv"]),
          "Historical awards (SDVOSB set-aside, FY24-25, primary PSC)": int(p0["awards"]),
          "Incumbent concentration (top winner share)": p0["top"], "Relevant PSC codes": ", ".join(x["pscs"]), "NAICS": m.get("naics"),
          "Est. annual revenue potential (ASSUMPTION-based)": round(x["rev"]), "Revenue basis (evidence)": x["basis"], "Est. gross margin % (ASSUMPTION)": round(x["gm"] * 100),
          "Est. gross profit": round(x["rev"] * x["gm"]), "Est. net profit (ASSUMPTION-based)": round(x["net"]),
          "Competitive intensity": intensity, "Partnership requirements": m.get("dealer_program"),
          "Working capital need (receivables, est.)": round(x["wc"]), "Wholesale pricing": "UNKNOWN — request in outreach",
          "Payment terms": "UNKNOWN — request in outreach", "Direct shipping capability": m.get("gov_pricing_or_dropship") or "unknown",
          "Manufacturer authorization availability": "UNKNOWN — request letter of authorization",
          "Existing federal presence": m.get("federal_presence"), "Regulatory requirements": "; ".join(reg),
          "Active contract opportunities": m.get("active_opps") or "", "Date contacted": last.get("date", ""),
          "Response received": last.get("response", ""), "Follow-up date": last.get("follow_up", ""),
          "Partnership status": last.get("status", "Not contacted"), "Next action": last.get("next_action", m.get("next_action", "")),
          "Do not contact": "YES" if m.get("do_not_contact") else (("HOLD: " + m["outreach_hold"]) if m.get("outreach_hold") else ""), "Supporting sources": " | ".join(m.get("sources") or []),
          "Sub-scores profit/win/demand/wc/ease/recur/ops": "/".join(str(round(x[k])) for k in ["profit","win","demand","wc","ease","recur","ops"]),
        })
    with open(os.path.join(HERE, "PRG_Global_Manufacturer_Distributor_Database.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, COLUMNS); w.writeheader(); w.writerows(out)
    try:
        import openpyxl
        from openpyxl.styles import Font, PatternFill, Alignment
        wb = openpyxl.Workbook(); ws = wb.active; ws.title = "Ranked Database"
        ws.append(COLUMNS)
        for r in out: ws.append([r[c] for c in COLUMNS])
        for c in ws[1]:
            c.font = Font(bold=True, color="FFFFFF"); c.fill = PatternFill("solid", fgColor="1F3A5F")
            c.alignment = Alignment(wrap_text=True, vertical="top")
        ws.freeze_panes = "D2"; ws.auto_filter.ref = ws.dimensions
        for col, wd in zip("ABCDEFGHIJ", [8, 8, 30, 18, 40, 28, 34, 18, 18, 30]):
            ws.column_dimensions[col].width = wd
        a = wb.create_sheet("Industry ranking")
        a.append(["PSC", "Name", "FY25 obligated $", "Growth FY23-25", "SDVOSB set-aside $/yr", "SB set-aside FY25 $",
                  "SDVOSB awards FY24-25", "Distinct SDVOSB winners", "Top-winner share", "Avg SDVOSB award $"])
        for c, d in sorted(D.items(), key=lambda kv: -kv[1]["sdv"])[:80]:
            a.append([c, d["name"], round(d["fy25"]), round((d["fy25"] / d["fy23"] - 1) * 100, 1) if d["fy23"] > 0 else None,
                      round(d["sdv"]), round(d["sb"]), int(d["awards"]) or None, d["winners"], d["top"],
                      round(d["sdv"] * 2 / d["awards"]) if d["awards"] else None])
        s = wb.create_sheet("Assumptions & method")
        for line in open(os.path.join(HERE, "README.md")).read().splitlines():
            s.append([line])
        s.column_dimensions["A"].width = 140
        wb.save(os.path.join(HERE, "PRG_Global_Manufacturer_Distributor_Database.xlsx"))
    except ImportError:
        print("openpyxl missing — CSV only", file=sys.stderr)
    print(f"{len(out)} ranked; top 10:")
    for r in out[:10]:
        print(f"  {r['Profitability rank']:>3} {r['Score (0-100)']:>5} {r['Manufacturer'][:40]:40} net~${r['Est. net profit (ASSUMPTION-based)']:,} email={'Y' if r['Contact email'] else '-'}")

if __name__ == "__main__":
    main()
