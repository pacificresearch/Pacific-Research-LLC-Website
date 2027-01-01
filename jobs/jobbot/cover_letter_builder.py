"""Employer-specific cover letters (200-350 words) from documented achievements only.

Structure: specific opening (employer + exact title + the posting's own focus) -> 2-3
documented achievements chosen for relevance -> connection to the organization's work
as the POSTING describes it (never an invented personal motivation) -> close.
Optional Claude polish is accepted only if it passes the fact guard and word-count check.
"""
from __future__ import annotations

import hashlib
import re
import shutil
import subprocess
from datetime import date

from docx import Document
from docx.shared import Pt
from reportlab.lib.pagesizes import LETTER
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer
from xml.sax.saxutils import escape

from .config import path
from .evidence import fact_guard, profile

FOCUS = [
    (r"decentralized|remote trial|dct|virtual trial", "decentralized and hybrid trial delivery"),
    (r"infectious|vaccine|covid|antiviral", "infectious disease research"),
    (r"study start.?up|site activation", "study start-up and site activation"),
    (r"site monitoring|monitoring visit|clinical monitor|\bcra\b", "site monitoring and data quality"),
    (r"laborator|\blabs?\b|central lab|bioanalytic", "laboratory project delivery"),
    (r"site (operations|network|management)|research site", "research site operations"),
    (r"medical device|biomedical|medtech", "medical technology programs"),
    (r"humanitarian|refugee|emergency|crisis", "humanitarian health operations"),
    (r"global health|international|country office", "global health programs"),
    (r"health security|biosecurity|biodefense|preparedness|pandemic", "health security and preparedness"),
    (r"federal|government|dod|\bva\b|hhs", "federal health programs"),
    (r"partnership|alliance", "partnership development"),
    (r"program manag|project manag", "program delivery"),
    (r"clinical operations|clinical trial", "clinical trial operations"),
]


def needed(job: dict, category: str, score: float) -> tuple[bool, str]:
    t = (job.get("description") or "").lower()
    if re.search(r"cover letter (is )?(required|must)|(must|please) (include|submit|attach) a cover letter", t):
        return True, "required by employer"
    if re.search(r"cover letter", t):
        return True, "requested/encouraged in posting"
    if category == "C":
        return True, "international role"
    if re.search(r"manager|director|lead|chief", job["title"].lower()) and score >= 85:
        return True, "senior and competitive"
    if category == "B":
        return True, "explains transition beyond site-level research"
    return False, "not needed"


