# Cold outreach sending rules (Andrew, 2026-11-30, standing, no exceptions)

Supersedes the wave-1 template and `QUEUE.json` (marked SUPERSEDED). Andrew said "send":
send without asking for approval of the list. These rules govern every manufacturer email.

## Sending
1. No more than 10 emails in one session/day. At least 3 to 5 minutes between sends.
2. Never the same subject twice in one day. Subject is 4 to 8 plain words naming the company's product.
3. Before each send, search Sent Items for that address AND that domain in the last 30 days. If
   found, skip it and report it.
4. Only addresses printed on the company's own site or another verified source. Never construct one.
   Unverifiable: list the company for Andrew instead of sending.
5. After each batch, check the Inbox for "Undeliverable". Report each bounce: company, address,
   error code. If 2 or more come back as spam (550 5.7.350 or similar), stop sending for the day.

## Writing
6. Under 90 words, plain text only (bodyType text). No HTML, links, images, attachments or tables.
7. No em dashes or special characters anywhere, subject included. Plain hyphens and commas.
8. No dollar figures or statistics in the first email.
9. None of: "partnership opportunity", "long-term commercial partnership", "expand sales for both
   organizations", "wholesale pricing", "act now", "free", "guarantee", opt-out or "I won't write
   again" lines.
10. Each email is different: open with one specific detail about that company (a product line, a
    program on its site, recent news), then one question: do you work with distributors or dealers
    on government orders, and who should I talk to?
11. Signature: Andrew O'Donnell / Pacific Research Group LLC / (650) 213-2381. No UEI, CAGE or
    certification lines in the first email.

## Default
12. Unless Andrew says "send", create Outlook drafts instead. (He said "send" on 11/30.)

## Order
Named government or channel contacts first (deliverability and relevance), then by estimated net
profit. The day's batch is in `outreach/DAY_<date>.json`; each entry is sent by a scheduled
check-in, one per check-in, 4 minutes apart.
