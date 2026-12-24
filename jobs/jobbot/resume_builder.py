"""Tailored resume generation (DOCX = editable, PDF = submitted), from evidence only.

Three baseline families — clinical, program, international — each with its own headline,
summary, skill emphasis and bullet variants (all copied from your own documents).
A per-job derivative re-ranks bullets and skills against the posting. Text is never
invented: the builder only selects, orders and picks among documented variants.
"""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Pt
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import LETTER
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import KeepTogether, ListFlowable, ListItem, Paragraph, SimpleDocTemplate, Spacer
from xml.sax.saxutils import escape

from .config import path
from .evidence import fact_guard, profile

FAMILIES = ("clinical", "program", "international")
PER_ROLE = {"clinical": {"prg": 3, "stanford": 6, "iqarus": 2, "choc": 2, "usaf": 2},
            "program": {"prg": 5, "stanford": 5, "iqarus": 3, "choc": 1, "usaf": 3},
            "international": {"prg": 3, "stanford": 4, "iqarus": 4, "choc": 2, "usaf": 3}}
FAMILY_TAG_BOOST = {
    "clinical": {"clinical trials", "gcp", "regulatory", "decentralized", "enrollment", "edc", "redcap", "sponsor", "irb",
                 "data quality", "protocol adherence", "training"},
    "program": {"cross-functional", "budget", "p&l", "federal", "medical devices", "milestones", "process improvement",
                "stakeholder", "vendor", "operations", "leadership", "procurement"},
    "international": {"humanitarian", "interagency", "multinational", "field operations", "public health", "refugee",
                      "partnerships", "logistics", "capacity building", "emergency response", "stakeholder"},
}
SKILL_ORDER = {"clinical": ["clinical", "leadership", "data", "program", "tools"],
               "program": ["program", "leadership", "clinical", "data", "tools"],
               "international": ["program", "leadership", "clinical", "data", "tools"]}


def _tokens(s: str) -> set[str]:
    return set(re.findall(r"[a-z][a-z0-9&+\-/]{2,}", s.lower()))


def _relevance(text: str, tags: list[str], job_text: str, job_tokens: set[str], family: str) -> float:
    jt = job_text.lower()
    tags = [str(t) for t in tags]
    tag_hits = sum(2.0 for t in tags if t.lower() in jt)
    boost = sum(1.0 for t in tags if t in FAMILY_TAG_BOOST[family])
    overlap = len(_tokens(text) & job_tokens) * 0.15
    return tag_hits + boost + overlap


