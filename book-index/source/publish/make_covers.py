import re, io, sys
from pypdf import PdfReader, PdfWriter, Transformation
from pypdf.generic import NameObject, DecodedStreamObject, RectangleObject, DictionaryObject
from PIL import Image

ORIG = "/root/.claude/uploads/c1f0c3d7-2a19-50f2-a1fb-257ac59775fb/9de5d902-Full_book_cover.pdf"
OLD_SPINE = 105.552; BLEED = 9.0; PANEL = 432.0
CX = 441 + OLD_SPINE/2                      # split line in the middle of the spine
BG = "0.691 0.667 0.687 0.811"              # back/spine background colour (from the file)

# ---- barcode page with unused non-embedded fonts removed
import os
BCFILE=os.environ.get("BCFILE","build/barcode.pdf"); BCX=os.environ.get("BCX"); BCY=os.environ.get("BCY")
bc = PdfReader(BCFILE).pages[0]
bcd = bc.get_contents().get_data().decode('latin1')
fonts = bc['/Resources']['/Font']
for k in list(fonts.keys()):
    if (k + ' ') not in bcd and (k + '\n') not in bcd:
        del fonts[k]

def widths(font):
    f = font.get_object(); fc = int(f['/FirstChar']); w = [float(x) for x in f['/Widths']]
    return lambda s, size: sum(w[ord(ch) - fc] for ch in s) * size / 1000

def base_page():
    w = PdfWriter(clone_from=PdfReader(ORIG)); pg = w.pages[0]
    d = pg.get_contents().get_data().decode('latin1')
    # 1. remove the two leftover layout guide frames (black overprint strokes)
    for g in ["9.5 9.5 968.552 647 re\nS", "441.5 0.5 104.552 665 re\nS"]:
        assert d.count(g) == 1, g; d = d.replace(g, "")
    # 2. remove QR + web address from their old place (redrawn below)
    qr = "q\n33.9335984 0 0 33.9335984 203.6612244 57.4151031 cm\n/Im1 Do\nQ"
    assert d.count(qr) == 1; d = d.replace(qr, "")
    i = d.index("/P <</Lang (en-US)/MCID 37 >>BDC"); j = d.index("EMC", i) + 3
    d = d[:i] + d[j:]
    # 3. new bottom layout: QR + two-line web address on the left, barcode box on the right
    tw = widths(pg['/Resources']['/Font']['/TT3'])
    l1, l2 = "PASSIONTOURISMECONOMY.COM", "PASSION-TOURISM.COM"
    cx = 158.0
    add = (f"\nq\n33.9336 0 0 33.9336 {cx-16.9668:.4f} 56.0 cm\n/Im1 Do\nQ\n"
           f"BT\n/CS0 cs 0 0 0 0 scn\n/TT3 1 Tf\n10 0 0 10 {cx - tw(l1,10)/2:.4f} 40.5 Tm\n({l1})Tj\n"
           f"10 0 0 10 {cx - tw(l2,10)/2:.4f} 28.5 Tm\n({l2})Tj\nET\n")
    if os.environ.get('KDPCLEAR')=='1':
        sep='q 1 0 0 1 128.828 101.8488 cm\n0 0 m\n183.6 0 l'
        assert d.count(sep)==1; d=d.replace(sep,'q 1 0 0 1 165.2 101.8488 cm\n0 0 m\n110.8 0 l')
    d = d + add + f"q /CS0 cs {BG} scn 546.0 0 1.6 666 re f Q\n"   # hide the photo's light 1-pt left edge at the spine fold
    d = f"q /CS0 cs {BG} scn 0 0 548 666 re f Q\n" + d   # solid background under back + spine: no hairline gaps
    st = DecodedStreamObject(); st.set_data(d.encode('latin1'))
    pg[NameObject('/Contents')] = w._add_object(st.flate_encode())
    # barcode: 140 x 70 pt, 0.25 in from spine edge and bottom trim
    bw_=float(bc.mediabox.width)
    if os.environ.get('NOBARCODE')!='1':
        pg.merge_transformed_page(bc, Transformation().translate(float(BCX) if BCX else 441 - 18 - bw_, float(BCY) if BCY else BLEED + 18))
    # 4. sharper front image: resample to ~300 ppi (same picture, same colours)
    im0 = pg['/Resources']['/XObject']['/Im0'].get_object()
    pil = Image.open(io.BytesIO(im0.get_data() if False else im0._data))
    # 5. flatten the QR code's soft mask onto the background colour (no transparency left)
    im1 = pg['/Resources']['/XObject']['/Im1'].get_object()
    if '/SMask' in im1 and os.environ.get('NOQRFLAT')!='1':
        q = Image.open(io.BytesIO(im1._data)); m = Image.open(io.BytesIO(im1['/SMask'].get_object()._data)).convert('L')
        if q.mode == 'CMYK':
            bgc = tuple(int(round(float(v)*255)) for v in BG.split())
            # PIL reads Adobe CMYK JPEGs inverted; build the background the same way PIL holds q
            inv = q.info.get('adobe_transform') is not None or True
            probe = Image.new('CMYK', (1,1), bgc)
            bgimg = Image.new('CMYK', q.size, bgc)
            flat = Image.composite(q, bgimg, m.resize(q.size))
            b2 = io.BytesIO(); flat.save(b2, 'JPEG', quality=100, subsampling=0)
            im1._data = b2.getvalue()
            del im1['/SMask']
    return w, pg, pil, im0

