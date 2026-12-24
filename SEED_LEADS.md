# Seed leads — vetted external batches into the game/VTuber/3D list

Muse (or anyone vetting by hand) can supply quality leads that enter
`roblox_scout_state/email_leads.json` through the **same gates** as scout-found
leads: schema, published-business-contact attestation, `usable_email`,
child/seller checks, dashboard HQ blocks, dedupe vs existing leads + `seen.json`,
then `save_email_leads()` — so scoring, caps, cooldowns, dashboard and sending
treat them identically. Source is stamped `seed_muse`.

## Excluded countries (never research or deliver these)

Markets not ready to pay are rejected at intake (`skipped_country`) and
refused at send on every track. Do not include leads from: India, Pakistan,
Bangladesh, Nepal, Sri Lanka, Philippines, Indonesia, Egypt, Vietnam,
Myanmar, Cambodia, Afghanistan, Nigeria, Ghana, Kenya, Ethiopia, Uganda,
Tanzania, Algeria, Morocco, Tunisia, South Africa
(IN PK BD NP LK PH ID EG VN MM KH AF NG GH KE ET UG TZ DZ MA TN ZA).
This applies even when the contact is published and the lead looks strong.
Germany/Austria/Korea are separately consent-restricted in sending.

## Batch format

A JSON array (max 200). See `seed_leads.example.json` (fake leads only).

Required per lead: `channel`, `email`, `niche`
(`vtuber|unreal|characters|product|minis|roblox|minecraft|gaming|aivideo`), `url`
(the public page where the contact was published), `angle` (the pitch hook),
`evidence` (≥20 chars: why this lead is quality — recent activity, monetization
cue, visible gap, where the email is published), `contact_cue: true`
(attests the email is published for business contact; no guessed addresses,
no captcha-walled YouTube emails).

Optional: `subscribers`, `videos`, `country` (2-letter), `category`, `where`,
`need` (0–10), `lang`, `last_upload`, `latest_title`, `channel_id`,
`tier` (`A` hand-verified / `B` signal-verified, default `B`).
Batch file may be a bare array or `{"batch_id": "<timestamp>", "leads": [...]}`.
Unknown fields are dropped.

## Delivery (encrypted, never plaintext in git)

The repo is public. Plaintext `seed_leads.json` is gitignored — never commit it.
The batch travels as ciphertext, locked with `DB_PASSPHRASE` exactly like
`new_leads.json.enc`:

```bash
# 1. Muse prepares seed_leads.json locally (not committed) and shows counts/niches.
# 2. Whoever holds DB_PASSPHRASE locks it (never paste the passphrase in chat):
DB_PASSPHRASE='...' bash ci/data_sync.sh encrypt-file seed_leads.json seed_leads.json.enc
# 3. Commit ONLY seed_leads.json.enc to main (replacing any previous batch) and delete the plaintext.
rm seed_leads.json
```

The next Roblox scout run decrypts it, imports through the gates, deletes the
plaintext, and reports counts only (accepted / rejected by reason) in the run
log and Telegram digest — no addresses. Re-running the same batch is a no-op
(batch hash remembered in state; dedupe protects even if state is lost).
After import, the `.enc` file can be removed in a later commit; leaving it is
harmless.

Local/manual alternative: put plaintext `seed_leads.json` beside
`roblox_scout.py` and run `python roblox_scout.py --seed-only`
(or set `SEED_LEADS_FILE=/path/to/batch.json`).

## Quality bar

- VTubers/creators: active ≤14 days, ~1k–100k audience (sweet spot 3k–50k),
  monetization cues, visible thumbnail/model gap, published business contact.
- Indie devs: Steam page live/coming-soon, devlog ≤30 days, weak/no capsule
  or trailer, small team, release ≤6 months.
- 3D product: live store, photo-only product pages, render-friendly goods,
  published contact on own domain.
- Disqualify: child indicators, sellers/competitors, inactive >60 days,
  agency-locked, "do not contact", no published contact.

## Tests

