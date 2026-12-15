import re, io, sys, subprocess
from pypdf import PdfReader, PdfWriter
from pypdf.generic import (NameObject, DecodedStreamObject, RectangleObject, NumberObject,
                           ArrayObject, DictionaryObject, TextStringObject, FloatObject)
from pypdf.annotations import Link
from PIL import Image

SRC, COVER, OUT = sys.argv[1], sys.argv[2], sys.argv[3]
TARGET_PPI = 150

def roman_to_int(s):
    v={'i':1,'v':5,'x':10,'l':50,'c':100}; t=0
    for i,c in enumerate(s):
        t += -v[c] if i+1<len(s) and v[s[i+1]]>v[c] else v[c]
    return t
def pdfpage(label):          # printed label -> 1-based page in the source interior
    return roman_to_int(label) if re.fullmatch(r'[ivxlc]+',label) else int(label)+48

# ---------- image resolutions per object (max over placements)
ppi={}
for line in subprocess.run(['pdfimages','-list',SRC],capture_output=True,text=True).stdout.splitlines()[2:]:
    f=line.split()
    if len(f)>13 and f[2] in ('image','smask'):
        ppi[int(f[10])]=max(ppi.get(int(f[10]),0), float(f[12]))

r = PdfReader(SRC)
w = PdfWriter(clone_from=r)

# ---------- 1. crop every page to the trim (no bleed, no marks)
for p in w.pages:
    t=RectangleObject([float(v) for v in p.trimbox])
    p.mediabox=t; p.cropbox=t; p.bleedbox=t; p.trimbox=t

# ---------- 2. reader-size images: JPEG up to 150 ppi for plain RGB/gray, lossless Flate for the rest
import zlib
done=set(); jpg=0; flate=0
def to_flate(o):
    global flate
    if o.get('/Filter') is None:
        o._data=zlib.compress(o._data,9); o[NameObject('/Filter')]=NameObject('/FlateDecode'); flate+=1
def visit(res):
    global jpg
    xo=(res.get('/XObject') or {}) if res else {}
    for k,ref in list(xo.items()):
        o=ref.get_object()
        if ref.idnum in done: continue
        done.add(ref.idnum)
        if o.get('/Subtype')=='/Form': visit(o.get('/Resources')); continue
        if o.get('/Subtype')!='/Image': continue
        if '/SMask' in o: to_flate(o['/SMask'].get_object())
        cs=o.get('/ColorSpace'); n=None
        if hasattr(cs,'get_object'): cs=cs.get_object()
        if isinstance(cs,ArrayObject) and cs[0]=='/ICCBased': n=int(cs[1].get_object()['/N'])
        elif cs=='/DeviceRGB': n=3
        elif cs=='/DeviceGray': n=1
        plain = n in (1,3) and '/Mask' not in o and int(o.get('/BitsPerComponent',8))==8
        if plain:
            W_,H_=int(o['/Width']),int(o['/Height']); mode='RGB' if n==3 else 'L'
            try:
                if o.get('/Filter') is None: img=Image.frombytes(mode,(W_,H_),o._data)
                elif o.get('/Filter')=='/DCTDecode': img=Image.open(io.BytesIO(o._data)).convert(mode)
                elif o.get('/Filter')=='/FlateDecode' and '/DecodeParms' not in o: img=Image.frombytes(mode,(W_,H_),zlib.decompress(o._data))
                else: img=None
            except Exception: img=None
            if img is None: to_flate(o); continue
            CAP=1388   # 150 ppi across a full 9.25 in page
            sc=min(1.0, CAP/max(W_,H_))
            if sc<1.0: img=img.resize((max(1,int(W_*sc)),max(1,int(H_*sc))),Image.LANCZOS)
            bb=io.BytesIO(); img.save(bb,'JPEG',quality=85,optimize=True)
            o._data=bb.getvalue(); o[NameObject('/Filter')]=NameObject('/DCTDecode')
            if '/DecodeParms' in o: del o['/DecodeParms']
            o[NameObject('/Width')]=NumberObject(img.width); o[NameObject('/Height')]=NumberObject(img.height)
            if '/SMask' in o:
                sm=o['/SMask'].get_object(); sw,sh=int(sm['/Width']),int(sm['/Height'])
                raw=zlib.decompress(sm._data) if sm.get('/Filter')=='/FlateDecode' else (sm._data if sm.get('/Filter') is None else None)
                if raw is not None and (sw,sh)!=(img.width,img.height):
                    m=Image.frombytes('L',(sw,sh),raw).resize((img.width,img.height),Image.LANCZOS)
                    sm._data=zlib.compress(m.tobytes(),9); sm[NameObject('/Filter')]=NameObject('/FlateDecode')
                    sm[NameObject('/Width')]=NumberObject(img.width); sm[NameObject('/Height')]=NumberObject(img.height)
            jpg+=1
        else:
            to_flate(o)
for p in w.pages: visit(p['/Resources'])
print('images as JPEG',jpg,'| compressed losslessly',flate)

# ---------- 3. ebook ISBN on the copyright page (page ii)
cp=w.pages[1]; d=cp.get_contents().get_data().decode('latin1')
for y_old in ('210.9559','189.9567','168.9575','147.9583'):
    y_new='%.4f'%(float(y_old)-21)
    assert d.count(' 51 %s Tm'%y_old)==1, y_old
    d=d.replace(' 51 %s Tm'%y_old,' 51 %s Tm'%y_new)
anchor='(ISBN: 979-8-9972747-0-2 \\(paperback\\) )Tj\nET\n'
assert d.count(anchor)==1
d=d.replace(anchor, anchor+'BT\n/TT0 1 Tf\n11 0 0 11 51 210.9559 Tm\n(ISBN: 979-8-9972747-1-9 \\(ebook\\) )Tj\nET\n')
st=DecodedStreamObject(); st.set_data(d.encode('latin1')); cp[NameObject('/Contents')]=w._add_object(st.flate_encode())

