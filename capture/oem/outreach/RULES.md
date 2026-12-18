# Cold outreach sending rules (Andrew, 2026-11-30, standing, no exceptions)

Supersedes the wave-1 template and `QUEUE.json` (marked SUPERSEDED). Andrew said "send":
send without asking for approval of the list. These rules govern every manufacturer email.

## Sending
1. Daily quota: 20 DELIVERED emails (Andrew 12-18, raised from 10). A send that bounces does not
   count toward the 20; check the Inbox for "Undeliverable" about 15 minutes after each send and
   replace each bounce with the next firm, at most 4 replacements a day (24 sends maximum).
   Follow-ups (rule 20) count toward the 20. At least 3 to 5 minutes between sends.
   Automatic step-down: if a day has 3 or more bounces of any kind, or any spam bounce, the next
   sending day's quota is 10; return to 20 after one day with 1 or fewer bounces.
2. Never the same subject twice in one day. Subject is 4 to 8 plain words naming the company's product.
3. Before each send, search Sent Items for that address AND that domain in the last 30 days. If
   found, skip it and report it.
4. Only addresses printed on the company's own site or another verified source. Never construct one.
   Unverifiable: list the company for Andrew instead of sending. Generic role addresses (dealers@,
   info@, sales@, contact@ and the like) only when the company's own website prints that exact
   address; prefer a named person or a published government/dealer channel contact (Andrew 12-18,
   after four guessed-or-stale generic addresses bounced 12-16/12-17).
5. After each batch, check the Inbox for "Undeliverable". Report each bounce: company, address,
   error code. If 2 or more come back as spam (550 5.7.350 or similar), stop sending for the day.

## Writing
6. Under 90 words, plain text only (bodyType text). No HTML, images, attachments or tables, and no
   links except the one website line in the signature (rule 11).
7. No em dashes or special characters anywhere, subject included. Plain hyphens and commas.
8. No dollar figures or statistics in the first email.
9. None of: "partnership opportunity", "long-term commercial partnership", "expand sales for both
   organizations", "wholesale pricing", "act now", "free", "guarantee", opt-out or "I won't write
   again" lines.
10. Each email is different: open with one specific detail about that company (a product line, a
    program on its site, recent news), then close with exactly these two sentences (Andrew 12-08: the
    single-sentence version read awkwardly): "Do you work with distributors or dealers on government
    orders? If so, who would be the best person to speak with?"
11. Signature, four lines (Andrew 12-09: always end with the PRG website link):
    Andrew O'Donnell
    Pacific Research Group LLC
    (650) 213-2381
    https://pacificresearchllc.com
    The full https:// URL makes Outlook and most mail clients show it as a clickable link in a
    plain-text email (checked 12-09: the site answers 200). No UEI, CAGE or certification lines in
    the first email.

## Default
12. Unless Andrew says "send", create Outlook drafts instead. (He said "send" on 11/30.)

## Order
Named government or channel contacts first (deliverability and relevance), then by estimated net
profit. The day's batch is in `outreach/DAY_<date>.json`; each entry is sent by a scheduled
check-in, one per check-in, 4 minutes apart.

## Microsoft 365 outbound spam protection (checked 2026-12-01)

Source: https://learn.microsoft.com/en-us/defender-office-365/outbound-spam-protection-about and the
Exchange Online sending limits it links to.

**Diagnosis of the 11/30 bounces.** Read from the NDR headers for sales@penflex.com:
- Our authentication is fine: SPF pass, DKIM pass, DMARC pass. Microsoft's own outbound filter scored
  the message SCL 1, not spam. Microsoft did not block or restrict the account.
- The rejection came from the recipient's filter (Barracuda, `cudaops.com`), which returned 550
  5.7.350. That is a judgement on the content and sender, not a fault in our mail setup.
- Likely causes: the old wave-1 format (HTML, an em dash in the subject, a dollar figure, an opt-out
  line, the same subject sent 46 times in one afternoon), and the header `x-ai-generated: mcp-office365`
  that the connector stamps on every message it sends.

DNS checked: SPF `v=spf1 include:secureserver.net include:spf.protection.outlook.com -all`; DKIM
selector1 and selector2 CNAMEs present; DMARC `p=none` reporting to andrew@.

**Rules added from Microsoft's guidance:**
13. Stay far below Exchange Online limits: 30 messages per minute and 10,000 recipients per day.
    Microsoft calls bulk mail from Microsoft 365 "best effort" only. Our 10 a day, 4 minutes apart,
    is well inside.
14. One recipient per message. Never Bcc lists, never multiple companies on one email.
15. List hygiene: an address that bounces for any reason is removed and never retried
    (`do_not_contact`), as Microsoft directs.
16. If any send returns **550 5.1.8** (sender restricted by Microsoft), stop all sending immediately.
    Tell Andrew: the account must be unblocked at security.microsoft.com/restrictedentities after a
    password reset, per Microsoft.
17. Never send from a primary-domain address in bulk. Ten personal one-to-one emails a day is not bulk.
    Any future volume above that goes through a dedicated subdomain or a third-party provider, as
    Microsoft recommends.
18. CORRECTED 2026-12-05: drafts do NOT avoid the `X-AI-Generated` header. The connector's own
    description says a draft is stamped with it too. Drafts are used because unattended sends stall
    on approval (every scheduled send 12-01 to 12-04 stalled or never ran), not for deliverability.
    The only ways around the header are Andrew writing in Outlook himself or a separate sending
    domain/provider (rule 17).
19. Never write that PRG "supplies" or "sells to" federal agencies. It has no supply sales yet.
    Say it "bids on federal supply orders" (Andrew 12-05: do not misrepresent sales history).
20. Follow-ups (added 2026-12-16 after Andrew asked about the unanswered first wave). One follow-up
    per firm, sent as a reply in the original thread, no sooner than 30 days after the first email
    (rule 3), and only if there is no reply, no bounce and no do_not_contact. Under 50 words, same
    rules 6-11, no new claims. A follow-up counts toward the 10-a-day cap. Never a second follow-up.
    Carried first-time sends go before follow-ups. Mark it FOLLOWED_UP with the date in outreach.json.
