"""Offline tests for slice A: admin@ fully unreserved + shared daily quota (mailbox_ledger.py).

No network, no credentials, no real state: every state dir is a temp dir.
Run: python test_mailbox_ledger.py   (or pytest test_mailbox_ledger.py)
"""
import contextlib
import hashlib
import json
import os
import sqlite3
import tempfile
from datetime import datetime, timedelta, timezone

import mailbox_ledger as ledger

DAY = ledger.today_key()
# 10:00 UTC is 11:00 Lagos the same day; 23:30 UTC the day before is 00:30 Lagos today;
# 23:30 UTC today is already tomorrow in Lagos and must not count.
T_TODAY = f"{DAY}T10:00:00+00:00"
T_LAGOS_EARLY = (datetime.fromisoformat(DAY) - timedelta(days=1)).strftime("%Y-%m-%d") + "T23:30:00+00:00"
T_TOMORROW_LAGOS = f"{DAY}T23:30:00+00:00"
T_YESTERDAY = (datetime.fromisoformat(DAY) - timedelta(days=2)).strftime("%Y-%m-%d") + "T10:00:00+00:00"
ADMIN = "admin@studio.example"
MAIN = "main@studio.example"
HELLO = "hello@studio.example"
INFO = "info@studio.example"


def lid(email):
    return hashlib.sha1(email.strip().lower().encode()).hexdigest()[:10]


@contextlib.contextmanager
def state(roblox=None, marketers=None, mk_meta=None, manual=None, roster=None, general_rows=None):
    """Temp state dirs for every track, wired in through the env vars the code reads."""
    with tempfile.TemporaryDirectory() as td:
        dirs = {}
        for name, env in (("roblox", "ROBLOX_SCOUT_STATE"), ("mk", "MK_STATE_DIR"), ("manual", "MANUAL_SENDS_DIR")):
            dirs[name] = os.path.join(td, name)
            os.makedirs(dirs[name])
        db = os.path.join(td, "outreach.db")
        old = {k: os.environ.get(k) for k in
               ("ROBLOX_SCOUT_STATE", "MK_STATE_DIR", "MANUAL_SENDS_DIR", "DB_PATH", "OUTREACH_DB",
                "AUTHOR_DB_PATH", "MARKETERS_BOX", "MAILBOX_SHARED_DAILY_CAP", "ROBLOX_MAILBOXES_OFF")}
        os.environ.update(ROBLOX_SCOUT_STATE=dirs["roblox"], MK_STATE_DIR=dirs["mk"],
                          MANUAL_SENDS_DIR=dirs["manual"], DB_PATH=db, MARKETERS_BOX="admin")
        os.environ.pop("OUTREACH_DB", None)
        os.environ.pop("AUTHOR_DB_PATH", None)
        os.environ.pop("MAILBOX_SHARED_DAILY_CAP", None)
        os.environ.pop("ROBLOX_MAILBOXES_OFF", None)
        try:
            if roblox is not None:
                json.dump(roblox, open(os.path.join(dirs["roblox"], "email_leads.json"), "w"))
            if marketers is not None:
                json.dump(marketers, open(os.path.join(dirs["mk"], "leads.json"), "w"))
            if mk_meta is not None:
                json.dump(mk_meta, open(os.path.join(dirs["mk"], "meta.json"), "w"))
            if manual is not None:
                json.dump(manual, open(os.path.join(dirs["manual"], "sent.json"), "w"))
            if roster is not None:
                json.dump(roster, open(os.path.join(dirs["manual"], "mailboxes.json"), "w"))
            if general_rows is not None:
                conn = sqlite3.connect(db)
                conn.execute("CREATE TABLE scout_leads (sender_inbox TEXT, sent_at TEXT, followup_sent_at TEXT)")
                conn.executemany("INSERT INTO scout_leads VALUES (?, ?, ?)", general_rows)
                conn.commit()
                conn.close()
            yield dirs
        finally:
            for k, v in old.items():
                if v is None:
                    os.environ.pop(k, None)
                else:
                    os.environ[k] = v


