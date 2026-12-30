"""Search strategy v3 (Andrew 12/30): allocate by lane and rank by expected compensation, advancement,
international exposure, equity and interview conversion.

The six lanes and their target share of applications:
  ir            30%  international relations, foreign affairs, geopolitical risk, diplomacy, development
  defense       20%  international defense, government partnerships, national security programs
  vc_health_ai  20%  venture-backed healthcare, biotechnology and AI
  intl_bd       15%  international business development, market expansion, strategic partnerships
  ghs           10%  global health security and humanitarian operations
  clinical       5%  senior clinical research and clinical program management
  other          0%  no allocation. Never used to fill a quota.

What this module decides, all deterministic and unit-tested:
  - comp():         advertised pay normalized to annual USD (hourly x2080, daily x260, weekly x52,
                    monthly x12), read from the structured fields or the posting text.
  - equity():       confirmed (the posting offers equity, options, RSUs or a grant), speculative
                    (VC-backed private company, posting silent) or none. Bonus and commission are flagged separately.
  - seniority():    priority (Manager+, Program Officer, Chief of Staff and the like), mid
                    (specialist, analyst, advisor) or excluded (coordinator, technician, assistant,
                    entry-level, junior research).
  - international(): genuine international scope. An employer operating globally is NOT enough, and a
                    domestic clinical-research role never counts.
  - lane() and resume_version(): which of the seven resume versions to build.
  - priority():     the v3 0-100 ranking score.
  - gate():         qualify / reject / review-queue decision, with the reason.
"""
from __future__ import annotations

import re

LANES = {"ir": 0.30, "defense": 0.20, "vc_health_ai": 0.20, "intl_bd": 0.15, "ghs": 0.10, "clinical": 0.05}
LANE_LABEL = {"ir": "International relations / foreign affairs / development",
              "defense": "International defense / gov partnerships / national security",
              "vc_health_ai": "Venture-backed healthcare, biotech and AI",
              "intl_bd": "International BD / market expansion / partnerships",
              "ghs": "Global health security / humanitarian ops",
              "clinical": "Senior clinical research / clinical program management",
              "other": "Outside the allocation"}
FLOOR_USD = 120000          # default minimum target (advertised top of range must reach it)
TARGET_LO, TARGET_HI = 150000, 250000
REVIEW_QUEUE_IR = "ir_below_floor"   # exceptional international-affairs roles under the floor

