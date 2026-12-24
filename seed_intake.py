#!/usr/bin/env python3
"""Seed-lead intake: externally vetted leads (e.g. a weekly batch prepared by Muse) enter the
game/VTuber/3D list through the SAME gates as scout-found leads.

Delivery (see SEED_LEADS.md): the batch travels encrypted as seed_leads.json.enc, locked with
DB_PASSPHRASE via ci/data_sync.sh encrypt-file — the same mechanism as new_leads.json.enc.
Plaintext seed_leads.json is gitignored and must never be committed (public repo).
The roblox_scout workflow decrypts it before the scout run; import_seed_leads() below then
validates every row and hands accepted leads to save_email_leads(), so scoring, caps,
cooldowns, dashboard and sending treat them identically to scout-found leads.

Gates, in order: schema -> contact-cue attestation + evidence -> usable_email ->
child/seller text check -> HQ blocked emails/domains -> dedupe vs existing leads,
seen keys and within the batch. Rejections are counted by reason only: no email
addresses are ever logged or sent to Telegram.

Standard library only. The scout-specific checks are injected by roblox_scout.py so
this module stays unit-testable offline.
"""
import hashlib
import json
import os
import re
import urllib.parse

NICHES = ("vtuber", "unreal", "characters", "product", "minis", "roblox", "minecraft", "gaming", "aivideo")
REQUIRED = ("channel", "email", "niche", "url", "angle", "evidence", "contact_cue")
# Whitelisted optional fields copied onto the lead dict; anything else is dropped.
OPTIONAL = ("subscribers", "videos", "country", "category", "where", "need", "lang",
            "last_upload", "latest_title", "channel_id", "tier")
MAX_BATCH = int(os.getenv("SEED_MAX_BATCH", "200"))


def _host(url):
    try:
        return urllib.parse.urlparse(url or "").netloc.lower()
    except Exception:
        return ""


def validate_row(row, *, usable_email, looks_like_child, is_seller_channel):
    """(lead_dict, None) when the row passes schema/contact/child/seller gates, else (None, reason)."""
    if not isinstance(row, dict):
        return None, "schema"
    for field in REQUIRED:
        if field == "contact_cue":
            continue
        if not str(row.get(field) or "").strip():
            return None, "schema"
    niche = str(row["niche"]).strip().lower()
    if niche not in NICHES:
        return None, "schema"
    url = str(row["url"]).strip()
    if not url.lower().startswith(("http://", "https://")) or not _host(url):
        return None, "schema"
    # The email must be one the lead published for business contact, with the source
    # page as evidence. No attestation + evidence, no import — auditable or nothing.
    if row.get("contact_cue") is not True or len(str(row["evidence"]).strip()) < 20:
        return None, "no_contact_cue"
    email = str(row["email"]).strip().lower()
    if email.rsplit(".", 1)[-1] in ("example", "test", "invalid", "localhost"):
        return None, "bad_email"   # reserved TLDs: example batches must never enter the list
    if not usable_email(email, _host(url)):
        return None, "bad_email"
    text = " ".join(str(row.get(k) or "") for k in ("channel", "angle", "evidence", "category"))
    if looks_like_child(text):
        return None, "child"
    if is_seller_channel(text):
        return None, "seller"
    lead = {"source": "seed_muse", "niche": niche, "channel": str(row["channel"]).strip(),
            "email": email, "url": url, "angle": str(row["angle"]).strip(),
            "evidence": str(row["evidence"]).strip()[:500], "key": f"seed:{email}"}
    for field in OPTIONAL:
        if row.get(field) not in (None, ""):
            lead[field] = row[field]
    if "subscribers" in lead:
        try:
            lead["subscribers"] = max(0, int(lead["subscribers"]))
        except Exception:
            lead.pop("subscribers")
    if "need" in lead:
        try:
            lead["need"] = max(0.0, min(10.0, float(lead["need"])))
        except Exception:
            lead.pop("need")
    # Quality tier: A = hand-verified (page read, contact confirmed on it),
    # B = signal-verified (strong public signals, contact published). Default B.
    lead["tier"] = str(lead.get("tier") or "B").strip().upper()
    if lead["tier"] not in ("A", "B"):
        return None, "schema"
    if lead.get("country"):
        lead["country"] = str(lead["country"]).strip().upper()[:2]
    return lead, None


