# PRG SBIR/STTR digest — 2026-12-28

Pipeline `sbir_sttr_pipeline.py` (sbir-v1). Gate doc: `sbir/GATE.md`.
Default mechanism is **STTR** — Andrew is job searching, so the SBIR
primarily-employed rule cannot be satisfied. SBIR appears only where
the work is solo-operator-shaped, and always flagged as a conflict.

## Source health — read this before the ranking

| Source | Status | Detail |
| --- | --- | --- |
| Parent NOFO PA-27-102 | **OK** | 1 record(s) — 25 IC budget row(s), 2 future due date(s) parsed from the announcement itself |
| Parent NOFO PA-27-100 | **OK** | 1 record(s) — 25 IC budget row(s), 2 future due date(s) parsed from the announcement itself |
| Omnibus exclusion set | **OK** | PA-27-100, PA-27-101, PA-27-102, PAR-27-098 — derived from the parents' own Companion Funding Opportunity block, not from titles |
| IC-code harvest | **OK** | 712 record(s) — 3 quer(ies) over 48 page(s), released within 900 days |
| IC-code map | **OK** | 24 two-letter IC code(s) resolved from the NIH Guide index itself (accumulated across runs); unresolved codes yield a cap RANGE, never a guessed institute |
| NIH Guide search API | **OK** | 641 record(s) — 8 quer(ies) over 128 page(s), released within 900 days |
| Administrative notices | **OK** | 21 SBIR/STTR notice(s) were policy, rescission, correction or webinar announcements rather than funding opportunities, and were not gated: NOT-OD-27-017 (Notice of Change: Updates to SBIR and STTR Foreign Risk Noti); NOT-GM-26-014 (Notice of Informational Webinar on the NIGMS Small Business ); NOT-OD-26-090 (Notice of Information: Implementation of HHS Annual SBIR and); NOT-HL-26-005 (Notice to Rescind NOT-HL-24-008 "NHLBI Announces New Policie); NOT-OD-26-076 (Notice to Rescind NOT-OD-24-077 "Technical and Business Assi) |
| grants.gov Search2 | **OK** | 697 record(s) — 9 keyword page(s) |
| NIH Guide weekly RSS | **OK** | 4 record(s) |
| SBIR.gov cross-agency topics | **FAILED** | HTTP 403 Forbidden — cross-agency topic search UNAVAILABLE this run; any non-NIH topic that exists only on sbir.gov was not swept |
| DoD DSIP open topics | **FAILED** | JSON decode: expected JSON, got text/html (61140 bytes) — the endpoint answered with an HTML page, which is what a block or a WAF challenge looks like |
| Simpler.Grants.gov API | **NO-CREDENTIAL** | no SIMPLER_GRANTS_API_KEY in env — this source returns 401 without one. Request a key at https://wiki.simpler.grants.gov/product/api . Not fatal: it indexes the same opportunities as Search2, which ran. |
| SAM.gov Opportunities v2 | **NO-CREDENTIAL** | no SAM_API_KEY in env — contract-based SBIR topics (PHS solicitations, DoD component buys) were NOT swept. Grant-based NIH coverage is unaffected. |
| SBA budgetary guideline | **OK** | 1 record(s) — read live: $335,937 Phase I / $2,239,578 Phase II |
| Seen-list | **OK** | no NEW or CHANGED survivor this run — showing the standing shortlist unchanged so the digest is never silently empty |

> **This sweep is incomplete.** 4 source(s) did not return data: SBIR.gov cross-agency topics, DoD DSIP open topics, Simpler.Grants.gov API, SAM.gov Opportunities v2. Anything that exists only there was not screened. Do not read the ranking below as cross-agency coverage.

## Ranked shortlist — 2 of 2 survivor(s)

### 1. PAR-27-040 — Small Business Transition Grant for New Entrepreneurs (Parent R41/R42 Clinical Trial Optional)

- **Verified against**: https://grants.gov/grantsws/rest/opportunity/att/download/355773
- **Mechanism**: SBIR/STTR | **Agency**: NIH | **Institute**: not resolved | **Stage**: POSTED
- **Restricted eligibility field** ("transition grant"): transition-to-entrepreneurship mechanism; the field is first-timers, not incumbents
- **Parent announcement**: Yes
- **Next due date**: 2027-01-05 (8 day(s) out) — NEXT CYCLE
  - due date read from: https://grants.gov/grantsws/rest/opportunity/att/download/355773
  - full published cycle: 2027-01-05, 2027-04-05, 2027-09-05, 2028-01-05
