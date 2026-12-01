#!/usr/bin/env python3
"""Market rates for PRG's proposed MAS labor categories from GSA CALC+ (api.gsa.gov/acquisition/calc/v3,
current awarded MAS ceiling rates). Writes calc_rates.csv with percentile ranges per category."""
import csv, json, ssl, statistics, urllib.parse, urllib.request
CTX = ssl.create_default_context(cafile="/root/.ccr/ca-bundle.crt")
CATS = [  # (PRG labor category, CALC keyword, SIN filter)
 ("Program Manager", "program manager", "541611"),
 ("Project Manager", "project manager", "541611"),
 ("Senior Management Consultant / Subject Matter Expert", "subject matter expert", "541611"),
 ("Management Analyst", "management analyst", "541611"),
 ("Clinical Research Coordinator", "clinical research", None),
 ("Clinical Research Program Manager", "clinical research manager", None),
 ("Data Analyst", "data analyst", None),
 ("Statistician / Biostatistician", "statistician", None),
 ("Technical Writer", "technical writer", None),
 ("Biomedical Equipment Technician", "biomedical", None),
 ("Training Specialist / Instructor", "instructor", "611430"),
 ("Healthcare Operations Consultant", "healthcare consultant", None),
 ("Administrative Support Specialist", "administrative assistant", "541611"),
]
def fetch(kw, sin):
    out = []
    for page in range(1, 6):
        q = {"keyword": kw, "page": page, "page_size": 100}
        if sin: q["filter"] = f"sin:{sin}"
        u = "https://api.gsa.gov/acquisition/calc/v3/api/ceilingrates/?" + urllib.parse.urlencode(q)
        d = json.load(urllib.request.urlopen(u, timeout=90, context=CTX))
        hits = d["hits"]["hits"]
        out += [h["_source"] for h in hits]
        if len(hits) < 100: break
    return out
rows = []
for cat, kw, sin in CATS:
    try:
        r = fetch(kw, sin)
    except Exception as e:
        rows.append({"labor_category": cat, "note": f"fetch failed: {e}"}); continue
    r = [x for x in r if x.get("current_price") and x.get("schedule") == "MAS" and kw.split()[0] in (x.get("labor_category") or "").lower()]
    p = sorted(float(x["current_price"]) for x in r)
    sm = [x for x in r if x.get("business_size") == "S"]
    if len(p) < 5:
        rows.append({"labor_category": cat, "keyword": kw, "sin_filter": sin or "", "n": len(p), "note": "too few matches"}); continue
    q = statistics.quantiles(p, n=4)
    exp = statistics.median([x.get("min_years_experience") or 0 for x in r])
    edu = statistics.mode([x.get("education_level") or "?" for x in r])
    rows.append({"labor_category": cat, "keyword": kw, "sin_filter": sin or "", "n": len(p),
                 "p25": round(q[0], 2), "median": round(q[1], 2), "p75": round(q[2], 2),
                 "small_biz_median": round(statistics.median(float(x["current_price"]) for x in sm), 2) if sm else "",
                 "typical_min_experience_yrs": exp, "typical_education": edu, "note": ""})
w = csv.DictWriter(open("calc_rates.csv", "w", newline=""), fieldnames=["labor_category","keyword","sin_filter","n","p25","median","p75","small_biz_median","typical_min_experience_yrs","typical_education","note"])
w.writeheader(); w.writerows(rows)
for x in rows: print(x)
