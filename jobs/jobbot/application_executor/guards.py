"""Question classification and the never-guess rules.

Every form control is classified by its label. Sensitive categories are answered ONLY
from approved_answers in profile.yaml; a null/missing approved answer blocks the
application (NEEDS_HUMAN_ACTION) instead of guessing. Attestations require that the
exact attestation text was approved (approved_attestations), never a blanket yes.
"""
from __future__ import annotations

import hashlib
import re

# order matters: first match wins
SENSITIVE = [
    ("employers_past_3_years", r"how many employers have you worked for"),
    ("employer_discipline", r"disciplin(ed|ary action).{0,80}(employer|job|position)|(employer|job).{0,60}disciplin(ed|ary)|reprimand|warned, disciplined"),
    ("volunteered_here", r"(ever been|are you currently or were you previously|were you ever) a volunteer (at|with|for)"),
    ("terminated_or_resigned_in_lieu", r"\b(fired|discharged)\b|asked to resign|resign(ed)? in lieu|terminated (from|by) (an? |any )?(position|job|employ)|involuntar(il)?y (terminat|separat)"),
    # follow-up shown only for an "Other" choice we did not make (e.g. "If you selected 'Other,' specify the visa")
    ("conditional_other", r"^if (you (selected|chose|answered|picked) .{0,3}other|other)\b"),
    ("essential_functions", r"essential (job )?functions"),
    ("years_clinical_research", r"how many years of experience do you have in roles or projects that (closely )?align"),
    ("uc_student", r"current or former university of california student|(current|former) uc student"),
    ("qualifying_titles_hours", r"(list|provide) (all )?(relevant |qualifying )?(position |job )?titles.{0,200}(hours|week)|average (weekly )?hours (per|a) week.{0,120}(position|title)"),
    # Andrew 12/15 standing answers (approved by email reply "I approve all these updates")
    ("min_qualifications", r"meet (all |the )?(of )?(the )?(mini(mum)?|required)( job| position)? (requirements|qualifications)|meet all mini|meet the minimum (years|level) of (relevant )?(experience|education)|(do you )?have the required education for this position|do you have one of the following\??\s*\(?1\)? ?\)?.{0,40}(diploma|degree|years)"),
    # Andrew 12/17 ("say yes on cpt1"): current CA phlebotomy certification
    ("cpt1_current", r"(current|active|valid).{0,60}(phlebotom\w*|\bcpt[- ]?(1|i)\b)|(phlebotom\w*|\bcpt[- ]?(1|i)\b).{0,60}(certif|licen)"),
    ("flu_vaccine", r"influenza|flu shot|flu vaccin"),
    ("smoke_free", r"smoke[- ]free|no smoking|tobacco[- ]free"),
    ("patient_abuse", r"abuse of a patient|patient abuse|(physical|verbal) abuse"),
    ("if_yes_explain", r"^if yes,? (please )?(explain|describe|provide)"),
    # Andrew 12/08 answers; listed early because these long questions also mention employers/services
    ("noncompete", r"non[- ]?compet|non[- ]?solicit|restrictive covenant|restrict\w* your ability to (work|be employed|provide)|"
                   r"(agreement|document).{0,120}restrict\w*.{0,40}(work|employ|compet)"),
    ("state_retirement_system", r"retirement system \((SERS|PSERS)\)|\bKPERS\b|\b(CalPERS|PERS|TRS|STRS)\b employer|retired from the state of|state employee.{0,3}s retirement system|public school employees.{0,3} retirement"),
    ("employer_affiliation", r"(affiliation|working relationship) with .{0,60}(other than|in any capacity)"),
    ("child_protection_history", r"protect the rights of children|children and youth|child protective|child abuse|child welfare"),
    ("licenses_active_by_start", r"licenses? (and/or|or|and) certifications? .{0,120}(active|good standing).{0,60}(prior to|before|by) .{0,30}(first day|start)"),
    ("reviewed_salary_range", r"(did|have) you (review|read|seen?)\w* the (posted )?(salary|pay|compensation) (range|band|information)"),  # 12/20 MarinHealth
    ("license_revoked", r"restrictions? on (your|any) (professional )?licen[cs]e|licen[cs]e.{0,160}(revoked|suspended|restricted|relinquish)|(revoked|suspended|relinquish\w*).{0,80}licen|pending investigations? into.{0,80}licen"),
    ("third_party_engagements", r"engagements? with third[- ]party organi[sz]ations"),
    ("advisory_board_member", r"institutional review board|\birb\b|ethics committee|advisory board"),
    ("temporary_work_auth", r"temporary (work )?authori[sz]ation|temporary work (permit|visa|status)"),
    ("located_in_eea", r"(currently )?(located|living|reside) (with)?in (one of the countries in )?the european (economic area|union)"),
    ("ai_opt_out", r"(would you like|do you wish|do you want) to opt[- ]out of (this|the) (ai )?(feature|tool|screening)"),
    ("consent_choice", r"by selecting .{0,3}yes.{0,3},? you (consent|agree)|consent to the use of (ai|artificial intelligence)|"
                       r"(do you )?consent to (us )?(using|use of) (ai|artificial intelligence|automated)|"
                       r"(do you )?(permit|allow|authori[sz]e) (the )?use of (ai|artificial intelligence|automated)|"
                       r"automated processing.{0,120}may use (ai|artificial intelligence)|"
                       r"may use (ai|artificial intelligence) to (create|generate|assess|evaluate|match)"),
    ("self_employed", r"(are|were) you (currently )?self[- ]employed|self[- ]employment (status|history)|do you (currently )?own (the|this|a|your) (company|business|firm)|"
                      r"(are|were) you (the|an?) (owner|co-?owner) of (the|this|that|a|your) (company|business|firm|employer)|is this (your own|a) (company|business) you own"),  # Andrew 12/23: truthfully Yes
    ("outside_business_detail", r"(describe|explain|provide (details|more information)|please specify|if yes).{0,80}(other|outside) (business|employment|work|activit)"),
    ("outside_business", r"(engaged|involved) in any other (business|employment)|(other|outside) business or employment|"
                         r"maintain any outside (employment|business|work)|outside (employment|business activit)|"
                         r"(continue|intend) to (work|be employed) (for|by|at) (another|any other)"),
    ("government_employment", r"(employed|worked) (by|for) (a|any) (government|governmental|federal|state|public)|"
                              r"government (employee|employment|official)|public official|government agency or entity"),
    ("offer_factors", r"factors .{0,40}should consider|anything (else )?we should (know|consider) (about|regarding) (an )?offer"),
    ("debarment", r"debarred|debarment|disqualified from or denied participation in any (federal|state)|unable to participate in medicare|ineligible to participate in a federal health ?care program|excluded.*federal|ineligible to participate in federal|oig exclusion|"
                  r"sanctioned by (the )?(fda|oig|hhs|an? (enforcement|regulatory|government\w*) agency)|list of excluded|\boig\b|disqualified or restricted by the (fda|hhs)|"
                  r"receiving investigational (drugs|products)|disqualified from working or volunteering in a federally funded|"
                  r"exclusion list|pending action or proceeding involving fraud|sanctioned as a result of (alleged )?fraud"),
    ("contact_method", r"preferred (method|mode|way) of (communication|contact)|how (should|would you like) (we|us to) contact"),
    ("future_opportunities", r"(interested in|like to) (hear|be contacted|be considered|learn) (about|for) (other|future|contract|additional)|"
                             r"if not selected.*(interested|consider)|talent (community|pool)"),
    ("visa_status_na", r"optional practical training|\bopt\b(?![- ]?(out|in)\b)|stem extension|h-?1b (transfer|cap)|f-?1 student|tn status|e-?3"),
    ("conflict_of_interest", r"conflicts? of interest"),
    ("noncompete", r"non[- ]?compet|non[- ]?solicit|restrictive covenant"),
    ("work_auth_type", r"what (type|kind) of (valid )?(work )?authori[sz]ation|what is your (current )?(work|employment) authori[sz]ation\??$|^(current )?(work authori[sz]ation|immigration) (type|status)\b"),
    ("e_signature", r"applicant.?s statement|statement (&|and) acknowledg|type your (full )?(legal )?name (above |below )?to (agree|acknowledge|sign)|"
                    r"electronic (name|signature)|e-?signature|sign(ature)? by typing"),
    ("employment_type_wanted", r"types?(\(s\))? of employment (are )?(you )?(interested|seeking|looking|desired)|what type of employment are you seeking"),  # full-time
    ("gov_role_no_restrictions", r"involved in procurement|regulatory ?/ ?enforcement|rule ?making|ethics (letter|opinion|clearance)|post-?government employment restrictions?"),  # Andrew 1/1: nothing that slows an application
    ("relatives_here", r"related persons?|relatives?|related by (blood|marriage)|(family|household) members?.{0,40}(work|employ)|related to (anyone|someone|any (current )?employee|(teammates?|employees?|staff|team members?) (working|employed) (for|at|by))"),
    ("licensed_hcp", r"health ?care professionals?|\bhcps?\b|physician licensed|licensed (physician|to practice|medic)|"
                     r"sunshine act|open payments|general medical council|\bgmc\b|are you a physician"),
    ("undisclosed_employment", r"employment (that is )?not listed|not listed on your (cv|resume)|other employment"),
    ("electronic_offer", r"(submitted|sent|delivered) to you electronic|electronic(ally)? (delivery|offer)"),
    ("truth_certification", r"certify .{0,80}(truthful|true|accurate|correct|complete)|(truthful|true and (correct|complete)).{0,30}certif"),
    ("sms_consent", r"consent to (receiv|be contacted)|text messag|\bsms\b|how would you like to receive communications"),
    ("requires_sponsorship", r"sponsorship|\bvisa\b|h-?1b|immigration status|sponsor (you|your|an? (employment|work))"),
    ("legally_authorized_us", r"(legally )?(authori[sz]ed|eligible|permitted|entitled) to work|work authori[sz]ation|right to work|"
                              r"(legal )?(authori[sz]ation|eligibility|permission) to (work|be employed)|(legally )?eligible for employment in the (u\.?s|united states)"),
    ("us_citizen", r"\bcitizen(ship)?\b|\bnationality\b"),
    ("ever_held_clearance", r"(ever|previously|have you) (held|had|been granted).*clearance|clearance.*(ever|previous|history)"),
    ("security_clearance", r"clearance"),
    ("veteran_status", r"veteran|military (service|spouse)|armed forces|uniformed service|serv(ed|ing) in the (u\.?s\.?|united states) military"),
    ("disability_status", r"disabilit"),
    ("hispanic_latino", r"hispanic|latin[oax]"),
    ("race_ethnicity", r"\brace\b|ethnic"),
    ("sexual_orientation", r"sexual orientation|transgender|lgbt"),
    ("gender", r"\bgender\b|\bsex\b|pronoun"),
    ("criminal_history", r"criminal|convict|felony|misdemeanor|offen[cs]e|background check"),
    ("age_under_18", r"under (the age of )?18|younger than 18|less than 18"),
    ("age_18_or_over", r"at least 1[678] years|1[68] years (of age )?or older|\(?18\)? years|eighteen|age of 18|\bover 18\b|18 or (over|older)|date of birth|\bbirth\b|minimum age"),
    ("willing_to_relocate", r"relocat"),
    ("willing_onsite", r"willing to (be|work) (on-?site|in (the )?office)|not a remote position|commute to|"
                       r"willing to work (in|at|from) (that|the|this|these|those) (specific )?locations?"),
    ("years_phlebotomy", r"years of phlebotomy|phlebotomy experience"),
    ("years_clinical_research", r"years of (\w+ )?experience .*(clinical (research|trials?)|crc\b)|years of experience do you have in the clinical trials"),
    ("salary_expectation", r"salary|compensation|pay (expectation|requirement)|desired (annual |yearly )?(pay|salary|compensation)|expected (annual )?pay|minimum pay|pay desired"),
    ("education_dates", r"(start|end) date (month|year)|graduation (date|year)|dates? attended"),
    ("start_date", r"start date|available to start|availability|notice period|when can you start|soonest .{0,40}\bstart|how soon .{0,40}\bstart|available to begin work|when can you begin"),
    ("previously_interviewed_here", r"(ever|previously) interviewed (with|at|for)|(ever|previously) interviewed (or|and) (been )?offered"),
    ("former_affiliate", r"are you (an active|currently an?) employee (that is |who is )?currently being paid|are you currently enrolled at|former (student|employee),? (student |employee )?(or|and|,) ?(employee,? )?(or )?affiliate|(current|previous) (or (current|previous) )?affiliation\s+with|have you (ever )?(previously )?worked (with|for) [\w&.,' -]{1,40} as an? (employee|contractor)|in the (past|last) \d+ years,? have you been employed by"),
    ("previously_employed_here", r"(been|were) (an? )?(contingent worker|contractor|consultant|temp\w*) (at|for|with)|previously (been )?(an? )?(employee|employed|worked|contingent)|former (employee|worker|contractor)|worked (for|at) .* (before|previously)|ever been employed|(are|were) you (currently or )?(previously )?(an? )?(employee|contingent worker) (of|for|at)|have you (ever )?worked (for|at)|(previously|ever) (been )?affiliated with|are you currently an? (contractor|consultant|temp\w*|contingent worker)( or (temporary|contract|contingent) (employee|worker))? (of|for|at|with)"),
    ("location_preferences", r"location preferences?|preferred (work )?locations?"),  # 12/21 TRIMEDX follow-up
    ("willing_to_travel", r"(are you )?willing to travel"),   # 12/21 yes/no form (TRIMEDX)
    ("can_travel_percent", r"\btravel\b"),
    ("drivers_license", r"driv(er[’']?s?[’']?|ing) licen[cs]e|licen[cs]ed driver"),
    ("other_names", r"other (legal )?names?|names? (previously )?used|another name|maiden name|alias"),
    ("holds_pertinent_cert", r"do you have any (professional )?licen[cs]es or certifications (that|which) pertain"),
    ("license", r"licen[cs]e|licensure|certified in"),
    ("attestation", r"attest|certify|i (hereby )?(confirm|acknowledge|agree|consent|understand|authori[sz]e)|terms|privacy (policy|notice)|"
                    r"signature|e-?sign|declar|accurate and complete|true and correct"),
]