`python test_seed_intake.py` — offline; covers schema, contact-cue, bad email,
child/seller, HQ blocks, dedupe (existing/seen/in-batch), idempotent re-import,
and that accepted leads score through `lead_score`.

## Priority angles

1. **VTuber characters first** (user direction: characters over edits). Seed
   `vtuber`/`characters` leads lead with the 3D model/rig pitch
   (`characters.html#models`, same routing as scout VTuber leads), not
   thumbnails/edits. Future batches prioritize: debut and 2.0 announcements,
   PNGTubers wanting to go 3D, model fundraising goals, agency indie waves,
   growing VTubers with weak/rigid models.
2. Indie games (capsule/trailer/characters), 3D product renders.
3. **AI video** (`aivideo` niche): brands, restaurants, artists, authors,
   events and app/software sellers who buy short-form video ads; routes to
   `ai-video.html` with the existing AI-video offer, same as `3d_aivideo` leads.

Proposed send-mix change (**not applied** — user decision): raise
`NICHE_SHARES` vtuber 16→20 and characters 14→16, funded by unreal 16→14 and
roblox 10→8, so character work gets a bigger slice of the daily cap.

## The recurring automation (mirrors the present setup)

Seed scouting runs **5-6 times every day**, matching the scout cron
(01:41/05:41/09:41/13:41/17:41/21:41 UTC), targeting **~100 seed leads/day**
(~17-20 verified leads per run). No new workflow: each cycle piggybacks the
existing scout run.

1. **Research (Muse, each cycle)**: vet ~17-20 leads against the quality bar
   above, VTuber characters first. Each lead carries published contact,
   evidence, angle and `tier` (`A` hand-verified: page read, contact confirmed
   on it; `B` signal-verified). The batch file is
   `{"batch_id": "2026-12-24T09:41Z", "leads": [...]}` — timestamped batch id.
   Muse keeps a delivered-leads ledger so batches never repeat; the importer
   also dedupes vs the live list, `seen.json`, HQ blocks and within the batch,
   so a repeat is rejected, never double-emailed.
2. **Delivery**: batch encrypted as `seed_leads.json.enc`, committed
   (ciphertext only), replacing the previous cycle's file.
3. **Import (next scout cron)**: decrypts, imports through the gates, stamps
   `seed_last.json` (batch id, accepted/rejected counts), deletes plaintext.
   Idempotent: re-running the same batch is a no-op (batch hash remembered;
   dedupe protects even if state is lost), so it is safe every cycle.
   Counts-only reporting — no per-lead log lines at this volume.
4. **Dashboard**: Leads "Muse quality batches" card updates each cycle (last
   batch id, accepted/rejected, Muse leads waiting). Seed leads are
   searchable as source "Muse quality batch", appear in Lead sources (can be
   switched off) and What-gets-replies, so reply-rate learning rates Muse
   batches against scout sources. Tier A scores +5, tier B +2, so
   hand-verified leads mail first within their niche.
5. **Sending**: unchanged — niche shares, caps, cooldowns, mailbox ledger.
   At 100 seed leads/day plus scout-found leads, the queue will grow faster
   than daily caps drain it: mailing stays best-score-first, and stale seed
   leads lose freshness points after 7/60 days (existing scoring), so old
   low-tier leads sink rather than block fresh ones. **Flagged, not applied:**
   if the waiting queue keeps growing, raise daily caps / niche shares for
   vtuber+characters (see proposed share change above) or trim intake to
   tier A only — user decision, mailbox reputation first.

Failure/empty alerting without spam: a malformed/undecryptable batch is
reported once in that run's log + Telegram digest and scouting continues; a
missing batch is a silent no-op (the dashboard card's last-batch timestamp
shows stalls). No per-cycle success pings — the daily digest carries the
day's seed totals via the card/stamp.

Pause it: delete `seed_leads.json.enc` from main (no new imports), switch off
"Muse quality batch" in dashboard Lead sources (waiting seed leads stop being
emailed), or tell Muse to stop the seed cycles. Any one pauses its part; all
three stop it completely.
