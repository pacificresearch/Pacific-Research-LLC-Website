"""Weighted 0-100 match score + category assignment.

Weights (fixed by the operating spec):
  30% qualifications/experience fit   20% interview likelihood
  15% compensation/benefits           15% career advancement
  10% employer quality                10% geography/lifestyle/work arrangement

A good total never overrides eligibility == fail (enforced in pipeline + here: total capped at 0).
Optional semantic layer (semantic.py) refines fit + interview likelihood for the top of each pool.
"""
from __future__ import annotations

import re
from datetime import date

WEIGHTS = {"fit": 0.30, "interview": 0.20, "comp": 0.15, "advancement": 0.15, "employer": 0.10, "geo": 0.10}

# Rough market bands, used ONLY when no salary is advertised; always labeled "estimated".
ESTIMATE_BANDS = [
    (r"director", (150000, 210000)), (r"senior .*manager|sr\.? .*manager|manager ii|lead", (130000, 175000)),
    (r"clinical trial manager|clinical project manager|clinical study manager", (125000, 165000)),
    (r"program manager|project manager|operations manager", (110000, 150000)),
    (r"senior cra|sr\.? cra|cra ii|clinical research associate ii", (100000, 135000)),
    (r"\bcra\b|clinical research associate", (85000, 115000)),
    (r"senior clinical research coordinator|clinical research supervisor", (85000, 115000)),
    (r"coordinator|associate|analyst|specialist|officer", (70000, 100000)),
]

SENIORITY = [
    (r"\b(director|principal)\b", 85), (r"\b(senior|sr\.?|lead|staff|manager ii|iii)\b.*\bmanager\b", 92),
    (r"\bmanager\b|\bchief of party\b|\bhead\b", 88), (r"\b(lead|supervisor|senior|sr\.?)\b", 75),
    (r"\b(specialist|analyst|officer|associate ii|cra ii)\b", 55),
    (r"\b(coordinator|associate|assistant)\b", 45),
]


INTL_SCOPE = re.compile(r"global health|international development|humanitarian|country office|low- and middle-income|"
                        r"\blmics?\b|usaid|overseas|field office|in-country|international (programs?|operations|travel)|"
                        r"emergency response|refugee|resettlement|migration")
DOMAIN = re.compile(r"health|clinical|medical|biomed|bio\w*|pharma|patient|life science|device|research|trial|"
                    r"public|humanitarian|global|hospital|care\b|disease|vaccine|lab|diagnostic|therapeut|science|"
                    r"defense|federal|government|army|navy|air force|va\b|dod|international|foreign|diplomat|embassy|policy|"
                    r"development|security|affairs|relief|refugee|migration")


def domain_relevant(job: dict) -> bool:
    """A non-clinical title only counts as 'fit' when the work itself is health/research/federal-health."""
    t = job["title"].lower()
    if DOMAIN.search(t):
        return True
    d = (job.get("description") or "").lower()[:6000]
    return len(re.findall(r"clinical|patient|health|medical|biomedical|trial|research", d)) >= 8


def categorize(job: dict, terms: dict) -> str:
    t = job["title"].lower()
    emp = job["employer"].lower()
    # Andrew 11/13: lane F = UN / WHO / global health (5-10 a day), checked before generic international
    if job.get("ats") in ("reliefweb", "un_careers") or any(x in emp for x in terms.get("global_health_employers", [])):
        return "F"
    intl_emp = any(x in emp for x in terms.get("international_employers", []))
    if job.get("country") not in ("united states", "") or intl_emp:
        return "C"
    # Andrew 11/13: dedicated lanes — D = big tech (20%), E = startups (20%)
    if job.get("ats") == "bigtech" or any(x == emp or emp.startswith(x + " ") for x in terms.get("bigtech_employers", [])):
        return "D"
    if any(x == emp or emp.startswith(x) for x in terms.get("startup_employers", [])):
        return "E"
    if len(INTL_SCOPE.findall((job["title"] + " " + (job.get("description") or "")[:8000]).lower())) >= 3:
        return "C"  # US-based role with meaningful international responsibilities
    if re.search(r"clinical (research|trial|study|operations|project)|\bcra\b|clinical monitor|study start|"
                 r"site (activation|management)|research (operations|program) manager|ecoa|eclinical", t):
        return "A"
    return "B"


def family_for(job: dict, category: str) -> str:
    t = (job["title"] + " " + (job.get("description") or "")[:6000]).lower()
    if category == "A":
        return "clinical"
    if category in ("C", "F"):
        return "international"
    if category in ("D", "E") and re.search(r"clinical (research|trial|study|operations)|\bcra\b", job["title"].lower()):
        return "clinical"
    if len(INTL_SCOPE.findall(t)) >= 2:
        return "international"
    if len(re.findall(r"clinical (trial|research|stud|site|operations)|\bsite\b|protocol|\bgcp\b|investigator|enrollment", t)) >= 6:
        return "clinical"
    return "program"