def upscale(w, pg, pil, im0):
    if pil.mode != 'CMYK': return False
    big = pil.resize((pil.width * 3, pil.height * 3), Image.LANCZOS)
    buf = io.BytesIO(); big.save(buf, 'JPEG', quality=95, subsampling=0)
    raw = buf.getvalue()
    # Adobe CMYK JPEGs in PDF are stored inverted unless /Decode says otherwise: keep PIL's convention by adding Decode if needed
    im0._data = raw
    im0[NameObject('/Width')] = type(im0['/Width'])(big.width)
    im0[NameObject('/Height')] = type(im0['/Height'])(big.height)
    im0[NameObject('/Length')] = type(im0['/Width'])(len(raw))
    return True

def build(spine_pt, bleed_out, out):
    w, pg, pil, im0 = base_page()
    up = upscale(w, pg, pil, im0) if os.environ.get('NOUPSCALE')!='1' else False
    buf = io.BytesIO(); w.write(buf); base = buf.getvalue()
    delta = spine_pt - OLD_SPINE
    total = 987.552 + delta
    ow = PdfWriter(); new = ow.add_blank_page(width=total, height=666)
    def clipped(x0, x1, dx):
        p = PdfReader(io.BytesIO(base)).pages[0]
        c = p.get_contents().get_data()
        st = DecodedStreamObject(); st.set_data(b"q %.4f 0 %.4f 666 re W n\n" % (x0, x1 - x0) + c + b"\nQ\n")
        p[NameObject('/Contents')] = st
        new.merge_transformed_page(p, Transformation().translate(dx, 0))
    S0, S1 = 441.0, 441.0 + OLD_SPINE          # old spine edges
    if abs(delta) < 0.001 and os.environ.get('KDPCLEAR')=='1':
        dy=3.5
        p = PdfReader(io.BytesIO(base)).pages[0]
        st = DecodedStreamObject(); st.set_data(f"q /CS0 cs {BG} scn 0 0 {S0+2} 666 re f Q\n".encode())
        clipped_dy = lambda x0,x1,dx,dyy: None
        cl = lambda x0,x1,dx,dyy: None
        def clip2(x0,x1,dx,dyy):
            q = PdfReader(io.BytesIO(base)).pages[0]
            c = q.get_contents().get_data()
            s2 = DecodedStreamObject(); s2.set_data(b"q %.4f %.4f %.4f 666 re W n\n" % (x0, -dyy, x1-x0) + c + b"\nQ\n")
            q[NameObject('/Contents')] = s2
            new.merge_transformed_page(q, Transformation().translate(dx, dyy))
        clip2(S0, 987.552, 0, 0)
        clip2(0, S0, 0, dy)
        c = new.get_contents().get_data()
        st2 = DecodedStreamObject(); st2.set_data(f"q /CS0 cs {BG} scn 0 0 {S0+1} 666 re f Q\n".encode() + c)
        new[NameObject('/Contents')] = ow._add_object(st2.flate_encode())
    elif abs(delta) < 0.001:
        clipped(0, 987.552, 0)
    else:
        # spine colour across the new spine first
        clipped(0, S0, 0)                                   # back cover, unchanged
        clipped(S1, 987.552, delta)                         # front cover, moved to the new spine edge
        # spine: content centred in the new spine, clipped to it
        p = PdfReader(io.BytesIO(base)).pages[0]
        c0 = p.get_contents().get_data()
        nw = OLD_SPINE + delta
        st = DecodedStreamObject()
        st.set_data(b"q %.4f 0 %.4f 666 re W n\n" % (S0 - delta/2, nw) + c0 + b"\nQ\n")
        p[NameObject('/Contents')] = st
        fillst = f"q /CS0 cs {BG} scn {S0:.4f} 0 {nw:.4f} 666 re f Q\n".encode()
        new.merge_transformed_page(p, Transformation().translate(delta/2, 0))
        c = new.get_contents().get_data()
        st2 = DecodedStreamObject(); st2.set_data(fillst + c)
        new[NameObject('/Contents')] = ow._add_object(st2.flate_encode())
    SX=float(os.environ.get('SX','1')); SY=float(os.environ.get('SY','1'))
    if SX!=1 or SY!=1:
        new.add_transformation(Transformation().scale(SX,SY))
        W_,H_=total*SX,666*SY; bx,by=BLEED*SX,BLEED*SY
        new.mediabox=RectangleObject([bx-bleed_out,by-bleed_out,W_-bx+bleed_out,H_-by+bleed_out])
        new.cropbox=new.mediabox; new.bleedbox=new.mediabox
        new.trimbox=RectangleObject([bx,by,W_-bx,H_-by])
        ow.add_metadata({'/Title': 'The Devotion Dividend - cover'}); ow.write(out); return up, round(W_,3)
    c = BLEED - bleed_out
    new.mediabox = RectangleObject([c, c, total - c, 666 - c])
    new.cropbox = new.mediabox; new.bleedbox = new.mediabox
    new.trimbox = RectangleObject([BLEED, BLEED, total - BLEED, 666 - BLEED])
    ow.add_metadata({'/Title': 'The Devotion Dividend - cover'})
    ow.write(out); return up, round(total,3)

if __name__ == "__main__":
    print(build(float(sys.argv[2]), float(sys.argv[3]), sys.argv[1]))
