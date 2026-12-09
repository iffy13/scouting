#!/usr/bin/env python3
"""Builds site/upload.html: the Upload samples card from the dashboard as its own page with its own link.

   python3 make_upload_page.py        (run again whenever the card in site/dashboard.html changes)

It reuses the dashboard's styles, card and upload code word for word, so the two never drift apart. The page asks for the GitHub key once
and keeps it in the browser; it is the same key the dashboard uses, so if the dashboard already has it the page finds it.
"""
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
SITE = os.path.join(HERE, "..", "..", "site")


def main():
    d = open(os.path.join(SITE, "dashboard.html"), encoding="utf-8").read()
    head = d[:d.index("<body>")]
    head = re.sub(r"<title>.*?</title>", "<title>Upload samples</title>", head, count=1)
    head = re.sub(r'<link rel="manifest"[^>]*>\n?', "", head)
    head = head.replace("</head>", "<script>try{var t=localStorage.getItem('scout-dash-theme');if(t)document.documentElement.dataset.theme=t}catch(e){}</script>\n</head>", 1)
    card0 = d.index('<div class="card" id="ul-card">')
    card = d[card0:d.index("\n    </section>", card0)].rstrip()
    card = card.replace("Add your GitHub key first (Controls tab). It needs <b>Contents: Read and write</b> permission.",
                        "Paste your GitHub key once. It needs <b>Contents: Read and write</b> permission for the scouting repo."
                        '<form id="ul-keyform" style="display:flex;gap:8px;margin-top:10px"><input id="ul-key" type="password" placeholder="github_pat_…" autocomplete="off" style="flex:1;min-width:0">'
                        '<button class="btn primary sm" type="submit">Save key</button></form>')
    js = d[d.index("  /* upload big samples"):d.index("  if (token) connect();")]
    page = head + f'''<body>
<div class="orbs" aria-hidden="true"><i></i><i></i><i></i></div>
<div class="wrap" style="padding-top:max(18px,env(safe-area-inset-top))">
  <div class="top" style="margin-bottom:14px"><div class="brand"><div class="logo">IS</div><div><p class="hello">Scouting HQ</p><h1>Upload samples</h1></div></div>
    <div class="top-right"><div class="seg" id="theme-seg" role="group" aria-label="Theme"><button type="button" data-t="auto" aria-pressed="true">Auto</button><button type="button" data-t="light" aria-pressed="false">Light</button><button type="button" data-t="dark" aria-pressed="false">Dark</button></div><a class="btn sm" href="dashboard.html">Dashboard</a></div></div>
  {card}
</div>
<script>
(() => {{
  const REPO = "iffy13/scouting", BRANCH = "main";
  const $ = id => document.getElementById(id);
  const esc = s => String(s ?? "").replace(/[&<>"]/g, c => ({{ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }}[c]));
  const local = {{
    get(k) {{ try {{ return localStorage.getItem(k) || ""; }} catch (e) {{ return ""; }} }},
    set(k, v) {{ try {{ v ? localStorage.setItem(k, v) : localStorage.removeItem(k); }} catch (e) {{}} }},
  }};
  let token = local.get("scout-dash-gh");
  function applyTheme(t) {{
    if (t === "auto") delete document.documentElement.dataset.theme; else document.documentElement.dataset.theme = t;
    document.querySelectorAll("#theme-seg button").forEach(b => b.setAttribute("aria-pressed", String(b.dataset.t === t)));
    const dark = t === "dark" || (t === "auto" && matchMedia("(prefers-color-scheme: dark)").matches);
    const m = document.querySelector('meta[name="theme-color"]'); if (m) m.setAttribute("content", dark ? "#07080d" : "#f4f5fb");
  }}
  applyTheme(local.get("scout-dash-theme") || "auto");
  $("theme-seg").addEventListener("click", e => {{ const b = e.target.closest("[data-t]"); if (!b) return; local.set("scout-dash-theme", b.dataset.t === "auto" ? "" : b.dataset.t); applyTheme(b.dataset.t); }});
  const kf = $("ul-keyform");
  if (kf) kf.addEventListener("submit", e => {{ e.preventDefault(); token = $("ul-key").value.trim(); if (token) {{ local.set("scout-dash-gh", token); location.reload(); }} }});
{js}  refreshWhenReady();
  function refreshWhenReady() {{ const b = $("ul-refresh"); if (b && token) b.click(); }}
}})();
</script>
</body>
</html>
'''
    open(os.path.join(SITE, "upload.html"), "w", encoding="utf-8").write(page)
    print("wrote site/upload.html", len(page) // 1024, "KB")


if __name__ == "__main__":
    main()
