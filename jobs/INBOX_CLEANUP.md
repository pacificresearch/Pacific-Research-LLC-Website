# Nightly inbox cleanup (Andrew 12/06)

Runs at the end of the 8 PM EOD report, after outcomes are synced (so employer replies are recorded first).
Mailboxes: PRG Gmail (the Gmail connector; it also receives his forwarded personal Gmail) and PRG Outlook
(the Microsoft 365 connector; it also receives the LinkedIn alerts he forwards from his personal Outlook).

**Method: label + archive. Never delete, never trash, never mark spam, never unsubscribe.**
Gmail: add the label, then remove `INBOX` (unlabel_thread). Outlook: add the category and move to the matching folder
under Archive (outlook_batch_modify_labels with moveToFolderId); never a Deleted Items destination.

## STAYS in the inbox (Andrew's rule: "money / personal, and only real follow-ups — not automated stuff")
- **Money**: banks, credit cards, statements, bills, payments, PayPal, taxes, insurance, payroll, invoices,
  order confirmations with a charge, card/account changes, Google/AWS/GoDaddy billing notices.
- **Personal**: family/friends, VA (health, benefits, appointments, secure messages), county veterans service
  office and anything his representative sends for signature, medical, legal, housing.
- **Real follow-ups**: a message written by a person who expects an answer, e.g. a recruiter or hiring manager
  writing personally (interview scheduling, phone screen, assessment link), a contracting officer, a teaming
  partner, a government help-desk ticket about PRG registrations (SAM, PIEE, SBA/VetCert), a client or vendor.
- **Open items from this system**: only (a) tonight's job report, (b) any DECISION NEEDED / INTERVIEW REQUEST
  email whose question is still unanswered, and (c) an email with a live deadline (e.g. Penn SparkHire due 12/9).
  Everything older from the system is archived.
- Anything starred or marked important **by Andrew himself**, and anything you are unsure about. Unsure = keep.

## ARCHIVED (with label / Outlook folder+category)
| Label | What |
|---|---|
| `Jobs/Applications` | ATS receipts ("thank you for applying"), application status updates, **rejections** (record them in jobbot first), Workday/iCIMS/Greenhouse account, password-reset and verification-code emails older than 1 day |
| `Jobs/Alerts` | LinkedIn/Indeed/Glassdoor job alerts, including the "FW:" forwards from his personal Outlook; job-board digests and "jobs you may like" |
| `Jobs/System` | This system's own emails once superseded: older nightly reports, midday updates, packet emails older than 7 days, corrections |
| `Orders & Shipping` | Shipped / out-for-delivery / delivered notices (the order confirmation itself is money and stays) |
| `Notifications` | Credit-score-went-up alerts, account "tips", app/security notices that need no action, DMARC reports, calendar auto-replies, "accepted:" meeting receipts, newsletters |
| `Promotions` | Marketing, sales pitches, cold outreach from vendors (e.g. financing offers), webinars, surveys |

## Forwarded personal Outlook (aodhan.o@outlook.com → PRG Gmail, Andrew 12/10)
Andrew forwards his personal Outlook into PRG Gmail. Find it with
`(to:aodhan.o@outlook.com OR from:aodhan.o@outlook.com OR deliveredto:aodhan.o@outlook.com)`.
- Every such thread also gets the label `Outlook (aodhan)` so he can see where it came from.
- Then sort it by the same rules above: money / personal / real follow-ups stay in the inbox; everything
  automated gets its category label and is archived.
- If Andrew set the Gmail filter ("Skip the Inbox" + label `Outlook (aodhan)`), forwarded mail never lands in
  the inbox: sweep that label instead and **move the keepers back to the inbox** (add `INBOX`).
- Volume control: besides the nightly run, the 3-hourly keep-alive does a light sweep of the last 4 hours of
  forwarded mail (same rules, same report counts roll into the nightly line).

## Report
Add one line to the nightly email: "Inbox cleanup: archived N (Applications a, Alerts b, …); kept M in inbox."
If an archived thread later gets a reply from a person, Gmail puts it back in the inbox on its own; leave it.
