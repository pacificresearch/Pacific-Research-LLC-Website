# Job lane strategy v3 (Andrew 12/30)

Goal: get the most out of expected pay, career advancement, international exposure, equity and interview
conversion. Positions that rank below the bar never fill a quota.

Code: `jobbot/strategy.py` holds the decisions and has its own unit tests (`tests/test_strategy.py`). It is
wired into `job_scoring.score`, `semantic.blend`, `pipeline.qualify / shortlist / prepare` and
`application_tracker`. To roll back, set `strategy: legacy` in `data/config.yaml`.

## Allocation (`strategy.LANES`, `daily_total` default 20)

| Lane | Share | 20/day | What counts |
|---|---|---|---|
| `ir` | 30% | 6 | Foreign policy, diplomacy, geopolitical risk and intelligence, international organizations, development, public-private partnerships, foreign government relations |
| `defense` | 20% | 4 | International defense, government partnerships, national security programs (Anduril, Palantir, Shield AI, Helsing, Vannevar Labs and others) |
| `vc_health_ai` | 20% | 4 | Venture-backed healthcare, biotech and AI (Anthropic, OpenAI, Scale AI, Abridge, Glean and others) |
| `intl_bd` | 15% | 3 | International BD, market expansion, strategic partnerships |
| `ghs` | 10% | 2 | Global health security and humanitarian operations |
| `clinical` | 5% | 1 | Senior clinical research and clinical program management only |
| `other` | 0 | 0 | Never shortlisted |

When a lane is short of qualified roles, its slots go to other lanes only for roles that clear `spill_bar` (75).
Otherwise they stay empty. Each lane takes at most 2 roles per employer per day, and only one requisition per
role title (`Anduril` and `Anduril Industries` count as the same employer).

## Gate (`strategy.gate`)

| Result | Fires when |
|---|---|
| **reject** | The title is routine coordinator, technician, assistant, entry-level, junior research or intern work. |
| **reject** | The function is outside his documented experience (engineer, scientist, sales AE/SDR, recruiter, legal, finance, clinician). |
| **reject** | The advertised top of the range, annualized, is under **$120K**. |
| **reject** | A clinical-lane role is not senior. |
| **review** | An exceptional international-affairs role (`ir`) is below $120K. It goes to a separate review queue (`applications.review_queue = ir_below_floor`, `shortlist()['review']`) and never into the main queue. |
| **hold** | The role sits outside the six lanes. |
| **qualify** | Everything else, provided the v3 score is at least `min_score_v3` (55). |

## Score (0-100)

| Component | Weight | Basis |
|---|---|---|
| Expected compensation | 25% | Annualized; $150K-$250K+ scores highest |
| Interview conversion | 25% | The existing outcome-calibrated model, blended with the Claude requirement review |
| Advancement / seniority | 15% | Priority titles score highest |
| Genuine international exposure | 15% | See below |
| Equity / variable pay | 10% | See below |
| Target-employer tier | 10% | Tier from the target list |

**Compensation.** Hourly pay is multiplied by 2,080, daily by 260, weekly by 52 and monthly by 12. Pay is
read from the structured fields first, then from the posting text. Funding, revenue and budget figures
("$60M+ raised", "$180B+ annually") are never read as pay.

**Equity.**

| Status | Meaning |
|---|---|
| `confirmed` | The posting itself offers equity, options, RSUs or a stock grant. "Health equity" and DEI wording are ignored. |
| `rsu_likely` | Public company, but the posting is silent. |
| `speculative` | Private, venture-backed company, and the posting is silent. |
| `not_applicable` | Foundation, UN, government or university. Scored neutral, not penalized. |
| `none` | Private company that offers none, or does not say. |

Bonus, commission and uncapped commission are flagged separately.

**International.** A role counts as international when:
- the place of performance is abroad,
- the title carries an international term and the description has at least one strong signal (ministries,
  embassies, allied governments, foreign military sales, multilateral bodies, cross-border work, regional
  remits), or
- the description has three or more strong signals.

Boilerplate about the employer being global ("a global leader in 60 countries") is stripped before the
check. A domestic clinical-research title is never international because the sponsor operates globally.