# ---------------------------------------------------------------- target employers
# lane hint + tier (1 = marquee). Matched as a lowercase substring of the employer name.
TARGETS = {
    # defense / national security
    "anduril": ("defense", 1), "palantir": ("defense", 1), "shield ai": ("defense", 1), "helsing": ("defense", 1),
    "vannevar": ("defense", 1), "saronic": ("defense", 1), "epirus": ("defense", 2), "govini": ("defense", 2),
    "rebellion defense": ("defense", 2), "skydio": ("defense", 2), "applied intuition": ("defense", 2),
    "castelion": ("defense", 2), "hadrian": ("defense", 2), "chaos industries": ("defense", 2),
    "true anomaly": ("defense", 2), "istari": ("defense", 2), "second front": ("defense", 2), "primer": ("defense", 2),
    "hawkeye 360": ("defense", 2), "hawkeye360": ("defense", 2), "blacksky": ("defense", 2), "planet labs": ("defense", 2),
    "rhombus": ("defense", 2), "defense unicorns": ("defense", 2), "spacex": ("defense", 1),
    # AI / health tech (venture-backed or AI labs)
    "anthropic": ("vc_health_ai", 1), "openai": ("vc_health_ai", 1), "scale ai": ("vc_health_ai", 1),
    "abridge": ("vc_health_ai", 1), "glean": ("vc_health_ai", 1), "zipline": ("vc_health_ai", 1),
    "hippocratic": ("vc_health_ai", 1), "ambience": ("vc_health_ai", 2), "tempus": ("vc_health_ai", 2),
    "flatiron": ("vc_health_ai", 2), "verily": ("vc_health_ai", 1), "neuralink": ("vc_health_ai", 2),
    "formation bio": ("vc_health_ai", 2), "tennr": ("vc_health_ai", 2), "decagon": ("vc_health_ai", 2),
    # geopolitical risk / intelligence / think tanks / foundations / development finance
    "eurasia group": ("ir", 1), "control risks": ("ir", 1), "kroll": ("ir", 1), "rane": ("ir", 2),
    "stratfor": ("ir", 2), "dataminr": ("ir", 2), "oxford analytica": ("ir", 2), "dga group": ("ir", 1),
    "albright stonebridge": ("ir", 1), "teneo": ("ir", 2), "flashpoint": ("ir", 2), "recorded future": ("ir", 2),
    "rand corporation": ("ir", 1), "rand ": ("ir", 1), "csis": ("ir", 1), "center for strategic": ("ir", 1),
    "council on foreign relations": ("ir", 1), "brookings": ("ir", 1), "atlantic council": ("ir", 1),
    "carnegie endowment": ("ir", 1), "wilson center": ("ir", 2), "crisis group": ("ir", 1),
    "gates foundation": ("ir", 1), "givewell": ("ir", 1), "open philanthropy": ("ir", 1),
    "world bank": ("ir", 1), "international finance corporation": ("ir", 1), "ifc": ("ir", 1),
    "inter-american development": ("ir", 1), "idb": ("ir", 1), "asian development bank": ("ir", 1),
    "nato": ("ir", 1), "united nations": ("ir", 1), "undp": ("ir", 1), "unops": ("ir", 1), "unicef": ("ir", 1),
    "chemonics": ("ir", 2), "dai global": ("ir", 2), "abt": ("ir", 2), "palladium": ("ir", 2), "fhi 360": ("ir", 2),
    "rti international": ("ir", 2), "tetra tech": ("ir", 2), "mercy corps": ("ir", 2),
    # global health security / humanitarian / medical assistance
    "international sos": ("ghs", 1), "medaire": ("ghs", 2), "global rescue": ("ghs", 2), "crisis24": ("ghs", 2),
    "international rescue committee": ("ghs", 1), "irc": ("ghs", 2), "world health organization": ("ghs", 1),
    "path": ("ghs", 2), "clinton health access": ("ghs", 1), "chai": ("ghs", 2),
    "save the children": ("ghs", 2), "care usa": ("ghs", 2), "international medical corps": ("ghs", 2),
    "gavi": ("ghs", 1), "cepi": ("ghs", 1), "msf": ("ghs", 1), "doctors without borders": ("ghs", 1),
}
NONPROFIT_PUBLIC_RX = re.compile(r"foundation|united nations|\bun[a-z]{1,4}\b|world bank|\bifc\b|\bidb\b|nato|"
                                 r"university|college|institute|council|center for|centre|crisis group|brookings|"
                                 r"rand\b|csis|committee|corps|save the children|department of|agency|ministry|"
                                 r"commission|organization|hospital|health system|medical center|givewell|philanthropy")
PUBLIC_CO_RX = re.compile(r"\b(google|alphabet|apple|microsoft|amazon|meta|nvidia|oracle|ibm|salesforce|palantir|"
                          r"leidos|booz allen|lockheed|raytheon|rtx|northrop|general dynamics|boeing|l3harris|"
                          r"saic|caci|kroll|tetra tech|planet labs|blacksky|iqvia|icon|medtronic)\b")


def target(employer: str) -> tuple[str | None, int]:
    e = (employer or "").lower() + " "
    best = (None, 3)
    for k, (lane, tier) in TARGETS.items():
        kk = k if k.endswith(" ") else k
        if (re.search(r"\b" + re.escape(kk.strip()) + r"\b", e)) and tier < best[1]:
            best = (lane, tier)
    return best


# ---------------------------------------------------------------- compensation
PERIOD_MULT = {"hour": 2080, "hourly": 2080, "hr": 2080, "day": 260, "daily": 260, "week": 52, "weekly": 52,
               "month": 12, "monthly": 12, "year": 1, "yearly": 1, "annual": 1, "annually": 1, "yr": 1, "salary": 1}
