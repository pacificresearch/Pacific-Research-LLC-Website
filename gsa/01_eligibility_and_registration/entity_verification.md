# PRG entity verification for the MAS offer (checked 2026-12-01)

Every row was checked live against the primary source named in it.

| Item | Verified value | Source (checked 2026-12-01) |
|---|---|---|
| Legal name | Pacific Research Group LLC | SAM.gov Entity API v3 |
| UEI | J585TLDV1CH1 | SAM.gov Entity API v3 |
| CAGE | 1Z9B6 | SAM.gov Entity API v3 |
| SAM status | **Active**. Registered 2026-04-17, activated 2026-06-19, **expires 2027-06-15**, purpose "All Awards" | SAM.gov Entity API v3 |
| Entity start date | **2026-03-31** (California LLC, for profit) | SAM.gov Entity API v3 (`entityStartDate`) |
| Fiscal year end | 12/31 | SAM.gov Entity API v3 |
| Physical address | 2827 E Coolidge Ave, Orange, CA 92867-5213 | SAM.gov Entity API v3 |
| SAM business types | Veteran-Owned Business; Service-Disabled Veteran-Owned Business; LLC; For Profit | SAM.gov Entity API v3 |
| SBA certification | **SDVOSB and VOSB active through 2029-05-26** | SBA certification directory (search.certifications.sba.gov), via `capture/tools/vet_partner.py` |
| Exclusions | None | SAM.gov public exclusions search |
| NAICS on SAM | 541714 (primary), 541611, 541612, 541618, 541620, 541690, 541720, 541380, 541511, 541512, 541519, 518210, 541930, 541990, 611430, 611710, 621112, 621999, 624230 | SAM.gov Entity API v3 |
| PSC on SAM | R408, R499, R707, R425, Q999 | SAM.gov Entity API v3 |
| Federal awards to date | **None**. USAspending shows no contracts or IDVs to UEI J585TLDV1CH1 | USAspending API, FY2026 to date |
| Existing GSA contract | None found. Not a duplicate offer. | USAspending (no IDV); see note |

## What this means for the MAS offer

- **Corporate age is about 8 months.** That is under the standard two-year corporate experience requirement, so the offer must use the **Startup Springboard** path. Its exact rules are documented in `A_eligibility.md`.
- **There is no PRG contract past performance.** Founder experience can be presented only as **individual key-personnel experience**, never as PRG performance (CLAUDE.md honesty rule).
- **There are no manufacturer letters of supply yet.** Product SINs are not offerable at initial submission (see `08_manufacturer_authorizations/`).

## Housekeeping found during verification (Andrew)

- The SBA certification directory shows **no public email** on PRG's profile. Adding `contact@pacificresearchllc.com` makes PRG findable by primes and contracting officers. Update it at certify.sba.gov under the profile settings. This is not part of the GSA offer.