## Seven resume versions (`strategy.resume_version` → `tracks.SPECS`, text in `data/profile.yaml` `tracks`)

`intl_affairs` · `natsec_defense` · `global_health_security` · `healthtech_ai` · `partnerships_bd` ·
`exec_program_ops` · `clinical_leadership`

Every version restates documented CV facts only: no new numbers, credentials, languages, clearance, or
management experience that isn't there. The fact guard still runs on every build.

## Quality control

- **Official site.** `jobbot/verify.py` runs before materials are built. Greenhouse, Lever and Ashby
  postings are checked through their public APIs. Other links are checked by HTTP status and "closed"
  wording on the page.
  - Aggregator-only URLs (ZipRecruiter, Indeed, LinkedIn, VC portfolio boards and the like) are
    rejected.
  - Each check is stamped in `jobs.last_verified` and `jobs.verified_status`.
- **Requirements.** The Claude mandatory-requirement review stays required before materials are built, and
  transferable experience is accepted where the posting allows it.
- **Dedupe.** Applications are matched against every prior application on employer + normalized title,
  and on canonical posting URL across sources.
- **Tracking.**
  - New columns on `applications`: `lane`, `resume_version`, `comp_annual_min/max`, `comp_label`,
    `equity`, `variable_pay`, `review_queue`, `v3_score`, `outcome`, `outcome_at`.
  - `outcome` is stamped automatically on INTERVIEW, OFFER or a post-submission rejection.

## Discovery

- **Main engine:** `employers.yaml` + `search.yaml`, unchanged.
- **International-affairs engine:** `intl_affairs.yaml`, run with `python3 -m jobbot discover --engine
  intl_affairs`. It also runs in the daily cycle.
  - It has its own title vocabulary, so the clinical-lane include list never filters out foreign-policy,
    diplomacy, risk, development or defense-partnership roles.
  - 34 curl-verified boards; the target employers on unsupported ATSs are listed at the bottom of the file.
  - The USAJOBS international-affairs queries need `USAJOBS_API_KEY` and `USAJOBS_EMAIL`.
- **VC portfolio boards and big tech:** a16z, Sequoia, Accel, General Catalyst, Lightspeed, Thrive, 8VC,
  Insight, Khosla, Lux, Kleiner, Index, Greylock and YC were harvested 12/30.
  - Each posting is resolved to the employer's own Greenhouse, Ashby or Lever posting.
  - The same harvest covered Google, Amazon, Microsoft, Apple, NVIDIA, OpenAI, Anthropic, Palantir,
    Anduril, SpaceX, Shield AI, Saronic, Scale AI and others.

## Before / after (12/30)

The same open pool of 1,141 jobs was ranked both ways. The expanded pool adds 289 a16z, 2,435 other-VC and
1,603 big-tech postings.

| Top-20 shortlist | Legacy ranker | v3, same pool | v3, expanded pool |
|---|---|---|---|
| Median top of pay range | $165K | $228K | $250K |
| Roles at $150K+ | 65% | 89% | 90% |
| Equity confirmed in the posting | 15% | 50% | 55% |
| Any equity (confirmed, RSU or speculative) | 20% | 72% | 95% |
| Genuinely international | 15% | 44% | 80% |
| Target employers | 5% | 44% | 65% |
| Lane mix | 9 other, 8 clinical, 2 IR, 1 defense | 4 IR, 4 defense, 4 VC, 3 BD, 2 GHS, 1 clinical | 6 IR, 6 defense, 4 VC, 3 BD, 1 clinical |

The same-pool v3 column has 18 roles, not 20: the pool had too few qualifying roles to fill every lane.

**History.** Of the 439 applications submitted before 12/30:
- 235 were clinical research and 202 fell outside every v3 lane.
- 181 (41%) were coordinator-, junior- or technician-level titles that v3 now excludes.
- Zero were in the international-affairs, defense or venture health/AI lanes.
- The 8 interviews came from clinical (3) and other (5).

v3 deliberately cuts routine CRC roles, which produced 2 of those 8 interviews. Lane-level interview rates
will be re-measured once v3 applications have outcomes.
