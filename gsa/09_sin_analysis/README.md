# SIN selection

The full screen covers all 277 Refresh 34 SINs. It records each SIN's category, NAICS, eLibrary holder
count, requirement flags, PRG feasibility tier and score. It is in `MAS_SIN_screen_Refresh34.csv` and
`.md`. **Sales by SIN are filled for only 20 SINs.** GSA's SSQ+ has no public export, so those 20 come
from a secondary source that cites SSQ+. Everything else is marked NOT RETRIEVED. To complete the
column, Andrew or a signed-in session exports SSQ+ by SIN for FY2024 and FY2025, then reruns
`build_sin_screen.py`.

## Recommended initial offer (Startup Springboard, once a FASt Lane sponsor exists)

The SIN list should follow the sponsor's requirement first, since the sponsor letter names its SINs.
The default set is below. Each SIN needs **one relevant project of Andrew's** that is ongoing or ended
within the last 2 years (`06_technical_proposals/factor4_...WORKSHEET.md`).

| Order | SIN | Why | Gate |
|---|---|---|---|
| 1 | **541611** Management and Financial Consulting, Acquisition and Grants Management Support, and Business Program and Project Management | Largest professional-services SIN on MAS (FY25 about $5.96B). It is a direct fit for clinical research and healthcare operations program management. | One founder PM project in the window |
| 2 | **541990** All Other Professional, Scientific and Technical Services (public health planning, statistics, emergency management) | Growing fast (FY25 about $91.8M vs $19.9M), with a thinner field (274 holders). Fits Operation Allies Welcome-type work and analytics. | One project in the window. OAW is probably too old. |
| 3 | **611430** Professional and Management Development Training | 1,150 holders. Instructor credentials are already held. | A defined course list with titles, lengths and syllabi |
| 4 | **541690** Technical Consulting | 441 holders. Clinical research and biomedical technology consulting. | One project in the window |
| + | **OLM** Order-Level Materials | Lets orders carry incidental materials | Added with the services SINs |

Price list: `07_pricing_and_market_research/services_price_proposal_DRAFT.csv` covers 10 labor
categories. Rates sit between the CALC+ 25th percentile and the small-business median, and **must be
checked against PRG's own cost build-up** before the offer.

## Add after award (by modification)

1. **Product SINs:** for each manufacturer that grants dealer authorization, in the profit order from
   `capture/oem/`. Medical candidates are 339113R and 339113LAB. Letters of Supply are needed only for
   IT and A10 products.
2. **532490L** Lab and Biomedical Equipment Maintenance: needs an OEM service certificate. Andrew holds
   AAMI CBET and USAF 4A2X5 experience.
3. **561320** Temporary Staffing (W2 aggregator model), **561210FAC** Facilities (licensed trade
   subcontractors), and **54151S** IT services (IT key personnel). Each needs its qualifying project
   first.

Excluded: pure software or subscription resale SINs (511210, 54151ECOM, 54151). These hit CLAUDE.md's
hard-kill #1, resale with no added value.
