# Daily outreach routine: paste this into claude.ai once

Why a routine: a fresh session started by a routine loads `.claude/settings.json`, so Outlook sends
run without permission prompts. Claude cannot attach the Microsoft 365 connector to a routine itself;
it has to be selected once in the routines screen.

Setup (one time): claude.ai/code -> Routines -> New routine
- Repository: pacificresearch/Pacific-Research-LLC-Website (branch main)
- Schedule: weekdays, 9:07 AM Eastern
- Connectors: Microsoft 365 (required)
- Permission mode: Auto
- Prompt: everything between the lines below

---
PRG manufacturer outreach, daily run. Andrew O'Donnell ordered this on 11/30 and 12/7: send without
asking him, then report at the end of the day. Follow capture/oem/outreach/RULES.md exactly.

1. git pull main. Read RULES.md, outreach.json, PRG_Global_Manufacturer_Distributor_Database.csv,
   manufacturers.json, and any DAY_*.json with entries still SCHEDULED.
2. Stop rules: if yesterday had 2 or more spam bounces (550 5.7.350 or similar), or any 550 5.1.8,
   send nothing today and report why. Honor any reply asking to stop: set do_not_contact.
3. Build today's list toward the rule 1 quota (20 delivered, or 10 after a bad bounce day): first any SCHEDULED entries carried from earlier days, then the
   next manufacturers per RULES.md (verified published email, Tier 1 CLEAR, no hold or
   do_not_contact, no address or domain in Sent Items or Drafts in the last 30 days, named
   government or channel contacts first, then by estimated net profit). Write each new email per
   rules 6-11: plain text, under 90 words, a unique 4-8 word subject naming the product, one
   specific detail from the firm's record, closing with the two sentences in rule 10 ("Do you work with
   distributors or dealers on government orders? If so, who would be the best person to speak with?"), signature "Andrew O'Donnell / Pacific Research Group LLC /
   (650) 213-2381 / https://pacificresearchllc.com" (rule 11, website link on its own line), ASCII only, no dollar figures, no banned phrases. Save as DAY_<today>.json.
4. Send them with outlook_send_mail (bodyType text), one at a time, at least 4 minutes apart, inside
   8 AM-5 PM Eastern. Check Sent Items for the address and domain right before each send. Mark each
   SENT in the DAY file and append it to outreach.json.
5. Replies: read the Inbox for replies from any outreach domain. Log them in outreach.json. A
   manufacturer that invites PRG to apply as a dealer: answer only with factual company information
   from capture/library/company_profile.md and ask for dealer pricing, drop-ship and GSA
   participating-dealer terms. Never send a price, quote, signed agreement, credit application,
   resale certificate or fee; list those for Andrew.
6. At 4:30 PM Eastern (use send_later to come back), check the Inbox for "Undeliverable" since
   morning and mark bounces BOUNCED and do_not_contact. Commit, open a PR and merge it to main.
   Then email Andrew a report from andrew@pacificresearchllc.com to andrew@pacificresearchllc.com,
   subject "PRG outreach report <date>", plain text: emails sent (company, person, subject), bounces
   with error codes, replies and what each asked for, what needs Andrew, and the running totals.
---
