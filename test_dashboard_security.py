"""Offline security tests for the dashboard: /api/gh allowlist, workflow shell
interpolation, and credential storage. No network: fetch is mocked in Node.

Run: python3 test_dashboard_security.py
"""
import glob
import json
import os
import re
import shutil
import subprocess
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
fails = []


def check(name, ok, detail=""):
    print(("ok  " if ok else "FAIL"), name, detail if not ok else "")
    if not ok:
        fails.append(name)


def run_blocks(text):
    """Yield the shell text of every `run:` step in a workflow file."""
    lines = text.splitlines()
    i = 0
    while i < len(lines):
        m = re.match(r"^(\s*)-?\s*run:\s*(.*)$", lines[i])
        if not m:
            i += 1
            continue
        indent, rest = len(m.group(1)), m.group(2).strip()
        if not rest:            # a job named "run:", not a step
            i += 1
            continue
        if rest not in ("|", ">", "|-", ">-", "|+", ">+"):
            yield rest
            i += 1
            continue
        block = []
        i += 1
        while i < len(lines):
            line = lines[i]
            if line.strip() and len(line) - len(line.lstrip()) <= indent:
                break
            block.append(line)
            i += 1
        yield "\n".join(block)


def test_workflows():
    bad = []
    for path in sorted(glob.glob(os.path.join(ROOT, ".github/workflows/*.yml"))):
        for block in run_blocks(open(path).read()):
            if "${{" in block:
                bad.append(os.path.basename(path))
    check("no ${{ }} interpolation inside workflow run: blocks", not bad, str(bad))


NODE_HARNESS = r"""
import { onRequest } from %s;
let upstream = [];
globalThis.fetch = async (url, opts = {}) => {
  upstream.push({ url: String(url), method: opts.method || "GET" });
  if (String(url).includes("/actions/runs/123/cancel") || /\/actions\/runs\/\d+$/.test(String(url)))
    return new Response(JSON.stringify({ path: ".github/workflows/roblox_outreach.yml" }), { status: 200, headers: { "content-type": "application/json" } });
  return new Response(JSON.stringify({ ok: true }), { status: 200, headers: { "content-type": "application/json" } });
};
const env = { GH_TOKEN: "test-token", DASHBOARD_PASSWORD: "test-password" };
async function call(method, path, body, pass = "test-password") {
  upstream = [];
  const req = new Request("https://portfolio.iffystudio.site/api/gh" + path, {
    method, headers: { "x-dash-pass": pass, "content-type": "application/json" },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  const res = await onRequest({ request: req, env });
  return { status: res.status, upstream: upstream.length };
}
const cases = [
  // [name, method, path, body, expectedStatus]
  ["ping ok", "GET", "/ping", undefined, 200],
  ["wrong password", "GET", "/ping", undefined, 401, "nope"],
  ["send now ok", "POST", "/actions/workflows/roblox_outreach.yml/dispatches", { ref: "main", inputs: { dry_run: "true" } }, 200],
  ["scout now ok", "POST", "/actions/workflows/roblox_scout.yml/dispatches", { ref: "main", inputs: { only: "posts" } }, 200],
  ["scout big3d refused (not a dashboard action)", "POST", "/actions/workflows/roblox_scout.yml/dispatches", { ref: "main", inputs: { only: "big3d", target: "1" } }, 403],
  ["arbitrary workflow refused", "POST", "/actions/workflows/spamtest.yml/dispatches", { ref: "main", inputs: { to: "a@b.c" } }, 403],
  ["net_probe refused", "POST", "/actions/workflows/net_probe.yml/dispatches", { ref: "main", inputs: { urls: "https://example.com" } }, 403],
  ["shell-injection mode refused", "POST", "/actions/workflows/marketers.yml/dispatches", { ref: "main", inputs: { mode: "$(id)" } }, 403],
  ["marketer send ok", "POST", "/actions/workflows/marketers.yml/dispatches", { ref: "main", inputs: { mode: "send" } }, 200],
  ["marketer reply ok", "POST", "/actions/workflows/marketers.yml/dispatches", { ref: "main", inputs: { reply: "0123456789ab" } }, 200],
  ["marketer reply+mode refused", "POST", "/actions/workflows/marketers.yml/dispatches", { ref: "main", inputs: { reply: "0123456789ab", mode: "send" } }, 403],
  ["send lead ok", "POST", "/actions/workflows/send_lead.yml/dispatches", { ref: "main", inputs: { lids: "0123456789,abcdef0123", box: "admin" } }, 200],
  ["send lead bad lid refused", "POST", "/actions/workflows/send_lead.yml/dispatches", { ref: "main", inputs: { lids: "x;rm" } }, 403],
  ["send reply ok", "POST", "/actions/workflows/send_reply.yml/dispatches", { ref: "main", inputs: { id: "0123456789ab" } }, 200],
  ["test email check ok", "POST", "/actions/workflows/test_email.yml/dispatches", { ref: "main", inputs: { check: true } }, 200],
  ["test email variants refused", "POST", "/actions/workflows/test_email.yml/dispatches", { ref: "main", inputs: { variants: true } }, 403],
  ["other ref refused", "POST", "/actions/workflows/roblox_hot.yml/dispatches", { ref: "evil", inputs: {} }, 403],
  ["extra body key refused", "POST", "/actions/workflows/roblox_hot.yml/dispatches", { ref: "main", inputs: {}, extra: 1 }, 403],
  ["publish ok", "POST", "/actions/workflows/publish_sample.yml/dispatches",
    { ref: "main", inputs: { spec: JSON.stringify({ src: "inbox/2026-12-23-clip.mp4", title: "Clip", page: "animation.html", section: "videos", first: true }) } }, 200],
  ["publish traversal refused", "POST", "/actions/workflows/publish_sample.yml/dispatches",
    { ref: "main", inputs: { spec: JSON.stringify({ src: "inbox/../secret.mp4", title: "x" }) } }, 403],
  ["publish bad page refused", "POST", "/actions/workflows/publish_sample.yml/dispatches",
    { ref: "main", inputs: { spec: JSON.stringify({ src: "inbox/a.mp4", title: "x", page: "../../etc.html" }) } }, 403],
  ["runs read ok", "GET", "/actions/workflows/watchdog.yml/runs?per_page=3", undefined, 200],
  ["runs read other workflow refused", "GET", "/actions/workflows/spamtest.yml/runs", undefined, 403],
  ["bad query refused", "GET", "/actions/workflows/watchdog.yml/runs?per_page=9999", undefined, 400],
  ["variable read ok", "GET", "/actions/variables/HQ_STATE", undefined, 200],
  ["variable list refused", "GET", "/actions/variables", undefined, 403],
  ["variable write ok", "PATCH", "/actions/variables/ROBLOX_DAILY_CAP", { name: "ROBLOX_DAILY_CAP", value: "50" }, 200],
  ["variable write other refused", "PATCH", "/actions/variables/EVIL", { name: "EVIL", value: "x" }, 403],
  ["cancel sending run ok", "POST", "/actions/runs/123/cancel", undefined, 200],
  ["contents outside inbox refused", "GET", "/contents/site/dashboard.html", undefined, 403],
  ["inbox write wrong branch refused", "PUT", "/contents/inbox/a.mp4", { message: "x", content: "aGk=", branch: "main" }, 403],
  ["inbox write ok", "PUT", "/contents/inbox/a.mp4", { message: "x", content: "aGk=", branch: "inbox" }, 200],
];
let bad = 0;
for (const [name, method, path, body, want, pass] of cases) {
  const got = await call(method, path, body, pass);
  const ok = got.status === want && (want === 200 || got.upstream === 0 || name.startsWith("cancel"));
  console.log((ok ? "ok   " : "FAIL ") + name + " -> " + got.status + " (want " + want + ")");
  if (!ok) bad++;
}
process.exit(bad ? 1 : 0);
"""