- **Phase I cap**: IC-dependent: $400,000.00 / $700,000.00 / SBA Guideline | **Phase II cap**: IC-dependent: $2,500,000.00 / $3,000,000.00 / SBA Guideline
  - source: https://grants.gov/grantsws/rest/opportunity/att/download/352561
  - basis: institute could not be resolved for this notice, so the full verified spread across all 25 participating components is shown instead of picking one. Confirm the assignment with the program officer before budgeting.
- **Fit**: 0.4/5 — clears the bar on general health-research literacy only
- **Partner**: Stanford Department of Medicine — Division of Primary Care and Population Health / Stanford Center for Population Health Sciences
  - Stanford Dept of Medicine credible: **YES** — Department of Medicine division; population-health STTR partnering is routine and needs no lab.
- **PI rule**: STTR: PD/PI may be employed by the partnering non-profit research institution, so long as the PI holds a formal appointment with or commitment to PRG (no salary required) and commits >=10% effort. Compatible with Andrew taking a full-time role.

**Three candidate specific aims:**

1. Aim 1. Quantify the delivery gap the topic names within the partner institution's population, stratified by the subgroups the funding IC cares about, using existing EHR and registry data.
2. Aim 2. Co-design the intervention with the clinicians and coordinators who would run it, and specify implementation strategies and fidelity measures explicitly (not as an afterthought).
3. Aim 3. Pilot in 2-3 clinics with feasibility, acceptability, and fidelity endpoints prespecified, plus a costed pathway to the Phase II hybrid effectiveness-implementation design.

- **Prior-award landscape**: 4 distinct SBIR/STTR project(s) FY2021-FY2026 (4 project-year rows), THIN. Top firms: Serinus Biosciences Inc (1), Laborecom Therapeutics Inc. (1), Persista Bio Inc (1). Top-3 concentration 75%.
- **Program officer(s)**: Kadir Aslan (1), Coralie Isabelle Poizat (1), Guillermo Arreaza-Rubin (1)
  - reproduce: https://reporter.nih.gov/search — criteria: activity R41/R42/R43/R44, FY2021-2026, text "transition entrepreneurs"
- **FOREIGN-AFFILIATION SCREENING**: this announcement carries foreign-review language (malign foreign, due diligence program, covered individual, foreign country of concern). The 2026 reauthorization expanded that review; budget disclosure time even though PRG is clean.
- **Novelty**: UNCHANGED (first seen 2026-08-25)

> **NO-GO (this cycle)** — only 8 days to the next due date; a first STTR needs 90+ to close an IP allocation agreement with the institution — target 2027-04-05 instead

### 2. PAR-27-039 — Small Business Transition Grant for New Entrepreneurs (Parent R43/R44 Clinical Trial Optional)

- **Verified against**: https://grants.gov/grantsws/rest/opportunity/att/download/355775
- **Mechanism**: SBIR/STTR | **Agency**: NIH | **Institute**: not resolved | **Stage**: POSTED
- **Restricted eligibility field** ("transition grant"): transition-to-entrepreneurship mechanism; the field is first-timers, not incumbents
- **Parent announcement**: Yes
- **Next due date**: 2027-01-05 (8 day(s) out) — NEXT CYCLE
  - due date read from: https://grants.gov/grantsws/rest/opportunity/att/download/355775
  - full published cycle: 2027-01-05, 2027-04-05, 2027-09-05, 2028-01-05
- **Phase I cap**: IC-dependent: $400,000.00 / $700,000.00 / SBA Guideline | **Phase II cap**: IC-dependent: $2,500,000.00 / $3,000,000.00 / SBA Guideline
  - source: https://grants.gov/grantsws/rest/opportunity/att/download/352561
  - basis: institute could not be resolved for this notice, so the full verified spread across all 25 participating components is shown instead of picking one. Confirm the assignment with the program officer before budgeting.
- **Fit**: 0.4/5 — clears the bar on general health-research literacy only
- **Partner**: Stanford Department of Medicine — Division of Primary Care and Population Health / Stanford Center for Population Health Sciences
  - Stanford Dept of Medicine credible: **YES** — Department of Medicine division; population-health STTR partnering is routine and needs no lab.
- **PI rule**: STTR: PD/PI may be employed by the partnering non-profit research institution, so long as the PI holds a formal appointment with or commitment to PRG (no salary required) and commits >=10% effort. Compatible with Andrew taking a full-time role.

**Three candidate specific aims:**

1. Aim 1. Quantify the delivery gap the topic names within the partner institution's population, stratified by the subgroups the funding IC cares about, using existing EHR and registry data.
2. Aim 2. Co-design the intervention with the clinicians and coordinators who would run it, and specify implementation strategies and fidelity measures explicitly (not as an afterthought).
3. Aim 3. Pilot in 2-3 clinics with feasibility, acceptability, and fidelity endpoints prespecified, plus a costed pathway to the Phase II hybrid effectiveness-implementation design.

