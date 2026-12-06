# Distributor / reseller application packet

Started 2026-12-05 on Andrew's order to replicate the Vestil relationship across
industries. Every value here is copied from `capture/library/company_profile.md`
or a primary source. Blank means only Andrew can supply it.

## Five things only Andrew can do (they unlock every application)

| # | Item | Why it blocks | Time / cost | Where |
|---|---|---|---|---|
| 1 | **California seller's permit** | Vestil asked for a resale certificate on 12-01 and again on 12-03. Every wholesale account will ask for one. A CDTFA-230 resale certificate must carry PRG's seller's permit number. CDTFA says wholesalers and retailers selling tangible goods in California must hold a permit. | Free (CDTFA sometimes asks a security deposit). Online. | https://cdtfa.ca.gov/taxes-and-fees/faqseller.htm ; certificate form CDTFA-230 https://www.cdtfa.ca.gov/formspubs/pub103/valid-resale-certificates.htm |
| 2 | **Add supply NAICS codes to SAM** | PRG's SAM registration lists only services NAICS (541714 primary). Supply set-asides are written under manufacturing and wholesale NAICS, and a CO checks SAM. Proposed adds: 423450 medical equipment, 423490 other professional equipment, 423830 industrial machinery, 423840 industrial supplies, 423610 electrical, 423430 computers, 423210 furniture, 424130 industrial paper/packaging, 423990 other durable goods, 333924 material handling. | ~20 min in SAM (Login.gov). | sam.gov > Workspace > Entity > Update registration |
| 3 | **EIN and a signed W-9** | Every credit and dealer application asks for the tax ID. It is not in the repository and must not be. | 5 min. | irs.gov/forms-pubs/about-form-w-9 |
| 4 | **Which address goes on applications** | SAM and the company profile say 2827 E Coolidge Ave, Orange, CA 92867. Outreach copy says "Los Angeles" only. A dealer application must match SAM and the W-9, so applications use the SAM address unless SAM is changed. | Decision. | Open item since 11-18. |
| 5 | **Credit applications and dealer agreements** | Gated: a credit application and a dealer agreement are financial commitments. Claude fills them, Andrew signs. | Per supplier. | |

Also: **the SAM.gov API key expires 2026-12-17** (`capture/SAM_KEY.md`). After that the
opportunity matching in this lane falls back to the public search.

## Paste-ready field sheet

| Field | Value |
|---|---|
| Legal name | Pacific Research Group LLC |
| Entity type | Limited liability company (single member) |
| Address | 2827 E Coolidge Ave, Orange, CA 92867 (SAM address; see item 4) |
| Phone | (650) 213-2381 |
| Email | andrew@pacificresearchllc.com |
| Website | https://pacificresearchllc.com |
| Principal / buyer | Andrew O'Donnell, Managing Director |
| UEI / CAGE | J585TLDV1CH1 / 1Z9B6 |
| SAM status | Active through 2027-06-15 |
| Certifications | SBA-certified SDVOSB and VOSB (VetCert, 2026-05-26 to 2029-05-26) |
| EIN | Andrew |
| Seller's permit / resale certificate | Andrew (item 1) |
| Employees | 1 |
| Warehouse / showroom | None. Orders ship direct from the manufacturer to the end customer. |
| Inventory | None held. |
| Markets served | Federal agencies (VA, DoD, civilian), state and local government, hospitals, universities, commercial buyers |
| Annual sales | None yet in product resale. Do not estimate. |
| Trade references | None in product resale yet. Offer: Vestil once the account opens. |
| Bank reference | Andrew |
| Requested terms | Distributor pricing; blind drop-ship to end customer; net 30 on approved credit; letter of authorization for government quotes |

## Honest answers to the questions applications always ask

- **How long in business?** Use the formation date from the Secretary of State record (Andrew).
  Say product resale is a new line.
- **Current customers?** None in product resale. Do not name prospects as customers.
- **Projected annual purchases?** Leave blank or "depends on government awards". Do not invent a
  figure: some agreements turn a stated projection into a minimum.
- **Do you have a GSA schedule?** No. A GSA MAS application is being prepared (`gsa/`).
- **Territory?** National, government and institutional accounts.

## How an application moves

1. Claude finds the official form and fills every field it can from this sheet.
2. Anything asking for EIN, signature, bank data, credit, a personal guarantee, a fee or a
   minimum purchase stops there and goes to Andrew as one paste-ready item.
3. Status is tracked in `../PARTNERS.csv` (`application_status`, `next_action`, `follow_up`).