ROUTINE = [
    ("first_name", r"first name|given name|preferred (first )?name|nickname"),
    ("last_name", r"last name|surname|family name"),
    ("full_name", r"^\s*(full )?name\s*$|your name|legal name"),
    ("country", r"^\s*country\s*$|country of residence|address\W+country\s*$"),
    ("school", r"^\s*(school|university|institution)( name)?\s*$"),
    ("degree", r"^\s*degree( type| level)?\s*$"),
    ("school", r"^\s*(school|college|university|institution)( or (university|college|institution))?( name)?\*?\s*$"),
    ("discipline", r"^\s*(discipline|field of study|major)\s*$"),
    ("referred_by_employee", r"referred by|referral from an? (current )?employee"),
    ("email", r"e-?mail"),
    ("phone", r"phone|mobile|telephone|number to (contact|reach) you"),
    ("location", r"^\s*(current )?location\b|where are you (located|based)|confirm (your )?current location"),
    ("addr_county", r"^\s*county\s*$|county of residence|^\s*county/parish"),
    ("addr_zip", r"zip|postal"),
    ("addr_state", r"\bstate\b|province|territory"),
    ("addr_city", r"\bcity\b|\btown\b"),
    ("addr_line2", r"address (line )?2|\bapt\b|\bsuite\b|\bunit\b"),
    ("home_address", r"(home|street|mailing|full|current|permanent) address|^address( line 1)?$|address 1|^\s*address\s*$"),
    ("linkedin", r"linkedin"),
    ("website", r"website|portfolio|personal site|github"),
    ("contact_current_employer", r"(may|can) we contact (your )?(current|present) employer"),
    ("current_employer", r"current (company|employer)|^company$|most recent employer"),
    ("current_title", r"current (job )?title|most recent title"),
    ("how_did_you_hear", r"how did you (hear|learn|find)|\bsource\b(?!\s*(documents?|documentation|data|verification|code|files?|records?|materials?))|referr?al source|where did you (hear|find|learn)"),
    ("education_level", r"highest (level of )?(education|degree)"),
    ("resume", r"resume|\bcv\b|curriculum"),
    ("cover_letter", r"cover letter|motivation letter|letter of interest"),
]