FX = {"USD": 1.0, "EUR": 1.08, "GBP": 1.27, "CHF": 1.12, "CAD": 0.73, "AUD": 0.66, "SGD": 0.74}
MONEY_RX = re.compile(
    r"(?P<cur>US\$|USD\s?|\$|€|£|EUR\s?|GBP\s?|CHF\s?)\s?(?P<a>\d{1,3}(?:[,.]\d{3})+|\d+(?:\.\d+)?)\s?(?P<k>[kK])?"
    r"(?:\s*(?:-|–|—|to)\s*(?:US\$|USD\s?|\$|€|£|EUR\s?|GBP\s?|CHF\s?)?\s?(?P<b>\d{1,3}(?:[,.]\d{3})+|\d+(?:\.\d+)?)\s?(?P<k2>[kK])?)?"
    r"(?:\s*(?:USD|EUR|GBP|CHF))?"
    r"(?:\s*(?:/|per|an|a)\s*(?P<per>hour|hr|day|week|month|year|yr|annum|annually))?", re.I)


def _num(s: str | None, k: str | None) -> float | None:
    if not s:
        return None
    s = s.replace(",", "")
    if re.fullmatch(r"\d{1,3}\.\d{3}", s):   # 120.000 (European thousands)
        s = s.replace(".", "")
    v = float(s)
    return v * 1000 if k else v


def annualize(amount: float | None, period: str | None) -> float | None:
    """Hourly/daily/weekly/monthly to annual. With no stated period, infer from magnitude."""
    if amount is None:
        return None
    p = (period or "").lower().strip()
    if p in PERIOD_MULT:
        return amount * PERIOD_MULT[p]
    if amount < 300:
        return amount * 2080          # $27 -> hourly
    if amount < 2000:
        return amount * 260           # daily rate
    if amount < 25000:
        return amount * 12            # monthly
    return amount


def _from_text(text: str) -> tuple[float | None, float | None, str | None, str]:
    """Best pay range in the posting text: largest annualized range that looks like compensation."""
    best = None
    for m in MONEY_RX.finditer(text or ""):
        a, b = _num(m.group("a"), m.group("k")), _num(m.group("b"), m.group("k2") or m.group("k"))
        if a is None or a < 10:
            continue
        if re.match(r"\s?(\+|[mMbB]\b|[mMbB]\+|million|billion|bn\b|mm\b)", text[m.end():m.end() + 9]):
            continue   # "$180B+ annually", "$60M+ raised": money, but not pay
        ctx = text[max(0, m.start() - 120): m.end() + 60].lower()
        if not re.search(r"salary|pay|compensation|base|range|wage|hour|annual|per year|/yr|ote|rate", ctx):
            continue
        if re.search(r"revenue|funding|raised|valuation|series [a-e]|million|billion|budget|portfolio|grant of", ctx) \
                and not re.search(r"salary|base pay|pay range|compensation range", ctx):
            continue
        per = m.group("per")
        if not per and re.search(r"per hour|/hour|/hr|hourly", ctx):
            per = "hour"
        if not per and max(a, b or 0) < 20000:
            continue   # in free text a bare number is pay only when it is annual-sized or carries a period
        cur = m.group("cur").strip().upper().replace("US$", "USD").replace("$", "USD").replace("€", "EUR").replace("£", "GBP")
        lo, hi = annualize(a, per), annualize(b, per) if b else None
        if hi and hi < lo:
            lo, hi = hi, lo
        if lo < 15000:
            continue
        key = (hi or lo)
        if best is None or key > (best[1] or best[0]):
            best = (lo, hi, per, cur or "USD")
    if not best:
        return None, None, None, "USD"
    return best


def comp(job: dict) -> dict:
    """Annual USD view of advertised pay. label: advertised | text | unknown."""
    lo, hi = job.get("salary_min"), job.get("salary_max")
    per = job.get("salary_period")
    cur = (job.get("salary_currency") or "USD").upper()
    label = "advertised"
    if not (lo or hi):
        lo, hi, per, cur = _from_text(job.get("description") or "")
        label = "text" if (lo or hi) else "unknown"
    else:
        lo, hi = annualize(lo, per) if lo else None, annualize(hi, per) if hi else None
        # salary_max = 27 with salary_min = 25 and no period: hourly (annualize infers from magnitude)
    fx = FX.get(cur)
    if label == "unknown" or fx is None:
        return {"label": "unknown" if label == "unknown" else "foreign_currency", "currency": cur,
                "annual_min": None, "annual_max": None, "annual_mid": None}
    lo_u = round((lo or hi) * fx)
    hi_u = round((hi or lo) * fx)
    return {"label": label, "currency": cur, "period": per or "year", "annual_min": lo_u, "annual_max": hi_u,
            "annual_mid": round((lo_u + hi_u) / 2)}