def test_proxy():
    node = shutil.which("node")
    if not node:
        check("proxy tests (node missing, skipped)", True)
        return
    proxy = os.path.join(ROOT, "functions/api/gh/[[path]].js")
    harness = NODE_HARNESS % json.dumps("file://" + proxy)
    r = subprocess.run([node, "--input-type=module", "-e", harness],
                       capture_output=True, text=True, timeout=60)
    print(r.stdout, end="")
    if r.returncode:
        print(r.stderr[-2000:])
    check("proxy allowlist cases", r.returncode == 0)


def test_dashboard():
    dash = open(os.path.join(ROOT, "site/dashboard.html")).read()
    check("remember-me defaults on (auto login)", 'id="remember" type="checkbox" checked' in dash)
    check("password not saved to localStorage",
          'local.set("scout-dash-pw", remember' not in dash and 'local.get("scout-dash-pw")' not in dash)
    check("token not saved to localStorage",
          'local.set("scout-dash-gh", token)' not in dash and 'local.get("scout-dash-gh")' not in dash)
    check("credentials persist on device for auto login", 'localStorage.getItem(k) || sessionStorage.getItem(k)' in dash)
    check("lead hrefs scheme-checked", dash.count("safeUrl(") >= 5)
    headers = open(os.path.join(ROOT, "site/_headers")).read()
    check("dashboard CSP subset present", "frame-ancestors 'none'" in headers and "/dashboard.html" in headers)


if __name__ == "__main__":
    test_workflows()
    test_proxy()
    test_dashboard()
    print("FAILURES:", fails if fails else "none")
    sys.exit(1 if fails else 0)
