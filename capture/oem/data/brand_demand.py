#!/usr/bin/env python3
"""Verified per-manufacturer federal demand: FY24-25 contract obligations on awards whose text names
the brand (USAspending keyword search), split into all awards / small-business & SDVOSB set-asides,
and awards to the manufacturer itself vs. to resellers. Writes data/brand_demand.json."""
import json, os, re, ssl, sys, time, urllib.request
from concurrent.futures import ThreadPoolExecutor
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CTX = ssl.create_default_context(cafile="/root/.ccr/ca-bundle.crt")
SA = ["SBA", "SBP", "SDVOSBC", "SDVOSBS", "VSA", "VSS"]
GENERIC = {"medical","products","industries","manufacturing","company","systems","international","technologies",
           "engineering","enterprises","group","corporation","inc","llc","the","of","and","usa","america","american","co"}
def kw(name):
    n = re.sub(r"\(.*?\)", "", name)
    n = re.sub(r"[,.]|\b(inc|llc|corp|corporation|co|company|ltd|l\.l\.c)\b\.?", " ", n, flags=re.I)
    w = [x for x in n.split() if x]
    # keep the distinctive head of the name: up to 2 words, never a lone generic word
    head = w[:2] if len(w) >= 2 else w
    if len(head) == 1 and head[0].lower() in GENERIC:
        return None
    return " ".join(head)
def post(url, body):
    for a in range(4):
        try:
            return json.load(urllib.request.urlopen(urllib.request.Request(url, data=json.dumps(body).encode(),
                   headers={"Content-Type": "application/json"}), timeout=120, context=CTX))
        except Exception as e:  # noqa: BLE001
            err = e; time.sleep(2 * (a + 1))
    return {"error": str(err)}
def one(m):
    k = m.get("brand_keyword") or kw(m["manufacturer"])
    if not k or len(k) < 4:
        return m["manufacturer"], {"keyword": k, "status": "skipped: name too generic"}
    out = {"keyword": k}
    for tag, sa in (("all", None), ("setaside", SA)):
        f = {"time_period": [{"start_date": "2023-10-01", "end_date": "2025-09-30"}],
             "award_type_codes": ["A", "B", "C", "D"], "keywords": [k]}
        if sa: f["set_aside_type_codes"] = sa
        # Keyword search is fuzzy, so keep only awards whose DESCRIPTION names the brand as a whole
        # phrase. Top 100 awards by value per query.
        r = post("https://api.usaspending.gov/api/v2/search/spending_by_award/",
                 {"filters": f, "fields": ["Award ID", "Recipient Name", "Award Amount", "Description"],
                  "limit": 100, "page": 1, "sort": "Award Amount", "order": "desc"})
        if "error" in r:
            out[tag] = None; out["status"] = "UNVERIFIED: " + r["error"][:80]; continue
        rx = re.compile(r"(?<![A-Za-z0-9])" + re.escape(k) + r"(?![A-Za-z0-9])", re.I)
        res = [x for x in r.get("results", []) if rx.search(x.get("Description") or "")]
        tok = k.split()[0].upper()
        mine = lambda x: tok in (x.get("Recipient Name") or "").upper()
        own = sum(x["Award Amount"] or 0 for x in res if mine(x))
        tot = sum(x["Award Amount"] or 0 for x in res)
        rs = {}
        for x in res:
            if not mine(x): rs[x["Recipient Name"]] = rs.get(x["Recipient Name"], 0) + (x["Award Amount"] or 0)
        out[tag] = {"total": round(tot), "to_manufacturer": round(own), "to_others": round(tot - own),
                    "awards": len(res), "resellers": len(rs),
                    "top_resellers": [n for n, _ in sorted(rs.items(), key=lambda kv: -kv[1])][:5],
                    "examples": [(x["Recipient Name"], round(x["Award Amount"] or 0), (x["Description"] or "")[:90]) for x in res[:3]]}
    out.setdefault("status", "ok")
    return m["manufacturer"], out
if __name__ == "__main__":
    M = json.load(open(os.path.join(HERE, "manufacturers.json")))
    with ThreadPoolExecutor(8) as ex:
        res = dict(ex.map(one, M))
    json.dump(res, open(os.path.join(HERE, "data", "brand_demand.json"), "w"), indent=1)
    print(len(res), sum(1 for v in res.values() if v.get("status") == "ok"))