def import_seed_leads(path, *, existing, seen, blocked_emails, blocked_domains,
                      usable_email, looks_like_child, is_seller_channel, save_email_leads,
                      seen_batches=(), is_skipped_country=None):
    """Import one seed batch file. Returns a counts-only report dict (never addresses).

    existing: current email_leads list. seen: seen.json dict. blocked_*: HQ block sets.
    save_email_leads: roblox_scout.save_email_leads (dedupe + India skip + stamp + persist).
    seen_batches: hashes of batches already imported (idempotent re-runs).
    """
    report = {"accepted": 0, "rejected": 0, "reasons": {}, "already_imported": False, "error": ""}
    try:
        raw = open(path, "rb").read()
    except Exception:
        report["error"] = "unreadable"
        return report
    batch_hash = hashlib.sha256(raw).hexdigest()
    report["batch"] = batch_hash[:12]
    if batch_hash in set(seen_batches or ()):
        report["already_imported"] = True
        return report
    try:
        rows = json.loads(raw.decode("utf-8"))
    except Exception:
        report["error"] = "not_json"
        return report
    if isinstance(rows, dict):
        report["batch_id"] = str(rows.get("batch_id") or "")[:64]   # timestamped, e.g. 2026-12-24T09:41Z
        rows = rows.get("leads")
    if not isinstance(rows, list):
        report["error"] = "not_a_list"
        return report
    if len(rows) > MAX_BATCH:
        report["error"] = f"batch_too_large>{MAX_BATCH}"
        return report

    known_emails = {(l.get("email") or "").strip().lower() for l in existing or []}
    seen_keys = set(seen or {})
    accepted, in_batch = [], set()

    def reject(reason):
        report["rejected"] += 1
        report["reasons"][reason] = report["reasons"].get(reason, 0) + 1

    for row in rows:
        lead, reason = validate_row(row, usable_email=usable_email,
                                    looks_like_child=looks_like_child,
                                    is_seller_channel=is_seller_channel)
        if reason:
            reject(reason)
            continue
        email = lead["email"]
        if email in blocked_emails or email.split("@")[-1] in blocked_domains:
            reject("blocked")
            continue
        from countries import lead_excluded
        if lead_excluded(lead) or (is_skipped_country and is_skipped_country(lead)):
            reject("skipped_country")
            continue
        keys = {f"seed:{email}", email, lead["url"].rstrip("/").lower()}
        if lead.get("channel_id"):
            keys.add(f"yt:{lead['channel_id']}")
        if email in known_emails or email in in_batch or keys & seen_keys:
            reject("duplicate")
            continue
        in_batch.add(email)
        # Per-lead provenance for the dashboard: which batch this lead came from.
        lead["batch"] = report.get("batch_id") or report["batch"]
        accepted.append(lead)

    if accepted:
        before = len(existing or [])
        total = save_email_leads(accepted)
        # save_email_leads may still drop rows (its own dedupe/India gate): report truth.
        report["accepted"] = max(0, total - before) if isinstance(total, int) else len(accepted)
        dropped = len(accepted) - report["accepted"]
        if dropped > 0:
            report["rejected"] += dropped
            report["reasons"]["dropped_at_save"] = report["reasons"].get("dropped_at_save", 0) + dropped
    return report


def format_report(report):
    """Counts-only summary, safe for logs and Telegram (no addresses, no names)."""
    if report.get("error"):
        return f"Seed intake: batch not imported ({report['error']})."
    if report.get("already_imported"):
        return "Seed intake: this batch was already imported, nothing to do."
    reasons = ", ".join(f"{k} {v}" for k, v in sorted(report["reasons"].items()))
    return (f"Seed intake: {report['accepted']} quality leads added to the list"
            + (f", {report['rejected']} rejected ({reasons})" if report["rejected"] else "")
            + ". They score and send like scout-found leads.")
