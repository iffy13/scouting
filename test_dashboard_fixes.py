#!/usr/bin/env python3
"""Offline tests for slice B: marketers visibility (outcome stamping on every run,
stale-send alert, reply-check stamps) and portfolio views truth (a failed views
read is an error, never a fake 0). No network, no credentials: load/save/notify/
mailbox/views are mocked. Run: python3 test_dashboard_fixes.py
"""
import copy
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import types
import urllib.error
from datetime import datetime, timezone

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ROOT)
os.chdir(ROOT)
for k in ("HQ_STATE", "DASHBOARD_PASSWORD", "GITHUB_OUTPUT"):
    os.environ.pop(k, None)

import dashboard_stats as ds
import marketers as mk

fails = []


def check(name, ok, detail=""):
    print(("ok  " if ok else "FAIL"), name, detail if not ok else "")
    if not ok:
        fails.append(name)


AT = datetime(2026, 12, 23, 15, 0, tzinfo=timezone.utc)   # inside the 13-22 UTC window


def lead(**kw):
    base = {"id": "x1", "email": "seller@example.com", "name": "Seller", "first": "Seller",
            "status": "new", "subject": "question", "body": "hi", "audit": [],
            "found": "2026-12-23T10:00:00+00:00"}
    base.update(kw)
    return base


class SendLimited(Exception):
    pass


def fake_sender(send_impl=None, inbound=None):
    box = types.ModuleType("sender.smtp_mailbox")
    box.SendLimited = SendLimited
    box.send = send_impl or (lambda *a, **k: "<mid@example.com>")
    box.inbound_since = lambda *a, **k: inbound or []
    pkg = types.ModuleType("sender")
    pkg.smtp_mailbox = box
    sys.modules["sender"] = pkg
    sys.modules["sender.smtp_mailbox"] = box
    return box


def run_send(leads, meta, *, paused=False, cfg=object(), health="", cap=15, done=0,
             verify=(True, ""), send_impl=None, at=AT, hours=(13, 22)):
    saved, notes = {}, []
    mk.load = lambda name, default: copy.deepcopy(leads if name == "leads.json" else meta)
    mk.save = lambda name, data: saved.__setitem__(name, copy.deepcopy(data))
    mk.notify = lambda *a, **k: notes.append(a)
    mk.account = lambda: (cfg, "admin@example.com" if cfg else "")
    mk.health = lambda l, m: health
    mk.cap_today = lambda m: (cap, "2026-12-01")
    mk.sent_today = lambda l: done
    mk.verify = lambda l: verify
    mk.blocked = lambda e: False
    mk.PAUSED, mk.HOURS, mk.DRY, mk.GAP = paused, list(hours), False, (0, 0)
    mk.now = lambda: at
    mk.today = lambda: "2026-12-23"
    mk.LAST_STATUS_CHANGED = False
    fake_sender(send_impl)
    sent = mk.send_share()
    return sent, saved, notes


def outcome_of(saved):
    m = saved.get("meta.json") or {}
    return m.get("last_outcome"), m.get("stop_reason"), m.get("last_run_at")


def test_send_outcomes():
    cases = [
        ("paused", dict(leads=[lead()], meta={}, paused=True), 0),
        ("mailbox_not_connected", dict(leads=[], meta={}, cfg=None), 0),
        ("bounce_hold", dict(leads=[], meta={}, health="held: 10% bounced"), 0),
        ("outside_window", dict(leads=[lead()], meta={}, at=datetime(2026, 12, 23, 9, tzinfo=timezone.utc)), 0),
        ("cap_reached", dict(leads=[lead()], meta={}, done=15), 0),
        ("pool_empty", dict(leads=[], meta={}), 0),
        ("all_skipped", dict(leads=[lead()], meta={}, verify=(False, "bad address")), 0),
        ("sent", dict(leads=[lead()], meta={}), 1),
    ]
    for want, kw, want_sent in cases:
        sent, saved, _ = run_send(**kw)
        outcome, reason, run_at = outcome_of(saved)
        check(f"send_share stamps {want}", outcome == want and bool(reason) and bool(run_at)
              and sent == want_sent and "meta.json" in saved, f"got {outcome!r} {reason!r} sent={sent}")

    def held(*a, **k):
        raise SendLimited("daily limit")
    sent, saved, notes = run_send([lead()], {}, send_impl=held)
    outcome, reason, _ = outcome_of(saved)
    check("send_share stamps gmail_held_back", outcome == "gmail_held_back" and sent == 0
          and any(n[0] == "problem" for n in notes), f"got {outcome!r} sent={sent}")

    # stop-reason change flags a dashboard refresh; the same reason again does not
    run_send([lead()], {}, paused=True)
    check("status change flagged for refresh", mk.LAST_STATUS_CHANGED is True)
    run_send([lead()], {"last_outcome": "paused", "stop_reason": "paused in the dashboard"}, paused=True)
    check("unchanged status not flagged", mk.LAST_STATUS_CHANGED is False)