def select(job: dict, family: str, emphasize: list[str] | None = None, track: str | None = None) -> dict:
    """Return the structured, tailored resume content (all strings from the evidence library).

    With a `track` (v2, Andrew 12/18) the resume is a distinct version for that career track: its own headline,
    summary and curated competencies from profile `tracks`, role order and bullet budget from tracks.SPECS, and
    the Stanford role annotated with the lead-coordinator responsibility it documents. Without one it is the v1
    family resume.
    """
    from .tracks import SPECS, STANFORD_SUBTITLE, prg_set_for
    spec = SPECS.get(track) if track else None
    if spec:
        family = spec["family"]
    if family not in FAMILIES:
        raise ValueError(family)
    pr = profile()
    tdef = (pr.get("tracks") or {}).get(track, {}) if spec else {}
    job_text = f"{job.get('title', '')}\n{job.get('description', '')}"
    jtok = _tokens(job_text)
    emphasize = set(emphasize or [])
    roles = []
    prg_set = prg_set_for(job, (spec or {}).get("prg_set") or {"clinical": "crc", "program": "pm",
                                                                 "international": "pm"}[family])
    for role in pr["experience"]:
        scored = []
        pool = role["bullets"]
        if role["id"] == "prg":   # Andrew 12/23: one approved set per resume, at most two bullets
            pool = [b for b in pool if b.get("set") == prg_set] or pool
        for b in pool:
            text = (b.get("variants") or {}).get(family) or b["text"]
            # a different family's variant can win when it matches the posting's language better
            for fam, v in (b.get("variants") or {}).items():
                if len(_tokens(v) & jtok) > len(_tokens(text) & jtok) + 3:
                    text = v
            s = _relevance(text, b.get("tags", []), job_text, jtok, family) + (6 if b["id"] in emphasize else 0)
            scored.append((s, b["id"], " ".join(text.split())))
        k = (spec["per_role"] if spec else PER_ROLE[family]).get(role["id"], 3)
        if role["id"] == "prg":
            k = min(k, 2)
        if k <= 0:
            continue
        top = sorted(scored, key=lambda x: -x[0])[:k]
        if role["id"] == "prg":   # keep the set's own order (bullet 1, bullet 2)
            order = [b["id"] for b in pool]
            top.sort(key=lambda x: order.index(x[1]))
        r_out = {**{x: role[x] for x in ("title", "org", "location", "dates")},
                 "bullets": [{"id": i, "text": t, "score": round(s, 2)} for s, i, t in top]}
        if spec and spec.get("su_subtitle") and role["id"] == "su":
            # documented in su.dct_lead; the official title is kept verbatim
            r_out["title"] = f"{role['title']} {STANFORD_SUBTITLE}"
        roles.append((role["id"], r_out))
    if spec:
        rank = {rid: n for n, rid in enumerate(spec["order"])}
        roles.sort(key=lambda x: rank.get(x[0], 99))
    if re.search(r"coordinator|\bcrc\b", (job.get("title") or "").lower()):
        # Andrew 12/23: coordinator (CRC) jobs list Stanford first and PRG lower
        ids = [rid for rid, _ in roles]
        if "su" in ids and "prg" in ids and ids.index("prg") < ids.index("su"):
            su = roles.pop(ids.index("su"))
            roles.insert(ids.index("prg"), su)
    roles = [r for _, r in roles]
    skills = []
    for group in SKILL_ORDER[family]:
        items = pr["skills"].get(group, [])
        skills += sorted(items, key=lambda x: -len(_tokens(x) & jtok))
    seen, ordered = set(), []
    if tdef.get("skills"):
        skills = list(tdef["skills"])   # curated per track: a focused list beats a 26-keyword spray
    for s in skills:
        if s.lower() not in seen:
            seen.add(s.lower())
            ordered.append(s)
    summary = " ".join((tdef.get("summary") or pr["summaries"][family]).split())
    gaps = _gap_lines(job, pr, roles, summary, ordered[:18 if tdef.get("skills") else 26])
    crc_job = prg_set == "crc" or bool(re.search(r"coordinator|\bcrc\b", (job.get("title") or "").lower()))
    for role in roles:
        prg_org = next((r["org"] for r in pr["experience"] if r.get("id") == "prg"), None)
        if not gaps or role["org"] != prg_org:
            continue
        if crc_job:   # Andrew 12/23: CRC jobs keep at most 2 PRG bullets: the top gap line replaces the second
            role["bullets"] = role["bullets"][:1] + gaps[:1]
        else:
            role["bullets"] = role["bullets"][:2] + gaps[:2]
    return {"family": family, "track": track if spec else None, "contact": pr["contact"], "prg_set": prg_set,
            "prg_gaps": [g["id"] for g in gaps],
            "headline": tdef.get("headline") or pr["headlines"][family],
            "summary": summary, "roles": roles,
            "skills": ordered[:18 if tdef.get("skills") else 26],
            "certifications": pr["certifications"], "publications": pr["publications"],
            "education": pr["education"],
            "field_experience": " ".join(pr["field_experience"].split()) if family == "international" else None}


GAP_BOILERPLATE = (r"equal (employment )?opportunit|federal contractor|affirmative action|vevraa|collective bargaining|"
                   r"recaptcha|privacy|salary range|pay range|hiring range|contractual rate|work agreements? (are|is) reviewed|"
                   r"legal duty|disabilit|accommodation|background check|e-verify|benefits?\b|drug[- ]free|discount|"
                   r"hiring process|screen, evaluate|share this job|visitors|vendor decisions|protected categor|subject to")


def _gap_lines(job: dict, pr: dict, roles: list[dict], summary: str, skills: list[str]) -> list[dict]:
    """Andrew 12/23: PRG gap lines for skills the posting asks for that the rest of the resume does not show.

    Only his pre-written PRG gap lines are eligible (profile bullets with set: gap); a line qualifies when its
    gap_rx matches the posting and matches nothing else on the resume. Ranked by how often the posting asks."""
    jt = f"{job.get('title', '')}\n{job.get('description', '')}".lower()
    # drop legal/EEO/pay/benefits boilerplate sentences so a gap means a real duty or requirement
    jt = " ".join(x for x in re.split(r"(?<=[.!?\u2022\n])\s+", jt) if not re.search(GAP_BOILERPLATE, x))
    shown = "\n".join([summary, *skills, *[b["text"] for r in roles for b in r["bullets"]]]).lower()
    prg = next((r for r in pr["experience"] if r["id"] == "prg"), {"bullets": []})
    out = []
    for b in prg["bullets"]:
        rx = b.get("gap_rx")
        if b.get("set") != "gap" or not rx:
            continue
        hits = len(re.findall(rx, jt))
        if hits and not re.search(rx, shown):
            out.append((hits, {"id": b["id"], "text": " ".join(b["text"].split()), "score": float(hits)}))
    return [g for _, g in sorted(out, key=lambda x: -x[0])]


def no_em_dash(s: str) -> str:
    """Andrew 12/23: no em dashes anywhere on a resume or cover letter."""
    s = re.sub(r"\s*\u2014\s*", ", ", s) if isinstance(s, str) else s
    return s.replace(", ,", ",")


