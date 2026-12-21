# PRG Property Acquisition Screener — 2026-12-21-8365b1

_Generated 2026-12-21T13:50:29.540648+00:00_. Cadence: weekly. Strategy: 2–4 unit pure cash flow, ≤ $400,000, conventional investor financing, VA entitlement preserved (never modelled).

## 0. Self-test and data sources

| Check | Status |
|---|---|
| RENTCAST_API_KEY | MISSING |
| BRAVE_SEARCH_API_KEY | MISSING |
| CENSUS_API_KEY | MISSING |
| FRED_API_KEY | MISSING |
| BLS_API_KEY | MISSING |
| ATTOM_API_KEY | MISSING |
| rentcast_reachable | ok |
| zillow_reachable | ok |
| census_popest_reachable | ok |
| fhfa_reachable | ok |
| cache_db | /home/user/Pacific-Research-LLC-Website/property/cache/prg_property.sqlite |
| census_popest | 387 MSAs |
| zillow_zhvi_zori | 894 metros |
| fhfa_hpi | 410 MSAs |
| bls_laus | 393 metros |
| census_acs | SKIPPED (CENSUS_API_KEY missing) — income, renter share, 2-4 unit stock share, vacancy UNKNOWN |
| census_bps_permits | 931 CBSAs |
| stage1_components_active | rent_to_value=0.31, affordability=0.12, insurance_cost=0.12, population_growth=0.12, net_migration=0.12, unemployment=0.12, hpi_momentum=0.06 |

**Assumptions in force (config.yaml, not quotes):** 7.50% / 30-yr, baseline 25% down; vacancy 5%, credit loss 1%, management 8% of collected, R&M 5% GSR, capex 5% GSR (raised for pre-1960/1940 stock). Insurance is a hazard-tiered table ESTIMATE.

## 1. Stage 1 — market screen

275 metros screened on public data; 30 selected for Stage 2 (14 seeds forced in). Component weights active this run: rent_to_value=0.31, affordability=0.12, insurance_cost=0.12, population_growth=0.12, net_migration=0.12, unemployment=0.12, hpi_momentum=0.06.