# ---------------------------------------------------------------- equity / variable pay
EQUITY_CONFIRMED_RX = re.compile(
    r"\b(stock options?|equity (grant|package|compensation|award|stake|ownership)s?|"
    r"(meaningful|generous|competitive|significant|early[- ]stage|startup)\s+equity|"
    r"equity\s*(\+|and|&)\s*(benefits|bonus)|(salary|base|cash)\s*(\+|and|&|plus)\s*equity|"
    r"\+\s*equity|offers? equity|\bplus equity|\d[kK]?\s*(\+|plus|and)\s*equity|eligible (for|to receive) equity|restricted stock|\brsus?\b|"
    r"ownership in the company|employee stock|espp|stock[- ]based compensation|share options?)", re.I)
EQUITY_NEGATED_RX = re.compile(r"(health|pay|racial|gender|social|education|diversity,?|inclusion and|dei|"
                               r"digital|vaccine|care|access and) equity|equity[,]? (and|&) inclusion|"
                               r"private equity|equity research|brand equity|home equity", re.I)
BONUS_RX = re.compile(r"\b(annual|performance|signing|sign-on|target|discretionary|quarterly) bonus|bonus (eligible|target|plan|potential)|\bbonus\b", re.I)
COMMISSION_RX = re.compile(r"uncapped commission|commission|\bote\b|on-target earnings", re.I)


def equity(job: dict) -> dict:
    text = (job.get("description") or "")
    clean = EQUITY_NEGATED_RX.sub(" ", text)
    confirmed = bool(EQUITY_CONFIRMED_RX.search(clean)) or bool(re.search(r"\+\s*equity|& equity\b", job.get("compensation_summary") or "", re.I))
    emp = (job.get("employer") or "").lower()
    vc = (job.get("source") or "").startswith("vc_") or target(emp)[0] in ("defense", "vc_health_ai") \
        and not PUBLIC_CO_RX.search(emp)
    nonprofit = bool(NONPROFIT_PUBLIC_RX.search(emp)) or job.get("ats") in ("usajobs", "un_careers", "reliefweb")
    public = bool(PUBLIC_CO_RX.search(emp))
    if confirmed and not nonprofit:
        status = "confirmed"          # the employer's posting states it
    elif public and not nonprofit:
        status = "rsu_likely"         # public company: RSUs are standard but the posting does not state them
    elif vc and not nonprofit:
        status = "speculative"        # private, venture-backed; posting silent on equity
    elif nonprofit:
        status = "not_applicable"   # foundation / UN / government / university: equity does not exist there
    else:
        status = "none"             # private company that offers none (or does not say)
    return {"status": status, "bonus": bool(BONUS_RX.search(text)) and not nonprofit,
            "commission": bool(COMMISSION_RX.search(text)) and not nonprofit,
            "uncapped": bool(re.search(r"uncapped", text, re.I))}


# ---------------------------------------------------------------- seniority
PRIORITY_TITLE_RX = re.compile(
    r"\b(senior manager|sr\.? manager|manager|director|associate director|deputy director|program officer|"
    r"programme officer|country (manager|director|lead|representative)|regional (lead|director|manager)|"
    r"strategic advisor|senior advis[oe]r|principal|chief of staff|partnerships? lead|head of|lead|"
    r"international operations|chief of party|team lead|general manager)\b", re.I)
EXCLUDE_TITLE_RX = re.compile(
    r"\b(coordinator|co-ordinator|technician|tech\b|inspector|assembler|operator|associate,? manufacturing|administrative|admin\b|assistant|receptionist|clerk|"
    r"entry[- ]level|junior|jr\.?|intern(ship)?|trainee|apprentice|fellow(ship)?|new grad|graduate program|"
    r"research (associate|assistant)|clinical research associate i\b|data entry|scheduler|"
    r"(analyst|associate|specialist|officer|representative)\s+(i|1)\b|level (i|1)\b)", re.I)
