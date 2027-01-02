"""GitHub auto-reconnect fix (v1.8.1): the dashboard must reconnect GitHub on
every login and heal a dropped connection by itself, and must never wipe the
saved GitHub key except from the explicit Disconnect button.

Offline: string/segment checks on site/dashboard.html, extracted by anchors.
"""
import pathlib, re

ROOT = pathlib.Path(__file__).parent
html = (ROOT / "site/dashboard.html").read_text()
fails = []


def check(name, cond):
    print(("PASS " if cond else "FAIL ") + name)
    if not cond:
        fails.append(name)


def segment(start_anchor, end_anchor=None, length=3000):
    i = html.find(start_anchor)
    if i < 0:
        return ""
    if end_anchor:
        j = html.find(end_anchor, i + len(start_anchor))
        return html[i:j] if j > i else html[i:i + length]
    return html[i:i + length]


# (a) connect()'s catch block: no key clearing, no token wipe; it keeps retrying.
connect_seg = segment("async function connect()", '$("tok-form")')
catch_i = connect_seg.find("} catch (e) {")
catch_seg = connect_seg[catch_i:catch_i + 1200] if catch_i >= 0 else ""
check("connect() found, with a catch block", bool(connect_seg) and bool(catch_seg))
check("(a) connect() catch does not clear scout-dash-gh", 'session.set("scout-dash-gh", "")' not in catch_seg)
check("(a) connect() catch does not wipe token", 'token = ""' not in catch_seg)
check("(a) connect() catch keeps the key and says it will keep retrying",
      "still saved" in catch_seg and "keep retrying" in catch_seg)
check("(a) connect() retries loadVars() once before failing",
      connect_seg.count("await loadVars()") >= 2)
check("(a) connect() schedules a timed retry on failure",
      "setTimeout" in catch_seg and "20000" in catch_seg and "ensureGH(true)" in catch_seg)

# (b) The only scout-dash-gh clear in the whole file is inside the tok-forget handler.
clear_lines = [ln for ln in html.splitlines() if 'session.set("scout-dash-gh", "")' in ln]
check("(b) exactly one scout-dash-gh clear in the file", len(clear_lines) == 1)
check("(b) that clear is inside the tok-forget (Disconnect) handler",
      bool(clear_lines) and "tok-forget" in clear_lines[0])

# (c) No pre-login boot connect remains.
check("(c) no pre-login `if (token) connect()` boot call", "if (token) connect();" not in html)

# (d) probeProxy retries the ping (loop of >=3 attempts or an attempts constant).
probe_seg = segment("async function probeProxy()", "const DEFAULTS")
waits = re.search(r"PROBE_WAITS\s*=\s*\[([^\]]+)\]", probe_seg)
n_waits = len([x for x in waits.group(1).split(",") if x.strip()]) if waits else 0
check("(d) probeProxy has a retry loop over >=3 attempts",
      "for (" in probe_seg and "/ping" in probe_seg and n_waits >= 3)
check("(d) probeProxy backs off between attempts", "800" in probe_seg and "2000" in probe_seg)

# (e) open() establishes the connection after probeProxy.
open_seg = segment("async function open(", "async function saveCredential")
check("(e) open() probes the proxy", "await probeProxy()" in open_seg)
check("(e) open() then reconnects GitHub (ensureGH/connect after the probe)",
      open_seg.find("await probeProxy()") >= 0
      and open_seg.find("ensureGH()", open_seg.find("await probeProxy()")) > open_seg.find("await probeProxy()"))

# (f) The refresh / visibility path calls the reconnect helper.
quiet_seg = segment("async function quietRefresh()", "function lockApp")
check("(f) quietRefresh() calls ensureGH()", "ensureGH()" in quiet_seg)
check("(f) visibilitychange is wired to quietRefresh",
      'addEventListener("visibilitychange", quietRefresh)' in html)
check("(f) ensureGH() is throttled and never overlaps",
      "ghEnsuring" in html and "ghLastCheck" in html and "15000" in html)
check("(f) ensureGH() re-probes the proxy and connects via proxy or saved key",
      "await probeProxy()" in segment("async function ensureGH", "/* Reconnect GitHub", 1200)
      or ("viaProxy || token" in html and "return await connect()" in html))
check("ghConnected flag is tracked and set on a successful connect",
      "let ghConnected = false" in html and "ghConnected = true" in html)

# Lock and Disconnect behaviour unchanged in spirit.
check("Lock still only clears the saved password",
      'session.set("scout-dash-pw", "")' in segment("function lockApp", '$("lock")'))
check("Disconnect still hides the controls and shows the connect form",
      bool(clear_lines) and '$("ctl").hidden = true' in clear_lines[0] and '$("ctl-auth").hidden = false' in clear_lines[0])

# (g) Version bump.
check("(g) VERSION is 1.9.1", (ROOT / "VERSION").read_text().strip() == "1.9.1")
check("(g) APP_VERSION is 1.9.1", 'const APP_VERSION = "1.9.1";' in html)
check("(g) CHANGELOG has a 1.9.1 entry", "## 1.9.1" in (ROOT / "CHANGELOG.md").read_text())

print("FAILURES:", fails if fails else "none")
raise SystemExit(1 if fails else 0)