def clean(obj):
    if isinstance(obj, str):
        return no_em_dash(obj)
    if isinstance(obj, list):
        return [clean(x) for x in obj]
    if isinstance(obj, dict):
        return {k: clean(v) for k, v in obj.items()}
    return obj


def _contact_line(c: dict) -> str:
    return " | ".join(x for x in (c.get("location"), c.get("email"), c.get("phone"), c.get("linkedin")) if x)


def write_docx(r: dict, out: Path) -> None:
    r = clean(r)
    d = Document()
    st = d.styles["Normal"]
    st.font.name, st.font.size = "Calibri", Pt(10.5)
    for s in d.sections:
        s.left_margin = s.right_margin = s.top_margin = s.bottom_margin = Pt(46)
    p = d.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = p.add_run(r["contact"]["name"])
    run.bold, run.font.size = True, Pt(16)
    p = d.add_paragraph(_contact_line(r["contact"]))
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p = d.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.add_run(r["headline"]).bold = True

    def h(t):
        para = d.add_paragraph()
        rr = para.add_run(t.upper())
        rr.bold, rr.font.size = True, Pt(11)

    h("Professional Summary")
    d.add_paragraph(r["summary"])
    h("Core Competencies")
    d.add_paragraph(" | ".join(r["skills"]))
    h("Experience")
    for role in r["roles"]:
        para = d.add_paragraph()
        para.add_run(f"{role['title']} | {role['org']}, {role['location']}").bold = True
        para.add_run(f" | {role['dates']}")
        para.paragraph_format.keep_with_next = True   # 12/23: a job title never sits apart from its bullets
        for n, b in enumerate(role["bullets"]):
            bp = d.add_paragraph(b["text"], style="List Bullet")
            bp.paragraph_format.keep_together = True
            if n < len(role["bullets"]) - 1:
                bp.paragraph_format.keep_with_next = True
    if r.get("field_experience"):
        h("Global Field Experience")
        d.add_paragraph(r["field_experience"])
    h("Licenses and Certifications")
    for c in r["certifications"]:
        d.add_paragraph(c, style="List Bullet")
    h("Publications")
    for c in r["publications"]:
        d.add_paragraph(c, style="List Bullet")
    h("Education")
    for c in r["education"]:
        d.add_paragraph(c)
    d.save(out)


def write_pdf(r: dict, out: Path) -> None:
    r = clean(r)
    base = ParagraphStyle("b", fontName="Helvetica", fontSize=9.6, leading=12.2)
    name = ParagraphStyle("n", parent=base, fontName="Helvetica-Bold", fontSize=15, leading=18, alignment=TA_CENTER)
    center = ParagraphStyle("c", parent=base, alignment=TA_CENTER)
    head = ParagraphStyle("h", parent=base, fontName="Helvetica-Bold", fontSize=10.5, spaceBefore=7, spaceAfter=2)
    role_st = ParagraphStyle("r", parent=base, spaceBefore=4)
    e = lambda s: escape(s)
    flow = [Paragraph(e(r["contact"]["name"]), name), Paragraph(e(_contact_line(r["contact"])), center),
            Paragraph(f"<b>{e(r['headline'])}</b>", center), Spacer(1, 4),
            Paragraph("PROFESSIONAL SUMMARY", head), Paragraph(e(r["summary"]), base),
            Paragraph("CORE COMPETENCIES", head), Paragraph(e(" | ".join(r["skills"])), base),
            Paragraph("EXPERIENCE", head)]

    def bullets(items):
        return ListFlowable([ListItem(Paragraph(e(t), base), leftIndent=10) for t in items], bulletType="bullet",
                            start="•", leftIndent=10, bulletFontSize=8)

    for role in r["roles"]:
        flow.append(KeepTogether([   # 12/23: a job title stays on the same page as its bullets
            Paragraph(f"<b>{e(role['title'])} | {e(role['org'])}, {e(role['location'])}</b> | "
                      f"{e(role['dates'])}", role_st),
            bullets([b["text"] for b in role["bullets"]])]))
    if r.get("field_experience"):
        flow += [Paragraph("GLOBAL FIELD EXPERIENCE", head), Paragraph(e(r["field_experience"]), base)]
    flow += [Paragraph("LICENSES AND CERTIFICATIONS", head), bullets(r["certifications"]),
             Paragraph("PUBLICATIONS", head), bullets(r["publications"]),
             Paragraph("EDUCATION", head)] + [Paragraph(e(x), base) for x in r["education"]]
    doc = SimpleDocTemplate(str(out), pagesize=LETTER, leftMargin=0.6 * inch, rightMargin=0.6 * inch,
                            topMargin=0.5 * inch, bottomMargin=0.5 * inch, title=f"{r['contact']['name']} Resume",
                            author=r["contact"]["name"])
    doc.build(flow)


