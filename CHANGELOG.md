# Changelog

Versioning starts at 1.0.0 (2026-12-23). Every merge bumps the version:
patch for fixes, minor for features, major for breaking changes.
The dashboard footer shows the running version.

## 1.1.1 — 2026-12-23
- Fix stuck Sending batches (0/N forever): progress now shows % done,
  elapsed and ~time left, refreshes live every 30s, failed runs resolve
  the batch, and batches with no live run past a generous window resolve
  to "Couldn't confirm" with dismiss/retry instead of spinning forever.
  Empty batches no longer show 0/0.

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
