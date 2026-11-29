import sys
from pypdf import PdfReader,PdfWriter
from pypdf.generic import NameObject,DictionaryObject,DecodedStreamObject,ArrayObject
IN,OUT=sys.argv[1],sys.argv[2]
w=PdfWriter(clone_from=PdfReader(IN))
ref=w.pages[26]['/Resources']
fonts=ref['/Font'].get_object()
fname=[k for k in fonts if 'PalatinoLinotype-Roman' in fonts[k].get_object()['/BaseFont'] and fonts[k].get_object()['/Subtype']=='/Type0'][0]
fontref=fonts.raw_get(fname); gsref=ref['/ExtGState'].get_object().raw_get('/GS0')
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
def so(b):
    o=DecodedStreamObject(); o.set_data(b); return w._add_object(o)
for p in range(28,49):
    pg=w.pages[p-1]; s=roman(p); x=CEN[p%2]-width(s)/2
    R=pg['/Resources'].get_object()
    if '/Font' not in R: R[NameObject('/Font')]=DictionaryObject()
    if '/ExtGState' not in R: R[NameObject('/ExtGState')]=DictionaryObject()
    R['/Font'].get_object()[NameObject('/PNUMF')]=fontref
    R['/ExtGState'].get_object()[NameObject('/PNUMGS')]=gsref
    hexs=''.join('%04X'%CID[c] for c in s)
    old=pg['/Contents']; oldl=list(old.get_object()) if isinstance(old.get_object(),ArrayObject) else [old]
    pg[NameObject('/Contents')]=ArrayObject([so(b"q\n")]+oldl+[so(b"Q\n"),so(f"q\nBT\n0 0 0 1 k\n/PNUMGS gs\n/PNUMF 1 Tf\n9 0 0 9 {x:.4f} 41.7063 Tm\n<{hexs}>Tj\nET\nQ\n".encode())])
w.write(OUT); print('done',len(w.pages))