| Rank | Market | Score | ZHVI | ZORI | Rent/Value | Pop 20→24 | Dom. mig/1000 | Unemp. | HPI 3y | Permits/1000 | Catalyst | Seed |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | Bangor, ME | 78.0 | $272,687 | $1,580 | 7.0% | 3.1% | 8.71 | 3.2 | 5.2% | 3.1 | 57.9 |  |
| 2 | Abilene, TX | 76.9 | $222,454 | $2,002 | 10.8% | 4.2% | 5.33 | 3.6 | 6.5% | 6.29 | 72.6 |  |
| 3 | Warner Robins, GA | 75.7 | $250,993 | $1,536 | 7.3% | 6.1% | 10.11 | 3.6 | 3.3% | 6.65 | 72.5 |  |
| 4 | Columbia, SC | 75.5 | $250,601 | $1,555 | 7.4% | 4.8% | 8.41 | 3.8 | 4.6% | 6.98 | 74.4 |  |
| 5 | Greenville, NC | 74.8 | $238,942 | $1,478 | 7.4% | 4.1% | 4.55 | 3.6 | 2.9% | 7.11 | 57.3 |  |
| 6 | Hickory-Lenoir-Morganton, NC | 74.4 | $262,845 | $1,558 | 7.1% | 2.2% | 9.04 | 3.2 | 5.1% | 8.41 | 64.5 |  |
| 7 | Iowa City, IA | 73.5 | $295,475 | $1,817 | 7.4% | 4.0% | -2.75 | 2.7 | 3.7% | 6.93 | 34.0 |  |
| 8 | Jackson, TN | 72.1 | $199,639 | $1,375 | 8.3% | 1.7% | 5.83 | 4.0 | 3.8% | 2.57 | 57.5 |  |
| 9 | Pittsburgh, PA | 72.0 | $222,362 | $1,490 | 8.0% | -1.0% | -2.27 | 3.0 | 4.5% | 2.39 | 38.9 |  |
| 10 | Champaign-Urbana, IL | 71.9 | $231,714 | $1,389 | 7.2% | 2.5% | -13.5 | 3.1 | 6.0% | 3.77 | 28.9 |  |
| 11 | Blacksburg-Christiansburg-Radford, VA | 71.4 | $278,017 | $1,903 | 8.2% | 0.2% | -0.81 | 3.7 | 5.3% | 2.7 | 31.4 |  |
| 12 | Cleveland, OH | 71.4 | $245,776 | $1,405 | 6.9% | -0.6% | -2.23 | 1.9 | 6.4% | 1.92 | 53.3 | ✓ |
| 13 | Johnson City, TN | 71.2 | $276,810 | $1,482 | 6.4% | 3.6% | 15.21 | 3.4 | 5.5% | 4.26 | 58.5 |  |
| 14 | Augusta-Richmond County, GA-SC | 71.1 | $246,854 | $1,466 | 7.1% | 4.0% | 7.44 | 4.2 | 4.1% | 6.5 | 75.7 |  |
| 15 | Lansing-East Lansing, MI | 71.1 | $241,318 | $1,341 | 6.7% | 1.4% | 6.05 | 3.6 | 5.4% | 1.79 | 54.3 |  |
| 16 | Gulfport-Biloxi, MS | 70.9 | $222,128 | $1,434 | 7.8% | 2.4% | 4.32 | 3.5 | 4.9% | 7.76 | 37.1 |  |
| 17 | Winston-Salem, NC | 70.9 | $273,236 | $1,475 | 6.5% | 4.2% | 8.69 | 3.4 | 4.0% | 6.66 | 52.0 |  |
| 24 | Fort Wayne, IN | 69.4 | $254,466 | $1,259 | 5.9% | 3.2% | 1.48 | 3.0 | 5.4% | 3.54 | 63.2 | ✓ |
| 53 | Little Rock-North Little Rock-Conway, AR | 65.3 | $225,998 | $1,209 | 6.4% | 2.7% | 4.83 | 3.4 | 3.1% | 4.08 | 59.3 | ✓ |
| 54 | Toledo, OH | 65.2 | $199,328 | $1,222 | 7.4% | -0.7% | -2.54 | 4.0 | 5.7% | 0.82 | 36.6 | ✓ |
| 57 | Odessa, TX | 64.8 | $249,406 | $1,542 | 7.4% | 2.7% | -0.04 | 3.7 | 5.1% | 5.42 | 33.5 | ✓ |
| 75 | Montgomery, AL | 62.5 | $209,915 | $1,364 | 7.8% | 0.6% | -1.75 | 3.7 | 4.5% | 2.77 | 30.9 | ✓ |
| 90 | Chattanooga, TN-GA | 60.3 | $313,330 | $1,467 | 5.6% | 4.2% | 9.92 | 3.4 | 4.3% | 5.03 | 50.8 | ✓ |
| 96 | Huntsville, AL | 59.7 | $311,869 | $1,367 | 5.3% | 9.6% | 18.4 | 3.0 | 2.5% | 8.33 | 65.8 | ✓ |
| 105 | Fayetteville-Springdale-Rogers, AR | 59.0 | $360,030 | $1,560 | 5.2% | 10.1% | 13.22 | 2.8 | 3.7% | 14.8 | 65.0 | ✓ |
| 107 | Midland, TX | 58.6 | $324,191 | $1,513 | 5.6% | 7.3% | 10.05 | 3.2 | 3.8% | 7.0 | 61.0 | ✓ |
| 155 | Louisville/Jefferson County, KY-IN | 55.5 | $273,440 | $1,356 | 5.9% | 2.3% | -0.19 | 3.8 | 4.5% | 4.38 | 56.1 | ✓ |
| 183 | Memphis, TN-MS-AR | 52.0 | $239,001 | $1,398 | 7.0% | -0.5% | -5.95 | 4.5 | 0.8% | 2.46 | 51.2 | ✓ |
| 199 | Philadelphia-Camden-Wilmington, PA-NJ-DE-MD | 49.6 | $381,057 | $1,864 | 5.9% | 1.4% | -3.42 | 3.6 | 4.5% | 2.04 | 58.9 | ✓ |
| 219 | Milwaukee-Waukesha, WI | 44.3 | $377,327 | $1,485 | 4.7% | -0.0% | -3.36 | 3.1 | 5.9% | 1.97 | 50.6 | ✓ |