# The TITLE decides the focus first (12/03: description-wide matching produced "laboratory project delivery" for a
# clinical program manager because the posting mentioned a lab, and "federal health programs" for Amgen).
TITLE_FOCUS = [
    (r"medical equipment procurement", "medical equipment sourcing and procurement"),
    (r"distribution project management", "project coordination, scheduling and vendor management"),
    (r"fleet logistics operations", "logistics operations program management"),
    (r"consultant - capital medical equipment", "capital medical equipment planning and sourcing"),
    (r"senior consultant advisory services", "healthcare operations advisory and program delivery"),
    (r"strategy and transformation operations", "health plan strategy, transformation and operations"),
    (r"operations director i, satellite", "clinical site operations leadership"),
    (r"epidemiological surveillance", "public health surveillance program management"),
    (r"strategy execution", "strategy execution and program management"),
    (r"external care management", "care management operations and partner coordination"),
    (r"htm cybersecurity", "medical device security and healthcare technology management"),
    (r"federal energy|project management analyst", "federal program and project management support"),
    (r"emergency services coordinator", "emergency preparedness and response operations"),
    (r"strategic implementation|deputy director of strategy", "health program strategy, implementation and operations"),
    (r"safety operations manager", "hospital safety, accreditation readiness and operations"),
    (r"pharmacy implementations", "health plan program implementation and operations"),
    (r"carb-x|pace initiatives", "research program project management and funder coordination"),
    (r"equipment planner", "medical equipment planning, asset management and lifecycle accountability"),
    (r"healthcare operations (manager|facility administrator)|facility administrator", "healthcare facility operations and team leadership"),
    (r"procurement advisor|contract and procurement", "contracting, procurement and FAR compliance"),
    (r"office operations support", "office operations and program support"),
    (r"medical certification program", "health program operations and compliance"),
    (r"program manager 1b", "public health program operations"),
    (r"commercialization", "program launch and cross-functional project management"),
    (r"medicaid|enrollment program", "health plan program operations and compliance"),
    (r"justice systems", "behavioral health program project management"),
    (r"senior project manager - healthcare|project manager ii\b", "healthcare project management"),
    (r"capital equipment|program services manager", "medical equipment program management and supplier coordination"),
    (r"market operations manager", "healthcare market operations and team leadership"),
    (r"strategy (&|and) operations", "strategy and operations program management"),
    (r"transformative therapeutics", "translational research program management"),
    (r"director,? operations and infrastructure", "research institute operations, facilities and compliance"),
    (r"transfer center|patient transfer|logistics manager", "hospital operations, patient logistics and command-center coordination"),
    (r"assistant director.*programs", "cancer center program leadership and operations"),
    (r"service line operations manager", "outpatient clinic operations and team leadership"),
    (r"\bpmo\b|project management office", "project management office operations and portfolio coordination"),
    (r"clinic administrator|practice administrator|practice manager", "outpatient clinic operations and administration"),
    (r"special projects advisor", "executive special projects and cross-agency operations"),
    (r"analyst.*contracts|contracts? (analyst|specialist|manager)", "contract analysis, pricing and compliance"),
    (r"director of programs", "program leadership and operations"),
    (r"policy advisor", "policy, risk and compliance program work"),
    (r"group program manager", "program management and operations"),
    (r"data and research analyst|research analyst", "research data analysis and reporting"),
    (r"analyst i/ii|program and operations", "program and operations analysis"),
    (r"research (&|and) evaluation", "research and evaluation operations"),
    (r"\bdme\b|consign|durable medical equipment", "medical equipment program management and inventory accountability"),
    (r"operations analyst", "operations analysis and process improvement"),
    (r"manager,? operations.*(outpatient|clinic)|occupational medicine|clinic operations", "outpatient clinic operations and team leadership"),
    (r"project administrator", "clinical department project administration and operations"),
    # 12/30 any-field public-sector / operations titles
    (r"chief of staff", "executive operations and cross-agency program management"),
    (r"efficiency program manager|operational efficiency|process improvement", "operations improvement and program management"),
    (r"program implementation lead|implementation lead", "public health program implementation and operations"),
    (r"senior project analyst|project analyst", "public-sector project management and analysis"),
    (r"refugee|asylum|humanitarian", "humanitarian health operations"),  # 12/18
    (r"service (operations )?manager|biomed|clinical engineering|\bbmet\b", "medical equipment service operations and biomedical team leadership"),  # 12/21 HTM
    (r"clinical research professional|research service clinical professional", "multi-study clinical research coordination"),  # 12/26 CU open-rank CRP
    (r"medical instrumentation", "medical equipment service operations and biomedical team leadership"),  # 12/26 KP
    (r"field (service )?engineer|service engineer|imaging engineer", "medical equipment service operations and biomedical team leadership"),  # 12/22 HTM FSE
    (r"health system specialist|health science specialist", "health system operations analysis and program improvement"),  # 12/22 federal
    (r"manager,? research programs?|research programs? manager", "research program management and operations"),  # 12/22
    (r"^project manager\b.*clinical research|clinical research systems? manager", "clinical research project and systems management"),  # 12/20
    (r"research finance|research administrat|grants? (and|&) contracts", "research financial administration, sponsor budgets and award compliance"),
    (r"(ophthalmic|research|clinical|study) project manager", "clinical research project management"),
    (r"trial master file|\btmf\b", "trial master file and essential-document management"),
    (r"strategic initiatives?|strategy (team|manager|associate)", "cross-functional strategic project management"),
    (r"\bclin rsch crd\b|\bclin rsch coord|clin(ical)? res(earch)? coord|\bcrc\b", "multi-study clinical research coordination"),
    (r"manager,? clinical research|clinical research manager", "clinical research operations and team leadership"),
    (r"investigator site services|site services", "investigator site support and study documentation"),
    (r"coverage analysis|medicare coverage", "clinical trial billing compliance and coverage analysis"),
    (r"translational medicine|administrative director", "clinical and translational research program administration"),
    (r"^research manager|research manager\b", "research operations and program administration"),
    (r"clinical research (study )?assistant|research (study )?assistant|assistant senior, research|research associate", "participant-facing clinical research and study coordination"),
    (r"budget (and|&) contracts?|contracts? (and|&) budgets?", "clinical trial budgets, contracts and site financial management"),
    (r"\bqa\b|quality assurance", "GCP quality assurance, audit readiness and CAPA follow-through"),
    (r"clinical trials? specialist", "clinical trial operations"),
    (r"director of clinical research|research operations", "research operations and program administration"),
    (r"data (and|&) research specialist|research specialist, clinical|research project coordinator", "clinical study execution, protocol compliance and documentation"),
    (r"coor(dinator)? clinical research|coordinator,? clinical research", "multi-study clinical research coordination"),
    (r"clinical research spec|research protocol specialist", "clinical study execution, protocol compliance and documentation"),
    (r"interviewer", "participant interviews and protocol-driven data collection"),
    (r"clinical trials? associate|study management associate", "clinical trial operations"),
    (r"practice administrator|administrator - practice", "clinical program operations"),
    (r"team supervisor|research supervisor", "running clinical research programs and the coordinator teams behind them"),
    (r"regulatory (coordinator|specialist)|research regulatory|\(regulatory\)", "research regulatory affairs and IRB compliance"),
    (r"compliance (&|and) monitoring|research compliance", "research compliance, study monitoring and audit readiness"),
    (r"screening coordinator|recruitment|enrollment", "trial screening, eligibility review and participant enrollment"),
    (r"research data (associate|coordinator|specialist)|clinical data (associate|coordinator)", "clinical research data management and query resolution"),
    (r"clinical research associate", "multi-study clinical research coordination"),
    (r"coordinator-clin research|clin research coord", "multi-study clinical research coordination"),
    (r"clinical studies coordinator|study coordinator", "multi-study clinical research coordination"),
    (r"centrali[sz]ed study|study associate", "remote study support, site communication and trial documentation"),
    (r"trial navigator", "trial screening, participant visits and study coordination"),
    (r"clinical supplies", "clinical trial supply logistics, specimen shipping and project coordination"),
    (r"(clinical )?research assistant", "participant-facing clinical research and study coordination"),
    (r"clinical research analyst", "clinical research data management and study operations"),
    (r"supervisor - research|research department", "running clinical research programs and the coordinator teams behind them"),
    (r"clinical trials? coordinator", "multi-study clinical research coordination"),
    (r"coordiantor", "multi-study clinical research coordination"),
    (r"research assistant \(regulatory\)", "research regulatory affairs and IRB compliance"),
    (r"human subjects? research", "human-subjects research coordination and participant safety"),
    (r"trial committee|adjudication|data monitoring committee", "running study oversight committees and the documentation behind them"),
    (r"country study lead|study lead|trial lead", "leading studies end to end across sites"),
    (r"research planning|research program development", "research program development and resource planning"),
    (r"tobacco|behavioral science|cessation", "behavioral research program management"),
    (r"research support", "research support and program administration"),
    (r"tumor|center administrator", "research center administration"),
    (r"regulatory specialist|regulatory affairs|regulatory manager", "research regulatory affairs and IRB compliance"),
    (r"clinical trial start.?up|start.?up project", "study start-up and site activation"),
    (r"imaging.{0,40}research|research integration", "integrating research into clinical imaging and procedural operations"),
    (r"training program", "training and workforce development programs"),
    (r"experience improvement|patient experience", "patient experience and service improvement"),
    (r"improvement consultant|process improvement", "quality and process improvement"),
    (r"research operations", "research operations and program administration"),
    (r"project manager.{0,5}research|research project manager", "clinical research project management"),
    (r"cancer center|oncology|cancer institute", "oncology clinical research operations"),
    (r"clinical affairs", "clinical affairs and study operations"),
    (r"risk management|clinical risk", "clinical risk management and regulatory compliance"),
    (r"grant|research administration|sponsored (programs|research)", "research and grant administration"),
    (r"implementation|solution consult|eclinical|\bedc\b", "clinical systems implementation and client delivery"),
    (r"incubat|innovation", "launching and scaling new health programs"),
    (r"clinic manager|practice manager|ambulatory", "clinic operations and team leadership"),
    (r"scientific communication|publication|medical writing|medical communication", "scientific publications and evidence communication"),
    (r"evidence generation|real.?world evidence|\brwe\b|heor", "evidence-generation study operations"),
    (r"clinical systems engineering|clinical engineering|biomedical|healthcare technology", "clinical systems and medical technology management"),
    (r"emergency prep|preparedness", "emergency preparedness and safety management"),
    (r"quality|patient safety|accreditation|performance improvement", "quality, accreditation and patient safety programs"),
    (r"global health|international", "global health program operations"),
    (r"start.?up manager|site activation|study start", "study start-up and site activation"),
    (r"site strategy|feasibility|site selection", "site strategy and feasibility for multi-site trials"),
    (r"study project manager|trial manager|\bctm\b|clinical project manager|study manager", "clinical study management from start-up to close-out"),
    (r"data specialist|data manager|data coordinator", "clinical research data quality and management"),
    (r"specialist,? clinical research|clinical research specialist|clinical development specialist", "clinical study execution and documentation"),
    (r"policy analyst", "health program analysis and reporting"),
    (r"research program analyst|program analyst", "research program coordination and data-driven operations"),
    (r"clinical research (program )?manager|research program manager|clinical research supervisor|supervisor,? clinical research",
     "running clinical research programs and the coordinator teams behind them"),
    (r"study coordinator|research coordinator", "multi-study clinical research coordination"),
    (r"clinical operations", "clinical operations leadership"),
    (r"director of operations|operations manager|business manager|strategic planning", "research operations and program administration"),
    (r"clinical program manager|program manager", "clinical program operations"),
    (r"associate director", "research program leadership and administration"),
    (r"\bprogram\b", "clinical program operations"),
]


