# GSA MAS SIN screen for PRG: all 277 Refresh 34 SINs

Prepared 2026-12-01. The full table is `B_sins.csv` in this folder: 277 rows, 32 columns. It is rebuilt by `scripts/build.py` from the raw files in `raw/`.

## 1. Bottom line

1. **Under current rules, PRG cannot get a MAS contract just because it is a startup.** Since Refresh 31 (Apr 2026), Startup Springboard has been limited to **FASt Lane** offers. Refresh 33 (Oct 2026) opened FASt Lane to every Large Category, but only for new offers that show "a validated federal requirement ... through agency sponsorship or documented customer demand." Without that, a new offeror needs **two years of corporate experience**. In practice the first deliverable is a **written request from a federal ordering activity** that wants PRG on Schedule. Without that letter, PRG has three routes:
   - wait for two years of corporate experience;
   - offer through a joint venture whose partner has the experience (a JV under two years old also has to be in FASt Lane);
   - sell through existing MAS holders under Contractor Team Arrangements or subcontracts.

   **No SIN-level Springboard exclusion exists in Refresh 34.** Springboard is open in every category; the FASt Lane sponsorship is the gate.
2. **Where Springboard is used, it covers the past-performance gap.** Startup Springboard offerors may substitute **key-personnel** projects and customer references for corporate ones. Refresh 34 asks for **1 relevant project per services SIN** and **3 PPQ references**. The narrative must explain how the key person will be "meaningfully involved." Also under Springboard, the proposed key personnel's resumes become the minimum qualification standard for the life of the contract.
3. **Seven SINs are credible now on Andrew's individual record.** They are 541611, 541990, 611430ST, 611430, 541690, 54151HEAL and 611710. All are services, so they need little working capital. The best fits are 541990 and 611430ST: they have the fastest published growth and a thinner field than 541611.
4. **Every healthcare-equipment and product play is gated by an OEM or manufacturer authorization.** These are PRG's natural "value-added supply" lane: 532490L, 532490ESA, 611430TTS, 339113R, 339113LAB and other lab equipment SINs. For example, 532490L and 532490ESA require an OEM certificate uploaded with the offer.
5. **Clinical staffing (621I) is not on GSA MAS.** It is VA FSS Schedule 621I, run by the VA National Acquisition Center. Medical and pharmaceutical supply schedules are also VA FSS. None of these appear in this table. They should be screened separately if PRG wants clinical staffing.

## 2. Data sources and what is missing

