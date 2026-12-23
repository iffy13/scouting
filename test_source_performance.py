#!/usr/bin/env python3
"""Offline tests for dashboard_stats.source_performance. Fake leads only; no network/credentials."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dashboard_stats as ds
import hq_state

_n = [0]


def lead(source, status="new", niche="", tier="", batch="", **kw):
    _n[0] += 1
    l = {"channel": f"Fake {_n[0]}", "email": f"biz{_n[0]}@fake-{_n[0]}.example.com",
         "source": source, "status": status, "niche": niche, "tier": tier, "batch": batch,
         "found": "2026-12-20"}
    l.update(kw)
    return l


def main():
    # empty: Muse total + Tier A/B rows still present, honest None rates/opened
    p = ds.source_performance([], opened_by=None, seed={})
    keys = [r["key"] for r in p["rows"]]
    assert keys == ["muse"], p
    assert [r["key"] for r in p["seed_rows"]] == ["muse:A", "muse:B"]
    muse = p["rows"][0]
    assert muse["waiting"] == muse["emailed"] == muse["replies"] == 0
    assert muse["reply_rate"] is None and muse["opened"] is None and muse["opened_views"] is None
    assert p["opened_available"] is False and p["seed_last"]["batch_id"] == ""

    leads = (
        # Muse Tier A, batch week of Mon 2026-12-21: 4 emailed, 2 replies, 1 bounce, 3 waiting
        [lead("seed_muse", "replied", "vtuber", "A", "2026-12-24T09:41Z", sent_at="2026-12-24", replied_at="2026-12-25"),
         lead("seed_muse", "sent", "vtuber", "A", "2026-12-24T09:41Z", sent_at="2026-12-24", replied_at="2026-12-26"),
         lead("seed_muse", "bounced", "characters", "A", "2026-12-24T09:41Z", sent_at="2026-12-24"),
         lead("seed_muse", "sent", "product", "A", "2026-12-24T09:41Z", sent_at="2026-12-24")]
        + [lead("seed_muse", "new", "vtuber", "A", "2026-12-24T09:41Z") for _ in range(3)]
        # Muse Tier B, next week: 10 emailed, 1 reply
        + [lead("seed_muse", "replied", "aivideo", "B", "2026-12-29T01:41Z", sent_at="2026-12-29", replied_at="2026-12-30")]
        + [lead("seed_muse", "sent", "aivideo", "B", "2026-12-29T01:41Z", sent_at="2026-12-29") for _ in range(9)]
        # YouTube VTuber (youtube_api + niche vtuber): 20 emailed, 1 reply (5%)
        + [lead("youtube_api", "replied", "vtuber", sent_at="2026-12-20", replied_at="2026-12-21")]
        + [lead("youtube_api", "sent", "vtuber", sent_at="2026-12-20") for _ in range(19)]
        # Daily creators: waiting only -> rate None, sorts last
        + [lead("youtube_daily", "new", "gaming") for _ in range(5)]
        # Steam: 10 emailed, 2 replies (20%) -- beats Muse total (3/14 = 21.4%? no: muse wins)
        + [lead("steam", "replied", "characters", sent_at="2026-12-20", replied_at="2026-12-21") for _ in range(2)]
        + [lead("steam", "sent", "characters", sent_at="2026-12-20") for _ in range(8)]
        # unknown / missing source must not crash
        + [lead("", "new"), {"status": "sent", "sent_at": "2026-12-20"}, "junk", None]
    )
    opened = [
        {"lid": hq_state.lid(leads[0]["email"]), "source": "Muse quality batch", "views": 3},
        {"lid": hq_state.lid(leads[1]["email"]), "source": "Muse quality batch", "views": 1},
        {"lid": hq_state.lid(leads[17]["email"]), "source": "YouTube search", "views": 2},  # first YT VTuber
        {"name": "Old Row", "source": "Steam coming-soon games", "views": 4},              # legacy, no lid
        {"lid": "nope", "source": "Nowhere", "views": 9},                                   # ignored
        "junk",
    ]
    p = ds.source_performance(leads, opened_by=opened,
                              seed={"batch_id": "2026-12-29T01:41Z", "at": "2026-12-29T02:00Z",
                                    "accepted": 17, "rejected": 3})
    by = {r["key"]: r for r in p["rows"]}
    seed_by = {r["key"]: r for r in p["seed_rows"]}

    # Muse total + splits
    assert (by["muse"]["waiting"], by["muse"]["emailed"], by["muse"]["replies"],
            by["muse"]["bounced"]) == (3, 14, 3, 1), by["muse"]
    assert by["muse"]["reply_rate"] == 21.4 and by["muse"]["bounce_rate"] == 7.1
    assert by["muse"]["opened"] == 2 and by["muse"]["opened_views"] == 4
    a, b = seed_by["muse:A"], seed_by["muse:B"]
    assert (a["emailed"], a["replies"], a["reply_rate"], a["opened"]) == (4, 2, 50.0, 2), a
    assert (b["emailed"], b["replies"], b["reply_rate"], b["opened"]) == (10, 1, 10.0, 0), b
    # batch weeks: 2026-12-24 -> Mon 2026-12-21; 2026-12-29 -> Mon 2026-12-28; newest first
    week_keys = [r["key"] for r in p["seed_rows"] if ":week:" in r["key"]]
    assert week_keys == ["muse:week:2026-12-28", "muse:week:2026-12-21"], week_keys
    assert seed_by["muse:week:2026-12-21"]["waiting"] == 3

    # friendly labels + grouping
    assert by["youtube_vtuber"]["label"] == "YouTube VTuber"
    assert (by["youtube_vtuber"]["emailed"], by["youtube_vtuber"]["reply_rate"],
            by["youtube_vtuber"]["opened"]) == (20, 5.0, 1)
    assert by["youtube_daily"]["label"] == "Daily creators (YouTube)"
    assert by["steam"]["opened"] == 1 and by["steam"]["opened_views"] == 4  # legacy name row
    assert by["unknown"]["total"] == 2

    # sort by reply % desc, no-data last
    rates = [r["reply_rate"] for r in p["rows"]]
    assert rates == sorted([r for r in rates if r is not None], reverse=True) + [None] * rates.count(None), rates
    assert p["rows"][0]["key"] == "muse" and p["rows"][-1]["reply_rate"] is None
    assert p["seed_last"] == {"batch_id": "2026-12-29T01:41Z", "at": "2026-12-29T02:00Z",
                              "accepted": 17, "rejected": 3, "error": ""}
    assert p["opened_available"] is True

    # view counter unreadable -> opened None everywhere, counts still work
    p2 = ds.source_performance(leads, opened_by=None, seed=None)
    assert all(r["opened"] is None for r in p2["rows"] + p2["seed_rows"])
    assert {r["key"]: r for r in p2["rows"]}["muse"]["replies"] == 3

    # dashboard wiring: card + renderer + call sites present, no fake-zero copy
    html = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "site", "dashboard.html")).read()
    for needle in ('id="src-perf"', 'id="src-perf-seed-table"', "function drawSourcePerf()",
                   "drawSeed(); drawSourcePerf();", "No Muse batch imported yet",
                   "source_performance", "perfFallback"):
        assert needle in html, needle
    print("test_source_performance: all passed")


if __name__ == "__main__":
    main()