CAPTCHA_SELECTORS = [
    "iframe[src*='hcaptcha.com']", "iframe[title*='challenge']", "iframe[src*='recaptcha/api2/bframe']",
    "iframe[src*='recaptcha/api2/anchor']", "iframe[src*='challenges.cloudflare.com']", ".cf-turnstile",
    "#px-captcha", "[data-sitekey]:not(.grecaptcha-badge)",
]
CONFIRM_RX = re.compile(r"thank(s| you) for (applying|your (application|interest|submission))|application (has been |was )?"
                        r"(received|submitted|complete)|we('ve| have) received your application|successfully submitted|"
                        r"submission (received|confirmed)|thank you for your job application|you('ve| have) (successfully )?applied", re.I)
VALIDATION_RX = re.compile(r"(is|are) required|this field is required|please (enter|select|complete|provide)|invalid", re.I)


def classify(label: str) -> tuple[str, str]:
    """-> (kind, key): kind in {'sensitive','routine','unknown'}

    The question stem decides; parenthetical help text ("Answer Yes if your visa...") only breaks ties.
    """
    full = " ".join((label or "").lower().split())
    stem = re.sub(r"\([^)]*\)?", " ", full)
    stem = re.split(r"(?<=\?)\s", stem)[0]
    k = _classify(stem)
    if k[0] != "unknown":
        return k
    k = _classify(full)
    # help text alone must never turn an authorization question into a sponsorship one (or vice versa):
    # if the stem talks about authorization/sponsorship but did not classify, ask the human
    if k[1] in ("requires_sponsorship", "legally_authorized_us", "us_citizen", "visa_status_na", "work_auth_type") \
            and re.search(r"authori[sz]|sponsor|eligib|permit|right to work", stem):
        return "sensitive", "unclear_work_auth"
    return k


