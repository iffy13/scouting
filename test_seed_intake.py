#!/usr/bin/env python3
"""Offline tests for seed_intake. Fake leads only; no network, no credentials."""
import json
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import seed_intake
import lead_score

# Stand-ins mirroring roblox_scout's checks closely enough for gate tests.
def usable_email(e, host=""):
    return "@" in e and "." in e.split("@")[-1] and not e.startswith(("noreply@", "support@"))

def looks_like_child(t):
    return "i am 12" in t.lower() or "my mom runs" in t.lower()

def is_seller_channel(t):
    return "commissions open" in t.lower() or "for hire" in t.lower()

GOOD = {"channel": "Fake VTuber", "email": "biz@fake-vtuber.com", "niche": "vtuber",
        "url": "https://example.com/fake", "angle": "3D model for 2.0 debut",
        "evidence": "Debut announced 2026-12-20, business email on contact page, weekly uploads.",
        "contact_cue": True, "subscribers": 12000, "country": "us", "need": 6}

def run(rows, existing=(), seen=None, blocked_e=(), blocked_d=(), seen_batches=()):
    saved = []
    def save(leads):
        saved.extend(leads)
        return len(existing) + len(leads)
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
        json.dump(rows, f)
        path = f.name
    try:
        report = seed_intake.import_seed_leads(
            path, existing=list(existing), seen=seen or {},
            blocked_emails=set(blocked_e), blocked_domains=set(blocked_d),
            usable_email=usable_email, looks_like_child=looks_like_child,
            is_seller_channel=is_seller_channel, save_email_leads=save,
            seen_batches=seen_batches)
    finally:
        os.unlink(path)
    return report, saved

def main():
    # happy path + scoring through lead_score
    report, saved = run([GOOD])
    assert report["accepted"] == 1 and report["rejected"] == 0, report
    lead = saved[0]
    assert lead["source"] == "seed_muse" and lead["country"] == "US" and lead["key"].startswith("seed:")
    assert lead_score.score(dict(lead, found="2026-12-23")) >= 60
    assert "biz@" not in seed_intake.format_report(report)  # counts only, never addresses

    # schema / niche / url
    for bad in ({k: v for k, v in GOOD.items() if k != "angle"},
                dict(GOOD, niche="crypto"), dict(GOOD, url="notaurl")):
        r, s = run([bad]); assert r["reasons"].get("schema") == 1 and not s, r
    # contact-cue attestation + evidence
    r, _ = run([dict(GOOD, contact_cue=False)]); assert r["reasons"].get("no_contact_cue") == 1, r
    r, _ = run([dict(GOOD, evidence="looks good")]); assert r["reasons"].get("no_contact_cue") == 1, r
    # bad email
    r, _ = run([dict(GOOD, email="noreply@fake.com")]); assert r["reasons"].get("bad_email") == 1, r
    # child / seller
    r, _ = run([dict(GOOD, evidence="I am 12 and my mom runs this channel, email published here ok")])
    assert r["reasons"].get("child") == 1, r
    r, _ = run([dict(GOOD, angle="commissions open, thumbnail designer for hire")])
    assert r["reasons"].get("seller") == 1, r
    # HQ blocks (email + domain)
    r, _ = run([GOOD], blocked_e={"biz@fake-vtuber.com"}); assert r["reasons"].get("blocked") == 1, r
    r, _ = run([GOOD], blocked_d={"fake-vtuber.com"}); assert r["reasons"].get("blocked") == 1, r
    # dedupe: existing, seen key, in-batch
    r, _ = run([GOOD], existing=[{"email": "BIZ@fake-vtuber.com"}])
    assert r["reasons"].get("duplicate") == 1, r
    r, _ = run([dict(GOOD, channel_id="UCfake")], seen={"yt:UCfake": "2026-12-01"})
    assert r["reasons"].get("duplicate") == 1, r
    r, s = run([GOOD, dict(GOOD, channel="Copy")])
    assert r["accepted"] == 1 and r["reasons"].get("duplicate") == 1, r
    # unknown fields dropped, need clamped
    r, s = run([dict(GOOD, need=99, secret_field="x")])
    assert s[0]["need"] == 10.0 and "secret_field" not in s[0], s
    # idempotent re-import by batch hash
    import hashlib
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
        json.dump([GOOD], f); path = f.name
    h = hashlib.sha256(open(path, "rb").read()).hexdigest()
    r = seed_intake.import_seed_leads(path, existing=[], seen={}, blocked_emails=set(),
        blocked_domains=set(), usable_email=usable_email, looks_like_child=looks_like_child,
        is_seller_channel=is_seller_channel, save_email_leads=lambda l: len(l), seen_batches=[h])
    os.unlink(path)
    assert r["already_imported"] and r["accepted"] == 0, r
    # aivideo niche accepted and scored like 3d_aivideo
    r, s = run([dict(GOOD, niche="aivideo", channel="Fake Brand")])
    assert r["accepted"] == 1 and lead_score.score(dict(s[0], found="2026-12-23")) >= 60, r
    # tier: A outscores B, bad tier rejected, default B
    r, s = run([dict(GOOD, tier="A")]); assert s[0]["tier"] == "A", s
    a = lead_score.score(dict(s[0], found="2026-12-23"))
    r, s = run([GOOD]); assert s[0]["tier"] == "B", s
    assert a > lead_score.score(dict(s[0], found="2026-12-23"))
    r, _ = run([dict(GOOD, tier="C")]); assert r["reasons"].get("schema") == 1, r
    # timestamped batch envelope + volume (20/run)
    rows = [dict(GOOD, email=f"biz{i}@fake{i}.com", channel=f"Fake {i}") for i in range(20)]
    r, s = run({"batch_id": "2026-12-24T09:41Z", "leads": rows})
    assert r["accepted"] == 20 and r["batch_id"] == "2026-12-24T09:41Z", r
    # malformed batch
    r, _ = run({"nope": 1}); assert r["error"] == "not_a_list", r
    # per-lead batch provenance stamped for the dashboard
    r, s = run({"batch_id": "2026-12-24T09:41Z", "leads": [GOOD]})
    assert s[0]["batch"] == "2026-12-24T09:41Z", s
    # routing: seed leads pitch by niche, never the default CREATOR thumbnail pitch
    import roblox_outreach
    expect = {"vtuber": "THREED", "characters": "THREED", "aivideo": "THREED",
              "product": "THREED", "minis": "THREED", "unreal": "GAMEDEV",
              "gaming": "YT", "minecraft": "YT", "roblox": "CREATOR"}
    for niche, kind in expect.items():
        got = roblox_outreach.kind_of({"source": "seed_muse", "niche": niche})
        assert got == kind, (niche, got, kind)
    print("test_seed_intake: all pass")

if __name__ == "__main__":
    main()