def _focus(job: dict) -> str:
    title = job["title"].lower()
    for rx, phrase in TITLE_FOCUS:
        if re.search(rx, title):
            return phrase
    t = f"{job['title']} {job.get('description', '')[:4000]}".lower()
    for rx, phrase in FOCUS:
        if re.search(rx, t):
            return phrase
    return "this work"


def _mission_sentence(job: dict) -> str | None:
    """A sentence the employer wrote about itself — referenced, not paraphrased into a claim about Andrew."""
    for s in re.split(r"(?<=[.!?])\s+", job.get("description") or ""):
        s = s.strip()
        if 60 < len(s) < 220 and re.search(r"\b(our mission|we are|we're|is dedicated|our goal|we help|we work)\b", s, re.I) \
                and not re.search(r"divers|equal opportunit|identities|wellbeing of our|submit interest|benefits|we are looking for", s, re.I) \
                and not re.search(r"[\u201c\u201d\n]|what we expect", s):
            return s
    return None


def compose(job: dict, family: str, emphasize: list[str] | None = None) -> str:
    pr = profile()
    jt = f"{job['title']} {job.get('description', '')}".lower()
    prior = {"clinical": {"cp.activ6": 5, "cp.data": 3, "cp.oaw": 1},
             "program": {"cp.prg": 3, "cp.oaw": 3, "cp.usaf": 3, "cp.activ6": 2},
             "international": {"cp.oaw": 5, "cp.activ6": 2, "cp.usaf": 1}}[family]
    sem_map = {"su.": "cp.activ6", "oaw.": "cp.oaw", "usaf.": "cp.usaf", "prg.": "cp.prg"}
    emph_cp = {v for e in (emphasize or [])[:3] for k, v in sem_map.items() if e.startswith(k)}

    def weight(p):
        hits = sum(2 for t in p["tags"] if re.search(rf"\b{re.escape(t)}\b", jt))
        return hits + prior.get(p["id"], 0) + (3 if p["id"] in emph_cp else 0)

    pts = sorted(pr["cover_points"], key=lambda p: -weight(p))
    chosen = [p for p in pts if p["id"] not in ("cp.pubs", "cp.ma")][:2]
    extra = []
    if any(p["id"] == "cp.activ6" for p in chosen):
        extra.append(next(p for p in pr["cover_points"] if p["id"] == "cp.pubs"))
    if family == "international" or job.get("country") not in ("", "united states"):
        extra.append(next(p for p in pr["cover_points"] if p["id"] == "cp.ma"))
    focus = _focus(job)
    employer, title = job["employer"], job["title"]
    opening = (f"I am applying for the {title} position at {employer}. The role's emphasis on {focus} matches the work "
               f"I have done across Stanford University's Department of Medicine, the U.S. Air Force Reserve, and a "
               f"federal humanitarian medical operation.")
    # 12/05: the pubs line opens "That work…", so it must follow the ACTIV-6 sentence it refers to (it was landing after
    # the PRG/USAF sentence and crediting the JAMA papers to the wrong job).
    seq = []
    for p in chosen:
        seq.append(p)
        if p["id"] == "cp.activ6" and extra and extra[0]["id"] == "cp.pubs":
            seq.append(extra[0])
    if extra and extra[0]["id"] != "cp.pubs":
        seq.append(extra[0])
    body1 = " ".join(p["text"] for p in seq)
    mission = _mission_sentence(job)
    p3 = (f"Your posting describes the organization this way: “{mission}” I would bring the same operational "
          f"discipline to that work: clear tracking, practical fixes when handoffs break, and steady coordination "
          f"across investigators, sponsors, partners, and field teams." if mission else
          f"I would bring the same operational discipline to {employer}: clear tracking, practical fixes when handoffs "
          f"break, and steady coordination across investigators, sponsors, partners, and field teams.")
    tail = " ".join(p["text"] for p in extra[1:])
    close = (f"I hold ACRP Project Manager and Certified Professional credentials and an MA in International Studies. "
             f"I would welcome the chance to discuss how I can contribute to the {title} role.")
    paras = [opening, body1, p3] + ([tail] if tail else []) + [close]
    return "\n\n".join(paras)


