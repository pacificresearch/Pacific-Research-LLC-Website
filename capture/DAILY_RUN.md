# Daily Capture Run — procedure for the scheduled session

> **CADENCE (Andrew, 2026-10-21): this run fires TWICE A WEEK, Monday and
> Thursday (13:00 UTC domestic, 14:00 UTC international), not daily.
> Look back 4 days so nothing posted between runs is missed. The two send
> blocks fire the same days. "Daily" below is historical wording.**

## 🩺 STEP 0 — SELF-TEST (run before anything else; Andrew's order 9/15)
The system must never rot silently again. Check, in order:
1. **Heartbeat**: read `capture/HEALTH.md` on main. If the newest
   successful-run date is more than 2 days old, the system has been
   failing — the notification to Andrew MUST lead with
   "⚠️ SYSTEM DEGRADED since <date>" and the failing check.
2. **SAM**: api.sam.gov reachable (one cheap query). Fail → notify:
   "network policy blocks api.sam.gov" + where to fix.
3. **Outlook**: Microsoft 365 tools available (ToolSearch for
   outlook_send_mail). Fail → the run still sweeps/screens/stages, but
   the notification MUST lead with: "⚠️ OUTLOOK DISCONNECTED — nothing
   can send. Fix: claude.ai/settings/connectors → Microsoft 365 →
   Disconnect → Connect fresh as Andrew@pacificresearchllc.com,
   accepting every permission screen."
4. **Queue**: capture/SEND_QUEUE.md parses; any item older than its
   deadline is pruned with a note, never sent.
At run end, update `capture/HEALTH.md` (via the ARTIFACT RULE PR):
date, each check ✅/❌, emails sent count, report path. HEALTH.md is
the heartbeat every later session trusts.

## 🧾 ARTIFACT RULE (Andrew, 9/15 — a run that leaves no trace FAILED)
Every run MUST land its artifacts where the next session can see them:
commit the day's report + PIPELINE refresh, push to a branch named
`capture/daily-YYYY-MM-DD` (or `intl/daily-YYYY-MM-DD`), open a PR to
main, and MERGE it before finishing (mcp github merge_pull_request —
sessions can merge their own run PRs). If pushing or merging fails,
the run's final notification to Andrew MUST begin "RUN FAILED —
artifacts not landed" and say exactly which step failed. A SUCCEEDED
Routine status with no merged artifacts is a silent failure; the
send blocks depend on today's committed report existing on main.