Discovered (non-seed) markets in the top of the universe that are NOT on the seed list: Bangor, ME, Abilene, TX, Warner Robins, GA, Columbia, SC, Greenville, NC, Hickory-Lenoir-Morganton, NC, Iowa City, IA, Jackson, TN, Pittsburgh, PA, Champaign-Urbana, IL, Blacksburg-Christiansburg-Radford, VA, Johnson City, TN, Augusta-Richmond County, GA-SC, Lansing-East Lansing, MI.

## 2. Stage 2 — properties

Listings pulled: 0 · candidates after early filter: 0 · underwritten: 0 · skipped for API budget: 0.

**No properties were underwritten.** RENTCAST_API_KEY missing: no live listings, no property records, no rent comps. Stage 2 skipped. Set the key (property/.env) and re-run.

## 4. Market report (selected markets)

| Market | Underwritten | Median price | Median gross rent | Median tax | Median econ cap | Median CF | Median CoC | Pop trend | Emp. trend | Wage | HPI 5y | Permits/1000 | Catalysts | Risks | Incentive | Confidence |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Bangor, ME | 0 | UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN | 3.1% | UNKNOWN | 1132.0 | 8.3% | 3.1 | University of Maine Morse Arena — 2,660-seat, 75,000 gsf bas | Healthcare concentration: Northern Light | City of Bangor Homeownership P | 90.0 |
| Abilene, TX | 0 | UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN | 4.2% | UNKNOWN | 1132.0 | 7.4% | 6.29 | Dyess AFB B-21 Raider beddown (third Main Operating Base): m | Dyess AFB mission dependence: B-21 beddo | NOT RESEARCHED | 90.0 |
| Warner Robins, GA | 0 | UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN | 6.1% | UNKNOWN | 1199.0 | 7.5% | 6.65 | Audi AG first US manufacturing plant (Middle Georgia Megasit | single-employer (Robins AFB) concentrati | Georgia Dream Homeownership Pr | 90.0 |
| Columbia, SC | 0 | UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN | 4.8% | UNKNOWN | 1191.0 | 7.8% | 6.98 | Scout Motors production center (Blythewood) — 2026-12-07 che | SC taxes non-owner-occupied residential  | Richland County Homeownership  | 90.0 |
| Greenville, NC | 0 | UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN | 4.1% | UNKNOWN | 1235.0 | 7.0% | 7.11 | Boviet Solar — first North American PV module/cell plant, Gr | public/health-sector concentration: ECU  | City of Greenville HOME Down P | 90.0 |
| Hickory-Lenoir-Morganton, NC | 0 | UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN | 2.2% | UNKNOWN | 1089.0 | 8.2% | 8.41 | Prysmian — $1B+ expansion of Claremont fiber-optic/glass pla | sector concentration in fiber-optic/data | Unifour Consortium Down-Paymen | 90.0 |
| Iowa City, IA | 0 | UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN | 4.0% | UNKNOWN | 1252.0 | 5.6% | 6.93 | Procter & Gamble Iowa City plant expansion — new production  | single-employer (University of Iowa + UI | City of Iowa City Down Payment | 90.0 |
| Jackson, TN | 0 | UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN | 1.7% | UNKNOWN | 1127.0 | 7.6% | 2.57 | Prysmian Jackson cable/fiber plant expansion (doubles facili | BlueOval City (Stanton, Haywood County — | THDA Great Choice Plus down pa | 90.0 |
| Pittsburgh, PA | 0 | UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN | -1.0% | UNKNOWN | 1421.0 | 5.6% | 2.39 | Eos Energy Enterprises headquarters relocation (Nova Place,  | court-ordered countywide reassessment (L | Urban Redevelopment Authority  | 85.0 |
| Champaign-Urbana, IL | 0 | UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN | 2.5% | UNKNOWN | 1242.0 | 7.4% | 3.77 | Illinois Fermentation and Agriculture Biomanufacturing (iFAB | single-employer (University of Illinois  | IHDA Access Home (statewide Il | 90.0 |
| Blacksburg-Christiansburg-Radford, VA | 0 | UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN | 0.2% | UNKNOWN | 1096.0 | 6.9% | 2.7 | Volvo Trucks New River Valley Plant $400M upgrade (Dublin, P | single-employer (Virginia Tech) concentr | Virginia Down Payment Assistan | 85.0 |
| Cleveland, OH | 0 | UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN | -0.6% | -0.1% | 1342.0 | 7.5% | 1.92 | Enclosed Huntington Bank Field (Browns dome) + adjoining mix | healthcare concentration — Cleveland Cli | Cuyahoga County Down Payment A | 92.0 |
| Johnson City, TN | 0 | UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN | 3.6% | UNKNOWN | 1086.0 | 9.7% | 4.26 | BWXT High Purity Depleted Uranium (HPDU) metal plant expansi | Economy anchored by three institutions — | Northeast Tennessee/Virginia H | 90.0 |
| Augusta-Richmond County, GA-SC | 0 | UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN | 4.0% | UNKNOWN | 1199.0 | 7.6% | 6.5 | Savannah River Plutonium Processing Facility (SRPPF) — NNSA  | Federal concentration: Fort Gordon (rena | Georgia Dream Homeownership Pr | 90.0 |
| Lansing-East Lansing, MI | 0 | UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN | 1.4% | UNKNOWN | 1288.0 | 6.6% | 1.79 | LG Energy Solution Michigan-Lansing battery cell plant (226  | public-sector concentration: State of Mi | City of Lansing Down Payment A | 90.0 |
| Gulfport-Biloxi, MS | 0 | UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN | 2.4% | UNKNOWN | 1068.0 | 6.4% | 7.76 | Gulf Ship shipyard modernization (Gulfport) (announced); HII | Windstorm/coastal insurance is the domin | NOT RESEARCHED | 90.0 |
| Winston-Salem, NC | 0 | UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN | 4.2% | UNKNOWN | 1206.0 | 7.9% | 6.66 | Innovation Quarter Phase II expansion (28 acres, up to 2.7M  | Hanesbrands, the city's largest public c | Forsyth County Community & Eco | 90.0 |
| Fort Wayne, IN | 0 | UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN | 3.2% | UNKNOWN | 1169.0 | 8.2% | 3.54 | Google data center + operational support complex, 700-acre c | Headline catalyst (Google $2B data cente | MakeMyMove 'Fort Wayne, Indian | 90.0 |
| Little Rock-North Little Rock-Conway, AR | 0 | UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN | 2.7% | UNKNOWN | 1182.0 | 5.8% | 4.08 | Amazon logistics facility at the Port of Little Rock (930,00 | Property-tax reset on purchase: Ark. Cod | City of Little Rock Down Payme | 90.0 |
| Toledo, OH | 0 | UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN | -0.7% | UNKNOWN | 1193.0 | 7.2% | 0.82 | Stellantis Toledo Assembly Complex — nearly $400M to add an  | auto-cycle exposure — Stellantis Toledo  | City of Toledo Home at Last —  | 85.0 |
| Odessa, TX | 0 | UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN | 2.7% | UNKNOWN | 1470.0 | 5.1% | 5.42 | Texas Critical Data Centers AI/HPC campus, Ector County (New | Oil/gas boom-bust exposure, heavier than | City of Odessa Homebuyer Assis | 90.0 |
| Montgomery, AL | 0 | UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN | 0.6% | UNKNOWN | 1179.0 | 6.6% | 2.77 | Hyundai Motor Manufacturing Alabama engine-production expans | Employment base is government-heavy (Max | NOT RESEARCHED | 90.0 |
| Chattanooga, TN-GA | 0 | UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN | 4.2% | UNKNOWN | 1242.0 | 7.8% | 5.03 | NOVONIX Enterprise South synthetic graphite anode plant (31, | Volkswagen Chattanooga (3,937 FT per Cha | City of Chattanooga Down Payme | 90.0 |
| Huntsville, AL | 0 | UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN | 9.6% | UNKNOWN | 1486.0 | 5.8% | 8.33 | U.S. Space Command permanent headquarters relocation to Reds | single-employer (Redstone Arsenal / fede | City of Huntsville Home Owners | 90.0 |
| Fayetteville-Springdale-Rogers, AR | 0 | UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN | 10.1% | UNKNOWN | 1389.0 | 8.0% | 14.8 | Walmart New Home Office, Bentonville: 350-acre headquarters  | Property-tax reset on purchase: Ark. Cod | Arkansas Development Finance A | 90.0 |
| Midland, TX | 0 | UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN | 7.3% | UNKNOWN | 1755.0 | 4.6% | 7.0 | AST SpaceMobile 400,000+ sf satellite manufacturing facility | Oil/gas boom-bust exposure: energy & min | City of Midland Homebuyer Assi | 90.0 |
| Louisville/Jefferson County, KY-IN | 0 | UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN | 2.3% | UNKNOWN | 1322.0 | 6.0% | 4.38 | Ford Louisville Assembly Plant retool for Universal EV Platf | Ford Louisville Assembly $1.9B retool is | Louisville Metro Office of Hou | 90.0 |
| Memphis, TN-MS-AR | 0 | UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN | -0.5% | UNKNOWN | 1321.0 | 4.1% | 2.46 | xAI / SpaceX AI 'Colossus' supercomputer campus — Colossus I | Shelby County population is shrinking: 9 | City of Memphis Citywide Down  | 85.0 |
| Philadelphia-Camden-Wilmington, PA-NJ-DE-MD | 0 | UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN | 1.4% | UNKNOWN | 1533.0 | 5.1% | 2.04 | Philadelphia Navy Yard redevelopment (Ensemble/Mosaic) — Gre | Philadelphia Wage/Earnings Tax (3.74% re | Philly First Home (City of Phi | 90.0 |
| Milwaukee-Waukesha, WI | 0 | UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN | -0.0% | UNKNOWN | 1325.0 | 8.0% | 1.97 | Microsoft Mount Pleasant AI datacenter campus (Racine County | Microsoft's $7B+ Mount Pleasant AI datac | Milwaukee Home Down Payment As | 85.0 |

## 5. Data-quality problems (biggest first)

- RENTCAST_API_KEY missing — no live listings, property records, tax bills, or rent comps; Stage 2 could not run on real data.
- CENSUS_API_KEY missing — ACS income, renter share, 2-4 unit stock share, vacancy and ZIP-level neighborhood profiles are UNKNOWN (Census API now requires a key).
- BRAVE_SEARCH_API_KEY missing — relocation incentives, landlord law, assessor sources and project catalysts were not researched automatically; the weekly Claude run must fill research/markets/*.yaml via web search.

## 6. API calls used

- bls: {'live': 0, 'cached': 2}
- bls_laus_file: {'live': 0, 'cached': 1}
- census_bps: {'live': 0, 'cached': 1}
- census_popest: {'live': 0, 'cached': 1}
- fhfa: {'live': 0, 'cached': 1}
- zillow: {'live': 0, 'cached': 2}

## 7. Keys / data that would most improve accuracy

- RENTCAST_API_KEY (highest impact): live 2-4 unit listings, property records with actual tax bills/assessments, unit counts, rental comps and AVMs — without it there is no property-level analysis.
- CENSUS_API_KEY (second): metro and ZIP-level income, renter share, 2-4 unit stock share, vacancy, in-migration, industry mix (economic diversity).
- BLS_API_KEY: lifts the shared-IP daily quota so QCEW wages and LAUS series come from the API reliably.
- BRAVE_SEARCH_API_KEY: automated research leads for catalysts, incentives, landlord law and assessor sources (still human-verified).
- FRED_API_KEY: metro active-listing counts and median days on market (Realtor.com series on FRED) for liquidity/inventory.
- Non-API: a lender quote (replaces the 7.50% assumption), one landlord insurance quote per finalist, county tax bills and rent rolls for finalists.

---
_No number in this report is a lender quote, an insurance quote, or a verified tax bill unless its status says VERIFIED. UNKNOWN is deliberate._