n_interior=len(w.pages)

# ---------- 4. web links and email links (whole words)
URL=re.compile(r'^(https?://\S+|www\.\S+|[A-Za-z0-9-]+(\.[A-Za-z0-9-]+)*\.(com|org|net|travel|app|io|gov|int|edu)(/\S*)?|[\w.+-]+@[\w-]+\.[\w.]+)$')
bbox=subprocess.run(['pdftotext','-bbox',SRC,'-'],capture_output=True,text=True).stdout
pages_bb=re.split(r'<page ',bbox)[1:]
links=0
for i,pg in enumerate(pages_bb):
    H=float(re.search(r'height="([\d.]+)"',pg).group(1))
    p=w.pages[i]; ox=0  # pdftotext coords are from the original media box origin
    for a,b,c,e,t in re.findall(r'xMin="([\d.]+)" yMin="([\d.]+)" xMax="([\d.]+)" yMax="([\d.]+)">([^<]*)<',pg):
        word=t.strip().rstrip('.,;:)').lstrip('(')
        word=word.replace('&amp;','&')
        if len(word)<6 or not URL.match(word) or word.lower().endswith(('.pdf','.jpg')) and '/' not in word: continue
        uri = ('mailto:'+word) if '@' in word else (word if word.startswith('http') else 'https://'+word)
        rect=(float(a),H-float(e),float(c),H-float(b))
        w.add_annotation(page_number=i, annotation=Link(rect=rect, url=uri)); links+=1

# ---------- 5. clickable contents (pages iii-v) and bookmarks
toc=[]
for i in (2,3,4):
    pg=pages_bb[i]; H=float(re.search(r'height="([\d.]+)"',pg).group(1))
    lines={}
    for a,b,c,e,t in re.findall(r'xMin="([\d.]+)" yMin="([\d.]+)" xMax="([\d.]+)" yMax="([\d.]+)">([^<]*)<',pg):
        key=round(float(b)/3)
        lines.setdefault(key,[]).append((float(a),float(b),float(c),float(e),t))
    for key,ws in sorted(lines.items()):
        ws.sort(); last=ws[-1][4]; m=re.fullmatch(r'\.*([ivxlc]+|\d+)',last)
        if not m: continue
        label=m.group(1)
        text=' '.join(x[4] for x in ws[:-1] if not re.fullmatch(r'\.+',x[4]))
        text=re.sub(r'\.{3,}.*$','',text).strip()
        if not text and len(ws)>0: text=re.sub(r'\.{3,}.*$','',ws[-1][4]).strip()
        if not text or re.fullmatch(r'[ivxlc]+|\d+',text) or len(text)<3 or (label.isdigit() and int(label)>600): continue
        try: target=pdfpage(label)
        except Exception: continue
        rect=(min(x[0] for x in ws), H-max(x[3] for x in ws), max(x[2] for x in ws), H-min(x[1] for x in ws))
        toc.append((text,target,i,rect))
for text,target,i,rect in toc:
    w.add_annotation(page_number=i, annotation=Link(rect=rect, target_page_index=target))   # cover inserted later shifts indexes; fixed below

# ---------- 6. covers as first and last page (from the KDP cover, trim only)
cv=PdfReader(COVER).pages[0]
def panel(x0):
    t=PdfWriter(); t.add_page(cv); q=t.pages[0]
    box=RectangleObject([x0, 9, x0+432, 657]); q.mediabox=box; q.cropbox=box; q.trimbox=box; q.bleedbox=box
    b=io.BytesIO(); t.write(b); return PdfReader(io.BytesIO(b.getvalue())).pages[0]
front=panel(float(cv.mediabox[2])-9-432); back=panel(9)
w.insert_page(front, 0); w.add_page(back)

# contents links: point at real page objects (front cover inserted, so source page p is now index p)
for p in w.pages:
    for an in (p.get('/Annots') or []):
        o=an.get_object()
        if o.get('/Subtype')=='/Link' and '/Dest' in o:
            dest=o['/Dest']; t=dest[0]
            if isinstance(t,(int,NumberObject)):
                o[NameObject('/Dest')]=ArrayObject([w.pages[int(t)+1].indirect_reference, NameObject('/Fit')])

# bookmarks
def nice(t):
    if t=='Goes to Work': return 'PassionExplorer.com: A Note on Where This Book’s Argument Goes to Work'
    m=re.match(r'PART ([IVX]+) · (.*)',t)
    if m: return 'Part %s · %s' % (m.group(1), m.group(2).title())
    return t
w.add_outline_item('Cover', 0)
parent=None
for text,target,i,rect in toc:
    idx=target
    if re.match(r'PART [IVX]+',text):
        parent=w.add_outline_item(nice(text), idx)
    elif text=='Conclusion':
        parent=w.add_outline_item('Back Matter', idx); w.add_outline_item(nice(text), idx, parent=parent)
    else:
        w.add_outline_item(nice(text), idx, parent=parent)
w.add_outline_item('Back cover', len(w.pages)-1)
w.page_mode='/UseOutlines'
w.add_metadata({'/Title':'The Devotion Dividend: Why Destinations Loved by Some Outperform Destinations Liked by Many',
                '/Author':'Dr. Jens Thraenhart','/Subject':'Digital edition. ISBN 979-8-9972747-1-9',
                '/Publisher':'Chameleon Strategies'})
w.compress_identical_objects(remove_duplicates=True, remove_unreferenced=True)
w.write(OUT)
print(f'pages {len(w.pages)} | images as JPEG {jpg} | web/email links {links} | contents links + bookmarks {len(toc)}')
