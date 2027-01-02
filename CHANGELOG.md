# Changelog

Versioning starts at 1.0.0 (2026-12-23). Every merge bumps the version:
patch for fixes, minor for features, major for breaking changes.
The dashboard footer shows the running version.

## 1.9.1 — 2027-01-02
- samuel@ sending re-enabled: its login now sits behind the new Gmail
  (samuelcamille023@gmail.com, "Send mail as" samuel@ verified), so the
  v1.6.5 pause is lifted. mailbox_pause pauses nothing by default;
  DISABLED_MAILBOXES can still pause any mailbox by prefix or address.
  The dashboard test-email From picker offers samuel@ again. Reading
  replies was never affected. hello@/info@/admin@ caps stay 100/day each.

## 1.9.0 — 2027-01-02
- Command Deck redesign (boss picked the direction and confirmed the preview):
  Today opens as one status board. A Command Deck header carries live status
  pills (sending on or paused for the night, GitHub connected, bounce rate
  against the 12% limit, samuel@ paused), the sending board with its big
  progress ring and bar comes first, then the big stat tiles (hot replies,
  waiting, follow-ups due, emailed today, per-mailbox sent/cap), the emails
  and replies chart, the money pipeline, and today's activity, all on the
  first screen. Mailbox health (sending mailbox, Gmail trust checks and the
  per-mailbox cards) now sits in the Sending tab under the batches. Restyle
  and relayout only: every feature, control and behaviour from 1.8.1 works
  exactly as before, including login persistence, GitHub auto-reconnect,
  mailbox caps, the reply drafting rules and lead origin chips.

## 1.8.1 — 2027-01-02
- GitHub connection in the dashboard reconnects by itself (boss asked): a failed
  connection no longer wipes the saved GitHub key, so there is no need to
  disconnect and reconnect again. The key is only removed by the Disconnect
  button. GitHub now connects after login, once the secure link has been
  checked (the old pre-login connect ran too early and could fail and wipe the
  key), the secure link check retries up to 3 times, a failed load retries
  once and then again after 20 seconds, and returning to the dashboard or its
  60-second refresh reconnects GitHub if it dropped during the session.

## 1.8.0 — 2027-01-01
- Dashboard AI relevance fix (boss asked: drafts must answer what the buyer
  actually said). Before: the buyer's words were squeezed through regex lists
  (one deliverable, digit-only quantities, a few styles/platforms, 4 signals),
  the AI saw only the latest reply clipped to 1500 chars, the prompt only
  forced mirroring 2 specifics, and nothing checked the draft afterwards, so
  it could pass every guard while ignoring half the email.
- Server (functions/api/ai.js): the reply text is now read in full (clip
  4000). A checklist pass extracts every point the buyer made: questions
  (price, time, samples, process, payment, revisions, source files, chat),
  multiple wants, quantities (spelled-out included), constraints and
  software/formats, budget, deadline, and the existing signals, first from a
  model pass that returns JSON, with the expanded deterministic extractor as
  fallback so drafting never breaks. Scout context (post title/snippet) is
  sent separately and labelled as NOT the buyer's words. The draft prompt
  must answer the checklist point by point, honestly ("what I need to
  confirm") instead of inventing a price/deadline/budget. A deterministic
  relevance verifier then compares draft against checklist: a dropped point
  triggers one rewrite with the missed points named, then the next model;
  if all fail the dashboard falls back as before. All existing guardrails
  stay: offer-don't-presume first outreach (60-75 words, "I offer",
  @iffy_studio), banned AI-tell words, VTuber only on explicit signals,
  DO_NOT_MESSAGE on opt-out, New Year greeting.
- Multi-match also exposed two phantom wants, both fixed: "bot" was
  matching inside "both" (development work) and a bare mention of a Steam
  page counted as wanting capsule art.
- Dashboard: buyerAsk now extracts from the buyer's own reply only (scout
  fields no longer invent wants), returns multiple deliverables, spelled-out
  quantities, the questions they asked, constraints, and software/formats;
  realisticDraft (the fallback) answers those questions and notes those
  constraints too, and the buyer panel shows Asked / Also wants /
  Constraints / Software chips so you can see what the draft used.

## 1.7.1 — 2027-01-01
- New Year greeting in dashboard drafts too (boss picked this next): the AI
  draft endpoint (functions/api/ai.js) instructs the model to open with
  "Hi <name>, Happy New Year." on 1 January (UTC) and adds the wish itself
  after the greeting line if the model forgot, never past the first-message
  word guard. The dashboard's fallback offer draft (realisticDraft) opens
  "Hi <name>, Happy New Year." the same day. Both drop the wish on
  2 January, like the bulk mail in 1.7.0.