| Data | Source | Status |
|---|---|---|
| SIN list (277 SINs, 12 Large Categories, 82 subcategories); NAICS; PSC; product/service code; cooperative purchasing; max order | "MAS Available Offerings Refresh 34" XLSX, attachment to solicitation 47QSMD20R0001 on SAM.gov (notice `9e966a416a40493b9ece3952de8241d0`, modified 2026-11-12), served from sws.gsa.gov | **Downloaded and parsed** (`raw/avail_r34.xlsx`). Cross-checked against the gsa.gov SIN lookup table (https://www.gsa.gov/buy-through-us/purchasing-programs/multiple-award-schedule): 277 SINs, no differences. |
| SIN-specific requirements, size standards | The 12 Refresh 34 Large Category attachments, same SAM.gov notice (`raw/cat/r34_*`) | **Downloaded and parsed** into per-SIN text blocks. Requirement flags are keyword-detected (column `special_requirements`), with a 400-character excerpt of each SIN's instructions. Treat a flag as "read the SIN text," not as a legal conclusion. |
| Offer rules (Springboard, FASt Lane, relevant project experience, PPQs, Letter of Supply, I-FSS-639/644) | Refresh 34 solicitation document; SCP-FSS-001 (Sep 2026, Refresh 33 draft, https://buy.gsa.gov/interact/system/files/DRAFT_SCP-FSS-001-_REFRESH%2033.pdf); Refresh 33 significant changes (https://buy.gsa.gov/interact/system/files/Significant_Changes_Attachment%20for%20MAS%20Refresh%2033%209.24.2026.pdf); GSA Startup Springboard page, updated 2026-10-13 (https://www.gsa.gov/sell-to-government/step-1-learn-about-government-contracting/how-to-access-contract-opportunities/help-with-mas-contracts-to-sell-to-government/roadmap-to-get-a-mas-contract/startup-springboard) | **Read in full** where cited. |
| Contractors holding each SIN | GSA eLibrary SIN detail pages (`https://www.gsaelibrary.gsa.gov/ElibMain/sinDetails.do?...specialItemNumber=<SIN>`), all 277 fetched 2026-12-01 | **Complete** (`raw/elib_counts.tsv`). These are current counts. Sales are FY2025, so sales per contractor is approximate. |
| **FY2025 / FY2024 sales by SIN** | SSQ+ (https://www.d2d.gsa.gov/report/fas-schedule-sales-query-plus-ssq) is an embedded Tableau workbook that needs a session token. It has no public CSV, and the legacy ssq.gsa.gov does not resolve. | **SSQ+ not retrieved.** Sales are filled for **20 SINs only**, from FEDSched's FY2025 analysis, which says it was "sourced from GSA SSQ+" (https://gsa.federalschedules.com/resources/gsa-mas-schedule-sales/). That is a secondary source. Where the source gives only the increase, FY2024 is computed as FY2025 minus the increase. 541611's FY2024 figure ($6.56B, rounded) is from https://www.gsascheduleservices.com/blog/professional-services-spending-breakdown/. **For the other 257 SINs the sales cells are blank and `sales_source` says so.** No sales figure was estimated. |

Program totals, from the same secondary source:
- **FY2025 MAS sales:** $50.65B, down about 2.6% from FY2024. About 14,579 contractors held a MAS contract.
- **Small businesses:** about 36% of MAS sales.
- **By Large Category, FY2025:** IT $27.30B, Professional Services $12.22B (FY2024 $13.92B), Security $1.76B, Miscellaneous $1.59B, Facilities $1.58B, Travel $1.37B, Office Management $1.25B, Industrial $0.92B, Transportation & Logistics $0.90B, Furniture $0.89B, Human Capital $0.46B, Scientific Management & Solutions $0.42B (down 22%).

**To complete the sales columns:**
1. Open SSQ+ at d2d.gsa.gov (public view).
2. Set the filters to Fiscal Year = 2024 and 2025, Contract = MAS, rows = SIN.
3. Export the crosstab to CSV and save it to `raw/ssq_sin_fy24_fy25.csv`.

Then re-run the build. The `SALES` dict in `scripts/build.py` is the only place to replace. This session was blocked from scripting the Tableau token, which is why the sales columns are partial.

## 3. Rules that apply to every SIN

- **TAA:** every product must be Trade Agreements Act compliant. Refresh 33 also removed the FPI/AbilityOne TAA exemption.
- **Product authorization:** under I-FSS-644, a reseller may offer only products it is authorized to sell. GSA's Verified Products Portal (VPP) data overrides everything else. A **Letter of Supply must be uploaded with the offer only for IT (Category F) and Printing & Photographic Equipment (A10)**, and only when the manufacturer is not a VPP participant. For other product SINs the CO may ask for proof. PRG holds no letters of supply yet.
- **Minimum sales (I-FSS-639):** the first option may not be exercised unless sales are expected to exceed **$100K in the first 60 months**. Each later 60-month period requires **$125K**.
- **Transactional Data Reporting (TDR)** is mandatory on all SINs since Refresh 31. Order-Level Materials (OLM) is available on all SINs.
- **Professional Services restrictions:** no personal services, no A/E (Brooks Act) work, no inherently governmental work, and **no contract staffing**. Staffing belongs under 561320. The contractor must hold every license and permit and maintain staff certifications.
- **SDVOSB:** on MAS this means ordering agencies can set aside individual orders for SDVOSBs. It is not an evaluation preference at the contract level.

## 4. Scoring method (labelled model, not data)

`prg_score_100` = demand (25) + growth (10) + competition (15) + feasibility (30) + working capital (10) + recurring revenue (10).

- **Demand:** log scale of FY2025 sales where known. Otherwise a **proxy from the contractor count** (`demand_basis` says which). The proxy is an estimate, not sales.
- **Growth:** FY2025 vs FY2024 where both are known. Otherwise a neutral 5.
- **Competition:** FY2025 sales per current contractor where known. Otherwise a neutral 7.
- **Feasibility:** tier A = founder fit (0–5) × 6; tier B = fit × 3; tier C = 0.
- **Working capital:** services 10, mixed 7, products 4.
- **Recurring revenue:** judgement, 0–10.
- Tier C and add-on-only (X) SINs score 0.

Tier definitions:
- **A:** credible now under Springboard with key-personnel experience. Still needs the FASt Lane agency sponsor.
- **B:** needs a partner, key hire, or OEM/manufacturer authorization first.
- **C:** not feasible. Reasons: a firm license PRG cannot hold, PRG hard kill #1 (pure resale), capital- or asset-heavy work, export control, or enterprise scale.
- **X:** add-on mechanism only (OLM, ANCILLARY, ANCRA, NEW, 541810ODC).

Tier counts: **A 7, B 204, C 61, X 5.**

## 5. (a) Credible now, on key-personnel experience (subject to a FASt Lane sponsor)

| Rank | SIN | Title | Contractors | FY25 sales | FY24 sales | YoY | FY25 sales per contractor | Score | Why / watch-outs |
|---|---|---|---|---|---|---|---|---|---|
| 1 | 541611 | Management & Financial Consulting, Acq/Grants Mgmt, Business Program & PM | 3,121 | $5.96B | ~$6.56B | ~-9% | ~$1.9M | 84 | Biggest services pool. PM, clinical-ops and OAW references fit. Most crowded field. Later add the **Program Evaluation subgroup**: RCT and impact-evaluation work maps to OMB M-20-12, but the subgroup has its own TEB, a 3-project test and a scenario test. |
| 2 | 541990 | All Other Prof/Sci/Tech (non-IT) | 274 | $91.8M | $19.9M | +361% | ~$0.34M | 72 | Scope names **public health planning, emergency preparedness/management, statistical services, impact evaluation**. This is the best literal fit, in a thin and fast-growing field. |
| 3 | 611430ST | Security Training (law enforcement, emergency preparedness, first responders, COOP) | 144 | $299.5M | $138.6M | +116% | ~$2.1M | 72 | EMS, TCCC and emergency-preparedness training plus COOP consulting. Cooperative purchasing means state and local buyers too. Branded courses (AHA, NAEMT) need **current instructor credentials**; confirm or hire before listing them. |
| 4 | 611430 | Professional & Management Development Training | 1,150 | n/r | n/r | n/r | n/r | 66 | GCP/clinical research, HTM and PM courses. Must list **defined COTS courses** with title, length and syllabus, plus labor categories for customization. |
| 5 | 541690 | Technical Consulting Services | 441 | n/r | n/r | n/r | n/r | 64 | Research studies, program analysis and feasibility in clinical research and healthcare technology management. |
| 6 | 54151HEAL | Health IT Services | 676 | n/r | n/r | n/r | n/r | 56 | Health analytics, clinical data systems (REDCap/OnCore/Medidata), biosurveillance, telemedicine. HIPAA/HITECH/FISMA/NIST; billed in arrears; cooperative purchasing. IT category = longest FASt Lane history. Max order $500K. |
| 7 | 611710 | Educational Support Services | 125 | n/r | n/r | n/r | n/r | 54 | Training and education support. Pair with 611430. |

n/r = not retrieved; SSQ+ export needed.

## 6. (b) Need a partner, hire, or authorization first (204 SINs; most relevant shown)

| SIN | Title | Contractors | FY25 sales | Gate to clear |
|---|---|---|---|---|
| 54151S | IT Professional Services | 5,084 | $13.15B (+2%) | IT key personnel beyond analytics |
| 561210FAC | Facilities Maintenance & Mgmt | 559 | $1.20B (+10.6%) | Licensed local trade subs; complete-FM offers need multi-service references |
| 541330ENG | Engineering Services | 1,211 | $1.45B | Degreed engineer as key person; no A/E |
| 541219 | Budget & Financial Mgmt | 416 | $410M (+50%) | Financial-management key personnel |
| 541614 | Deployment/Distribution/Transportation Logistics | 263 | n/r | Logistics key hire. OAW and DOT shipping are adjacent experience. |
| 561320 | Temporary Staffing | 155 | n/r | Staffing-ops references; 120/240-workday limits; 15–30% margin |
| 624SS | Social Services / Veterans' Readjustment & Behavioral Health | 71 | n/r | Licensed, credentialed clinicians; founder can be PM, not clinician |
| 532490L | Lab Maintenance, Repair, Leasing, Warranties | 28 | n/r | **OEM certificate with offer** (best fit for the CBET background) |
| 532490ESA | Equipment Service Agreements | 5 | n/r | **OEM certificate with offer**; only 5 holders |
| 611430TTS | Technical Training & Support | 20 | n/r | OEM or OEM-approved |
| 339113R | Medical/Rescue & Patient Transport Products | 69 | n/r | Manufacturer authorization, TAA |
| 339113LAB, 334515, 334516, 333415, 333314 | Lab, diagnostic and cold-chain equipment | 16–91 | n/r | Manufacturer authorization, TAA |

## 7. (c) Not feasible (61 SINs, full list in the CSV)

These SINs fail for the reasons below:
- **Firm licensure:** guards 561612, legal 541110, audit 541211, debt collection 561440, hazardous waste 562112.
- **Bonding/construction-like work:** 562910REM/RMI.
- **Pure resale (hard kill #1):** 511210 software licenses ($5.15B FY25), 54151ECOM subscriptions ($1.14B), 54151 software maintenance ($1.01B).
- **Platforms or enterprise scale:** 561422, 4PL, 561510, 561599L, 531, 518210FM/GM.
- **Certification-gated identity/PKI:** 541519PKI/CSP/PIV, 334290PACS, 541330SEC.
- **Oral technical evaluation plus cyber past performance:** 54151HACS.
- **Aviation:** 481211O/B, 488190, 611512, 541715AIR/APM.
- **Vehicles and marine:** all K-category vehicle SINs.
- **Export-controlled or arms-adjacent:** 333314NV, 337215, 336413, 336992.

## 8. Recommended sequence (pending the sponsor letter)

1. **Initial offer, all services:** 541990 + 541611 + 611430ST + 611430 + 541690. Add 54151HEAL if a sponsoring agency's requirement is health IT. Each needs one relevant project, from key personnel, and the three PPQs must come from real customers (supervisors or PIs from Stanford, USAF and OAW). **Do not name any reference before they agree** (Rail 2 / honesty rule).
2. **Before offering, line up the FASt Lane sponsor.** It must be a written request from a federal ordering activity, tied to an RFQ, RFI or sources sought, saying why it needs PRG on Schedule. The most natural sponsors are VA and DoD health activities PRG is already engaging through sources-sought responses.
3. **First add-ons by modification after award.** These are standard modifications, not FASt Lane (non-IT FASt Lane covers offers only), and each needs its own relevant project experience.
   - 532490L / 532490ESA / 611430TTS once one OEM service authorization is signed.
   - 339113R / 339113LAB once a distributor or manufacturer authorization is signed.
   - 561320 or 541614 once a key hire is on board.
   - 561210FAC only with licensed trade subs.

Raw files: `raw/` holds the SAM.gov attachments, eLibrary counts and web captures; `scripts/` holds the parsers and builder.
