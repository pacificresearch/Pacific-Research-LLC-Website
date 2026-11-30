#!/usr/bin/env python3
"""Builds the personalized first-wave emails. Prints JSON [{to, subject, body_html, manufacturer, tz}].
Usage: send_wave.py [TZ ...]   (filter to recipient time zones currently inside the 8-5 window)"""
import html, json, os, sys
sys.path.insert(0, os.path.dirname(__file__))
from openers import W
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
M = {m["manufacturer"]: m for m in json.load(open(os.path.join(HERE, "manufacturers.json")))}
SUBJECT = "Federal Government Distribution Partnership — Pacific Research Group LLC"
SIG = ("Best regards,<br><br>Andrew O'Donnell<br>Managing Director<br>Pacific Research Group LLC<br>"
       "SBA-Certified SDVOSB · UEI J585TLDV1CH1 · CAGE 1Z9B6<br>Orange, CA<br>(650) 213-2381<br>"
       "andrew@pacificresearchllc.com<br>pacificresearchllc.com")
def body(name, w):
    e = html.escape
    disp = name.split(" (")[0]
    return "".join([
        f"<p>{e(w['greeting'])},</p>",
        f"<p>{e(w['opener'])}</p>",
        f"<p>I am reaching out on behalf of Pacific Research Group LLC, an SBA-certified Service-Disabled Veteran-Owned Small Business pursuing federal procurement opportunities. We are interested in establishing an authorized reseller, dealer, or distribution relationship with {e(disp)} to supply your products to U.S. federal agencies.</p>",
        f"<p>{e(w['ask'])} More broadly, we would appreciate information on your partnership application process, wholesale and government pricing, manufacturer authorization letters, direct fulfillment to government sites, payment terms, and any training or sales requirements.</p>",
        "<p>Our objective is a long-term commercial partnership that expands federal sales for both organizations. Please let me know the appropriate next steps, or point me to the right partnership representative.</p>",
        "<p>If you would prefer not to receive further messages from me, just reply and say so, and I won't write again.</p>",
        f"<p>{SIG}</p>"])
if __name__ == "__main__":
    tzs = set(sys.argv[1:])
    out = []
    for name, w in W.items():
        m = M[name]
        if tzs and w["tz"] not in tzs:
            continue
        if m.get("do_not_contact") or m.get("outreach_hold") or (m.get("tier1") or {}).get("result") != "CLEAR":
            print("BLOCKED", name, file=sys.stderr); continue
        out.append({"manufacturer": name, "to": m["contact_email"], "tz": w["tz"], "subject": SUBJECT, "body_html": body(name, w)})
    print(json.dumps(out, indent=1, ensure_ascii=False))
