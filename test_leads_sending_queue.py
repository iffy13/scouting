#!/usr/bin/env python3
"""Offline tests for the Leads sending-monitor batch logic in site/dashboard.html.
Extracts the pure send-batch-logic block and runs it under node. No network.
Run: python3 test_leads_sending_queue.py
"""
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
html = open(os.path.join(ROOT, "site", "dashboard.html")).read()

fails = []
def check(name, ok, detail=""):
    print(("ok  " if ok else "FAIL"), name, detail if not ok else "")
    if not ok:
        fails.append(name)

m = re.search(r"/\* send-batch-logic:start \*/(.*?)/\* send-batch-logic:end \*/", html, re.S)
check("batch logic block present", bool(m))
check("sending section in Leads page", 'id="sending-card"' in html and 'id="sending-batches"' in html)
check("max 20 rule kept", "PICKED.size >= 20" in html and "slice(0, 20)" in html)
check("dispatch contract unchanged", "send_lead.yml/dispatches" in html and "lids: lids.join" in html)
check("batch persisted", "scout-send-batches-v1" in html)
check("active batch leads excluded from waiting list", "inBatch.has(l.lid)" in html)
check("dispatch failure retry/dismiss", "data-batch-retry" in html and "data-batch-dismiss" in html)
check("queue position + ETA shown", "Queued behind" in html and "batchEta" in html and "est." in html)
check("per-lead rows with origin/mailbox", 'class="srows"' in html and "originOf" in html and "best mailbox" in html)
check("live bar animates", "batch-bar${isActive" in html and "@keyframes batchslide" in html)
check("active runs captured for queue", "activeRuns.push" in html and "runs: activeRuns" in html)
check("origin captured at send", "origin: s.source" in html)