## ⚡ SEND CADENCE (Andrew's standing order 8/19)
Three send windows daily: MORNING (this 6:02 AM run), MIDDAY (~noon PT),
SIGN-OFF (~5 PM PT). Target: **at least 16 qualified outbound emails per
day** across the windows. Qualified = tailored capability responses to
gate-surviving pre-RFP notices, CO follow-ups, sub quote requests,
amendment acknowledgments. NEVER filler, never generic blasts, never
gate-failing notices; if qualified targets run short, send what
qualifies and report the shortfall honestly. Domestic only (intl/ is a
separate session's lane).

**Self-heal check (run every morning):** call `list_triggers`; if the
midday (~19:03 UTC) and sign-off (~00:04 UTC) Routines named "PRG midday
send window" / "PRG sign-off send window" do not exist, create them via
`create_trigger` (fresh session per fire, prompt = process
capture/SEND_QUEUE.md per its dedupe protocol FIRST, then fill the
window's quota per this cadence section, then update PIPELINE.md and
notify Andrew with the sent list).

A scheduled Routine fires a fresh cloud session every morning. That
session follows this procedure end-to-end and finishes with an
executive notification to Andrew. Human approval gates are marked ⛔ —
the run PREPARES those actions but never executes them.

## 1. Setup
- If `capture/WORKFLOW.md` is missing from the default branch, fetch and
  check out `claude/system-design-discussion-x15cat` (pre-merge state).
- Verify SAM.gov with a KEYED probe, not a reachability check: a
  bare GET to `api.sam.gov` answers 404 even with no key, so "the host
  is up" proves nothing (LEARNING_LOG 14). Issue one real search with
  the key the run will use and confirm HTTP 200. On 401/403 the key is
  dead or stale — STOP and notify; on a proxy 403 CONNECT the host is
  blocked — STOP and notify. Do not fabricate a report.

## 2. Generate the report
```
python3 samgov_opportunity_matcher.py --days 4 --limit 100 \
  > capture/reports/PRG_report_YYYY-MM-DD.md
```
**Partner team-ups are part of every domestic run (Andrew, 12-16).** The
matcher reads `capture/partners/partners.json`, pulls each partner's own
codes and LA County's open bids, and appends a "Partner team-ups" section
(also an Excel tab). Put each partner's flags in the notification. A flag is
a lead to raise with the partner, never a send. See `capture/partners/README.md`.

**Descriptions are hydrated automatically.** SAM's search endpoint
returns a URL in place of the notice body for 100% of notices, so the
run fetches each description before screening (cached across runs in
`~/.prg_desc_cache.json`). If the hydration line reports 0 retrieved,
the screen is running on titles only — STOP and fix it rather than
trusting the output.
(The SAM.gov key now lives in ONE place: the environment's network
secrets for `api.sam.gov`. The proxy attaches it as an `X-Api-Key`
header, so no key is stored in the code, in a `.env`, or in a shell.
Nothing needs to be set per-machine in the cloud.

`SAM_API_KEY` (or `--api-key`) still works and takes precedence —
use it off-proxy, e.g. on a local Windows checkout.

Either way the run ABORTS with exit 2 and writes no file if SAM
rejects the credential. A blank report is never produced.

## 3. Screen and select — VOLUME MODE (Andrew's standing order 8/17)
FIRST: for every pre-RFP notice (sources sought / RFI / presolicitation)
the matcher marks **`respond_recommended: True`**, draft a tailored
capability response the SAME DAY into its opportunity folder using
**`capture/templates/14_sources_sought_response.md`** — under 200 words,
answering only what the notice asks, in the notice's own words and
order. No FAR 9.104-1 recital, no SAM-registration sentence, no reflex
set-aside advocacy, and no credentials that do not bear on this scope
(Andrew, 8/19). Download notice attachments and follow any prescribed
format. Queue each as an Outlook draft when the connector is available;
notify Andrew of ALL pending sends. Never send a generic blast — the
8/17 batch sent one identical 118-word credential dump to a concrete
notice, a bat-removal notice, a staffing notice, and a software
subscription. Every response cites the notice's own scope language. Solicitations (biddable) still get ranked and selected below.
**Volume mode is gated on `respond_recommended`, NOT on "survived the
gate."** Those are different tests and conflating them is what sent three
of the 18 responses in the 2026-08-17 batch to notices PRG could never
win — including 36C26326Q1034, whose description opens "NOTICE OF INTENT
TO AWARD SOLE SOURCE ... THIS NOTICE IS NOT A REQUEST FOR COMPETITIVE
QUOTES." The contracting officer wrote back to correct us. A response
sent into a sole-source or intent-to-award notice costs credibility with
the exact CO we are trying to build a relationship with.

Before any batch send, confirm for every notice: `respond_recommended`
is True, `noncompetitive` is False, and the description was actually
retrieved (see step 2 — a notice screened on its title alone has not
been screened).

- Apply the CLAUDE.md capture-v3 gate to every notice in the report.
- Rank survivors by the report's weighted priority score, adjusted for:
  days of runway remaining, sub-$250K past-performance value, and
  recurring/follow-on potential.
- Select ONE opportunity as **CURRENT CONTRACT UNDER CONSIDERATION**.
  (Others stay listed in the report as backlog.) If nothing survives,
  the notification says so — that is a valid, cheap outcome.

## 4. Prepare the selected opportunity (per capture/WORKFLOW.md)
- Create the opportunity folder; write `00_screening.md`.
- Pull attachments from SAM if reachable; build the compliance matrix
  as far as the available documents allow.
- Draft proposal skeleton docs from `capture/library/`.
- Draft the CO email (RFI response, question submission, or quote cover
  — whatever the notice stage calls for), addressed to the CO of
  record, from Andrew@pacificresearchllc.com. If the Microsoft 365
  connector is available, save it as an Outlook DRAFT; otherwise write
  it to `03_proposal/co_email_draft.md`. ⛔ Andrew reviews and sends.
- If fulfillment needs hires: generate contingent job postings + the
  careers-page snippet per `05_job_posting_contingent.md`, insert into
  `site/careers/index.html`. LinkedIn/Indeed paste text goes in
  `05_staffing/`. ⛔ Andrew pastes to LinkedIn/Indeed.
- Commit everything to a branch `capture/YYYY-MM-DD-<notice-id>`, push,
  open a draft PR titled "Capture: <notice id> <short title>".

## 4b. Learning loop (principles of science — Andrew's standing order 8/19)
Open `capture/LEARNING_LOG.md`. Log every new kill pattern, pricing
lesson, or process failure from this run as a row (observation → fix).
If a kill criterion fired 3+ times cumulatively, propose the matcher
filter that automates it. The hypothesis under test: PRG can profitably
fulfill any contract that passes the gate — kills and losses refine the
gate, not the ambition.

## 5. Update the pipeline board
Refresh `capture/PIPELINE.md`: stages, deadlines, next actions, recently-done. This board is Andrew's single view of everything — keep it current and honest every run.

## 6. Notify (the run's final message — reaches Andrew by push + email)
Lead with: **CURRENT CONTRACT UNDER CONSIDERATION: <title> (<notice
id>)** — agency, response deadline, pursuit role, fulfillment model,
estimated value/margin band. Then, as a short checklist, the ⛔ actions
waiting on Andrew:
1. Send the drafted CO email (link/location of draft)
2. Post the prepared LinkedIn/Indeed text
3. Approve/adjust anything flagged in the compliance matrix
Then one line each for backlog survivors and the PASS count. No filler.

## Standing boundaries
- **Replying to a CO: use the reply tools, not `send_mail`.** Find their
  message and reply into the conversation so the exchange stays threaded
  on their end (`capture/WORKFLOW.md` Stage 2). `send_mail` with "RE:"
  in the subject starts a second thread. New conversations only.
- ⛔ NEVER submit a quote or a price, or publish a job posting to an
  external board. Prepare + notify only. Email to a contracting officer
  is sent only inside the boundary in `capture/SENDING_AUTHORITY.md`
  (Andrew, 2026-11-17: nonbinding sources-sought and RFI responses and
  clarification questions); everything else to a CO is prepare + notify.
  The careers page ships only via draft PR that Andrew merges.
- Amendments/updates on opportunities already in `capture/opportunities/`
  take priority over new selections — check them first (step 3).
- One selected contract at a time unless Andrew has said otherwise in
  the opportunity folder's `00_screening.md`.
