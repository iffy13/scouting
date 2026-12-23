"""Cross-track opt-outs: classification, shared suppression, send-path wiring."""
import json
import os
import tempfile

os.environ["SUPPRESSION_FILE"] = os.path.join(tempfile.mkdtemp(), "suppression.json")
os.environ.pop("HQ_STATE", None)
import suppression


def test_classification():
    assert suppression.is_optout("Please stop emailing me")
    assert suppression.is_optout("No thanks")
    assert suppression.is_optout("unsubscribe")
    assert suppression.is_optout("Not interested, we have someone")
    assert not suppression.is_optout("Yes, how much for a 3D model?")
    assert not suppression.is_optout("Can we stop by your office tomorrow?")
    # quoted history must not trigger
    assert not suppression.is_optout("Sounds great, send samples\n> unsubscribe")


def test_shared_suppression_email_and_domain():
    suppression.record("Person@StudioExample.com")
    assert suppression.is_suppressed("person@studioexample.com")
    assert suppression.is_suppressed("other@studioexample.com")  # whole domain
    suppression.record("someone@gmail.com")
    assert suppression.is_suppressed("someone@gmail.com")
    assert not suppression.is_suppressed("different@gmail.com")  # free mail: email only
    assert not suppression.is_suppressed("a@other-example.com")


def test_send_paths_wired():
    root = os.path.dirname(os.path.abspath(__file__))
    checks = {
        "outreach.py": ["suppression.load_sets", "suppression.record"],
        "followup.py": ["suppression.is_suppressed"],
        "roblox_outreach.py": ["suppression.is_optout", "opted_out", "suppression.is_suppressed"],
        "marketers.py": ["suppression.is_optout", "opted_out", "suppression.is_suppressed"],
        "send_now.py": ["suppression.load_sets", "already replied"],
        "send_reply.py": ["suppression.is_suppressed"],
        "dashboard_stats.py": ["def optouts", '"optouts": optouts(leads)'],
    }
    for f, needles in checks.items():
        text = open(os.path.join(root, f)).read()
        for n in needles:
            assert n in text, (f, n)
    dash = open(os.path.join(root, "site/dashboard.html")).read()
    for n in ["mergeOptouts", "DATA.optouts", "they already replied, so no automatic follow-up"]:
        assert n in dash, n


if __name__ == "__main__":
    test_classification()
    test_shared_suppression_email_and_domain()
    test_send_paths_wired()
    print("cross-track optout tests pass")