js = (m.group(1) if m else "") + r"""
const assert = (name, cond) => { console.log((cond ? "ok   " : "FAIL ") + name); if (!cond) process.exitCode = 1; };
const mk = (state, statuses) => ({ id: "b1", at: new Date().toISOString(), box: "admin", state,
  leads: statuses.map((s, i) => ({ lid: "lid" + i, name: "Lead " + i, status: s })) });

// progress
let p = batchProgress(mk("sending", ["sent", "sent", "queued", "failed"]));
assert("progress counts", p.total === 4 && p.sent === 2 && p.failed === 1 && p.pct === 75);
assert("progress empty", batchProgress(mk("queued", [])).pct === 0);

// active lids only from active batches
let batches = [mk("sending", ["queued"]), mk("done", ["sent"]), mk("dispatch-failed", ["failed"])];
batches[1].leads[0].lid = "done1"; batches[2].leads[0].lid = "fail1";
let active = activeBatchLids(batches);
assert("active lids", active.has("lid0") && !active.has("done1") && !active.has("fail1"));

// reconcile: recent-run sent + stats status + busy
let b = mk("queued", ["queued", "queued", "queued", "queued"]);
reconcileBatch(b, { lid1: "sent", lid2: "bounced" }, { lid0: "2026-12-23T17:00:00Z" }, new Set(["lid3"]));
assert("reconcile statuses", b.leads.map(l => l.status).join() === "sent,sent,failed,sending");
assert("reconcile state sending", b.state === "sending");
reconcileBatch(b, { lid3: "replied" }, {}, new Set());
assert("reconcile all resolved -> failed", b.state === "failed" && batchProgress(b).sent === 3 && batchProgress(b).pct === 100);
let b2 = mk("sending", ["sending", "queued"]);
reconcileBatch(b2, {}, { lid0: "x", lid1: "x" }, new Set());
assert("reconcile all sent -> done", b2.state === "done" && batchProgress(b2).pct === 100);
let b3 = mk("dispatch-failed", ["failed"]);
reconcileBatch(b3, { lid0: "sent" }, { lid0: "x" }, new Set());
assert("dispatch-failed untouched by reconcile", b3.state === "dispatch-failed" && b3.leads[0].status === "failed");

// prune: old finished dropped, active + dispatch-failed kept, cap 10
let now = Date.now();
let old = mk("done", ["sent"]); old.at = new Date(now - 8 * 864e5).toISOString();
let many = Array.from({length: 12}, () => mk("sending", ["queued"]));
assert("prune old done", pruneBatches([old, mk("sending", ["queued"])], now).length === 1);
assert("prune keeps dispatch-failed", pruneBatches([mk("dispatch-failed", ["failed"])], now).length === 1);
assert("prune caps at 10", pruneBatches(many, now).length === 10);

// stuck batch fixture: 5 leads, 1h old, no live run -> stale, never 0/5 forever
let stuck = mk("sending", ["sending","queued","queued","queued","queued"]);
stuck.at = new Date(now - 3600e3).toISOString();
reconcileBatch(stuck, {}, {}, new Set(), now, new Set());
assert("stuck 1h batch -> stale", stuck.state === "stale" && stuck.leads.every(l => l.status === "unknown"));
assert("stuck timing", batchTiming(stuck, now).elapsedMin === 60);
// fresh batch not stale; busy run protects old batch
let fresh = mk("sending", ["queued","queued","queued","queued","queued"]);
reconcileBatch(fresh, {}, {}, new Set(), now, new Set());
assert("fresh batch stays active", fresh.state === "sending" || fresh.state === "queued");
let busyOld = mk("sending", ["queued"]); busyOld.at = new Date(now - 7200e3).toISOString();
reconcileBatch(busyOld, {}, {}, new Set(["lid0"]), now, new Set());
assert("busy old batch not stale", busyOld.state === "sending");
// empty-lead batch (0/0) sanitized to stale, dismissible
let empty = sanitizeBatches([mk("sending", [])], now)[0];
assert("empty batch -> stale not 0/0", empty.state === "stale" && !!empty.error);
assert("prune keeps stale for dismiss", pruneBatches([empty], now).length === 1);
// failed run lids resolve batch
let fr = mk("sending", ["sending","sending"]);
reconcileBatch(fr, {}, {}, new Set(), now, new Set(["lid0","lid1"]));
assert("failed run -> failed state", fr.state === "failed" && batchProgress(fr).pct === 100);
// eta/elapsed
let eta = mk("sending", ["sent","queued","queued"]); eta.at = new Date(now - 600e3).toISOString();
assert("eta", batchTiming(eta, now).etaMin === 8 && batchTiming(eta, now).elapsedMin === 10);
// queue position: 2 batches ahead (20+6 lids, 4 already sent), mine third
let qb = mk("queued", ["queued","queued","queued"]);
qb.leads.forEach((l, i) => l.lid = "q" + i);
let runs = [{ lids: Array.from({length: 20}, (_, i) => "a" + i) },
            { lids: Array.from({length: 6}, (_, i) => "b" + i) },
            { lids: ["q0", "q1", "q2"] }];
let sentSet = new Set(["a0", "a1", "a2", "a3"]);
let qi = batchQueueInfo(qb, runs, sentSet);
assert("queue position", qi.known && qi.position === 3 && qi.aheadBatches === 2 && qi.aheadLeads === 22);
let qe = batchEta(qb, runs, sentSet);
assert("queue eta", qe.left === 3 && qe.etaMin === Math.ceil(25 * 3.75) && qe.etaLo === 63 && qe.etaHi === 125);
assert("lead eta grows down the queue", leadEtaMin(qb, runs, sentSet, 0) === Math.ceil(23 * 3.75)
  && leadEtaMin(qb, runs, sentSet, 2) > leadEtaMin(qb, runs, sentSet, 0));
// front of queue + unknown run
assert("front of queue", batchQueueInfo(qb, [runs[2]], sentSet).aheadBatches === 0);
assert("unknown run honest", batchQueueInfo(qb, [], sentSet).known === false
  && batchEta(qb, [], sentSet).etaMin === Math.ceil(3 * 3.75));
"""
r = subprocess.run(["node", "-e", js], capture_output=True, text=True, timeout=30)
print(r.stdout, end="")
check("node batch logic", r.returncode == 0, r.stderr.strip()[:400])

# inline dashboard script parses
scripts = re.findall(r"<script>(.*?)</script>", html, re.S)
check("inline script found", bool(scripts))
if scripts:
    import tempfile
    with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False) as fh:
        fh.write(max(scripts, key=len)); tmp = fh.name
    r = subprocess.run(["node", "--check", tmp], capture_output=True, text=True, timeout=30)
    os.unlink(tmp)
    check("dashboard inline script node --check", r.returncode == 0, r.stderr.strip()[:400])

print("\n%d failure(s)" % len(fails))
sys.exit(1 if fails else 0)