def test_ledger_counts_dedupe_and_lagos_day():
    roblox = [
        {"email": "a@lead.example", "sender": ADMIN, "sent_at": T_TODAY, "followup_at": T_LAGOS_EARLY},
        {"email": "b@lead.example", "sender": MAIN, "sent_at": T_TOMORROW_LAGOS},   # tomorrow in Lagos
        {"email": "c@lead.example", "sender": ADMIN, "sent_at": T_YESTERDAY},
    ]
    manual = {
        lid("a@lead.example"): {"first": {"at": T_TODAY, "sender": ADMIN}},        # merged already: dedupe
        lid("d@lead.example"): {"first": {"at": T_TODAY, "sender": HELLO}},
        lid("e@lead.example"): {"followup": {"at": T_TODAY, "sender": ADMIN}},
    }
    marketers = [   # no sender recorded: attributed to the MARKETERS_BOX local part
        {"email": "f@lead.example", "status": "sent", "sent_at": T_TODAY, "followup_at": T_TODAY},
        {"email": "g@lead.example", "status": "replied", "sent_at": T_YESTERDAY, "replied_at": T_TODAY},
    ]
    general = [(ADMIN, f"{DAY} 10:00:00", None), (MAIN, None, f"{DAY} 09:00:00")]   # naive UTC stamps
    with state(roblox, marketers, {"start": DAY}, manual, general_rows=general):
        row = ledger.breakdown(ADMIN)
        assert row == {"roblox": 2, "marketers": 2, "manual": 1, "general": 1, "author": 0, "total": 6}, row
        assert ledger.count_for(HELLO) == 1
        assert ledger.count_for(MAIN) == 1   # only the general follow-up; the studio send is tomorrow in Lagos
        assert ledger.external_count([ADMIN, "someone@gmail.example"], exclude_sources={"roblox", "manual"}) == 3
        assert ledger.room(ADMIN, 10) == 4
        assert ledger.room(ADMIN, 6) == 0
        assert ledger.marketers_totals() == {"sent_total": 2, "replies": 1, "bounced": 0}


def test_ledger_degrades_without_state_and_shared_cap_floor():
    with state():
        assert ledger.counts_today() == {}
        assert ledger.room(ADMIN, 80) == 80
        assert ledger.marketers_cap_today() is None
        assert ledger.shared_cap(15) == 15
        os.environ["MAILBOX_SHARED_DAILY_CAP"] = "120"
        try:
            assert ledger.shared_cap(15) == 120   # explicit floor raises the all-track ceiling
            assert ledger.room(ADMIN, 15) == 120
        finally:
            os.environ.pop("MAILBOX_SHARED_DAILY_CAP", None)


class FakeSvc:
    def __init__(self, accounts):
        self.accounts = accounts


def _acct(login):
    return {"type": "smtp", "cfg": {"user": login, "host": "smtp.example"}}


def test_sending_boxes_include_admin_and_line_defaults():
    import hq_state
    import roblox_outreach as o
    svc = FakeSvc({MAIN: _acct("main-login@gmail.example"), ADMIN: _acct("admin-login@gmail.example"),
                   HELLO: _acct("hello-login@gmail.example"), INFO: _acct("info-login@gmail.example"),
                   "alias@studio.example": _acct("main-login@gmail.example")})
    boxes = o.sending_boxes(svc, MAIN)
    assert boxes == [MAIN, ADMIN, HELLO, INFO], boxes   # admin@ in, alias out
    old_load = hq_state.load
    hq_state.load = lambda: {}
    try:
        cfg = o.box_settings(boxes, MAIN)
    finally:
        hq_state.load = old_load
    assert cfg[ADMIN]["on"] and cfg[ADMIN]["overflow"] and cfg[ADMIN]["lines"] == o.LINES
    assert cfg[HELLO]["lines"] == ["gamedev", "3d_chars"]   # first-extra slot not reshuffled by admin@
    assert cfg[INFO]["lines"] == ["aivideo", "3d_other", "art"]
    assert "gamedev" not in cfg[MAIN]["lines"]
    assert o.box_role(ADMIN, MAIN) == "all tracks"


def test_admin_warmup_seeded_from_marketers_history():
    import roblox_outreach as o
    start = (datetime.fromisoformat(DAY) - timedelta(days=40)).date().isoformat()
    marketers = [{"email": "f@lead.example", "status": "sent", "sent_at": f"{start}T10:00:00+00:00"}]
    with state(marketers=marketers, mk_meta={"start": start}) as dirs:
        old_state, old_dry = o.STATE_DIR, o.DRY
        o.STATE_DIR, o.DRY = dirs["roblox"], True
        try:
            caps, seen = o.box_caps([MAIN, ADMIN, HELLO], MAIN)
        finally:
            o.STATE_DIR, o.DRY = old_state, old_dry
    assert caps[ADMIN] >= 80, caps          # marketers cap, not a 10/day warm-up reset
    assert caps[HELLO] == o.MAILBOX_WARM_START
    assert seen[ADMIN] == start


def test_shared_room_blocks_other_track():
    # Studio already spent the whole shared budget from admin@ today: marketers get no room,
    # and vice versa a full buyer-email day leaves studio Send-now no room.
    roblox = [{"email": f"l{i}@lead.example", "sender": ADMIN, "sent_at": T_TODAY} for i in range(15)]
    with state(roblox=roblox, marketers=[], mk_meta={"start": DAY}):
        import marketers as mk
        old = (mk.load, mk.account, mk.health, mk.PAUSED)
        mk.load = lambda name, default: [] if name == "leads.json" else {"start": DAY}
        mk.account = lambda: ({"user": "admin-login@gmail.example"}, "admin-login@gmail.example")
        mk.health = lambda leads, meta: ""
        mk.PAUSED = False
        try:
            assert mk.send_share(force=True) == 0   # cap 15, external studio sends 15
        finally:
            mk.load, mk.account, mk.health, mk.PAUSED = old
    marketers = [{"email": f"m{i}@lead.example", "status": "sent", "sent_at": T_TODAY} for i in range(80)]
    with state(marketers=marketers, mk_meta={"start": DAY}):
        assert ledger.room(ADMIN, 80) == 0
        assert "no room left" in ledger.block_reason("admin@", ledger.room(ADMIN, 80), 80, 80)