MID_TITLE_RX = re.compile(r"\b(specialist|analyst|advis[oe]r|officer|associate|consultant|strategist|"
                          r"deployment|operations|program|project|partner)\b", re.I)
SENIOR_KEEP_RX = re.compile(r"\b(manager|director|lead|head|chief|principal|senior|sr\.?|supervisor|officer)\b", re.I)
STRETCH_RX = re.compile(r"\b(vice president|vp\b|svp|evp|chief (?!of staff)\w+ officer|c[eot]o\b|head of)\b", re.I)


def seniority(title: str) -> dict:
    t = title or ""
    if EXCLUDE_TITLE_RX.search(t) and not re.search(r"\b(manager|director|program officer|lead)\b", t, re.I):
        return {"level": "excluded", "points": 0}
    if STRETCH_RX.search(t):
        return {"level": "stretch", "points": 70}
    if re.search(r"\b(director|associate director|deputy director|country (director|manager|representative)|"
                 r"regional director|chief of party|general manager)\b", t, re.I):
        return {"level": "priority", "points": 95}
    if re.search(r"\b(senior manager|sr\.? manager|chief of staff|strategic advis[oe]r|senior advis[oe]r|"
                 r"program officer|programme officer|principal)\b", t, re.I):
        return {"level": "priority", "points": 92}
    if PRIORITY_TITLE_RX.search(t):
        return {"level": "priority", "points": 85}
    if re.search(r"\bsenior|sr\.?\b", t, re.I) and MID_TITLE_RX.search(t):
        return {"level": "mid", "points": 72}
    if MID_TITLE_RX.search(t):
        return {"level": "mid", "points": 60}
    return {"level": "unknown", "points": 50}


# ---------------------------------------------------------------- international scope
ABROAD_REGION_RX = re.compile(r"\b(emea|apac|latam|asia[- ]pacific|europe|african?|middle east|mena|gulf|"
                              r"latin america|indo-pacific|nordics|dach|benelux|gcc|sub-saharan|international|"
                              r"global|foreign|overseas|cross-border|country|regional)\b", re.I)
STRONG_INTL_RX = re.compile(
    r"foreign (government|ministr|militar|partner|polic|affairs)|ministr(y|ies) of|embass(y|ies)|consulate|"
    r"diplomat|multilateral|bilateral|international organi[sz]ations?|\bnato\b|allied (nations|partners|governments)|"
    r"partner nations|foreign military sales|\bfms\b|geopolit|political risk|country risk|sovereign|"
    r"international development|global development|\busaid\b|donor|in-country|overseas (posting|assignment|travel)|"
    r"travel internationally|international travel|cross-border|market entry|new markets? (abroad|internationally)|"
    r"(emea|apac|latam|asia-pacific|indo-pacific|europe|middle east|africa)\b|world bank|united nations|"
    r"ministries|host[- ]nation|export control|\bitar\b|internationali[sz]ation|global expansion|"
    r"international (expansion|markets?|partners?|customers|clients|programs?|operations|affairs|security)", re.I)
GLOBAL_EMPLOYER_PUFFERY_RX = re.compile(r"(global (leader|company|organization|footprint|presence|team|workforce)|"
                                        r"offices (worldwide|around the world|in \d+ countries)|"
                                        r"operat(e|es|ing) in \d+ countries|worldwide|around the globe|across the globe)", re.I)
CLINICAL_RESEARCH_TITLE_RX = re.compile(r"clinical (research|trial|study|studies)|\bcra\b|\bcrc\b|study (manager|start)|"
                                        r"clinical site|clinical monitor|research coordinator", re.I)


