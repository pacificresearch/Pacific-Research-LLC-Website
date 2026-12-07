# Supply pipeline v2: all industries (Andrew, 2026-12-05)

Dashboard: https://claude.ai/artifact/WydRqo2HxKuxEcP3pwpiae
Database: `PARTNERS.csv` / `PARTNERS.xlsx` / `PARTNERS.json`, built by `python3 capture/oem/partners_v2.py`.

## What is in it (2026-12-06)
- **910 partner programs**, deduplicated by web domain:
  - 585 from the federal-supply lane (11-30), which has USAspending demand evidence;
  - 325 new rows across eight lanes: IT/telecom/AV, software/cyber/cloud, electrical/energy,
    industrial/MRO, safety/emergency, facilities consumables, medical/lab/specialty, and
    services/primes/channels.
- **Every new row** was read from the company's own site, with sources on the row.
  - No email was guessed: 503 rows carry an email printed on the company's site.
  - 781 rows have an application or program page.
  - 38 state drop-ship to the end customer.
- **Not yet 1,000.** The research agents hit the shared web-search limit. The next run should add
  the companies they found but could not read (listed in each agent's notes): United Rentals,
  Herc, Vertiv, Tripp Lite/Eaton, Klein, Industrial Scientific, North American Rescue and others.

## Scoring (Andrew's 12-05 weights)
Profit 25, demand 20, low capital 15, direct fulfilment 15, approval odds 10, differentiation incl.
SDVOSB 10, recurring 5.
- A sub-score without evidence is neutral, and the row's `unevidenced` column names it.
- The new lanes have no award data yet, so their profit and demand scores are neutral.
- **No margin anywhere is a quoted figure.**

## Status
| Stage | Count |
|---|---:|
| Researched, not contacted | 848 |
| Inquiry in Outlook Drafts (send Mon 12-07) | 10 |
| Contacted, awaiting reply | 49 |
| Bounced (spam filter) | 2 |
| Approved, needs resale certificate (Vestil) | 1 |

## What converts this to revenue
1. Andrew-only unlocks (`applications/README.md`):
   - California seller's permit, which gives PRG a resale certificate;
   - supply NAICS codes in SAM;
   - W-9;
   - the address used on applications.
2. Ten inquiries a day (`outreach/RULES.md`), in score order, verified emails only. Web-form-only
   programs are filled from the field sheet once items 1 to 3 exist.
3. Each approved partner: get the price file and part numbers, then match SAM, DIBBS and GSA eBuy
   weekly (`revenue/`). A quote goes to Andrew for bid approval with landed cost, NMR and LoS checks.

## Lane notes worth acting on
- **Government channels for a new reseller without a schedule:**
  - Promark Technology lets approved resellers sell on its GSA schedule GS-35F-303DA.
  - Carahsoft and TD SYNNEX Public Sector open their contract vehicles to resellers.
  - S.P. Richards supports small dealers on OS5 set-asides with letters of supply.
- **Closest to the Vestil model:**
  - CasterHQ: blind drop-ship, Net 30, no minimum.
  - BOX Partners: confidential drop-ship, zero investment.
  - SunGoldPower: blind drop-ship.
  - Lift-All: drop-ships daily.
  - SmartAVI: free drop-ship.
  - Enviro Safety Products: a government reseller program that names SDVOSBs.
- **Primes with SDVOSB supplier programs:** V2X, CGI Federal, Sierra Nevada, Booz Allen, Amentum.