def test_stale_alert():
    old_sent = lead(id="old", status="sent", sent_at="2026-12-20T15:00:00+00:00")
    leads = [old_sent, lead()]
    meta, notes = {}, []
    mk.notify = lambda *a, **k: notes.append(a)
    mk.PAUSED, mk.HOURS = False, [13, 22]
    check("stale alert fires >24h in-window with pool", mk.maybe_stale_alert(meta, leads, at=AT) is True
          and notes and notes[0][0] == "problem" and meta.get("stale_alert_day"))
    check("stale alert once per day", mk.maybe_stale_alert(meta, leads, at=AT) is False and len(notes) == 1)
    check("no stale alert when paused", mk.stale_alert_due({}, leads, at=AT, paused=True) is False)
    check("no stale alert outside window", mk.stale_alert_due({}, leads, at=AT, inside=False) is False)
    check("no stale alert with empty pool", mk.stale_alert_due({}, [old_sent], at=AT) is False)
    check("no stale alert when sent recently",
          mk.stale_alert_due({}, [lead(status="sent", sent_at="2026-12-23T14:00:00+00:00"), lead()], at=AT) is False)
    check("no stale alert on first runs (pool just found)", mk.stale_alert_due({}, [lead()], at=AT) is False)
    check("stale alert when pool waited >24h and never sent",
          mk.stale_alert_due({}, [lead(found="2026-12-21T10:00:00+00:00")], at=AT) is True)


def test_watch_stamps():
    saved, notes = {}, []
    mk.load = lambda name, default: copy.deepcopy([lead(status="sent", sent_at="2026-12-22T15:00:00+00:00")]
                                                   if name == "leads.json" else {})
    mk.save = lambda name, data: saved.__setitem__(name, copy.deepcopy(data))
    mk.notify = lambda *a, **k: notes.append(a)
    mk.merge_replies = lambda leads: 0
    mk.now = lambda: AT
    mk.DRY = False
    mk.account = lambda: (None, "")
    check("watch stamps last_reply_check without mailbox",
          mk.watch() == 0 and (saved.get("meta.json") or {}).get("last_reply_check"))
    saved.clear()
    mk.account = lambda: (object(), "admin@example.com")
    fake_sender(inbound=[{"from": "Seller <seller@example.com>", "text": "yes please", "id": "m1"}])
    new = mk.watch()
    m = saved.get("meta.json") or {}
    check("watch stamps last_reply_at on a reply", new == 1 and bool(m.get("last_reply_at"))
          and bool(m.get("last_reply_check")), f"new={new} meta={m}")


def test_main_refresh_on_status_change():
    refreshed = []
    mk.settings = lambda: {}
    mk.repair = lambda: None
    mk.refresh = lambda why: refreshed.append(why)
    mk.load = lambda name, default: copy.deepcopy([] if name == "leads.json" else {})
    mk.cap_today = lambda m: (15, "2026-12-01")
    mk.sent_today = lambda l: 0
    mk.health = lambda l, m: ""
    mk.PAUSED = False

    def fake_send(force=False):
        mk.LAST_STATUS_CHANGED = True
        return 0
    mk.send_share = fake_send
    argv = sys.argv
    sys.argv = ["marketers.py", "--send"]
    try:
        mk.main()
    finally:
        sys.argv = argv
    check("main refreshes dashboard when stop reason changed", refreshed == ["marketers status changed"], str(refreshed))


def test_dashboard_stats_marketers():
    leads = [lead(status="replied", sent_at="2026-12-22T15:00:00+00:00", replied_at="2026-12-23T09:00:00+00:00"),
             lead(id="x2", email="other@example.com")]
    meta = {"start": "2026-12-01", "last_run_at": "2026-12-23T15:00:00+00:00",
            "last_outcome": "sent", "stop_reason": "sent 3 this run", "last_reply_check": "2026-12-23T14:00:00+00:00"}
    mk.load = lambda name, default: copy.deepcopy(leads if name == "leads.json" else meta)
    mk.settings = lambda: {}
    mk.merge_replies = lambda l: 0
    mk.PAUSED = False
    out = ds.marketers()
    check("dashboard_stats.marketers exposes visibility fields",
          out.get("last_sent_at") == "2026-12-22T15:00:00+00:00"
          and out.get("last_reply_at") == "2026-12-23T09:00:00+00:00"
          and out.get("last_run_at") == meta["last_run_at"]
          and out.get("stop_reason") == "sent 3 this run"
          and out.get("last_outcome") == "sent" and out.get("pool_ready") == 1, str({k: out.get(k) for k in
          ("last_sent_at", "last_reply_at", "last_run_at", "stop_reason", "pool_ready")}))