def _slug(s: str, n: int = 40) -> str:
    return re.sub(r"[^A-Za-z0-9]+", "", s.title())[:n]


def _camel(words: list[str]) -> str:
    return "".join(w if w.isupper() and len(w) <= 4 else w[:1].upper() + w[1:] for w in words)


def file_stem(name: str, title: str, suffix: str = "", employer: str = "") -> str:
    """Andrew 12/23: OA_Company_Role (e.g. OA_JohnsHopkinsUniversity_SrResearchProjectManager), + '_Cover_Letter'.

    OA = last-name initial + first-name initial. Company and role are each one CamelCase token: the short
    employer name (no parentheticals/departments/legal suffixes) and the short job title (12/10 rules: no
    parentheticals, "- dept/location" tails or req numbers)."""
    parts = name.replace("'", "").split()
    initials = (parts[-1][:1] + parts[0][:1]).upper() if parts else "OA"
    stop = {"of", "the", "and", "at", "for", "llc", "inc", "co", "corp", "corporation", "ltd", "pc", "pllc"}
    emp = re.sub(r"\(.*?\)|\[.*?\]", " ", employer or "")
    emp = re.split(r"\s[-–—|:/]\s|,|\s/\s", emp)[0]
    ew = [w for w in re.findall(r"[A-Za-z0-9&]+", emp.replace("&", " ")) if w.lower() not in stop]
    while len(ew) > 1 and len(_camel(ew)) > 28:
        ew = ew[:-1]
    company = _camel(ew) or "Employer"
    short = re.sub(r"\(.*?\)|\[.*?\]", " ", title)
    short = re.split(r"\s[-–—|:]\s", short)[0]
    words = re.findall(r"[A-Za-z0-9]+", short)[:5]
    while len(words) > 1 and len(_camel(words)) > 36:   # cut at a word boundary, never mid-word
        words = words[:-1]
    role = _camel(words) or "Role"
    return f"{initials}_{company}_{role}{suffix}"


def build(app_id: int, job: dict, family: str, emphasize: list[str] | None = None, track: str | None = None) -> dict:
    r = select(job, family, emphasize, track)
    family = r["family"]
    flat = "\n".join([r["summary"], *r["skills"], *[b["text"] for role in r["roles"] for b in role["bullets"]]])
    problems = fact_guard(flat, job.get("description", ""))
    if problems:
        raise ValueError(f"fact guard rejected resume: {problems}")
    folder = path("materials", f"app_{app_id:05d}", "x").parent
    last = r["contact"]["name"].split()[-1].replace("'", "")
    first = r["contact"]["name"].split()[0]
    stem = file_stem(r["contact"]["name"], job["title"], employer=job.get("employer", ""))
    pdf, docx = folder / f"{stem}.pdf", folder / f"{stem}.docx"
    write_pdf(r, pdf)
    write_docx(r, docx)
    sha = hashlib.sha256(pdf.read_bytes()).hexdigest()
    (folder / "resume_manifest.json").write_text(json.dumps(
        {"family": family, "track": r.get("track"), "pdf": pdf.name, "docx": docx.name, "sha256": sha,
         "bullets": [b["id"] for role in r["roles"] for b in role["bullets"]], "skills": r["skills"],
         "prg_set": r.get("prg_set"), "rules": "2026-12-23"}, indent=2))
    return {"pdf": str(pdf), "docx": str(docx), "sha256": sha, "family": family, "track": r.get("track")}


def build_baselines() -> list[str]:
    """The three untailored family baselines (for review and manual applications)."""
    out = []
    for fam in FAMILIES:
        generic = {"title": "", "description": "", "employer": "Baseline"}
        r = select(generic, fam)
        folder = path("materials", "baselines", "x").parent
        pr = profile()
        last = pr["contact"]["name"].split()[-1].replace("'", "")
        stem = f"{last}_{pr['contact']['name'].split()[0]}_Resume_{fam.title()}_Baseline"
        write_pdf(r, folder / f"{stem}.pdf")
        write_docx(r, folder / f"{stem}.docx")
        out.append(str(folder / f"{stem}.pdf"))
    return out


def build_track_baselines() -> list[str]:
    """One untailored PDF per career track (v2) for review and hand-applications."""
    from .tracks import TRACKS
    out = []
    pr = profile()
    folder = path("materials", "baselines_v2", "x").parent
    for trk in TRACKS:
        r = select({"title": "", "description": "", "employer": "Baseline"}, "clinical", None, trk)
        stem = file_stem(pr["contact"]["name"], f"Resume {trk.replace('_', ' ')}", employer="Baseline")
        write_pdf(r, folder / f"{stem}.pdf")
        write_docx(r, folder / f"{stem}.docx")
        out.append(str(folder / f"{stem}.pdf"))
    return out
