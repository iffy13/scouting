"""Offline tests for notification hardening (slice C). No network, no credentials:
pywebpush/py_vapid and Telegram are faked, state files live in a temp folder.

Run: python3 test_notify_hardening.py   (or pytest test_notify_hardening.py)
"""
import contextlib
import io
import json
import os
import sys
import tempfile
import types

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ROOT)
TMP = tempfile.mkdtemp(prefix="notify-test-")
os.environ["NOTIFY_HEALTH_FILE"] = os.path.join(TMP, "push_health.json")
os.environ.pop("HQ_STATE", None)
os.environ.pop("DASHBOARD_PASSWORD", None)

import notify  # noqa: E402


def reset_notify(cfg=None, hq_env=True):
    notify._state.update(cfg=cfg if cfg is not None else {}, dead=[], last_reason="")
    if hq_env:
        os.environ["HQ_STATE"] = "encrypted-blob"
        os.environ["DASHBOARD_PASSWORD"] = "pw"
    else:
        os.environ.pop("HQ_STATE", None)
        os.environ.pop("DASHBOARD_PASSWORD", None)
    try:
        os.remove(os.environ["NOTIFY_HEALTH_FILE"])
    except FileNotFoundError:
        pass


def health():
    return json.load(open(os.environ["NOTIFY_HEALTH_FILE"]))


def fake_push_modules(behaviour):
    """behaviour: {endpoint: status_code or None for success}"""
    pywebpush = types.ModuleType("pywebpush")

    class WebPushException(Exception):
        def __init__(self, code):
            self.response = types.SimpleNamespace(status_code=code)

    def webpush(sub, payload, **kw):
        code = behaviour.get(sub["endpoint"])
        if code:
            raise WebPushException(code)
        return types.SimpleNamespace(status_code=201)

    pywebpush.webpush, pywebpush.WebPushException = webpush, WebPushException
    py_vapid = types.ModuleType("py_vapid")
    py_vapid.Vapid02 = types.SimpleNamespace(from_raw=lambda raw: ("key", raw))
    sys.modules["pywebpush"], sys.modules["py_vapid"] = pywebpush, py_vapid


CFG = {"vapid": {"public": "pub", "private": "priv"},
       "subs": [{"endpoint": "https://push.example/a", "keys": {}},
                {"endpoint": "https://push.example/b", "keys": {}}],
       "prefs": {"reply": True, "scout": False}}


def test_zero_send_reasons_are_logged_and_recorded():
    cases = [
        (CFG, False, "reply", "no HQ_STATE/DASHBOARD_PASSWORD"),
        ({"vapid": {"private": "x"}, "subs": []}, True, "reply", "no phone subscriptions"),
        ({"vapid": {}, "subs": CFG["subs"]}, True, "reply", "no VAPID private key"),
        (CFG, True, "scout", "switched off"),
    ]
    for cfg, hq_env, kind, needle in cases:
        reset_notify(cfg, hq_env)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            assert notify.push(kind, "T", "B") == 0
        assert "0 sent" in out.getvalue() and needle in out.getvalue(), out.getvalue()
        h = health()
        assert h["last_sent"] == 0 and needle.split("/")[0] in h["last_reason"] and h["last_attempt_at"]


def test_dead_subscriptions_tracked_and_success_recorded():
    reset_notify(CFG)
    fake_push_modules({"https://push.example/a": 410, "https://push.example/b": None})
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        assert notify.push("reply", "New reply", "hi") == 1
    assert notify.dead_endpoints() == ["https://push.example/a"]
    assert "subscription has expired" in out.getvalue()
    h = health()
    assert h["last_sent"] == 1 and h["last_success_at"] and h["dead_endpoints"] == ["https://push.example/a"]


def test_all_refused_is_zero_with_reason():
    reset_notify(CFG)
    fake_push_modules({"https://push.example/a": 500, "https://push.example/b": 404})
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        assert notify.push("reply", "New reply", "hi") == 0
    assert "every phone refused (500, 404)" in out.getvalue()
    assert notify.dead_endpoints() == ["https://push.example/b"]
    assert health()["last_reason"].startswith("every phone refused")


def test_digest_urgent_reports_delivery():
    import digest
    digest.TG_TOKEN, digest.TG_CHAT = "", ""
    with contextlib.redirect_stdout(io.StringIO()):
        assert digest.urgent("hello", kind="none") is False   # no Telegram, no push
    digest.TG_TOKEN, digest.TG_CHAT = "tok", "123"
    digest.time.sleep = lambda s: None
    class Resp:
        status = 200
        def __enter__(self): return self
        def __exit__(self, *a): return False
    ok = Resp()
    orig = digest.urllib.request.urlopen
    try:
        digest.urllib.request.urlopen = lambda *a, **k: ok
        assert digest.urgent("hello", kind="none") is True
        def boom(*a, **k):
            raise OSError("down")
        digest.urllib.request.urlopen = boom
        with contextlib.redirect_stdout(io.StringIO()):
            assert digest.urgent("hello", kind="none") is False
    finally:
        digest.urllib.request.urlopen = orig
        digest.TG_TOKEN = digest.TG_CHAT = ""


