import sys, glob
from reportlab.pdfgen import canvas
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
fp=(glob.glob('/usr/share/fonts/**/DejaVuSans.ttf',recursive=True) or glob.glob('/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf'))[0]
pdfmetrics.registerFont(TTFont('BCFont',fp))
L=['0001101','0011001','0010011','0111101','0100011','0110001','0101111','0111011','0110111','0001011']
G=[''.join('1' if b=='0' else '0' for b in l)[::-1] for l in L]
R=[''.join('1' if b=='0' else '0' for b in l) for l in L]
PAR13=['LLLLLL','LLGLGG','LLGGLG','LLGGGL','LGLLGG','LGGLLG','LGGGLL','LGLGLG','LGLGGL','LGGLGL']
def ean13(code):
    d=[int(c) for c in code]; p=PAR13[d[0]]
    s='101'+''.join((L if p[i]=='L' else G)[d[i+1]] for i in range(6))+'01010'+''.join(R[x] for x in d[7:])+'101'
    return s
def ean5(code):
    d=[int(c) for c in code]; chk=(3*(d[0]+d[2]+d[4])+9*(d[1]+d[3]))%10
    PAR5=['GGLLL','GLGLL','GLLGL','GLLLG','LGGLL','LLGGL','LLLGG','LGLGL','LGLLG','LLGLG'][chk]
    parts=[(L if PAR5[i]=='L' else G)[d[i]] for i in range(5)]
    return '1011'+'01'.join(parts)
import os
code='9798997274702'; X=0.75; W,H=(140,70) if os.environ.get('ADDON','1')=='1' else (102,70)
c=canvas.Canvas(sys.argv[1],pagesize=(W,H),initialFontName='BCFont',initialFontSize=8)
c.setFillColorCMYK(0,0,0,0); c.rect(0,0,W,H,stroke=0,fill=1)
c.setFillColorCMYK(0,0,0,1)
def bars(pattern,x0,y0,h,guards=None):
    for i,b in enumerate(pattern):
        if b=='1':
            hh=h+(5 if guards and i in guards else 0)
            c.rect(x0+i*X,y0-(5 if guards and i in guards else 0),X,hh,stroke=0,fill=1)
x0=12; y0=14; p=ean13(code)
gi=set([0,1,2,45,46,47,48,49,92,93,94])
bars(p,x0,y0,40,gi)
c.setFont('BCFont',8)
c.drawCentredString(x0-6,y0-6,code[0])
for k in range(6): c.drawCentredString(x0+(3+7*k+3.5)*X,y0-6,code[1+k])
for k in range(6): c.drawCentredString(x0+(50+7*k+3.5)*X,y0-6,code[7+k])
import os
ADDON=os.environ.get('ADDON','1')=='1'
if ADDON:
    xa=x0+95*X+9*X; PRICE=os.environ.get('PRICE','90000'); pa=ean5(PRICE); bars(pa,xa,y0,34)
    for k,ch in enumerate(PRICE): c.drawCentredString(xa+(4+9*k+3.5)*X,y0+36,ch)
c.setFont('BCFont',7.2); c.drawCentredString(x0+47.5*X,y0+44,'ISBN 979-8-9972747-0-2')
c.showPage(); c.save()
