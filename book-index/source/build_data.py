import json,unicodedata,re
exec(open('match.py').read())
exec(open('overrides.py').read())
secorder={S1:1,S2:2,S3:3,S4:4}
def refs(h): return [[pdf,L,unicodedata.normalize('NFKC',a).strip()] for L,a,pdf,pos,cnt in h]
data=[{'sec':en['sec'],'so':secorder[en['sec']],'name':en['name'],'refs':refs(m),'see':en['see'],
       'subs':[{'name':n,'refs':refs(h)} for n,h in subs]} for en,m,subs in final]
P={p['L']:p for p in pages}
for d in data:
    if d['name'] in MAINSET: d['refs']=[[P[L]['pdf'],L,re.search(re.escape(a),P[L]['text'],re.I).group(0)] for L,a in MAINSET[d['name']]]
    for s in d['subs']:
        k=(d['name'],s['name'])
        if k in RENAME: s['name']=RENAME[k]; k=(d['name'],s['name'])
        if k in SET:
            s['refs']=[[P[L]['pdf'],L,re.search(re.escape(a),P[L]['text'],re.I).group(0)] for L,a in SET[k]]
        if k in DROP: s['refs']=[r for r in s['refs'] if r[1] not in DROP[k]]
        if k in REQUIRE: s['refs']=[r for r in s['refs'] if re.search(REQUIRE[k],P[r[1]]['text'])]
        if d['so']==2:
            key=[k for k in S2_NAME if s['name'].startswith(k)]
            assert len(key)==1, ('S2 rule missing/ambiguous', s['name'], key)
            before=[r[1] for r in s['refs']]
            s['refs']=[r for r in s['refs'] if re.search(S2_NAME[key[0]],P[r[1]]['text'],re.I)]
            gone=[L for L in before if L not in [r[1] for r in s['refs']]]
            if gone: print('S2 removed', d['name'][:28],'>',s['name'][:45], gone)
    d['subs']=[s for s in d['subs'] if s['refs']]
json.dump(data,open('index_data.json','w'),ensure_ascii=False,indent=0)
print('mains',len(data),'subs',sum(len(d['subs']) for d in data),'refs',sum(len(d['refs'])+sum(len(s['refs']) for s in d['subs']) for d in data))