## 1.7.0 — 2027-01-01
- New Year greeting in today's mail (boss asked, 2027-01-01): on 1 January
  (UTC) every first email and follow-up opens with the greeting plus
  "Happy New Year." — English tracks through messages_variants.greeting,
  Spanish/Portuguese/Arabic through localize, and the Roblox/game track
  through roblox_outreach.compose_checked. It drops itself on 2 January,
  and it is skipped on any mail where it would push the body past the
  75-word cap.

## 1.6.11 — 2026-12-28
- "Keep me signed in" now defaults to on and says "on this device" (it said
  "until I close this tab", from the old session-only behaviour).

## 1.6.10 — 2026-12-28
- Dashboard auto login: the dashboard password and the GitHub key now persist
  on the device (localStorage) instead of dying with the tab (sessionStorage),
  so the dashboard opens logged in across tabs, restarts and updates. The Lock
  button still wipes both from the device. Boss asked for this, 2026-12-28.

## 1.6.9 — 2026-12-28
- Bounce limit raised 8% -> 12% (boss's call): the studio guard and the
  marketers hold both. A 10% bounce week no longer stops all sending; past
  12% the pause still applies. Root cause of the bounces is still open:
  MillionVerifier credits are 0, so address checking runs on basic checks.

## 1.6.8 — 2026-12-28
- Cap count truth: the studio (Roblox) run now prints its cap maths every run
  (per-mailbox cap, sent today across all tracks, room left, and the run
  budget), and only prints "daily cap reached" when the cap really is the
  reason. A bounce-rate pause now prints as a bounce-rate pause.
- Bounce pause can clear itself: both the studio bounce guard and the
  marketers hold only count sends from the last 7 days, so old bounces age
  out instead of pausing sending for ever (the marketers hold also clears
  itself once its window is clean, no manual reset needed).

## 1.6.7 — 2026-12-25
- Mailbox caps display fixed: dashboard stats re-derive caps live instead of
  trusting stale health.json from the last sending run. Paused samuel@ now
  shows Paused, 0/0 (was 0/78, its pre-pause cap); hello@/info@/admin@ show
  100/day immediately. Studio run also ignores a stale dashboard cap setting
  on override mailboxes, matching send-now.
- Sending list clears itself: "couldn't confirm" batches keep reconciling, so
  late-confirmed sends finish them, and finished batches auto-clear (done/
  failed after 6h, couldn't-confirm after 24h) instead of staying forever.

## 1.6.6 — 2026-12-25
- hello@/info@/admin@ daily cap set to 100/day each (MAILBOX_CAP_OVERRIDES,
  default hello=100,info=100,admin=100), overriding warm-up caps while
  samuel@ is paused. Applies studio, send-now and general tracks; dashboard
  cap setting cannot lower an override. Set MAILBOX_CAP_OVERRIDES="" to revert.
- SPAM_TESTS.md: prepared mail-format test series, not sent until boss
  provides his Gmail list.

## 1.6.5 — 2026-12-24
- samuel@ paused for sending (no access to its linked Gmail): central guard in
  gmail_client + smtp_mailbox refuses every send/follow-up/test from it;
  studio picking, sending boxes, dashboard settings and service mailbox map
  reroute automatic mail to hello@/info@/admin@ with room. Re-enable with
  DISABLED_MAILBOXES="" once access is back. Reading replies unaffected.
- `no_capacity` now says why: the real SMTP refusal (code + server text),
  Google quota, not-connected and already-resting are distinct details
  (`last_failure_detail` / `failure_text()`), surfaced in test-email,
  send-now and manual-reply Telegram reports instead of a bare code.
  Send-now rests a mailbox that refuses with no_capacity for the run and
  reroutes automatic first emails to another mailbox with room (hand-picked
  mailbox and follow-ups are not rerouted), instead of failing every lead
  in the batch the same way.

## 1.6.4 — 2026-12-24
- Unified excluded-country rule (`countries.py`): IN PK BD NP LK PH ID EG
  VN MM KH AF NG GH KE ET UG TZ DZ MA TN ZA rejected at intake and refused
  at send on game, Muse seed, general, marketers, follow-up, send-now and
  manual reply tracks. Seed intake previously only checked India, so
  Nigeria/Philippines seed leads could enter; unsent excluded leads are
  purged, emailed history kept. SEED_LEADS runbook lists the countries.

## 1.6.3 — 2026-12-24
- Bounces now block everywhere: a hard bounce (mailbox/address does not
  exist) marks the lead invalid, cancels follow-ups, and suppresses the
  address across all tracks (email-only, domain too only if the domain
  itself is gone). Soft/temporary bounces cancel the follow-up without a
  permanent block. Bounced/invalid leads fold into dashboard HQ blocked
  like opt-outs, and Send-now / manual reply refuse bounced leads.
  Audit found bounce handling only set status in the game/marketers
  tracks, so another track could mail or follow up a dead address.

## 1.6.2 — 2026-12-24
- Fix Leads AI-draft first message saying "you are looking for": scout
  angle was sent as the buyer's words and facts said "wants". First
  outreach is now its own mode (buyer said nothing), offer framing
  ("I offer ... Would any of that help?"), 60-75 words, Discord
  @iffy_studio, with a hard guard in ai.js and the dashboard that
  rejects presumptive drafts and falls back to the offer draft.
- Inbox unread baseline: replies from before v1.5.1 count as read (the
  44-unread backlog clears); only new replies show unread until clicked.

## 1.6.1 — 2026-12-24
- Lead origin first: every lead row, detail sheet and inbox card leads with
  who found the lead (✦ Muse quality batch · Tier · date, or Scout ·
  YouTube/Steam/Hiring post/3D web...). Segment labels secondary.
  Filter chips: Muse leads / Scout leads.

## 1.6.0 — 2026-12-24
- Sending progress tracking: each batch shows queue position (queued behind
  N batches, leads ahead), ETA range from the 2.5-5 min email spacing, and a
  per-lead row (recipient, source origin, mailbox, queued/sending/sent/failed,
  per-lead ETA). Progress bar animates while a batch is live and the header
  totals leads to go / time to clear. Estimates are labelled as such; a lead
  shows sent only once confirmed (no per-lead live backend status exists).

## 1.5.1 — 2026-12-24
- Inbox: a buyer who says not interested / don't mail again is marked Lost
  and suppressed automatically, no manual marking. Replies show unread
  (dot, bold, badge count) until clicked; clicking marks read immediately
  and syncs across devices. Login shows a single version stamp.

## 1.5.0 — 2026-12-24
- Tone: offer, don't presume. Outbound pools, AI-video pitches, dashboard
  drafts and the AI prompt now say what Samuel offers and ask if it would
  help ("I offer 3D models, refreshes, mascots and emotes. Would any of
  that help?"), never tell a cold lead they need it. First messages capped
  at 75 words (was up to 97). New spam_score.py build gate scores every
  variant: spam triggers, presumptive claims, length, links, opt-out.
  367 variants clean, max 71 words. See DELIVERABILITY.md.

## 1.4.2 — 2026-12-24
- Login page version stamp now shows the real semver (was stuck on old
  internal "Version 14"); dashboard/version.txt served no-cache.

## 1.4.1 — 2026-12-24
- Discord handle corrected to @iffy_studio everywhere (drafts, AI prompt,
  profile defaults, site copy elements, page generators); was wrongly @iffy.
  Regression test asserts no bare @iffy remains.

## 1.4.0 — 2026-12-24
- Cross-track opt-outs: an opt-out heard by any track (general, studio/Roblox,
  marketers) suppresses that email and domain on every send path (first emails,
  follow-ups, Send now, dashboard replies, scheduled check-ins). Roblox and
  marketers replies now classify opt-outs; dashboard folds recorded opt-outs
  into HQ blocked on load and never auto-follow-ups replied/opted-out leads.

## 1.3.1 — 2026-12-24
- AI drafts actually tailored: proper text models (was reusing vision list),
  buyer specifics (deliverable/style/platform/budget/deadline) forced into
  prompt, generic lines banned, regenerate varies angle, status honestly
  shows AI model vs fallback template + real error.

## 1.2.2 — 2026-12-23
- Default About-Me profile in Controls (services, Discord (Iffy Studio) contact
  with WhatsApp ask, solution-first tone, fixed-quote promise, draft notes):
  AI drafts write as Samuel out of the box; saved profile values always win.

## 1.2.1 — 2026-12-23
- Fix stuck Sending batches (0/N forever): % done, elapsed, ~time left,
  30s live refresh, failed-run resolution, stale auto-resolve to
  "Couldn't confirm" with dismiss/retry. Empty batches never show 0/0.

## 1.2.0 — 2026-12-23
- Dashboard navigation overhaul: 5 tabs (Today/Inbox/Leads/Sending/More),
  Today needs-attention home, global search, source filter chips, badges.
- Performance: lazy tab rendering, inbox capped at 50 rows + show more,
  debounced search, content-visibility. Sticky selection bar.

## 1.1.0 — 2026-12-23
- Source performance card on Leads: waiting/emailed/replies/reply %/bounced/
  samples opened/paid per lead source, Muse batches split by Tier A/B and
  batch week. Honest no-data states (never fake zeros).

## 1.0.0 — 2026-12-23
- Seed intake: Muse quality batches enter the game/VTuber/3D list through the
  usual lead gates, labelled "Muse quality batch" with tier/batch/angle (PR #17).
- Buyer profile panel in the inbox: what they want, style, platform, budget,
  deadline, references, source/tier/batch, samples opened.
- Buyer-realistic reply drafts mirroring what the buyer asked, plus an
  AI draft button (Workers AI) using Samuel's profile from Controls.
  Drafts are editable and never auto-send; prices/deadlines are never invented.