def international(job: dict) -> dict:
    """Genuine international scope. 'Global' in the employer description is not scope."""
    title = job.get("title") or ""
    country = (job.get("country") or "united states").lower()
    abroad = country not in ("", "united states", "us", "usa")
    desc = GLOBAL_EMPLOYER_PUFFERY_RX.sub(" ", (job.get("description") or "")[:10000])
    signals = {m.group(0).lower() for m in STRONG_INTL_RX.finditer(desc)}
    title_intl = bool(re.search(r"\b(international|global|foreign|diplomat|embassy|country|overseas|cross-border|"
                                r"emea|apac|latam|europe|asia|africa|middle east|nato|geopolit|political risk)\b", title, re.I))
    if CLINICAL_RESEARCH_TITLE_RX.search(title) and not abroad:
        # Andrew 12/30: a domestic clinical-research role is never international because the sponsor is global
        genuine = bool(re.search(r"\b(international|global) (clinical )?(trial|study|operations)\b", title, re.I)) and len(signals) >= 3
        return {"genuine": genuine, "abroad": False, "signals": sorted(signals)[:6], "points": 60 if genuine else 0}
    genuine = abroad or (title_intl and len(signals) >= 1) or len(signals) >= 3
    points = 100 if abroad else 85 if (title_intl and signals) else 70 if len(signals) >= 3 else 30 if signals else 0
    return {"genuine": genuine, "abroad": abroad, "signals": sorted(signals)[:6], "points": points if genuine else min(points, 30)}


# ---------------------------------------------------------------- lanes
# titles that are international relations on their own
IR_TITLE_RX = re.compile(r"foreign (policy|affairs|government|service)|diplomac|diplomat|embassy|geopolit|political risk|"
                         r"country risk|international (relations|affairs|security|development|organi[sz]ation|policy|"
                         r"programs?|engagement|cooperation)|global (development|policy|affairs)|"
                         r"strategic intelligence|intelligence analyst|program officer|programme officer|chief of party", re.I)
# description vocabulary: counts only when the role is also genuinely international (>= 2 distinct)
IR_RX = re.compile(r"foreign (policy|affairs|government)|diplomac|geopolit|political risk|country risk|"
                   r"international (relations|affairs|security|development|organi[sz]ations?|policy)|"
                   r"global (development|policy)|public[- ]private partnerships?|government relations|government affairs|"
                   r"public policy|multilateral|development finance|democracy|rule of law|sanctions|"
                   r"think tank|ministr(y|ies)|embass(y|ies)|bilateral|treaty|trade policy|export control", re.I)
DEFENSE_RX = re.compile(r"\bdefen[cs]e\b|national security|\bgovernment\b(?! affairs| relations)|\bdod\b|department of (war|defense)|\bnatsec\b|"
                        r"military|warfighter|armed forces|\bmod\b|ministry of defen|foreign military|\bfms\b|"
                        r"\bnato\b|allied|intelligence community|government partnerships?|public sector|"
                        r"federal (programs?|civilian|government)|mission (partner|program|success|operations)|"
                        r"\busg\b|u\.s\. government|homeland", re.I)
NON_IR_TITLE_RX = re.compile(r"regulatory|clinical|medical|equity programs?|stock|payroll|employee|benefits|"
                                r"people|hr\b|talent|billing|revenue|sales|marketing|paid media|brand", re.I)
GHS_RX = re.compile(r"humanitarian|global health|health security|emergency (response|management|operations)|"
                    r"medical (assistance|evacuation|security|operations center)|medevac|evacuat|outbreak|"
                    r"pandemic|epidemic|biosecurity|biodefense|disaster (response|relief|management)|crisis (response|management)|refugee|"
                    r"travel (risk|security)|duty of care|relief", re.I)
BD_RX = re.compile(r"business development|partnerships?|alliances?|market (expansion|entry|development)|"
                   r"expansion|go[- ]to[- ]market|\bgtm\b|country manager|launch|new markets|commercial lead|"
                   r"strategic accounts|channel", re.I)
HEALTH_AI_RX = re.compile(r"healthcare|health care|health system|clinical|medical|patients?\b|biotech|pharma|therapeut|"
                          r"life science|diagnostic|genom|drug discovery|\bai\b|artificial intelligence|"
                          r"machine learning|\bllms?\b|foundation models?", re.I)
OPS_RX = re.compile(r"operations|program|project|chief of staff|strategy|biz ?ops|deployment|implementation|"
                    r"special projects|launch|general manager|delivery", re.I)


def _distinct(rx: re.Pattern, text: str) -> set[str]:
    return {m.group(0).lower() for m in rx.finditer(text)}