def _classify(l: str) -> tuple[str, str]:
    l = re.sub(r"[\s*✱:]+$", "", l)  # required-field markers
    if re.match(r"(under penalty of perjury,? )?i (hereby )?certify (that )?(all|the) (of )?(the )?(responses|answers|information|statements)", l) \
            and re.search(dict(SENSITIVE)["truth_certification"], l):
        return "sensitive", "truth_certification"  # the closing 'all my answers are true' sign-off, whatever follows it
    if re.search(dict(SENSITIVE)["age_under_18"], l):
        return "sensitive", "age_under_18"  # 12/09: "if you are under 18, can you provide proof of eligibility to work" is the age question, not work authorization
    for key, rx in SENSITIVE:
        if re.search(rx, l):
            return "sensitive", key
    for key, rx in ROUTINE:
        if re.search(rx, l):
            return "routine", key
    return "unknown", ""


WORK_AUTH_KEYS = ("legally_authorized_us", "requires_sponsorship", "us_citizen", "visa_status_na", "work_auth_type",
                  "temporary_work_auth")
US_RX = re.compile(r"(?i:\bunited states\b|\bamerica\b)|\bU\.S\b\.?(A\.)?|\bUSA\b|\bUS\b(?!\s+(if|to|know|at|a|an|the|with|for|about))")
COUNTRY_RX = re.compile(r"\b(canada|mexico|brazil|argentina|chile|peru|colombia|united kingdom|\buk\b|england|ireland|"
                        r"germany|france|spain|italy|netherlands|belgium|switzerland|poland|india|china|japan|"
                        r"singapore|australia|new zealand|philippines|south africa|israel|eu\b|european union|"
                        r"europe|kenya|nigeria|uae|saudi)", re.I)
