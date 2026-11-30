# PRG Global Manufacturer & Distributor Database — supply lane

Started 2026-11-30 on Andrew's order ("OEM Partnerships for PRG"). This is the
**value-added supply** lane: PRG resells manufactured product to federal buyers
as an authorized dealer. It is a play under CLAUDE.md, not a kill, **only when
PRG adds something** (sourcing, compliance paperwork, delivery coordination,
install or training through the manufacturer). Pure catalog resale of a
subscription or license is still CLAUDE.md kill #1.

## Files

| File | What it is |
|---|---|
| `data/demand_by_psc.csv` | Verified USAspending.gov obligations by product PSC, FY23–FY25, with SDVOSB and SB set-aside dollars, award counts, distinct winners, top-winner share. Regenerate with `data/pull_usaspending.py` and `data/pull_competition.py`. |
| `manufacturers.json` | Master record, one row per manufacturer, deduped by web domain. Research output; every contact email carries the page it was copied from. |
| `outreach.json` | Every message sent: date, recipient, subject, status, follow-up date, response. |
| `score.py` | Scores and ranks; writes the database. |
| `PRG_Global_Manufacturer_Distributor_Database.xlsx` / `.csv` | The database. Three sheets: ranked manufacturers, industry ranking, this method. |

Run: `python3 capture/oem/score.py`

## The rule that decides the ranking: the nonmanufacturer rule

Verified against 13 CFR 121.406 and 125.6 (Cornell LII, 2026-11-30):

- On a **small-business set-aside supply contract above the simplified
  acquisition threshold**, a nonmanufacturer like PRG must furnish the product
  of a **domestic small business manufacturer**, unless SBA has granted a class
  or individual waiver (125.6(a)(2)(ii); 121.406(b)).
- **121.406(c):** the limitations on subcontracting, the ostensible-subcontractor
  rule, and the nonmanufacturer rule **do not apply** to small-business
  set-aside acquisitions valued between the micro-purchase threshold and the
  simplified acquisition threshold.
- **UNVERIFIED:** whether 121.406(c) reaches SDVOSB set-asides (Part 128) and VA
  Veterans First buys, which carry their own VAAR clauses. Until a CO or the
  VAAR text confirms it, assume a VA SDVOSB supply buy wants a small US maker.
- **UNVERIFIED:** the current SBA class-waiver list. The SBA page now redirects
  to a 404 (legacy.sba.gov), and a waiver request goes to nmrwaivers@sba.gov.
  Check the solicitation; a CO can also request an individual waiver.

