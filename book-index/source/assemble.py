from pypdf import PdfReader,PdfWriter
from pypdf.generic import NameObject,DictionaryObject,DecodedStreamObject,ArrayObject
ORIG="/root/.claude/uploads/c1f0c3d7-2a19-50f2-a1fb-257ac59775fb/6538e2df-Full_book_tourism_indesign..pdf"
OUT="/home/user/scouting/book-index/Full book tourism - updated index.pdf"
src=PdfReader(ORIG); idx=PdfReader('index_pages.pdf'); nums=PdfReader('nums.pdf'); n=len(idx.pages); assert n<=22
w=PdfWriter()
for i in range(623): w.add_page(src.pages[i])
for i in range(n):
    pg=idx.pages[i]; pg.merge_page(nums.pages[i]); w.add_page(pg)
for k in range(22-n): w.add_blank_page(432,648)
for i in range(645,651): w.add_page(src.pages[i])
# --- roman numerals on xxviii–xlviii, copying the book's own numeral style from page xxvii
ref=w.pages[26]['/Resources']
fontref=ref['/Font'].get_object().raw_get('/C2_0'); gsref=ref['/ExtGState'].get_object().raw_get('/GS0')
f=fontref.get_object(); W=f['/DescendantFonts'][0].get_object()['/W']
wid={}; i=0
while i<len(W):
    a=int(W[i]); b=W[i+1]
    if isinstance(b,ArrayObject):
        for k,x in enumerate(b): wid[a+k]=float(x)
        i+=2
    else:
        for k in range(a,int(b)+1): wid[k]=float(W[i+2])
        i+=3
CID={'i':0x92,'v':0x9F,'x':0xA1,'l':0x95}
width=lambda s: sum(wid[CID[c]] for c in s)*9/1000
def roman(n):
    s=''
    for a,b in [(50,'l'),(40,'xl'),(10,'x'),(9,'ix'),(5,'v'),(4,'iv'),(1,'i')]:
        while n>=a: s+=b;n-=a
    return s
CEN={0:201.5632+width('xxvi')/2, 1:212.1336+width('xxvii')/2}
for p in range(28,49):
    pg=w.pages[p-1]; s=roman(p); x=CEN[p%2]-width(s)/2
    R=pg['/Resources'].get_object()
    if '/Font' not in R: R[NameObject('/Font')]=DictionaryObject()
    if '/ExtGState' not in R: R[NameObject('/ExtGState')]=DictionaryObject()
    R['/Font'].get_object()[NameObject('/PNUMF')]=fontref
    R['/ExtGState'].get_object()[NameObject('/PNUMGS')]=gsref
    hexs=''.join('%04X'%CID[c] for c in s)
    def so(b):
        o=DecodedStreamObject(); o.set_data(b); return w._add_object(o)
    old=pg['/Contents']; oldl=list(old.get_object()) if isinstance(old.get_object(),ArrayObject) else [old]
    pg[NameObject('/Contents')]=ArrayObject([so(b"q\n")]+oldl+[so(b"Q\n"),so(f"q\nBT\n0 0 0 1 k\n/PNUMGS gs\n/PNUMF 1 Tf\n9 0 0 9 {x:.4f} 41.7063 Tm\n<{hexs}>Tj\nET\nQ\n".encode())])
w.add_metadata({'/Title':'The Devotion Dividend (updated index)'})
w.write(OUT); print('pages',len(w.pages))