def lane(job: dict, intl: dict | None = None) -> str:
    title = job.get("title") or ""
    text = title + " " + (job.get("description") or "")[:8000]
    emp = job.get("employer") or ""
    intl = intl or international(job)
    t_lane, _ = target(emp)
    # senior clinical research / clinical program management (titles only; domestic clinical never becomes 'ir')
    if CLINICAL_RESEARCH_TITLE_RX.search(title):
        return "clinical"
    if GHS_RX.search(title) or (t_lane == "ghs" and (GHS_RX.search(text) or intl["genuine"])) \
            or len(_distinct(GHS_RX, text)) >= 3 and intl["genuine"]:
        return "ghs"
    if t_lane == "defense" or DEFENSE_RX.search(title) or len(_distinct(DEFENSE_RX, text)) >= 3:
        return "defense"
    if t_lane == "ir" or IR_TITLE_RX.search(title) or (intl["genuine"] and len(_distinct(IR_RX, text)) >= 2
                                                        and not NON_IR_TITLE_RX.search(title)):
        return "ir"
    if BD_RX.search(title) and (intl["genuine"] or re.search(r"market (expansion|entry)|new markets|expansion", text, re.I)):
        return "intl_bd"
    venture = (job.get("source") or "").startswith("vc_") or t_lane == "vc_health_ai"
    if venture and (t_lane == "vc_health_ai" or HEALTH_AI_RX.search(title) or len(HEALTH_AI_RX.findall(text)) >= 4) \
            and (OPS_RX.search(title) or BD_RX.search(title)):
        return "vc_health_ai"
    if BD_RX.search(title) and intl["genuine"]:
        return "intl_bd"
    if intl["genuine"] and OPS_RX.search(title):
        if NON_IR_TITLE_RX.search(title):
            return "other"
        return "ir" if len(_distinct(IR_RX, text)) else "intl_bd" if BD_RX.search(text) else "other"
    return "other"


# ---------------------------------------------------------------- resume versions (7)
RESUME_VERSIONS = {
    "intl_affairs": "International Affairs and Diplomacy",
    "natsec_defense": "National Security and Defense",
    "global_health_security": "Global Health Security",
    "healthtech_ai": "Healthcare Technology and AI",
    "partnerships_bd": "Strategic Partnerships and Business Development",
    "exec_program_ops": "Executive and Program Operations",
    "clinical_leadership": "Clinical Research Leadership",
}


def resume_version(job: dict, ln: str) -> str:
    title = job.get("title") or ""
    if ln == "clinical":
        return "clinical_leadership"
    if BD_RX.search(title) and ln != "ghs":
        return "partnerships_bd"
    if re.search(r"chief of staff|biz ?ops|business operations|strategy (and|&) operations|special projects|"
                 r"general manager", title, re.I):
        return "exec_program_ops"
    return {"ir": "intl_affairs", "defense": "natsec_defense", "ghs": "global_health_security",
            "vc_health_ai": "healthtech_ai", "intl_bd": "partnerships_bd"}.get(ln, "exec_program_ops")


# ---------------------------------------------------------------- scoring + gate
def comp_points(c: dict) -> float:
    hi, mid = c.get("annual_max"), c.get("annual_mid")
    if mid is None:
        return 55.0   # unknown: neutral-low; never rewarded as if high
    x = max(mid, min(hi or mid, FLOOR_USD))  # a range reaching the floor is negotiable to it
    if x >= TARGET_HI:
        return 100.0
    if x >= TARGET_LO:
        return 75 + 25 * (x - TARGET_LO) / (TARGET_HI - TARGET_LO)
    if x >= FLOOR_USD:
        return 55 + 20 * (x - FLOOR_USD) / (TARGET_LO - FLOOR_USD)
    return max(5.0, 55 * x / FLOOR_USD - 10)


EQUITY_POINTS = {"confirmed": 100, "rsu_likely": 70, "speculative": 55, "not_applicable": 50, "none": 20}
WEIGHTS_V3 = {"comp": 0.25, "interview": 0.25, "advancement": 0.15, "international": 0.15, "equity": 0.10, "employer": 0.10}