**Correction (2026-11-30, from the award data; Andrew asked "where are the medical
types?").** The largest SDVOSB set-aside medical dollars do NOT go to small-maker
products. Across the top 1,000 SDVOSB set-aside awards in medical PSCs for FY24–25
($614M; `data/medical_sdvosb_top1000_awards_fy24_25.json`), SDVOSB resellers sell
**large-OEM capital equipment**. Counting only awards that name the brand:

| OEM | SDVOSB set-aside $ FY24–25 (brand named) | SDVOSB resellers already selling it |
|---|---:|---|
| Stryker | $31.6M | Trillamed, Four Points, Beacon Point |
| Philips (monitoring) | $20.1M | Four Points, Alliant, MacLean Group |
| BD / Pyxis | $11.3M | Four Points, MicroTechnologies, Veterans Healthcare Supply |
| GE HealthCare | $6.3M | Trillamed |
| Rauland, Skytron, Hill-Rom/Baxter, Guldmann, Steris | $4.1–4.9M each | 1–4 each |

Most large awards say only "patient monitoring upgrade" and the like, so these
figures are lower bounds. The VA reaches brand-name equipment on SDVOSB
set-asides through NMR waivers and brand-name justifications. OEMs clearly
authorize several SDVOSB resellers each. **Large medical OEMs are therefore
scored on their own brand dollars** (`sdvosb_brand_dollars_fy24_25`). The
NMR haircut does not apply to them, and the margin assumption is 7%
(capital equipment, OEM-set price, ASSUMPTION).

For every **other** product line, the NMR logic below stands, and small US
manufacturers rank first: they are compliant on every set-aside
at every dollar value. Large OEMs are scored at 35% of the capture rate, since
they can be used only on sub-SAT SB set-asides, unrestricted buys, and
waivered classes.

## Industry ranking (verified demand)

From `data/demand_by_psc.csv`. SDVOSB set-aside dollars are the average of FY24
and FY25.

| PSC | Class | SDVOSB set-aside $/yr | SDVOSB awards FY24–25 | Distinct winners | Read |
|---|---|---:|---:|---:|---|
| 6515 | Medical & surgical instruments/supplies | $148.2M | 2,077 | 100+ | Largest SDVOSB product pool by 3.5x; fragmented field, mostly VA |
| 7110 | Office furniture | $37.4M | 723 | 31 | Concentrated: top winner holds 40% |
| 6530 | Hospital furniture & equipment | $16.6M | 325 | 80 | Set-aside dollars more than doubled FY24 to FY25; open field |
| 6525 | Medical imaging supplies | $16.3M | 159 | 48 | Large average award (~$205K) |
| 7510 | Office supplies | $13.3M | 2,443 | 24 | One firm holds 59%; AbilityOne overlap |
| 7195 | Misc. furniture & fixtures | $14.5M | 219 | 37 | |
| 5340 | Commercial hardware | $9.1M | 213 | 57 | +34% growth FY23–25 |
| 8135 | Packaging & packing materials | $5.5M | 19 | 6 | Small field, set-aside jumped 5x |
| 6150 / 6130 / 6110 | Electric power, converters, controls | $4.5M / $2.1M / $1.2M | 181+ | 45 | Total obligations growing 14–116% |
| 4120 / 4130 / 4110 | HVAC & refrigeration | $4.4M / $2.8M / $2.8M | 193 | 39 | +30–69% growth |

Product set-asides are small next to total product spending (6515: $148M SDVOSB
out of $4.4B). The other money is in SB set-asides below the SAT, where any
domestic product qualifies, and in unrestricted buys.

## ASSUMPTIONS (labelled, replace on first quote)

None of these is verified. Each is replaced by a quoted figure the moment a
manufacturer answers:

- **Gross margin by PSC group:** 8–15%, anchored to CLAUDE.md's value-added
  supply band of 10–20%. Medical 14%, furniture 15%, office/packaging 8%,
  hardware/HVAC/electrical 11–12%. Real dealer discounts are unknown until
  quoted, and **no reseller margin in this database is a quoted figure yet.**
- **Product share and capture rate:** a PSC's dollars are split evenly across the
  manufacturers in this database that list it as their primary PSC, because a
  niche maker does not own the whole class. PRG wins 10% of that slice's SDVOSB
  set-aside dollars and 2.5% of its SB set-aside dollars in years 1–2. Large
  medical OEMs with brand-named award evidence use their own brand dollars
  instead (see the correction above). A line without brand evidence is capped at
  $500K a year in revenue (ASSUMPTION: a new entrant's capacity in years 1–2). This assumes
  a new entrant with no product past performance. A large OEM line gets 35% of
  that rate. A line of unknown size gets 60%.
- **Opex per line:** $3,000 a year (quoting time, registrations, samples).
- **Working capital:** net-30 receivables (Prompt Payment Act) on revenue less
  margin, carried at a 12% cost of capital. This assumes manufacturer
  drop-ship with no inventory. PRG pays the maker before the government pays
  PRG unless terms say otherwise.

## Scoring (Andrew's weights)

| Criterion | Weight | How it is computed |
|---|---:|---|
| Expected annual net profit | 35% | Log-scaled from the estimated net profit above |
| Probability of winning | 20% | Small US maker +, large OEM −, fragmented field +, incumbent concentration −, maker has no federal channel + |
| Federal demand & growth | 15% | SDVOSB set-aside $ (log) plus FY23–25 growth of the primary PSC |
| Low working capital | 10% | Smaller average award +, drop-ship +, stocking minimums − |
| Ease of partnership | 10% | Dealer program, application URL, published contact, named person |
| Recurring revenue | 5% | Consumables 85, durable goods 40 |
| Low operational burden | 5% | Install, hazmat, or freight-heavy −, drop-ship + |

## Outreach rules (binding)

- Sending authority: `capture/SENDING_AUTHORITY.md`. A dealer or partnership
  inquiry to a manufacturer is a **supplier inquiry**, so it may be sent.
  Andrew must approve any dealer agreement, credit application, stocking order,
  enrollment fee, or signed authorization before it happens.
- **Personalized:** every email names the manufacturer and gives a reason
  specific to that firm, covering its product line, the federal demand for
  it, and why it fits PRG. There is no generic mail merge (Andrew, 11/30).
- **Verified addresses only:** an address is used only if it is printed on the
  firm's own site, and the page it came from is recorded. A guessed or
  pattern-built address never goes out. A firm with only a web form is
  recorded with its form URL, and the form is left for Andrew.
- **Tier 1 check before the first email** (`capture/PARTNER_VETTING.md`):
  the firm is real, has a published address, and is not on the SAM exclusions
  list. The SBA certification check does not apply, since manufacturers are
  not claiming SDVOSB status to PRG.
- Every email offers an opt-out. An opt-out is permanent: set
  `do_not_contact: true` on the record.
- One follow-up 5–7 business days after an unanswered email, then stop.
- Send window is 8 AM to 5 PM in the recipient's time zone where practical.
  Pace sends to stay inside Outlook rate limits.
- **Never claim** that PRG holds a GSA schedule, has prior supply past
  performance, has a warehouse, or has inventory. It has none of these.

## Converting partnerships into revenue (step 7)

When a solicitation matches a partner's catalog, the workflow is: verify
eligibility and the NMR position for that buy, then get the manufacturer
quote, confirm the authorization letter, compute landed cost (product,
freight, financing, fulfillment), estimate net profit, check pricing against
past awards on USAspending, and present the result to Andrew for **bid
approval**. A quote to the Government is never sent without Andrew.

## Profit evidence per manufacturer (added 2026-11-30)

`data/brand_demand.py` searches USAspending for FY24–25 awards whose
**description names the brand**, and splits the dollars into awards to the
maker itself and awards to resellers. The keyword search is fuzzy, so every
match was reviewed by hand. Only brands whose matched descriptions really are
that product are accepted (`data/brand_demand_review.json`). Generic names like
"National Guard", "Seating" and "Code Blue" are rejected as false matches.

Result: brand-named federal purchases of small-maker products are small,
mostly $20K–$500K over two years. Midmark ($10.6M resold by 14 resellers), A-dec
($5.0M) and BK Technologies ($4.1M) lead the small list. Large medical OEMs are an
order of magnitude above that (Stryker $31.6M in SDVOSB set-asides alone).

The database's revenue basis column now says which evidence each estimate
rests on:
- *brand SDVOSB set-aside awards* (verified; a floor),
- *brand-named awards resold* (verified, ×3 for awards that do not name the
  brand: ASSUMPTION), or
- *PSC slice: UNEVIDENCED* (no brand-named award found; estimate halved).

**Outreach goes in order of estimated net profit, evidence-backed lines first.**