def test_reply_watch_only_marks_on_delivery():
    import reply_watch
    seen = {}
    assert reply_watch.mark_if_delivered(seen, "a", 0, False, "t1") is False and seen == {}
    assert reply_watch.mark_if_delivered(seen, "a", 0, True, "t2") is True and seen == {"a": "t2"}
    assert reply_watch.mark_if_delivered(seen, "b", 1, False, "t3") is True
    assert reply_watch.delivered(None, None) is False


def test_marketers_pending_retry():
    import marketers
    fake = types.ModuleType("notify")
    calls = []
    fake.push = lambda *a, **k: calls.append(a) or 0
    real = sys.modules.get("notify")
    sys.modules["notify"] = fake
    try:
        assert marketers.notify("reply", "T", "B") == 0
        leads = [{"email": "x@example.com",
                  "notify_pending": [{"title": "Marketer replied: X", "body": "hi", "tries": 1}]}]
        with contextlib.redirect_stdout(io.StringIO()):
            marketers.retry_pending_notifications(leads)
        assert leads[0]["notify_pending"][0]["tries"] == 2   # kept for next run
        fake.push = lambda *a, **k: 1
        marketers.retry_pending_notifications(leads)
        assert "notify_pending" not in leads[0]               # delivered, cleared
        leads = [{"notify_pending": [{"title": "T", "body": "B", "tries": marketers.NOTIFY_MAX_TRIES}]}]
        fake.push = lambda *a, **k: 0
        with contextlib.redirect_stdout(io.StringIO()):
            marketers.retry_pending_notifications(leads)
        assert "notify_pending" not in leads[0]               # capped, not retried forever
    finally:
        if real is not None:
            sys.modules["notify"] = real


def test_dashboard_push_health():
    import dashboard_stats
    reset_notify(CFG)
    json.dump({"last_attempt_at": "2026-12-23T10:00:00+00:00", "last_success_at": "2026-12-23T09:00:00+00:00",
               "last_sent": 0, "last_kind": "reply", "last_reason": "every phone refused (410)",
               "dead_endpoints": ["https://push.example/a", "https://push.example/gone"]},
              open(os.environ["NOTIFY_HEALTH_FILE"], "w"))
    fake_hq = types.ModuleType("hq_state")
    fake_hq.load = lambda: {"push": {"subs": CFG["subs"]}}
    real = sys.modules.get("hq_state")
    sys.modules["hq_state"] = fake_hq
    try:
        h = dashboard_stats.push_health()
    finally:
        if real is not None:
            sys.modules["hq_state"] = real
        else:
            sys.modules.pop("hq_state", None)
    assert h["subs"] == 2 and h["hq_readable"] is True
    assert h["dead_endpoints"] == ["https://push.example/a"] and h["dead_count"] == 1 and h["expired"]
    assert "expired" in h["message"] and h["last_success_at"].startswith("2026-12-23")


def test_static_wiring():
    dash = open(os.path.join(ROOT, "site/dashboard.html")).read()
    assert 'register("dashboard-sw.js", { scope: "./" })' in dash
    assert '{ scope: "dashboard" }' not in dash
    fresh = dash.split("[?&]fresh=")[1].split("return;")[0]
    assert ".unregister()" not in fresh and "caches.delete" in fresh
    assert 'id="push-health"' in dash and "push_health" in dash and "pruneDeadSubs" in dash
    manifest = json.load(open(os.path.join(ROOT, "site/dashboard.webmanifest")))
    assert manifest["scope"] == "./" and manifest["start_url"].startswith("dashboard.html")
    for wf in ("replies.yml", "outreach.yml"):
        text = open(os.path.join(ROOT, ".github/workflows", wf)).read()
        assert "HQ_STATE: ${{ vars.HQ_STATE }}" in text and "DASHBOARD_PASSWORD" in text, wf
    portfolio = open(os.path.join(ROOT, ".github/workflows/portfolio_site.yml")).read()
    assert "replywatch-v1-" in portfolio
    outreach = open(os.path.join(ROOT, "outreach.py")).read()
    assert "_push_reply" in outreach and "reply_notify_tries" in outreach


if __name__ == "__main__":
    tests = [(n, f) for n, f in sorted(globals().items()) if n.startswith("test_") and callable(f)]
    for name, fn in tests:
        fn()
        print("ok  ", name)
    print(f"{len(tests)} tests passed")