def polish_with_claude(draft: str, job: dict, timeout: int = 120) -> str | None:
    if not shutil.which("claude"):
        return None
    prompt = (f"Edit this cover letter for natural flow and concision (200-330 words). Do NOT add any fact, number, "
              f"credential, motivation, personal connection or claim that is not already in the draft. Keep the "
              f"employer name and job title exactly. Return only the letter body paragraphs.\n\nDRAFT:\n{draft}")
    try:
        out = subprocess.run(["claude", "-p", "--tools", "", "--no-session-persistence",
                              "--system-prompt", "You are a careful editor. You never add facts."],
                             input=prompt, capture_output=True, text=True, timeout=timeout)
    except (subprocess.TimeoutExpired, OSError):
        return None
    text = out.stdout.strip()
    return text if out.returncode == 0 and text else None


def words(s: str) -> int:
    return len(re.findall(r"\b\w[\w'\-]*\b", s))


def build(app_id: int, job: dict, family: str, emphasize: list[str] | None = None, polish: bool = False) -> dict:
    from .resume_builder import no_em_dash
    body = no_em_dash(compose(job, family, emphasize))
    used = "template"
    if polish:
        cand = polish_with_claude(body, job)
        if cand and not fact_guard(cand, f'{job.get("title", "")}\n{job.get("description", "")}') and 200 <= words(cand) <= 350 \
                and job["employer"] in cand:
            body, used = no_em_dash(cand), "claude-polished"
    problems = fact_guard(body, f'{job.get("title", "")}\n{job.get("description", "")}')
    if problems:
        raise ValueError(f"fact guard rejected cover letter: {problems}")
    n = words(body)
    pr = profile()
    c = pr["contact"]
    folder = path("materials", f"app_{app_id:05d}", "x").parent
    last = c["name"].split()[-1].replace("'", "")
    from .resume_builder import file_stem
    stem = file_stem(c["name"], job["title"], "_Cover_Letter", employer=job.get("employer", ""))
    header = [c["name"], " | ".join(x for x in (c["location"], c["email"], c["phone"]) if x),
              date.today().strftime("%B %-d, %Y"), "", no_em_dash(f"Hiring Team, {job['employer']}"),
              no_em_dash(f"Re: {job['title']}"), "",
              "Dear Hiring Team,"]
    footer = ["Sincerely,", c["name"]]
    # PDF
    st = ParagraphStyle("b", fontName="Helvetica", fontSize=10.5, leading=14.5, spaceAfter=8)
    flow = [Paragraph(escape(h) if h else "&nbsp;", st) for h in header]
    flow += [Paragraph(escape(p), st) for p in body.split("\n\n")] + [Spacer(1, 4)]
    flow += [Paragraph(escape(f), st) for f in footer]
    pdf = folder / f"{stem}.pdf"
    SimpleDocTemplate(str(pdf), pagesize=LETTER, leftMargin=inch, rightMargin=inch, topMargin=0.9 * inch,
                      bottomMargin=0.9 * inch, title="Cover Letter", author=c["name"]).build(flow)
    # DOCX + plain text (for paste-in fields)
    d = Document()
    d.styles["Normal"].font.size = Pt(11)
    for h in header:
        d.add_paragraph(h)
    for p in body.split("\n\n"):
        d.add_paragraph(p)
    for f in footer:
        d.add_paragraph(f)
    docx = folder / f"{stem}.docx"
    d.save(docx)
    txt = folder / "cover_letter.txt"
    txt.write_text("Dear Hiring Team,\n\n" + body + "\n\nSincerely,\n" + c["name"] + "\n")
    return {"pdf": str(pdf), "docx": str(docx), "txt": str(txt), "words": n, "method": used,
            "sha256": hashlib.sha256(pdf.read_bytes()).hexdigest()}