def _kw_score(text: str, words: list[str]) -> float:
    hits = sum(1 for w in words if w in text)
    return min(100.0, 100.0 * hits / max(6, len(words) * 0.35))


def salary_view(job: dict) -> dict:
    lo, hi = job.get("salary_min"), job.get("salary_max")
    if lo or hi:
        usd = (job.get("salary_currency") or "USD").upper()
        fx = {"USD": 1.0, "EUR": 1.08, "GBP": 1.27, "CHF": 1.12}.get(usd, None)
        if fx is None:
            return {"label": "advertised", "min": lo, "max": hi, "currency": usd, "usd_mid": None}
        mid = ((lo or hi) + (hi or lo)) / 2 * fx
        return {"label": "advertised", "min": lo, "max": hi, "currency": usd, "usd_mid": mid,
                "usd_max": (hi or lo) * fx}
    t = job["title"].lower()
    if job.get("country") in ("", "united states"):
        for rx, band in ESTIMATE_BANDS:
            if re.search(rx, t):
                return {"label": "estimated", "min": band[0], "max": band[1], "currency": "USD",
                        "usd_mid": sum(band) / 2, "basis": "internal title band (not employer data)"}
    return {"label": "unknown", "usd_mid": None}


def score(job: dict, elig: dict, cfg: dict, terms: dict, tiers: dict, evidence_lexicon: set[str]) -> dict:
    category = categorize(job, terms)
    title = job["title"].lower()
    text = (job["title"] + "\n" + (job.get("description") or "")).lower()

    # --- fit: category vocabulary + overlap with documented evidence + title targets
    cat_kw = terms.get("category_keywords", {}).get(category, [])
    fit = 0.45 * _kw_score(text, cat_kw) + 0.40 * _kw_score(text, sorted(evidence_lexicon)) + 15
    if re.search(r"infectious|covid|vaccine|nih|decentralized|pragmatic|platform trial|post-acute", text):
        fit += 8
    if re.search(r"biomedical|medical device|healthcare technology|equipment", text) and category != "A":
        fit += 5
    if not domain_relevant(job):
        fit *= 0.55  # generic PM/ops roles outside health/research/federal-health are not a fit
    if re.search(r"\b(sales|marketing|human resources|hr\b|payroll|it infrastructure|infrastructure modernization|"
                 r"real estate|facilities|legal)\b", title):
        fit *= 0.6
    fit = min(fit, 100)

    # --- interview likelihood
    interview = 62.0
    seniority = next((v for rx, v in SENIORITY if re.search(rx, title)), 55)
    if seniority >= 85 and re.search(r"director|principal", title):
        interview -= 18
    for r in elig["eligibility_reasons"]:
        if r["outcome"] == "review":
            interview -= 10 if r["check"] == "specialized_experience" else 6
    if job.get("posted_date"):
        try:
            age = (date.today() - date.fromisoformat(job["posted_date"][:10])).days
            interview += 10 if age <= 7 else 4 if age <= 14 else -6 if age <= 45 else -15
        except ValueError:
            pass
    if re.search(r"veteran|military|vevraa|dod|va\b|federal", text):
        interview += 6
    if fit >= 75:
        interview += 8
    # Andrew 12/15 outcome review: 125 applications to large CRO/pharma/medtech -> 71 rejections, 0 interviews;
    # every interview came from academic medical centers / health systems (or a recruiter).
    if MASS_INDUSTRY_RX.search(job["employer"].lower()):
        interview -= 20
    elif is_health_system(job, cfg):
        interview += 8
    if re.search(r"\b(iii|senior|sr\.?)\b", title) and re.search(r"coordinator|crc", title):
        interview += 4  # CRC III / Senior CRC: higher pay and his one CRC-lane interview so far
    # Andrew 12/18: career-track prior blended with observed interview conversion (jobbot.tracks). Routine CRC
    # roles went 0-for-34 decided; they only rank when the science/setting is a documented match.
    try:
        from . import tracks
        trk = tracks.track_for(job, category)
        interview += tracks.adaptive_adjustment(trk)
        if trk == "crc" and not tracks.compelling_crc(job):
            interview -= 10
    except Exception:
        trk = None
    interview = max(5, min(interview, 100))

    # --- compensation
    sal = salary_view(job)
    s = cfg["salary"]
    mid = sal.get("usd_mid")
    intl = category == "C"
    floor = s["floor_usd"]
    if is_health_system(job, cfg):  # Andrew 11/13: $85K floor at hospitals / academic medical centers
        floor = min(floor, s.get("amc_floor_usd", 85000))
    if job.get("ats") == "usajobs" or re.search(r"department of|veterans affairs|national institutes", job["employer"].lower()):
        floor = min(floor, s.get("amc_floor_usd", 85000))  # Andrew 11/18: federal GS ranges, step increases + benefits
    if mid is not None and mid < floor <= (sal.get("usd_max") or 0):
        mid = floor  # Andrew 11/18: the posted range reaches the floor -> negotiable, not a penalty
    if mid is None:
        comp = 50
    elif intl:
        comp = 90 if mid >= s["target_min"] else 75 if mid >= floor else 55 if mid >= s["international_floor_usd"] else 25
    else:
        comp = 100 if mid >= s["target_max"] else 88 if mid >= s["target_min"] else 65 if mid >= floor else 20
    if sal["label"] == "estimated":
        comp = 50 + (comp - 50) * 0.5  # estimates move the needle half as much

    # --- advancement
    advancement = seniority
    if re.search(r"clinical research coordinator", title) and not re.search(r"senior|sr|lead|supervis|manager|iii", title):
        advancement = 45  # Andrew 11/18: too narrow at 20 — CRC roles are squarely his background

    # --- employer quality
    employer = {1: 90, 2: 75, 3: 60}.get(tiers.get(job["employer"], 3), 60)

    # --- geography: Andrew 11/4 — remote first, then hybrid, then major cities
    loc = (job.get("location") or "").lower()
    head = (job["title"] + " " + loc + " " + (job.get("description") or "")[:1500]).lower()
    g = cfg["geography"]
    if intl:
        geo = g["international"]["default"]
        for k, v in g["international"]["preferred"].items():
            if k in loc or k == (job.get("country") or ""):
                geo = v
                break
        if job.get("remote"):
            geo = max(geo, 90)
    elif job.get("remote") and not re.search(r"\bhybrid\b", loc):
        geo = g.get("remote_score", 100)
    elif re.search(r"\bhybrid\b", head):
        geo = g.get("hybrid_score", 92)
    elif any(c in loc for c in g.get("major_cities", [])):
        geo = g.get("major_city_score", 82)
    else:
        geo = g["other_us_score"]
    sub = {"fit": round(fit), "interview": round(interview), "comp": round(comp), "advancement": round(advancement),
           "employer": employer, "geo": geo}
    total = sum(WEIGHTS[k] * v for k, v in sub.items())
    # Andrew 11/30: lean on the MA in International Studies — boost roles with real international scope
    if intl or len(INTL_SCOPE.findall((job["title"] + " " + (job.get("description") or "")[:8000]).lower())) >= 2:
        total += 6
    out = {"category": category, "family": family_for(job, category), "track": trk, "subscores": sub, "salary": sal}
    if cfg.get("strategy", "v3") == "v3":
        # Andrew 12/30: v3 ranks by expected comp, conversion, advancement, international exposure, equity, employer
        from . import strategy
        ev = strategy.evaluate(job, interview, fit)
        out["v3"] = ev
        out["legacy_score"] = round(total, 1)
        total = ev["v3_score"]
    if elig["eligibility"] == "fail":
        total = 0.0
    out["score"] = round(total, 1)
    return out


MASS_INDUSTRY_RX = re.compile(r"\bicon\b|iqvia|parexel|syneos|thermo fisher|\bppd\b|medtronic|\bbd\b|becton|abbott|"
                              r"johnson & johnson|janssen|philips|ge health|stryker|baxter|edwards|fortrea|labcorp|"
                              r"medpace|resmed|beone|precision for medicine")


HEALTH_SYSTEM_RX = re.compile(r"health|hospital|medical cent|medicine|clinic\b|children'?s|cancer (cent|inst)|dana-farber|fred hutch|research institute|universit|"
                              r"mass general|cedars|kaiser|mayo|moffitt|st\.? jude|musc|vumc|ochsner|memorial", re.I)


def is_health_system(job: dict, cfg: dict) -> bool:
    """Hospital systems, academic medical centers and research universities (employer name or listed in search.yaml)."""
    emp = (job.get("employer") or "").lower()
    listed = [e.lower() for e in cfg.get("health_system_employers", [])]
    if any(e and e in emp for e in listed):
        return True
    return job.get("ats") in ("workday", "icims", "oracle", "taleo") and bool(HEALTH_SYSTEM_RX.search(emp)) \
        and not re.search(r"health(care)? (tech|ai)|omada|lyra|included", emp)