def test_portfolio_views_truth():
    os.environ["DASHBOARD_PASSWORD"] = "test-password"
    body = json.dumps({"message": "The view counter isn't switched on for this site yet."}).encode()

    def boom(days=30):
        raise urllib.error.HTTPError("https://example.invalid/api/views", 503, "Service Unavailable",
                                     hdrs=None, fp=io.BytesIO(body))
    ds.views_get = boom
    port = ds.portfolio([])
    check("views 503 is an error, not 0", port.get("configured") is False and port.get("views_30d") is None
          and port.get("error_status") == 503 and "503" in port.get("error", "")
          and "isn't switched on" in port.get("error", ""), str(port))
    stats = {"today": {"replies": 0}, "portfolio": port, "marketers": {}}
    alerts = ds.alerts(stats, {}, AT)
    check("alerts fire on views error", any("Portfolio views" in a[1] and "503" in a[2] for a in alerts), str(alerts))

    ds.views_get = lambda days=30: {"total": 7, "daily": [], "pages": [], "opened": [], "countries": [], "refs": []}
    port = ds.portfolio([])
    check("views success still shows the real number", port.get("configured") is True and port.get("views_30d") == 7)
    os.environ.pop("DASHBOARD_PASSWORD", None)
    port = ds.portfolio([])
    check("no password: views unknown, not 0", port.get("configured") is False and port.get("views_30d") is None)


def test_static_surfaces():
    html = open(os.path.join(ROOT, "site/dashboard.html")).read()
    check("Market tab status line", 'id="mk-status"' in html and "Last sent" in html and "Last reply" in html
          and "Last run" in html and "Status:" in html)
    check("Portfolio tab error state", "can't be read" in html and "not zero views" in html)
    wf = open(os.path.join(ROOT, ".github/workflows/portfolio_site.yml")).read()
    check("portfolio workflow fails instead of stripping KV",
          "deploy with the view counter failed" not in wf and "wrangler.toml.off" not in wf
          and "Portfolio view counter.*" not in wf
          and "not deploying without it" in wf and "VIEWS_KV_ID" in wf)
    check("portfolio workflow verifies /api/views",
          "/api/views" in wf and "X-Dash-Pass" in wf and "503" in wf)
    wd = open(os.path.join(ROOT, "ci/watchdog.sh")).read()
    check("watchdog covers marketers", "marketers.yml" in wd and "mode=all" in wd)


def test_watchdog_restarts_marketers():
    if not (shutil.which("bash") and shutil.which("jq")):
        print("skip watchdog shell test (bash/jq missing)")
        return
    with tempfile.TemporaryDirectory() as td:
        log = os.path.join(td, "gh.log")
        gh = os.path.join(td, "gh")
        with open(gh, "w") as f:
            f.write("#!/usr/bin/env bash\n"
                    f'echo "$@" >> {log}\n'
                    'case "$*" in\n'
                    '  *--jq*) echo 0 ;;\n'
                    '  *"workflow run"*) echo dispatched ;;\n'
                    '  *runs*) printf \'{"workflow_runs":[{"status":"completed","updated_at":"%s"}]}\' "$(date -u -d \'3 hours ago\' +%FT%TZ)" ;;\n'
                    '  *) echo "{}" ;;\n'
                    'esac\n')
        os.chmod(gh, 0o755)
        env = {**os.environ, "PATH": td + os.pathsep + os.environ["PATH"], "REPO": "owner/repo",
               "PAUSED": "true", "FROM": "6", "TO": "22", "MK_FROM": "0", "MK_TO": "24",
               "HQ_STATE": "", "TG_TOKEN": "", "TG_CHAT": ""}
        r = subprocess.run(["bash", "ci/watchdog.sh"], cwd=ROOT, env=env,
                           capture_output=True, text=True, timeout=60)
        calls = open(log).read() if os.path.exists(log) else ""
        check("watchdog restarts stale marketers chain",
              "workflow run marketers.yml" in calls and "mode=all" in calls,
              f"rc={r.returncode} out={r.stdout[-300:]} err={r.stderr[-200:]}")


if __name__ == "__main__":
    test_send_outcomes()
    test_stale_alert()
    test_watch_stamps()
    test_main_refresh_on_status_change()
    test_dashboard_stats_marketers()
    test_portfolio_views_truth()
    test_static_surfaces()
    test_watchdog_restarts_marketers()
    print(f"\n{len(fails)} failure(s)" if fails else "\nall ok")
    sys.exit(1 if fails else 0)
