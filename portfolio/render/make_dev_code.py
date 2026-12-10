#!/usr/bin/env python3
"""Puts real code from your games on the Game dev page (site/dev.html), highlighted, with tabs and a copy button.

   python3 make_dev_code.py

Put each game's scripts in site/dev/code/<game>/ as .lua or .luau files, and (optional) a meta.json:
   {"title": "Sword duel arena", "blurb": "What it does, in one or two lines.",
    "files": {"HitServer.lua": "Server: validate a hit", "CombatClient.lua": "Client: combat wheel"}}
Files are shown in the order listed in meta.json (or by name). With no folders there, the page shows no code section at all.
The code is public and copyable, so publish the parts you are happy for buyers to read (a system or two), not a whole game.
"""
import html
import json
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
SITE = os.path.join(HERE, "..", "..", "site")
CODE = os.path.join(SITE, "dev", "code")
BEGIN, END = "<!--code:begin-->", "<!--code:end-->"

KEYWORDS = set("and break do else elseif end false for function if in local nil not or repeat return then true until while continue type export".split())
TOKEN = re.compile(r"""(?P<c>--\[(=*)\[.*?\]\2\]|--[^\n]*)|(?P<s>"(?:\\.|[^"\\\n])*"|'(?:\\.|[^'\\\n])*'|\[(=*)\[.*?\]\4\])|(?P<n>\b\d+(?:\.\d+)?\b)|(?P<w>[A-Za-z_][A-Za-z_0-9]*)""", re.S)


def highlight(src):
    out, i = [], 0
    for m in TOKEN.finditer(src):
        out.append(html.escape(src[i:m.start()]))
        t = html.escape(m.group(0))
        if m.group("c"):
            out.append(f'<span class="c">{t}</span>')
        elif m.group("s"):
            out.append(f'<span class="s">{t}</span>')
        elif m.group("n"):
            out.append(f'<span class="s">{t}</span>')
        else:
            w = m.group("w")
            if w in KEYWORDS:
                out.append(f'<span class="k">{t}</span>')
            elif re.match(r"\s*[(\"'{]", src[m.end():m.end() + 3]) and w not in KEYWORDS:
                out.append(f'<span class="f">{t}</span>')
            else:
                out.append(t)
        i = m.end()
    out.append(html.escape(src[i:]))
    return "".join(out)


def game_block(slug):
    d = os.path.join(CODE, slug)
    meta = {}
    if os.path.exists(os.path.join(d, "meta.json")):
        meta = json.load(open(os.path.join(d, "meta.json"), encoding="utf-8"))
    files = [f for f in os.listdir(d) if f.lower().endswith((".lua", ".luau"))]
    order = list(meta.get("files", {}))
    files.sort(key=lambda f: (order.index(f) if f in order else 999, f))
    if not files:
        return ""
    title = html.escape(meta.get("title") or slug.replace("-", " ").title())
    tabs, panels = [], []
    for k, f in enumerate(files):
        label = html.escape(meta.get("files", {}).get(f) or f)
        src = open(os.path.join(d, f), encoding="utf-8").read().rstrip() + "\n"
        on = " on" if k == 0 else ""
        tabs.append(f'<button type="button" class="ctab{on}" data-p="{slug}-{k}">{label}</button>')
        panels.append(f'<div class="cpanel{on}" id="{slug}-{k}"><div class="cbar"><span>{html.escape(f)} &middot; {src.count(chr(10))} lines</span>'
                      f'<button type="button" class="ccopy">Copy</button></div><pre><code>{highlight(src)}</code></pre></div>')
    blurb = f'<p class="cap">{html.escape(meta["blurb"])}</p>' if meta.get("blurb") else ""
    return f'<div class="cgame"><h3>{title}</h3>{blurb}<div class="ctabs" role="tablist">{"".join(tabs)}</div>{"".join(panels)}</div>'


SECTION = '''<section id="code" aria-labelledby="code-h">
    <p class="eyebrow">Real code</p>
    <h2 id="code-h">Code from our games</h2>
    <p class="lede">The scripts behind the clips above, as they are in the games. Read them, copy them, ask me about any line.</p>
    {blocks}
  </section>
  <script>
  document.querySelectorAll(".cgame").forEach(g => {
    g.addEventListener("click", e => {
      const t = e.target.closest(".ctab");
      if (t) { g.querySelectorAll(".ctab,.cpanel").forEach(x => x.classList.remove("on")); t.classList.add("on"); g.querySelector("#" + t.dataset.p).classList.add("on"); return; }
      const c = e.target.closest(".ccopy"); if (!c) return;
      const code = c.closest(".cpanel").querySelector("code").textContent;
      const done = () => { c.textContent = "Copied"; setTimeout(() => { c.textContent = "Copy"; }, 1500); };
      try { navigator.clipboard.writeText(code).then(done, () => { c.textContent = "Select it"; }); } catch (_) { c.textContent = "Select it"; }
    });
  });
  </script>'''

CSS = '''.cgame { margin-top: 26px; } .cgame h3 { margin: 0 0 4px; }
.ctabs { display: flex; gap: 6px; flex-wrap: wrap; margin: 12px 0; }
.ctab { border: 1px solid #262a38; background: #11131b; color: #9aa0b4; border-radius: 99px; padding: 8px 14px; font-size: 13px; font-weight: 600; touch-action: manipulation; }
.ctab.on { background: var(--gold); color: #14151c; border-color: transparent; }
.cpanel { display: none; background: #0a0b10; border: 1px solid #262a38; border-radius: 14px; overflow: hidden; } .cpanel.on { display: block; }
.cbar { display: flex; justify-content: space-between; align-items: center; padding: 8px 12px; border-bottom: 1px solid #262a38; font: 500 12px "JetBrains Mono", monospace; color: #6b7187; }
.ccopy { border: 1px solid #262a38; background: #151824; color: #cfd3e0; border-radius: 8px; padding: 6px 12px; font-size: 12px; min-height: 34px; }
.cpanel pre { margin: 0; padding: 14px 16px; overflow: auto; font: 500 13px/1.6 "JetBrains Mono", monospace; color: #cfd3e0; max-height: 560px; tab-size: 2; }
@media (max-width: 860px) { .cpanel pre { font-size: 12px; } }
.cpanel .k { color: #ff7ab6; } .cpanel .f { color: #7cc7ff; } .cpanel .s { color: #ffd21f; } .cpanel .c { color: #6b7187; }
.cgame .cap { color: #9aa0b4; margin: 0; }
'''


def main():
    blocks = ""
    if os.path.isdir(CODE):
        for slug in sorted(os.listdir(CODE)):
            if os.path.isdir(os.path.join(CODE, slug)):
                blocks += game_block(slug)
    path = os.path.join(SITE, "dev.html")
    s = open(path, encoding="utf-8").read()
    if BEGIN not in s:                                   # first run: add the markers right before "What we build"
        anchor = '<section id="build"'
        assert anchor in s, "dev.html has no #build section to place the code before"
        s = s.replace(anchor, BEGIN + END + "\n  " + anchor, 1)
    if "/* dev code */" not in s:
        s = s.replace("</style>", "/* dev code */\n" + CSS + "</style>", 1)
    i, j = s.index(BEGIN) + len(BEGIN), s.index(END)
    s = s[:i] + (SECTION.replace("{blocks}", blocks) if blocks else "") + s[j:]
    open(path, "w", encoding="utf-8").write(s)
    print(f"dev.html: code section {'with ' + str(blocks.count('class=\"cgame\"')) + ' game(s)' if blocks else 'left out (no code folders yet)'}")


if __name__ == "__main__":
    main()
