#!/usr/bin/env python3
"""Build the personalized send queue for every manufacturer with a verified published email that
has not yet been written to. Each email names the firm and is built only from that firm's own
record (products, US-made claim, dealer program, brand award evidence) and verified USAspending
figures for its primary PSC. Runs Tier 1 (SAM exclusions + published address) on any firm not yet
checked. Writes outreach/QUEUE.json (status PENDING) for the sender session to process."""
import csv, html, json, os, re, sys, time
from concurrent.futures import ThreadPoolExecutor
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tier1
from openers import W
from send_wave import body as wave1_body, SIG, SUBJECT

M = json.load(open(os.path.join(HERE, "manufacturers.json")))
D = {r["psc"]: r for r in csv.DictReader(open(os.path.join(HERE, "data", "demand_by_psc.csv")))}
B = json.load(open(os.path.join(HERE, "data", "brand_demand.json")))
R = json.load(open(os.path.join(HERE, "data", "brand_demand_review.json")))
RANK = {r["Manufacturer"]: float(r["Est. net profit (ASSUMPTION-based)"]) for r in
        csv.DictReader(open(os.path.join(HERE, "PRG_Global_Manufacturer_Distributor_Database.csv")))}
done = {o["to"].lower() for o in json.load(open(os.path.join(HERE, "outreach.json")))}

def short(name):
    n = re.sub(r"\s*\(.*?\)", "", name)
    n = re.sub(r",?\s+(Inc\.?|LLC|L\.L\.C\.|Corp\.?|Corporation|Co\.|Company|Ltd\.?|Incorporated)$", "", n).strip(" ,")
    return n

def money(x):
    x = float(x)
    return f"${x/1e6:,.1f} million" if x >= 1e6 else f"${x/1e3:,.0f} thousand"

def cat(psc):
    return D[psc]["name"].lower().replace(":", ",").replace("  ", " ")

def products(m):
    p = re.split(r"[;,]", m.get("product_categories") or "")
    p = [x.strip() for x in p if x.strip()][:3]
    if not p: return "products"
    p = [x[0].lower() + x[1:] if len(x) > 1 and not x[:2].isupper() else x for x in p]
    return (", ".join(p[:-1]) + " and " + p[-1]) if len(p) > 1 else p[0]

def opener(m):
    n = short(m["manufacturer"]); s = []
    made = (m.get("us_made") or "").lower().startswith("yes")
    poss = n + ("'" if n.endswith("s") else "'s")
    s.append(f"{poss} {products(m)}{', made in the USA,' if made else ''} are the kind of product federal agencies buy repeatedly"
             + (", and on set-aside supply contracts the government generally requires the product of a U.S. small manufacturer." if made else "."))
    ev = B.get(m["manufacturer"]) or {}
    acc = m["manufacturer"] in R["accepted"] or any(m["manufacturer"].startswith(x) for x in R["accepted_prefix"])
    if acc and (ev.get("all") or {}).get("to_others", 0) >= 50000:
        s.append(f"Federal records show about {money(ev['all']['to_others'])} in {ev['keyword']}-named awards placed through resellers in FY2024–FY2025.")
    ps = [p for p in (m.get("psc_codes") or []) if p in D]
    if ps:
        r = D[ps[0]]; sdv = float(r["sdvosb_setaside_fy25"]); sb = float(r["sb_setaside_fy25"]); tot = float(r["fy25_obligated"])
        if sdv >= 500000:
            s.append(f"Agencies set aside {money(sdv)} of {cat(ps[0])} purchases for SDVOSBs in FY2025.")
        elif sb >= 1e6:
            s.append(f"Agencies set aside {money(sb)} of {cat(ps[0])} purchases for small businesses in FY2025.")
        elif tot >= 1e6:
            s.append(f"Agencies obligated {money(tot)} on {cat(ps[0])} in FY2025.")
    if (m.get("dealer_program") or "").lower().startswith("yes"):
        s.insert(0, f"I saw that {n} works through a dealer and distributor network.")
    return " ".join(s)

def greeting(m):
    nm, em = m.get("contact_name"), (m.get("contact_email") or "").lower()
    if nm and em and any(len(t) > 2 and t.lower() in em for t in nm.split()):
        return f"Dear {nm}"
    return f"Hello {short(m['manufacturer'])} team"

def body2(m):
    e = html.escape; n = short(m["manufacturer"])
    return "".join([
        f"<p>{e(greeting(m))},</p>", f"<p>{e(opener(m))}</p>",
        f"<p>I am reaching out on behalf of Pacific Research Group LLC, an SBA-certified Service-Disabled Veteran-Owned Small Business pursuing federal procurement opportunities. We are interested in establishing an authorized reseller, dealer, or distribution relationship with {e(n)} to supply your products to U.S. federal agencies.</p>",
        f"<p>Does {e(n)} work with a dealer or distributor focused on government accounts, and what would be required for PRG to become one? More broadly, we would appreciate information on your partnership application process, wholesale and government pricing, manufacturer authorization letters, direct fulfillment to government sites, payment terms, and any training or sales requirements.</p>",
        "<p>Our objective is a long-term commercial partnership that expands federal sales for both organizations. Please let me know the appropriate next steps, or point me to the right partnership representative.</p>",
        "<p>If you would prefer not to receive further messages from me, just reply and say so, and I won't write again.</p>",
        f"<p>{SIG}</p>"])

def eligible(m):
    a1 = re.search(r"AbilityOne overlap:\s*(\w+)", m.get("notes") or "", re.I)
    return (m.get("contact_email") and m["contact_email"].lower() not in done and not m.get("do_not_contact")
            and not m.get("outreach_hold") and not (a1 and a1.group(1).upper() in ("HIGH", "CONFIRMED")))

if __name__ == "__main__":
    todo = [m for m in M if eligible(m)]
    need = [m for m in todo if not m.get("tier1")]
    with ThreadPoolExecutor(4) as ex:
        for m, t in zip(need, ex.map(tier1.check, need)):
            m["tier1"] = t
    json.dump(M, open(os.path.join(HERE, "manufacturers.json"), "w"), indent=1, ensure_ascii=False)
    q, skipped = [], []
    for m in sorted(todo, key=lambda m: -RANK.get(m["manufacturer"], 0)):
        if m["tier1"]["result"] != "CLEAR":
            skipped.append((m["manufacturer"], m["tier1"]["result"])); continue
        b = wave1_body(m["manufacturer"], W[m["manufacturer"]]) if m["manufacturer"] in W else body2(m)
        q.append({"manufacturer": m["manufacturer"], "to": m["contact_email"], "subject": SUBJECT,
                  "body_html": b, "status": "PENDING", "est_net_profit": RANK.get(m["manufacturer"])})
    json.dump(q, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "QUEUE.json"), "w"), indent=1, ensure_ascii=False)
    print(len(q), "queued;", len(skipped), "skipped by Tier 1:", skipped[:20])
