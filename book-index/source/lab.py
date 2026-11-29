import json,re,sys
pages=json.load(open('pages.json'))
def roman(n):
    v=[(50,'l'),(40,'xl'),(10,'x'),(9,'ix'),(5,'v'),(4,'iv'),(1,'i')];s=''
    for a,b in v:
        while n>=a: s+=b;n-=a
    return s
for p in pages:
    p['L']= str(p['pdf']-48) if p['pdf']>48 else roman(p['pdf'])
BODY=[p for p in pages if p['pdf']<=623]   # exclude index & back pages
def find(rx,flags=re.I):
    r=re.compile(rx,flags); return [p['L'] for p in BODY if r.search(p['text'])]