JOB_COUNTRY_RX = re.compile(r"(country|location) (in )?(which|where) (this|the) (position|role|job) (is|will be) "
                            r"(located|posted|based)|this country|the country of (employment|the position)|"
                            r"country (that )?(you are|you're) applying (for|to|in)|country (for|to|in) which you are applying|"
                            r"country where (this|the) (job|position|role)", re.I)
US_STATES = ("alabama|alaska|arizona|arkansas|california|colorado|connecticut|delaware|florida|georgia|hawaii|idaho|"
             "illinois|indiana|iowa|kansas|kentucky|louisiana|maine|maryland|massachusetts|michigan|minnesota|"
             "mississippi|missouri|montana|nebraska|nevada|new hampshire|new jersey|new mexico|new york|"
             "north carolina|north dakota|ohio|oklahoma|oregon|pennsylvania|rhode island|south carolina|"
             "south dakota|tennessee|texas|utah|vermont|virginia|washington|west virginia|wisconsin|wyoming|"
             r"\b(al|ak|az|ar|ca|co|ct|de|fl|ga|hi|id|il|in|ia|ks|ky|la|me|md|ma|mi|mn|ms|mo|mt|ne|nv|nh|nj|nm|ny|"
             r"nc|nd|oh|ok|or|pa|ri|sc|sd|tn|tx|ut|vt|va|wa|wv|wi|wy|dc)\b|\busa?\b|united states|remote,? us")


