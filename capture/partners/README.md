# Partner team-ups

Andrew, 12-16: "create a place on each of our potential partners ... when you
search SAM daily you flag ones that BurnBot and PRG can team on ... State and
Local as well. Do that for all the companies we've met so far."

## The place for each partner

`partners.json` has one block per company PRG has met (11 blocks, 12 firms:
Compendious rides with Binnacle). Each block holds:

- **Identity from SAM.gov's entity API** (pulled 12-16): legal name, UEI,
  CAGE, HQ, NAICS, and whether SAM lists it as SDVOSB. SAM's SDVOSB flag is
  the firm's own assertion. Confirm an SBA VetCert before relying on it in
  a set-aside bid.
- **Relationship**: contact, where the conversation stands, and what the
  firm does, taken from its own emails or SAM narrative.
- **Role**: who primes and who performs.
- **match**: the NAICS, PSC codes and keywords that flag a notice for that
  partner. Tune these; the code does not need to change.
- **capability_source** (Andrew, 12-16): where the match rules come from.
  When PRG has the partner's capability statement, every keyword and code
  is taken from it (the doc and date are recorded), so a flag means the
  notice asks for work the partner says it does. Keywords name work, never
  a buyer: "Defense Health Agency" says who is buying, not who fits (the
  selftest rejects agency names). With no statement on file the report
  says so on that partner's section, and the flags are a looser fit.

Capability statements on file (12-16): MicroHealth, Forrey, East Quarry,
Osborne, Symmetric. Still to request: BurnBot, Binnacle/Compendious,
Delta Summit, Rich in Thought.

To add a partner, copy a block, pull the firm from the SAM entity API (UEI,
NAICS), fill in the relationship from the emails, build the match rules
from their capability statement, and run the selftest.

## Where the flags show up

| Run | Output |
|---|---|
| Daily SAM matcher (cloud runs and Andrew's PC) | "🤝 Partner Team-Ups" section in the executive HTML report, the markdown report, and a "Partner Team-Ups" Excel tab |
| `python3 capture/partners/partner_fit.py --days 1` | `reports/PARTNER_FIT_<date>.md` and `.json` |
| Daily boss report | one action row per partner with new flags |

Each flag names the notice, buyer, set-aside, due date, why it fits, and the
team structure:

- who primes on that set-aside;
- the 50% limitation on subcontracting (both SDVOSB counts as similarly
  situated);
- the nonmanufacturer rule and part-number (NSN) limits for the supply
  partners, Penflex and Vestil.

Expired notices and award notices are dropped. Superseded amendments are
collapsed to the latest version. A biddable notice due in under 7 days is
marked ⏳.

## What is covered

- **Federal:** SAM.gov, for every partner's codes, including codes outside
  PRG's own list.
- **State and local, live:** LA County open bids (LACoBids).
- **Not covered, and the report says so:**
  - Cal eProcure: this environment's network refuses it with HTTP 403.
    CAL FIRE fuels work posts there, so BurnBot's state work needs a hand
    check.
  - City and county portals on PlanetBids, OpenGov and Bonfire: these are
    JavaScript portals with no keyless API.

## Rules

A flag is a lead to raise with the partner. Nothing is sent, and no partner is
named to an agency, without Andrew (CLAUDE.md, `intl/COMPLIANCE_RAILS.md`
Rail 2).
