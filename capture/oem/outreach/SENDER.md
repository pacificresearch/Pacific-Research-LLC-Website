# Send-queue runner (manufacturer partnership outreach)

Andrew, 2026-11-30: "Just send all the emails all at once." Sending authority:
`capture/SENDING_AUTHORITY.md` (supplier inquiries may be sent without asking).
Outlook send is pre-allowed in `.claude/settings.json`.

For each entry in `capture/oem/outreach/QUEUE.json` with `status: PENDING`, in file order:
1. Search Outlook Sent Items with `recipient` = the entry's `to`, plus the subject. If a message
   with this subject already went to that address, set `status: SENT (found in Sent Items)` and skip.
2. Send with `mcp__Microsoft_365__outlook_send_mail`: `to` = [entry.to], `subject` = entry.subject
   exactly, `body` = entry.body_html exactly, `bodyType: html`. Never edit the body.
3. On success set `status: SENT`, `sent_utc`. On a rate-limit error wait about 60 s and retry once;
   on any other error set `status: ERROR <message>` and continue.
4. Every 25 sends, append the sent rows to `capture/oem/outreach.json` (same fields as existing rows,
   wave 2, follow_up = send date + 7 business days) and commit + push.
5. At the end, search the Inbox for "Undeliverable: Federal Government Distribution Partnership"
   and mark those recipients `BOUNCED` in both files. Note any replies (auto-acks included).
6. Commit, push, merge to main. Report: sent / skipped / bounced / errors, with the evidence.

Never send a quote, price, or agreement. A reply that asks for credit applications, NDAs, dealer
agreements, fees or stocking orders goes to Andrew; do not answer it.
