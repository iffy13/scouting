import re, sys
from pypdf import PdfReader, PdfWriter, Transformation
from pypdf.generic import RectangleObject
SRC, OUT = sys.argv[1], sys.argv[2]
mm=72/25.4; PW, PH = (152.4+6)*mm, (228.6+6)*mm; NEED = 20*mm
h=open('int_bbox.html').read(); pages=re.split(r'<page ',h)[1:]
shift={}
for i,pg in enumerate(pages,1):
    xs=[(float(a),float(b)) for a,b in re.findall(r'<word xMin="([\d.]+)" yMin="[\d.]+" xMax="([\d.]+)"',pg)]
    if not xs: continue
    gap = min(a for a,b in xs) if i%2 else 441-max(b for a,b in xs)
    if gap < NEED: shift[i] = NEED - gap + 0.3
w = PdfWriter(clone_from=PdfReader(SRC))
def boxes(p, t):
    bx=(PW-(t[2]-t[0]))/2; by=(PH-(t[3]-t[1]))/2
    box=RectangleObject([t[0]-bx, t[1]-by, t[2]+bx, t[3]+by])
    p.mediabox=box; p.cropbox=box; p.bleedbox=box; p.trimbox=RectangleObject(t)
for i,p in enumerate(w.pages,1):
    t=[float(v) for v in p.trimbox]
    if i in shift: p.add_transformation(Transformation().translate(shift[i] if i%2 else -shift[i], 0))
    boxes(p, t)
n=len(w.pages); target=((n+1+11)//12)*12-1
for k in range(n+1, target+1):
    np_=w.add_blank_page(width=441, height=666)
    boxes(np_, [0,9,432,657] if k%2 else [9,9,441,657])
w.write(OUT); print('nudged',len(shift),'pages; max',round(max(shift.values())/mm,2),'mm;',n,'->',target,'pages')