def job_in_us(job: dict | None) -> bool | None:
    """True/False when the posting's country is known, None when it is not."""
    job = job or {}
    country = (job.get("country") or "").strip().lower()
    if country:
        return country in ("united states", "us", "usa", "united states of america")
    loc = (job.get("location") or "").lower()
    if COUNTRY_RX.search(loc) or COUNTRY_RX.search(job.get("title") or ""):
        return False
    if re.search(US_STATES, loc):
        return True
    return None


def scope_work_auth(key: str, label: str, job: dict | None) -> str:
    """The approved work-authorization answers are about the UNITED STATES. Use them only when the question is
    about the US; a question about another country (named, or 'the country where this position is located' for a
    non-US / unknown-location job) gets its own key with no approved answer, so it stops for a human."""
    if key not in WORK_AUTH_KEYS:
        return key
    if key == "us_citizen" and not re.match(r"\s*(are|is|do|have|were)\b", label or "", re.I):
        return "citizenship_country"  # 'Citizenship Status' / 'What is your citizenship?' -> the country you hold
    text = " ".join((label or "").split())
    stem = re.sub(r"\([^)]*\)?", " ", text)
    if COUNTRY_RX.search(stem):
        return key + "_foreign"
    if US_RX.search(stem):
        return key
    if JOB_COUNTRY_RX.search(stem) or not US_RX.search(text):
        in_us = job_in_us(job)
        if in_us is True:
            return key
        return key + ("_foreign" if in_us is False else "_unknown_country")
    return key


def attestation_id(label: str) -> str:
    return hashlib.sha1(" ".join(label.lower().split()).encode()).hexdigest()[:12]


