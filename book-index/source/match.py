import json,re
exec(open('lab.py').read())
exec(open('entries.py').read())
def scope(sec):
    ok=[]
    for p in pages:
        n=p['pdf']
        if 13<=n<=47 or 49<=n<=523: ok.append(p)       # xiii–xlvii, 1–475
        elif sec in (S3,S4) and 552<=n<=576: ok.append(p)  # appendix + PPI (504–528)
    return ok
WIN=450
def hits(rx,pp,rng=None):
    rxs=[rx] if isinstance(rx,str) else rx
    cs=[re.compile(r,re.I) for r in rxs]
    out=[]
    for p in pp:
        if rng and not (p['pdf']-48>=rng[0] and p['pdf']-48<=rng[1]): continue
        t=p['text']
        for m0 in cs[0].finditer(t):
            a,b=max(0,m0.start()-WIN),m0.end()+WIN
            if all(c.search(t[a:b]) for c in cs[1:]):
                out.append((p['L'],m0.group(0),p['pdf'],m0.start(),len(cs[0].findall(t)))); break
    return out
res=[]
for en in E:
    pp=scope(en['sec'])
    m=hits(en['rx'],pp)
    subs=[(sb[0],hits(sb[1],pp,sb[2] if len(sb)>2 else None)) for sb in en['subs']]
    res.append((en,m,subs))

def prune(h,cap):
    if len(h)<=cap: return h
    for th in (2,3,4,5,6):
        k=[x for x in h if x[4]>=th]
        if len(k)<=cap: return k if k else sorted(h,key=lambda x:-x[4])[:cap]
    top=sorted(k,key=lambda x:-x[4])[:cap]; return sorted(top,key=lambda x:x[2])
final=[]
for en,mm,subs in res:
    final.append((en,prune(mm,15),[(n,prune(h,10)) for n,h in subs]))