- **Prior-award landscape**: 4 distinct SBIR/STTR project(s) FY2021-FY2026 (4 project-year rows), THIN. Top firms: Serinus Biosciences Inc (1), Laborecom Therapeutics Inc. (1), Persista Bio Inc (1). Top-3 concentration 75%.
- **Program officer(s)**: Kadir Aslan (1), Coralie Isabelle Poizat (1), Guillermo Arreaza-Rubin (1)
  - reproduce: https://reporter.nih.gov/search — criteria: activity R41/R42/R43/R44, FY2021-2026, text "transition entrepreneurs"
- **FOREIGN-AFFILIATION SCREENING**: this announcement carries foreign-review language (malign foreign, due diligence program, covered individual, foreign country of concern). The 2026 reauthorization expanded that review; budget disclosure time even though PRG is clean.
- **Novelty**: UNCHANGED (first seen 2026-08-25)

> **NO-GO (this cycle)** — only 8 days to the next due date; a first STTR needs 90+ to close an IP allocation agreement with the institution — target 2027-04-05 instead

## Kill ledger — 14 candidate(s) screened out

| Doc | Gate | Reason |
| --- | --- | --- |
| NOT-OD-26-037 | G3 | capability fit 0.0/5 — no site-level trial-operations demand in the text |
| NOT-AT-25-004 | G3 | capability fit 0.0/5 — no site-level trial-operations demand in the text |
| NOT-GM-25-012 | G3 | capability fit 0.0/5 — no site-level trial-operations demand in the text |
| PAR-26-001 | G2 | SBIR requires Andrew to be primarily employed by PRG, which the concurrent job search rules out, and the work is not solo-operator-shaped |
| NOT-OD-25-004 | G3 | capability fit 0.0/5 — no site-level trial-operations demand in the text |
| FOR-CA-25-086 | G1 | gated on a prior SBIR/STTR award PRG does not hold ("phase iib") |
| FOR-CA-25-087 | G5 | closed 424 day(s) ago |
| DE-FOA-0003670 | G3 | capability fit 0.0/5 — no site-level trial-operations demand in the text |
| TEMP-30794 | G2 | SBIR requires Andrew to be primarily employed by PRG, which the concurrent job search rules out, and the work is not solo-operator-shaped |
| HHS-2027-ACL-NIDILRR-BISA-0308 | G2 | SBIR requires Andrew to be primarily employed by PRG, which the concurrent job search rules out, and the work is not solo-operator-shaped |
| HHS-2027-ACL-NIDILRR-BISB-0309 | G2 | SBIR requires Andrew to be primarily employed by PRG, which the concurrent job search rules out, and the work is not solo-operator-shaped |
| FOR-NS-25-017 | G2 | not an SBIR/STTR mechanism |
| 26-510 | G3 | capability fit 0.0/5 — no site-level trial-operations demand in the text |
| 26-511 | G3 | capability fit 0.0/5 — no site-level trial-operations demand in the text |

## NIH Guide — posted this week (unfiltered, for eyeball)

- [Notice of Pre-Application Webinar for the Ancillary Studies to Ongoing Clinical Projects (RP1 Clinical Trial Not Allowed)](http://grants.nih.gov/grants/guide/notice-files/NOT-AR-27-002.html)
- [Notice of Pre-Application Webinar for RFA-AI-28-014 Systems Biology of Infection and Inflammation in Chronic Diseases (U19 Clinica](http://grants.nih.gov/grants/guide/notice-files/NOT-AR-27-003.html)
- [Notice of Early Expiration of PAR-25-059 "Innovation Grants to Nurture Initial Translational Efforts (IGNITE): Assay Development a](http://grants.nih.gov/grants/guide/notice-files/NOT-NS-27-005.html)
- [Notice of Early Expiration of PAR-25-225 "Innovation Grants to Nurture Initial Translational Efforts (IGNITE): Neurotherapeutic Ag](http://grants.nih.gov/grants/guide/notice-files/NOT-NS-27-006.html)

## Run metadata

- **run date**: 2026-12-28
- **elapsed**: 165.7s
- **candidates discovered**: 16
- **scored**: 16
- **unverifiable (no primary source)**: 0
- **survivors**: 2
- **killed**: 14
- **RePORTER window**: FY2021-FY2026
- **seen-list**: /home/runner/work/Pacific-Research-LLC-Website/Pacific-Research-LLC-Website/sbir/state/seen.json

---

_Every announcement number, due date, and budget cap above was copied from a primary source fetched during this run, and the URL it came from is printed beside it. Anything the run could not verify says NOT VERIFIED rather than carrying a guess._