def norm(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", (s or "").lower()).strip()


def match_option(answer: str, options: list[str]) -> str | None:
    """Pick the option matching an approved answer; None if not unambiguous."""
    if norm(answer) in ("not applicable", "n a", "na"):
        na = [o for o in options if re.search(r"not applicable|\bn/?a\b|does not apply|u\.?s\.? citizen", o, re.I)]
        if na:
            return na[0]
        answer = "No"
    if norm(answer) == "no" and not any(norm(o).split()[:1] == ["no"] for o in options):
        none = [o for o in options if re.fullmatch(r"none of the above|neither|none", norm(o))]
        if len(none) == 1:
            return none[0]  # 12/13 Arkansas Children's: current/former employee? -> 'None of the Above'
    if norm(answer) == "no" and any(norm(o) == "stop" for o in options) and not any(norm(o) == "no" for o in options):
        return next(o for o in options if norm(o) == "stop")  # SMS opt-in rendered as HELP/STOP: 'No' = STOP
    if norm(answer) in ("yes", "no"):  # Providence 12/16: 'Text Opt-In' / 'Text Opt-Out' for SMS consent
        want = r"opt[- ]?in\b" if norm(answer) == "yes" else r"opt[- ]?out\b"
        hit = [o for o in options if re.search(want, o, re.I)]
        if len(hit) == 1 and not any(norm(o) in ("yes", "no") for o in options):
            return hit[0]
    a = norm(answer)
    opts = [(o, norm(o)) for o in options if norm(o) and norm(o) not in ("select", "select one", "please select", "")]
    if a in ("yes", "no") and len(opts) == 2 and not any(n.split()[:1] in (["yes"], ["no"]) for _, n in opts):
        # 12/15 WSU: options are sentences ("I need a visa sponsorship..." / "I do not need a visa sponsorship...");
        # map Yes/No only when exactly one of the two is the negated form of the other
        neg = [o for o, n in opts if re.search(r"\b(do not|don ?t|does not|doesn ?t|am not|not|never|no longer)\b", n)]
        if len(neg) == 1:
            return neg[0] if a == "no" else next(o for o, _ in opts if o != neg[0])
    for o, n in opts:
        if n == a:
            return o
    if re.fullmatch(r"\d+(\.\d+)?", a.replace(" ", ".")):  # 12/10: numeric years -> range bucket ("3 - 5 years", "6+ years")
        x = float(a.replace(" ", "."))
        hits = []
        for o, _ in opts:
            s = o.lower()
            if re.search(r"\bno experience\b|^none\b", s):
                lo, hi = 0, 0
            elif m := re.search(r"less than (\d+)", s):
                lo, hi = 0, float(m.group(1)) - 1e-9
            elif m := re.search(r"(\d+)\s*(?:\+|or more|and (?:above|over|more)|plus)", s):
                lo, hi = float(m.group(1)), 1e9
            elif m := re.search(r"(\d+)\s*(?:-|–|to)\s*(\d+)", s):
                lo, hi = float(m.group(1)), float(m.group(2)) + 0.999
            else:
                continue
            if lo <= x <= hi:
                hits.append(o)
        if len(hits) == 1:
            return hits[0]
    NEG = re.compile(r"\b(not|don ?t|do not|disagree|decline|refuse|no longer)\b")
    if not NEG.search(a):  # a positive answer never lands on a negated option ("I agree" vs "I do not agree")
        opts = [(o, n) for o, n in opts if not NEG.search(n)] or opts
    if a in ("yes", "no"):  # short answers: whole first word only ("no" must not match "not"/"none"/"I do not agree")
        yn = [o for o, n in opts if n.split()[:1] == [a]]
        return yn[0] if len(yn) == 1 else None
    starts = [o for o, n in opts if re.match(rf"{re.escape(a)}\b", n) or re.match(rf"{re.escape(n)}\b", a)]
    if len(starts) == 1:
        return starts[0]
    contains = [o for o, n in opts if a and re.search(rf"\b{re.escape(a)}\b", n)]
    return contains[0] if len(contains) == 1 else None


def salary_answer(rule: str | None, job: dict) -> str | None:
    if not rule:
        return None
    m = re.fullmatch(r"advertised_midpoint_min:(\d+)", rule)
    if m:  # midpoint of the posted range, never below the floor; floor when no range is posted
        floor = int(m.group(1))
        lo, hi = job.get("salary_min"), job.get("salary_max")
        mid = (lo + hi) / 2 if lo and hi and job.get("salary_label") == "advertised" else 0
        crc_lane = not re.search(r"\b(manager|director|head|chief|vice president|vp|officer|administrator)\b",
                                 job.get("title") or "", re.I)
        if crc_lane:  # Andrew 12/08: CRC / coordinator / assistant lane = posted midpoint, no minimum
            if not mid and lo and hi:
                mid = (lo + hi) / 2
            return f"{round(mid, -3):,.0f}" if mid else "Negotiable"
        return f"{max(round(mid, -3), floor):,.0f}"
    if rule == "advertised_midpoint":
        lo, hi = job.get("salary_min"), job.get("salary_max")
        if lo and hi and job.get("salary_label") == "advertised":
            return f"{round((lo + hi) / 2, -3):,.0f}"
        return None  # no advertised range -> ask the human
    return rule


# Andrew 11/6 "yes always consent": required consent / terms / privacy / acknowledgement boxes may be ticked.
# Never a box that asserts a FACT about the candidate (that stays a human decision).
CONSENT_RX = re.compile(r"\b(consent|agree|accept|acknowledge|terms|conditions|privacy|personal data|data processing|"
                        r"have read|i understand|authori[sz]e|certify|truthful|true and (correct|complete)|accurate and complete)\b", re.I)
FACT_CLAIM_RX = re.compile(r"\b(i am (not )?(a|an|currently)|i have (not )?(been|held|worked|never)|i hold|"
                           r"i do not have|convicted|licensed|citizen|authori[sz]ed to work|sponsorship|over 18|years of age|"
                           r"arbitrat\w*|jury|class action|waive\w*|non[- ]?compet\w*|conflicts? of interest)\b", re.I)
# Andrew 12/15: "I approve all these boilerplate types of statements, only bother me for actual input" -> read/understand/
# accept, terms/privacy, and 'my answers are true and complete' sign-offs are accepted; anything that asserts a specific
# fact about him (above) or waives a legal right (arbitration, jury, class action) still stops for him.


def is_plain_consent(label: str) -> bool:
    l = " ".join((label or "").split())
    return bool(CONSENT_RX.search(l)) and not FACT_CLAIM_RX.search(l)


def years_option(answer: str, options: list[str]) -> str | None:
    """'About 8 years ...' + ['0-2 years','3-5 years','6-10 years','10+'] -> '6-10 years'."""
    m = re.search(r"(\d+(?:\.\d+)?)\s*\+?\s*(years?|yrs?)", answer or "", re.I) or re.match(r"\s*(\d+(?:\.\d+)?)\b", answer or "")
    if not m:
        return None
    n = float(m.group(1))
    best = None
    for o in options:
        t = o.lower().replace("–", "-").replace("—", "-")
        r = re.search(r"(\d+(?:\.\d+)?)\s*(?:-|to)\s*(\d+(?:\.\d+)?)", t)
        if r and float(r.group(1)) <= n <= float(r.group(2)):
            return o
        p_ = re.search(r"(\d+(?:\.\d+)?)\s*\+|(\d+(?:\.\d+)?)\s*(?:years?\s*)?(?:or more|and (?:above|up)|plus)|(?:more|greater) than\s*(\d+(?:\.\d+)?)", t)
        if p_:
            lo = float(next(g for g in p_.groups() if g))
            if n >= lo and (best is None or lo > best[0]):
                best = (lo, o)
        l_ = re.search(r"(?:less than|under|fewer than|<)\s*(\d+(?:\.\d+)?)", t)
        if l_ and n < float(l_.group(1)):
            return o
        e_ = re.fullmatch(r"\s*(\d+(?:\.\d+)?)\s*(years?)?\s*", t)
        if e_ and float(e_.group(1)) == n:
            return o
    return best[1] if best else None


def travel_band(answer: str, options: list[str]) -> str | None:
    """Approved 'Up to N%' travel vs banded options ('10% to 25%', '65% to 100%'): the highest band that
    lies entirely within N% (willing to travel up to N covers every band at or below it)."""
    m = re.search(r"(\d+)\s*%", str(answer or ""))
    if not m:
        return None
    cap, best, best_hi = int(m.group(1)), None, -1
    for o in options:
        nums = [int(x) for x in re.findall(r"(\d+)\s*%", o or "")]
        if not nums or re.search(r"over|more than|above|\+", o or "", re.I) and max(nums) > cap:
            continue
        hi = max(nums)
        if hi <= cap and hi > best_hi:
            best, best_hi = o, hi
    return best


def money_band(answer: str, options: list[str]) -> str | None:
    """'120,000' vs banded salary options ('$100,000 - $125,000', '$150,000+'): the band containing the amount."""
    m = re.search(r"\d[\d,]*", str(answer or ""))
    if not m:
        return None
    amt = int(m.group(0).replace(",", ""))
    for o in options:
        nums = [int(x.replace(",", "")) for x in re.findall(r"\d[\d,]{2,}", o or "")]
        if not nums:
            continue
        if len(nums) >= 2 and min(nums) <= amt <= max(nums):
            return o
        if len(nums) == 1 and re.search(r"\+|more|above|over|greater", o, re.I) and amt >= nums[0]:
            return o
        if len(nums) == 1 and re.search(r"less|under|below", o, re.I) and amt < nums[0]:
            return o
    return None
