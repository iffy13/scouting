"""Build gate: every first-message variant must be spam-safe, short, offer-toned.

Renders the real compose pools across kinds/niches/languages with fixture
leads and scores each (subject, body) with spam_score. Any spam trigger,
presumptive need claim ("you are looking for...", "you need..."), or body
over 75 words fails. Run: python3 test_spam_score.py
"""
import os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("HOLIDAY_UNTIL", "2000-01-01")
import spam_score as spam
import roblox_outreach as o

OPT = "If this is not relevant, just reply no and I will not email again."
SIG = "Samuel\nIffy Studio"
CTA = "Easier on Discord? I'm @iffy_studio. Add me, or drop yours and I'll message you."

def variants():
    out = []
    kinds = ["web_studio", "web_agency", "web_ugc", "web_edu", "web_creator", "youtube_api", "web_server"]
    for i in range(70):
        k = kinds[i % len(kinds)]
        lead = {"email": f"p{i}@example{i % 7}.com", "channel": f"Name{i}", "channel_id": f"name{i}.com",
                "source": k, "niche": "minecraft" if k == "web_server" else "roblox"}
        out.append((k, *o.compose(lead)))
    for i in range(40):
        lead = {"email": f"kid{i}@gmail.com", "channel": f"Maker{i}", "source": "youtube_api",
                "subscribers": 50 + i * 20, "latest_title": "I Survived 100 Days in Hardcore Minecraft",
                "niche": ["roblox", "minecraft"][i % 2]}
        out.append(("small", *o.compose(lead)))
    for niche in ("vtuber", "characters", "product", "minis", "aivideo"):
        for i in range(20):
            lead = {"email": f"t{niche}{i}@example.com", "channel": f"Chan{i}", "source": f"3d_{niche}",
                    "niche": niche, "where": "YouTube", "latest_title": "My latest stream", "category": "software"}
            out.append((f"3d-{niche}", *o.compose(lead)))
    for src in ("steam", "kickstarter", "roblox_game"):
        for i in range(15):
            lead = {"email": f"g{src}{i}@example.com", "channel": f"Dev{i}", "source": src, "niche": "unreal",
                    "game": "Starfall", "movies": 0, "screenshots": 3, "video": False, "weak_icon": True}
            out.append((f"gamedev-{src}", *o.compose(lead)))
    for pt in ("ANIM", "VIDEO", "THUMB", "BUILD", "MODEL", "DEV"):
        for i in range(10):
            lead = {"email": f"f{pt}{i}@example.com", "channel": f"Poster{i}", "source": "forum", "niche": "roblox",
                    "post_type": pt, "post_title": "Looking for help with my game", "url": "https://devforum.roblox.com/t/1"}
            out.append((f"forum-{pt}", *o.compose(lead)))
    for lang in ("es", "pt", "fr", "ja", "it"):
        for i in range(10):
            lead = {"email": f"l{lang}{i}@example.com", "channel": f"Canal{i}", "source": "youtube_api",
                    "niche": "roblox", "lang": lang, "latest_title": "Mi video nuevo"}
            out.append((f"lang-{lang}", *o.compose(lead)))
    # AI first-message template shape (dashboard/ai.js): offer + would it help + Discord
    out.append(("ai-first-vtuber", "a model idea for your channel",
                f"Hi Kiki,\n\nI offer 3D VTuber models, model refreshes, mascots and emotes, rigged and ready to stream. "
                f"Would any of that help your channel?\n\nRecent work: portfolio.iffystudio.site/characters.html\n\n{CTA}\n\n{OPT}\n\n{SIG}"))
    out.append(("ai-first-rit", "characters for your game",
                f"Hi,\n\nYou mentioned affordable characters for both the 2D and 3D versions. I offer 3D characters "
                f"and can scope a smaller starter set first. Would that help?\n\n{CTA}\n\n{OPT}\n\n{SIG}"))
    return out

BAD = [
    ("trigger", "quick question", f"Hi, this is a free special offer for you. {OPT} {SIG} plus enough words to pass the length check in this test body here today now please thanks."),
    ("presumptive", "hello", f"Hi, you are looking for a 3D model and you need emotes to enhance your streaming. {OPT} {SIG}"),
    ("caps", "HELLO THERE FRIEND", f"Hi, CHECK THIS OUT RIGHT NOW PLEASE. {OPT}"),
    ("punct", "hello!!", f"Hi!!! What do you think??? {OPT}"),
    ("links", "hello", f"Hi, see portfolio.iffystudio.site and also example.com/page for more. {OPT}"),
    ("shortener", "hello", f"Hi, see bit.ly/abc for my work and samples and more detail here. {OPT}"),
    ("no-optout", "hello", "Hi, I offer 3D characters for indie games and would love to talk about your project soon, would that help at all?"),
    ("ai-words", "hello", f"Hi, let us delve into the landscape and leverage this. {OPT}"),
    ("emdash", "hello", f"Hi, I offer characters — rigged and ready. {OPT}"),
    ("money", "hello", f"Hi, models from $200 this month for your game project. {OPT}"),
    ("html", "hello", f"<p>Hi, I offer characters.</p> {OPT}"),
    ("too-long", "hello", "Hi, " + " ".join(["word"] * 80) + f" {OPT}"),
]

def main():
    vs = variants()
    n = spam.assert_all_clean(vs)
    words = [spam.word_count(b) for _, _, b in vs]
    print(f"clean variants passed: {n}, words avg {sum(words)/len(words):.1f}, max {max(words)} (cap {spam.MAX_FIRST_WORDS})")
    assert max(words) <= spam.MAX_FIRST_WORDS
    for name, subj, body in BAD:
        score, reasons = spam.spam_score(subj, body)
        assert score >= spam.FAIL_THRESHOLD, (name, score, reasons)
        print(f"  bad/{name}: score {score} {reasons}")
    try:
        spam.assert_all_clean(vs + [BAD[1]])
        raise SystemExit("gate did not fail on presumptive variant")
    except AssertionError as e:
        assert "build failed" in str(e)
        print("build gate correctly fails on presumptive variant")
    # bare "offer" is the house tone, never a spam trigger
    assert spam.spam_score("hello", f"Hi, I offer 3D models, refreshes and mascots. Would any of that help? {OPT} {SIG}")[0] == 0
    print("ALL PASS")

if __name__ == "__main__":
    main()
