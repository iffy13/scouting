#!/usr/bin/env python3
"""Lead origin visibility: Muse vs Scout first on row/detail/inbox, segment secondary."""
import pathlib, re, subprocess, json, sys
html = (pathlib.Path(__file__).parent / "site/dashboard.html").read_text()
# extract origin helpers and run them in node
m = re.search(r"(const ORIGIN_MAP.*?const originChip.*?;\n)", html, re.S)
assert m, "origin helpers missing"
js = "const esc=s=>String(s);\n" + m.group(1) + """
const cases=[
 [{source:"Muse quality batch",tier:"A",batch:"2026-12-24T09:41Z"},"✦ Muse quality batch · Tier A · 2026-12-24"],
 [{source:"seed_muse",tier:"B"},"✦ Muse quality batch · Tier B"],
 [{source:"Small creator, posts often"},"Scout · YouTube daily creators"],
 [{source:"youtube_daily"},"Scout · YouTube daily creators"],
 [{source:"VTuber (web)"},"Scout · 3D web VTuber"],
 [{source:"3d_product"},"Scout · 3D web product"],
 [{source:"Steam coming-soon games"},"Scout · Steam"],
 [{source:"Hiring or request post"},"Scout · Hiring post"],
 [{source:""},"Scout · source unknown"],
 [{source:"something_new"},"Scout · something new"],
];
for(const [l,want] of cases){const got=originOf(l); if(got!==want){console.error(got,"!=",want);process.exit(1)}}
console.log("origin mapping ok");
"""
r = subprocess.run(["node","-e",js],capture_output=True,text=True)
assert r.returncode==0, r.stderr
# origin first everywhere
for needle in ['data-lq="✦ Muse quality batch">✦ Muse leads','data-lq="scout ·">Scout leads',
  '["Origin", esc(originOf(m))]','${originChip(m)} ${where}','["Origin", originOf(m)]',
  'const srcChip = originChip','${originChip(l)} ${esc(l.email)}','Found by ${esc(originOf(l))}',
  'originOf(l)]']:
    assert needle in html, needle
assert '["Source", m.source]' not in html
print("test_lead_origin: ALL PASS")