def evaluate(job: dict, interview: float, fit: float) -> dict:
    """Everything v3 knows about a posting. `interview` and `fit` come from the existing scorer/semantic review."""
    intl = international(job)
    ln = lane(job, intl)
    c = comp(job)
    eq = equity(job)
    sen = seniority(job.get("title") or "")
    t_lane, tier = target(job.get("employer") or "")
    employer_pts = {1: 100, 2: 80}.get(tier, 55)
    eq_pts = EQUITY_POINTS[eq["status"]] + (8 if eq["bonus"] else 0) + (6 if eq["uncapped"] else 0)
    # interview conversion: existing model, blended with fit; stretch titles and far-off seniority cost
    conv = 0.6 * interview + 0.4 * fit - (15 if sen["level"] == "stretch" else 0)
    sub = {"comp": round(comp_points(c)), "interview": round(max(0, min(100, conv))), "advancement": sen["points"],
           "international": intl["points"], "equity": min(100, eq_pts), "employer": employer_pts}
    total = _total(sub, ln)
    return {"lane": ln, "lane_label": LANE_LABEL[ln], "international": intl, "comp": c, "equity": eq,
            "seniority": sen, "target_tier": tier, "resume_version": resume_version(job, ln),
            "v3_subscores": sub, "v3_score": round(max(0.0, total), 1)}


def _total(sub: dict, ln: str) -> float:
    total = sum(WEIGHTS_V3[k] * v for k, v in sub.items())
    return round(max(0.0, total - (15 if ln == "other" else 0)), 1)


def rescore(ev: dict, interview: float, fit: float) -> dict:
    """Re-blend conversion after the semantic review refined interview likelihood and fit."""
    ev = dict(ev, v3_subscores=dict(ev["v3_subscores"]))
    conv = 0.6 * interview + 0.4 * fit - (15 if ev["seniority"]["level"] == "stretch" else 0)
    ev["v3_subscores"]["interview"] = round(max(0, min(100, conv)))
    ev["v3_score"] = _total(ev["v3_subscores"], ev["lane"])
    return ev


# functions outside his documented experience (the fact guard would never let a resume claim them)
FUNCTION_EXCLUDE_RX = re.compile(r"\b(engineer|engineering manager|developer|software|scientist|\bbie\b|machinist|"
                                 r"technologist|designer|recruiter|sourcer|accountant|controller|tax|payroll|counsel|"
                                 r"attorney|paralegal|nurse|\brn\b|physician|pharmacist|therapist|account executive|"
                                 r"sales development|\bsdr\b|\bbdr\b|copywriter|editor|data scientist|researcher\b|"
                                 r"research scientist|member of technical staff)\b", re.I)


def gate(job: dict, ev: dict) -> tuple[str, str]:
    """('qualify'|'reject'|'review'|'hold', reason). 'review' = separate below-floor IR review queue;
    'hold' = outside the allocation, never used to fill a quota."""
    sen, c, ln = ev["seniority"], ev["comp"], ev["lane"]
    if FUNCTION_EXCLUDE_RX.search(job.get("title") or "") and not re.search(r"program manager|operations manager|"
                                                                            r"chief of staff", job.get("title") or "", re.I):
        return "reject", f"v3 function: outside documented experience ({job.get('title')})"
    if sen["level"] == "excluded":
        return "reject", f"v3 seniority: routine coordinator / technician / assistant / entry-level / junior title ({job.get('title')})"
    if ln == "clinical" and not re.search(r"manager|director|lead|head|principal|senior|sr\.?|program", job.get("title") or "", re.I):
        return "reject", "v3: clinical lane takes senior clinical research / clinical program management only"
    top = c.get("annual_max")
    if top is not None and top < FLOOR_USD:
        if ln == "ir" and (ev["target_tier"] == 1 or ev["international"]["genuine"]) and sen["level"] in ("priority", "mid", "stretch"):
            return "review", f"v3: exceptional international-affairs role below ${FLOOR_USD//1000}K (top ${top:,.0f}) -> separate review queue"
        return "reject", f"v3 comp: advertised top of range ${top:,.0f}/yr (annualized) under the ${FLOOR_USD//1000}K minimum"
    if ln == "other":
        return "hold", "v3: outside the six allocation lanes"
    return "qualify", f"v3 {ln} score {ev['v3_score']}"


def allocate(total: int) -> dict[str, int]:
    """Largest-remainder split of `total` applications across lanes."""
    raw = {k: total * v for k, v in LANES.items()}
    out = {k: int(v) for k, v in raw.items()}
    for k in sorted(raw, key=lambda k: raw[k] - out[k], reverse=True)[: total - sum(out.values())]:
        out[k] += 1
    return out