def test_send_now_reasons_and_pick():
    import send_now
    accounts = {MAIN: _acct("main-login@gmail.example"), ADMIN: _acct("admin-login@gmail.example")}
    assert "isn't connected" in send_now.unusable_reason("nope", accounts, [MAIN, ADMIN], MAIN)
    os.environ["ROBLOX_MAILBOXES_OFF"] = ADMIN
    try:
        assert "switched off" in send_now.unusable_reason("admin", accounts, [MAIN], MAIN)
    finally:
        os.environ.pop("ROBLOX_MAILBOXES_OFF", None)
    assert ledger.block_reason("admin@", 0, 80, 80).startswith("admin@ has no room")
    assert "resting today" in ledger.block_reason("admin@", 5, 80, 10, resting=True, studio_used=5, slow_day=5)
    assert ledger.block_reason("admin@", 5, 80, 10, resting=True, studio_used=3, slow_day=5) == ""
    room = {MAIN: 10, ADMIN: 0, HELLO: 3}
    assert send_now.pick_box([ADMIN, HELLO], MAIN, room, lambda b: room[b] <= 0) == HELLO
    assert send_now.pick_box([ADMIN], MAIN, room, lambda b: room[b] <= 0) is None
    assert send_now.pick_box([ADMIN], MAIN, room, lambda b: room[b] <= 0, overflow=[MAIN, ADMIN]) == MAIN
    assert send_now.pick_box([], MAIN, room, lambda b: False) == MAIN


def test_dashboard_counts_admin_card_without_double_count():
    import dashboard_stats as ds
    leads = [{"email": "a@lead.example", "sender": ADMIN, "sent_at": T_TODAY, "status": "sent"},
             {"email": "b@lead.example", "sender": MAIN, "sent_at": T_TODAY, "status": "replied"}]
    marketers = [{"email": f"m{i}@lead.example", "status": "sent", "sent_at": T_TODAY} for i in range(3)]
    roster = {"boxes": {HELLO: {"login": "hello-login@gmail.example", "host": "smtp.example", "ok": True}}}
    health = {"mailboxes": [
        {"address": MAIN, "main": True, "cap": 100, "base_cap": 100, "settings": {}, "login": MAIN},
        {"address": ADMIN, "main": False, "cap": 10, "base_cap": 10, "settings": {}, "login": "admin-login@gmail.example"},
    ]}
    start = (datetime.fromisoformat(DAY) - timedelta(days=40)).date().isoformat()
    with state(marketers=marketers, mk_meta={"start": start}, roster=roster):
        out = ds.with_box_counts(health, leads, DAY)
    by = {m["address"]: m for m in out["mailboxes"]}
    assert set(by) == {MAIN, ADMIN, HELLO}                    # 4th-card behaviour: admin@ kept, roster added
    assert by[ADMIN]["role"] == "all tracks"
    assert by[ADMIN]["sent_today"] == 4                       # 1 studio + 3 buyer emails
    assert by[ADMIN]["sent_studio_today"] == 1 and by[ADMIN]["sent_other_today"] == 3
    assert by[ADMIN]["cap"] >= 80                             # stale 10/day warm-up cap raised to marketers cap
    assert by[ADMIN]["sent_total"] == 4
    assert out["sent_today"] == 5                             # sum of cards; marketers not added again
    assert out["marketers_box"] == ADMIN


def test_general_mailbox_room_subtracts_other_tracks():
    import outreach
    roblox = [{"email": f"l{i}@lead.example", "sender": ADMIN, "sent_at": T_TODAY} for i in range(65)]
    with state(roblox=roblox) as dirs:
        db = os.path.join(dirs["roblox"], "general.db")
        conn = sqlite3.connect(db)
        conn.execute("CREATE TABLE scout_leads (sender_inbox TEXT, sent_at TEXT, followup_sent_at TEXT)")
        conn.commit()
        conn.close()
        old_conn, old_cap = outreach.get_connection, outreach.mailbox_cap
        outreach.get_connection = lambda: sqlite3.connect(db)
        outreach.mailbox_cap = lambda box: 70
        try:
            assert outreach.mailbox_room(ADMIN) == 5
            assert outreach.mailbox_room(MAIN) == 70
        finally:
            outreach.get_connection, outreach.mailbox_cap = old_conn, old_cap


if __name__ == "__main__":
    for name, fn in sorted(list(globals().items())):
        if name.startswith("test_"):
            fn()
            print("ok", name)
