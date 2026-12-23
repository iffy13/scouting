# Deliverability: where we stand (2026-12-24)

No test emails were sent for this report. Scoring is offline, on the real
compose pools rendered with fixture leads (`test_spam_score.py`, 367 variants:
studio/agency/UGC/edu/creator/server, small creators, 3D niches, gamedev,
forum, ES/PT/FR/JA/IT, AI first-message shapes).

## Old vs new (same 355-variant render, same checker rules)

| Measure | Before v1.5.0 | After |
|---|---|---|
| Avg words, first message | 67.7 | 58.3 |
| Longest first message | 97 words | 71 words |
| Variants over 75 words | 94 / 355 (26%) | 0 |
| Presumptive need claims ("you need", "still need", "holding it back", "slowing down your") | 49 / 355 | 0 |
| Spam-score failures (score >= 10) | 50 / 355* | 0 |

\* 40 were checker false positives (foreign-language opt-outs not recognised,
UEFN counted as ALL CAPS). The integrated `spam_score.py` recognises
ES/PT/FR/IT/JA opt-outs and platform acronyms, so the honest old failure
count on content alone was the 94 over-length + 49 presumptive variants.

## Rules now enforced by the build gate (`spam_score.py` + `test_spam_score.py`)

- First message 25-75 words, plain text, one link max, no shorteners.
- No spam triggers (free, discount, special offer, act now, urgent, money
  claims...). Bare "offer" is allowed: it is the house tone.
- Offer, don't presume: "I offer 3D models, refreshes, mascots and emotes.
  Would any of that help?" Presumptive claims fail the build unless the
  buyer stated the need (reply drafts mirror their words; not scored here).
- No em dashes, double spaces, AI words, excess punctuation, ALL CAPS.
- Opt-out line required, in the email's language.
- AI drafts (dashboard + Workers AI prompt): same tone, 60-75 words max,
  Discord @iffy_studio, ask for theirs, WhatsApp secondary.

`roblox_outreach.lint()` enforces the same 75-word cap and presumptive ban
at send time, so a dashboard custom wording that breaks the rules is caught
before sending, not just in tests.

## What this does not prove

Offline scoring cannot prove inbox placement. Placement also depends on
mailbox reputation, volume/ramp, bounce and complaint rates, SPF/DKIM/DMARC,
and how recipients react. The copy side is now as clean as we can measure
without sending.

## Test plan (needs Samuel's approval before any sending)

1. Seed test, one email per mailbox (info@, hello@, admin@, samuel@) to a
   seed inbox Samuel controls, using one real variant each. Check
   Inbox / Promotions / Spam placement. 4 emails total, no leads contacted.
2. If any lands in Spam: note mailbox + variant, adjust copy/volume for that
   mailbox, retest once. Do not bulk-resend.
3. Ongoing, no extra sending: watch bounce rate per mailbox in the
   dashboard (keep under ~2%), reply rate by source (Source performance),
   and opt-outs. A rising bounce rate is the early warning, not copy score.
4. Optional later: Google Postmaster Tools for the sending domains to see
   domain reputation and spam rate directly.

Note: the old `test_deliverability.py` in this repo sends live seed emails
and rescues from Spam (auto-warmup). It currently fails on a missing
`verifier` module and was not run. Do not run it without Samuel's explicit
approval; the plan above is the smaller, safer version.
