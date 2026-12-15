import re, sys
from pypdf import PdfReader, PdfWriter, Transformation
from pypdf.generic import RectangleObject
SRC, OUT = sys.argv[1], sys.argv[2]
B = 3/25.4*72; NEED = 20/25.4*72
h=open('int_bbox.html').read(); pages=re.split(r'<page ',h)[1:]
shift={}
for i,pg in enumerate(pages,1):
    xs=[(float(a),float(b)) for a,b in re.findall(r'<word xMin="([\d.]+)" yMin="[\d.]+" xMax="([\d.]+)"',pg)]
    if not xs: continue
    gap = min(a for a,b in xs) if i%2 else 441-max(b for a,b in xs)
    if gap < NEED: shift[i] = NEED - gap + 0.3   # points, a hair over 20 mm
w = PdfWriter(clone_from=PdfReader(SRC))
for i,p in enumerate(w.pages,1):
    t=[float(v) for v in p.trimbox]            # trim 432 x 648 stays where it is
    if i in shift:
        dx = shift[i] if i%2 else -shift[i]     # away from the spine
        p.add_transformation(Transformation().translate(dx,0))
        p.trimbox = RectangleObject(t)          # boxes are not moved by the shift
    box = RectangleObject([t[0]-B, t[1]-B, t[2]+B, t[3]+B])
    p.mediabox=box; p.cropbox=box; p.bleedbox=box; p.trimbox=RectangleObject(t)
# pad to one less than a multiple of 12 (BookVault prints its barcode on the last page)
n=len(w.pages); target=((n+1+11)//12)*12-1
for k in range(n+1, target+1):
    odd = (k%2==1)
    t=[0,9,432,657] if odd else [9,9,441,657]
    np_=w.add_blank_page(width=441, height=666)
    np_.trimbox=RectangleObject(t)
    box=RectangleObject([t[0]-B,t[1]-B,t[2]+B,t[3]+B]); np_.mediabox=box; np_.cropbox=box; np_.bleedbox=box
w.write(OUT)
print('shifted pages',len(shift),'max shift mm',round(max(shift.values())/72*25.4,2),'pages',n,'->',target)
