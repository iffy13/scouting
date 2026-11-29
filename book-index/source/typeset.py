import json,html,sys
exec(open('lab.py').read())
data=json.load(open('index_data.json'))
FS=float(sys.argv[1]) if len(sys.argv)>1 else 11; LD=float(sys.argv[2]) if len(sys.argv)>2 else 13; GAP=float(sys.argv[3]) if len(sys.argv)>3 else 6
lab={p['pdf']:p['L'] for p in pages}
def fmt(refs):
    pdfs=[r[0] for r in refs]; out=[];i=0
    while i<len(pdfs):
        j=i
        while j+1<len(pdfs) and pdfs[j+1]==pdfs[j]+1: j+=1
        out.append(lab[pdfs[i]] if i==j else '<span style="white-space:nowrap">'+lab[pdfs[i]]+'–'+lab[pdfs[j]]+'</span>'); i=j+1
    return ', '.join(out)
INTRO={1:"Named destinations appearing as anchor cases, mini cases, or substantive references. Destinations mentioned briefly in passing or in list form only are excluded.",
2:"Every passion category covered as an anchor or mini case. Sub-entries list specific destinations and their chapter references.",
3:"Every named framework introduced or substantially applied. Chapter of introduction listed first. Cross-references show chapters where the framework is applied or cited.",
4:"Terms and concepts recurring across multiple chapters. Entries limited to concepts with substantive treatment across two or more chapters."}
e=html.escape
H=['<div class="title">Index</div><div class="subt">The Devotion Dividend · The Passion-Tourism Economy, Book 1</div>']
secs={}
for d in data: secs.setdefault((d['so'],d['sec']),[]).append(d)
def key(n):
    import unicodedata
    return unicodedata.normalize('NFKD',n).encode('ascii','ignore').decode().lower()
def letter(n):
    c=key(n)[0].upper(); return c if c.isalpha() else '#'
for (so,sec),items in sorted(secs.items()):
    H.append(f'<h2>{e(sec)}</h2><p class="intro">{e(INTRO[so])}</p>')
    cur=None
    for d in sorted(items,key=lambda x:key(x['name'])):
        L=letter(d['name'])
        if L!=cur:
            cur=L; H.append(f'<h3>{"Numerals" if L=="#" else L}</h3>')
        blk=[f'<p class="m">{e(d["name"])}{", "+fmt(d["refs"]) if d["refs"] else ""}</p>']
        if d['see']: blk.append(f'<p class="see">see also: {e(d["see"])}</p>')
        for s in d['subs']: blk.append(f'<p class="s">– {e(s["name"])}, {fmt(s["refs"])}</p>')
        H.append('<div class="ent">'+''.join(blk)+'</div>')
css=f'''@page{{size:432pt 648pt;margin:46pt 42pt 62pt 42pt}}
body{{margin:0;font-family:"P052",serif;font-size:{FS}pt;line-height:{LD}pt;color:#111}}
.title{{font:bold 24pt "Nimbus Sans",Arial,sans-serif;text-align:center;margin:0 0 4pt}}
.subt{{font-style:italic;color:#777;text-align:center;margin-bottom:12pt}}
h2{{font:bold 14pt "Nimbus Sans",Arial,sans-serif;margin:14pt 0 4pt;break-after:avoid}}
.intro{{font-style:italic;color:#888;text-align:justify;margin:0 0 6pt}}
h3{{font:bold 13pt "Nimbus Sans",Arial,sans-serif;margin:{GAP+4}pt 0 2pt;break-after:avoid}}
.ent{{margin-top:{GAP}pt}} p{{margin:0;text-align:justify}}
.m{{padding-left:10pt;text-indent:-10pt;break-after:avoid}}
.s{{padding-left:20pt;text-indent:-10pt;margin-top:{GAP*0.6}pt}}
.see{{padding-left:0}}'''
open('index_pages.html','w').write(f'<!doctype html><html><head><meta charset="utf-8"><style>{css}</style></head><body>{"".join(H)}</body></html>')
