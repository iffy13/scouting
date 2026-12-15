import pymupdf, re, io, os, sys, zipfile, html, datetime, uuid
from PIL import Image

SRC = sys.argv[1]; COVER = sys.argv[2]; OUT = sys.argv[3]
d = pymupdf.open(SRC)
E = html.escape

# ------------------------------------------------------------------ sections (source pages, 1-based)
def roman(s):
    v={'i':1,'v':5,'x':10,'l':50,'c':100}; t=0
    for i,c in enumerate(s): t+= -v[c] if i+1<len(s) and v[s[i+1]]>v[c] else v[c]
    return t
def P(label): return roman(label) if re.fullmatch(r'[ivxlc]+',label) else int(label)+48

S = [  # (id, title, start label, kind)
 ('title','Title Page','i','front'), ('copyright','Copyright','ii','front'),
 ('epigraph','Epigraph','vi','front'), ('praise','Advance Praise','vii','front'),
 ('dedication','Dedication','xii','front'), ('summary','Executive Summary','xiii','front'),
 ('foreword1','Foreword: At Scale, by Bruce Poon Tip','xviii','front'),
 ('foreword2','Foreword: In Depth, by Bill Bensley','xxii','front'),
 ('preface','Preface','xxvi','front'), ('introduction','Introduction','xxix','front'),
 ('methodology','Methodology Note','xliv','front'), ('disclaimer','Disclaimer','xlvii','front'),
 ('part1','Part I · The Crisis','1','part'),
 ('ch01','1. The Addiction to Numbers','3','ch'), ('ch02','2. The Hidden Economics No One Wants to Discuss','21','ch'),
 ('ch03','3. From Destination Beige to Destination Bold','41','ch'), ('ch04','4. The Source Market Trap','61','ch'),
 ('ch05','5. The Economics of Devotion','79','ch'),
 ('part2','Part II · The Community','99','part'),
 ('ch06','6. The Four Modes of Passion Travel','101','ch'), ('ch07','7. The Discovery to Advocacy Arc','131','ch'),
 ('ch08','8. The Authenticity Imperative','149','ch'), ('ch09','9. Purpose Before Passion','173','ch'),
 ('part3','Part III · The Frameworks','193','part'),
 ('ch10','10. The Transformation Pathway: The 4D Model','195','ch'), ('ch11','11. Tribes, Technology, and PassionExplorer.com','215','ch'),
 ('ch12','12. The SOAR Framework Applied','237','ch'), ('ch13','13. Passion Clusters','255','ch'),
 ('ch14','14. Building for Crisis Resilience','277','ch'),
 ('part4','Part IV · Implementation','295','part'),
 ('ch15','15. The 5Ps Implementation Framework','297','ch'), ('ch16','16. Infrastructure Designed for Devotion','321','ch'),
 ('ch17','17. The Stakeholder Coalition','347','ch'), ('ch18','18. The Ambassador Economy','371','ch'),
 ('part5','Part V · The Future','387','part'),
 ('ch19','19. Marketing to Movements','389','ch'), ('ch20','20. Conservation as Business Model','413','ch'),
 ('ch21','21. The Future Belongs to the Devoted','435','ch'),
 ('conclusion','Conclusion','456','back'), ('afterword1','Afterword: At Stake, by Alain St. Ange','463','back'),
 ('afterword2','Afterword: In Balance, by Héctor Coronel','467','back'), ('reflection','Reflection by Anna Pollock','471','back'),
 ('passionexplorer','PassionExplorer.com: A Note on Where This Book’s Argument Goes to Work','474','back'),
 ('movement','A Global Movement','476','back'), ('appendix','Appendix: Framework Reference Guide','504','back'),
 ('ppi','The Passion Purpose Index','526','back'), ('glossary','Glossary of Key Terms','529','back'),
 ('references','References','545','back'), ('resources','Digital Resources','562','back'),
 ('casestudies','Case Studies','564','back'), ('index','Index','576','index'),
 ('author','About the Author','598','back'), ('series','The Passion-Tourism Economy Series','601','back'),
]
starts=[P(s[2]) for s in S]; ends=starts[1:]+[d.page_count+1]
SEC=[dict(id=s[0],title=s[1],kind=s[3],a=a,b=b-1) for s,a,b in zip(S,starts,ends)]
page_sec={}
for s in SEC:
    for p in range(s['a'],s['b']+1): page_sec[p]=s
SKIP_PAGES={3,4,5}            # printed contents (replaced by linked nav)

# ------------------------------------------------------------------ helpers
SUP=str.maketrans('⁰¹²³⁴⁵⁶⁷⁸⁹','0123456789')
def is_header(s,pg_h):
    return s['size']<=8.6 and s['bbox'][1]<55
def is_folio(s,pg_h):
    return s['bbox'][1]>pg_h-62 and re.fullmatch(r'\s*([ivxlc]+|\d{1,3})\s*',s['text'] or '')
def fontclass(s):
    f=s['font'].split('+')[-1]
    return dict(bold=('Bold' in f), ital=('Italic' in f), arial=f.startswith('Arial'), size=round(s['size'],1), sup=bool(s['flags']&1))

images=[]; img_n=0
notes={}            # sec_id -> {num: text}
def img_file(xref, maxpx=int(os.environ.get('MAXPX','1200'))):
    global img_n
    try:
        pix=pymupdf.Pixmap(d,xref)
        if pix.n-pix.alpha>=4: pix=pymupdf.Pixmap(pymupdf.csRGB,pix)
        if pix.alpha:
            pix=pymupdf.Pixmap(pix,0)      # drop alpha
        im=Image.open(io.BytesIO(pix.tobytes('png'))).convert('RGB')
    except Exception:
        return None,0,0
    # composite soft mask on white when present
    try:
        smask=d.xref_get_key(xref,'SMask')
        if smask[0]=='xref':
            m=pymupdf.Pixmap(d,int(smask[1].split()[0]))
            mi=Image.open(io.BytesIO(m.tobytes('png'))).convert('L').resize(im.size)
            bg=Image.new('RGB',im.size,'white'); bg.paste(im,mask=mi); im=bg
    except Exception: pass
    s=min(1.0,maxpx/max(im.size))
    if s<1: im=im.resize((int(im.width*s),int(im.height*s)),Image.LANCZOS)
    img_n+=1; name=f'img{img_n:03d}.jpg'
    b=io.BytesIO(); im.save(b,'JPEG',quality=int(os.environ.get('Q','80')),optimize=True,progressive=True); images.append((name,b.getvalue()))
    return name,im.width,im.height

def render_region(page,rect,label):
    global img_n
    pix=page.get_pixmap(clip=rect,dpi=200)
    im=Image.open(io.BytesIO(pix.tobytes('png'))).convert('RGB')
    img_n+=1; name=f'img{img_n:03d}.png'
    im=im.quantize(colors=128,method=Image.Quantize.MEDIANCUT,dither=Image.Dither.NONE)
    b=io.BytesIO(); im.save(b,'PNG',optimize=True); images.append((name,b.getvalue()))
    return name,im.width,im.height

# ------------------------------------------------------------------ page -> elements
def spans_html(spans, sec_id, refs):
    out='';
    for s in spans:
        fc=fontclass(s); t=s['text']
        if not t: continue
        tt=t.translate(SUP)
        if (fc['sup'] or t!=tt) and re.fullmatch(r'\s*\d{1,3}(\s*[,–-]\s*\d{1,3})*\s*',tt):
            for n in re.findall(r'\d+',tt):
                rid=f'{sec_id}-ref{n}'
                first = rid not in refs; refs.add(rid)
                out+=f'<sup><a epub:type="noteref" href="#{sec_id}-note{n}"' + (f' id="{rid}"' if first else '') + f'>{n}</a></sup>'
            continue
        t=E(t)
        def supref(mm):
            r=''
            for n in re.findall(r'\d+',mm.group(0).translate(SUP)):
                rid=f'{sec_id}-ref{n}'; first=rid not in refs; refs.add(rid)
                r+=f'<sup><a epub:type="noteref" href="#{sec_id}-note{n}"'+(f' id="{rid}"' if first else '')+f'>{n}</a></sup>'
            return r
        t=re.sub(r'[⁰¹²³⁴⁵⁶⁷⁸⁹]+(?:[,–-][⁰¹²³⁴⁵⁶⁷⁸⁹]+)*',supref,t)
        if fc['ital'] and fc['bold']: t=f'<strong><em>{t}</em></strong>'
        elif fc['ital']: t=f'<em>{t}</em>'
        elif fc['bold'] and not fc['arial']: t=f'<strong>{t}</strong>'
        out+=t
    out=re.sub(r'</em><em>','',out); out=re.sub(r'</strong><strong>','',out)
    return out

def classify(lines):
    first=[s for l in lines for s in l['spans'] if s['text'].strip()]
    if not first: return None
    f=fontclass(first[0]); mx=max(fontclass(s)['size'] for s in first)
    txt=''.join(s['text'] for l in lines for s in l['spans']).strip()
    if f['arial'] and mx<14 and re.match(r'(\d{1,3}\.\s|[-–•]\s)',txt): return 'p'
    if f['arial'] and mx>=40: return 'chapnum'
    if f['arial'] and mx>=18: return 'h1'
    if f['arial'] and re.fullmatch(r'C\s*H\s*A\s*P\s*T\s*E\s*R',txt): return 'chaplabel'
    if f['arial'] and re.match(r'PART\s',txt): return 'h1'
    if f['arial'] and f['bold'] and mx>=12.5: return 'h2'
    if f['arial'] and (f['bold'] or mx>=11.5): return 'h3'
    if f['arial']: return 'h4'
    if mx>=40: return 'dropcap'
    if f['ital'] and all(fontclass(s)['ital'] for s in first) and len(txt)<400: return 'ital'
    if mx<=9.6: return 'small'
    if mx<=10.4: return 'box'
    return 'p'

TABLE_PAGES={76,132,173,207,297,299,318,337,363,364,388,413,553,564,566}
def page_elements(pno, sec_id, refs, in_notes):
    page=d[pno-1]; H=page.rect.height
    els=[]
    # tables drawn as vectors -> one image region
    excl=[]
    if pno in TABLE_PAGES:
        for tb in page.find_tables().tables:
            if tb.col_count<2 or tb.row_count<2: continue
            r=pymupdf.Rect(tb.bbox)
            rows=tb.extract()
            def cell(c):
                c=(c or '').replace('\u2011','-')
                c=re.sub(r'([a-z])-\n([a-z])',r'\1\2',c)
                return E(re.sub(r'\s+',' ',c).strip())
            hrow=rows[0]; rest=rows[1:]
            h='<table>'
            if any(x for x in hrow): h+='<thead><tr>'+''.join(f'<th>{cell(c)}</th>' for c in hrow)+'</tr></thead>'
            h+='<tbody>'+''.join('<tr>'+''.join(f'<td>{cell(c)}</td>' for c in row)+'</tr>' for row in rest if any(row))+'</tbody></table>'
            els.append((r.y0,'htmltable',h)); excl.append(r)
    info=page.get_image_info(xrefs=True)
    for im in info:
        r=pymupdf.Rect(im['bbox'])
        if r.width<40 or r.height<40 or not im['xref']: continue
        if any(r.intersects(x) for x in excl): continue
        name,w,h=img_file(im['xref'])
        if name: els.append((r.y0,'img',(name,w,h,r)))
    for b in page.get_text('dict')['blocks']:
        if b.get('type')!=0: continue
        lines=[]
        for l in b['lines']:
            sp=[s for s in l['spans'] if not is_header(s,H) and not is_folio(s,H)]
            if sp and ''.join(s['text'] for s in sp).strip(): lines.append(dict(l,spans=sp))
        if not lines: continue
        r=pymupdf.Rect(b['bbox'])
        lines=[l for l in lines if not any(pymupdf.Point((l['bbox'][0]+l['bbox'][2])/2,(l['bbox'][1]+l['bbox'][3])/2) in x for x in excl)]
        if not lines: continue
        groups=[]
        for l in lines:
            k=classify([l])
            if k in ('p','small','box','ital') and groups and groups[-1][0] in ('p','small','box','ital') and k!=groups[-1][0] and not (k=='ital' or groups[-1][0]=='ital'):
                k=groups[-1][0]
            if groups and groups[-1][0]==k: groups[-1][1].append(l)
            else: groups.append([k,[l]])
        for kind,lines in groups:
          if True:
            ry=lines[0]['bbox'][1]
            txt=''.join(s['text'] for l in lines for s in l['spans']).strip()
            if re.match(r'(Chapter \d+|Introduction|Preface|Conclusion)?\s*Endnotes$',txt): els.append((ry,'notesh',txt)); continue
            # join lines: remove line-end hyphenation
            parts=[]
            for l in lines:
                parts.append(spans_html(l['spans'],sec_id,refs))
            joined=''
            for i,pt in enumerate(parts):
                if i==0: joined=pt; continue
                lasttok=re.sub(r'<[^>]+>','',joined).split(' ')[-1]
                inurl=('://' in lasttok or lasttok.startswith('www.')) and not joined.endswith(' ')
                if inurl and re.match(r'[A-Za-z0-9/._%?=&#~-]',re.sub(r'<[^>]+>','',pt)) and not re.match(r'[A-Z][a-z]+ ',re.sub(r'<[^>]+>','',pt)):
                    joined+=pt
                elif re.search(r'[a-z]-$',joined) and re.match(r'[a-z]',re.sub(r'<[^>]+>','',pt)):
                    joined=joined[:-1]+pt
                elif joined.endswith((' ','—','–','/')) or pt.startswith(' '): joined+=pt
                else: joined+=' '+pt
            els.append((ry,kind,(joined.strip(),txt)))
    els.sort(key=lambda e:e[0])
    return els

# ------------------------------------------------------------------ build each section
CSS='''body{font-family:serif;line-height:1.45;margin:0 0.4em}
h1{font-family:sans-serif;font-size:1.6em;margin:1.2em 0 0.3em;text-align:center}
h2{font-family:sans-serif;font-size:1.25em;margin:1.3em 0 0.4em}
h3{font-family:sans-serif;font-size:1.05em;margin:1.1em 0 0.3em}
h4{font-family:sans-serif;font-size:0.95em;margin:1em 0 0.3em}
p{margin:0 0 0.7em;text-align:left}
p.subtitle{font-style:italic;text-align:center;margin-bottom:1.5em}
p.chaplabel{font-family:sans-serif;letter-spacing:0.3em;text-align:center;margin-top:2em;font-size:0.85em}
.box{background:#f3f1ec;padding:0.6em 0.8em;margin:0.8em 0;font-size:0.95em}
.small{font-size:0.85em}
figure{margin:1em 0;text-align:center} figure img{max-width:100%;height:auto}
figcaption{font-style:italic;font-size:0.9em;margin-top:0.3em}
ol.notes{font-size:0.85em;padding-left:1.6em} ol.notes li{margin-bottom:0.4em}
.ix1{margin:0.25em 0 0 0} .ix2{margin:0 0 0 1.5em;font-size:0.95em} .ixl{font-family:sans-serif;font-weight:bold;margin-top:1em}
nav ol{list-style:none;padding-left:1em}
table{border-collapse:collapse;width:100%;margin:1em 0;font-size:0.85em}
th,td{border:1px solid #999;padding:0.3em 0.4em;vertical-align:top;text-align:left}
th{background:#e8e6e1;font-family:sans-serif}
'''
def xhtml(title,body,cls=''):
    return f'''<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE html>
<html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops" xml:lang="en-GB" lang="en-GB">
<head><meta charset="UTF-8"/><title>{E(title)}</title><link rel="stylesheet" type="text/css" href="style.css"/></head>
<body{(' class="'+cls+'"') if cls else ''}>
{body}
</body></html>'''

files=[]
def linkurls(h):
    h=re.sub(r'(https?://)\s+',r'\1',h)
    def rep(mm):
        u=mm.group(1).rstrip('.,;)')
        tail=mm.group(1)[len(u):]
        href=re.sub(r'%(?![0-9A-Fa-f]{2})','%25',u).replace('&amp;','&').replace('&','&amp;')
        return f'<a href="{href}">{u}</a>{tail}'
    return re.sub(r'(https?://[^\s<"]+)',rep,h)
def finish_para(buf):
    return buf

for s in SEC:
    if s['kind']=='index': continue
    if s['id']=='title':
        files.append(('title','Title Page',xhtml('The Devotion Dividend','<section epub:type="titlepage" aria-label="Title page" style="text-align:center;margin-top:3em">'
          '<h1 style="font-size:2.2em;letter-spacing:0.05em">THE DEVOTION DIVIDEND</h1>'
          '<p class="subtitle" style="font-style:normal">Why Destinations Loved by Some Outperform Destinations Liked by Many</p>'
          '<p class="subtitle">Book One of the Passion-Tourism Economy series</p>'
          '<p style="text-align:center;margin-top:3em;font-family:sans-serif">Dr. Jens Thraenhart</p></section>')))
        continue
    refs=set(); body=[]; in_notes=False; notes_items=[]; pending_caption=None
    body.append(f'<section epub:type="{"chapter" if s["kind"]=="ch" else ("part" if s["kind"]=="part" else "frontmatter" if s["kind"]=="front" else "backmatter")}" aria-label="{E(s["title"])}">')
    if s['kind'] in ('front','back') and s['id'] not in ('title','copyright','epigraph','dedication'):
        pass
    titled=False; last_p=None; dropcap=''
    for pno in range(s['a'],s['b']+1):
        if pno in SKIP_PAGES: continue
        els=page_elements(pno,s['id'],refs,in_notes)
        for y,kind,val in els:
            if kind=='notesh':
                in_notes=True; body.append(f'<section epub:type="endnotes" role="doc-endnotes"><h2>{E(val)}</h2><ol class="notes">'); continue
            if in_notes and kind in ('h2','h3','h4','h1'):
                body.append('</ol></section>'); in_notes=False
            if in_notes:
                if kind in ('img','table'): continue
                h,txt=val
                m=re.match(r'\s*(\d{1,3})\.\s*(.*)',txt,re.S)
                if m:
                    n=m.group(1); content=re.sub(r'^\s*(<strong>)?\s*\d{1,3}\.\s*(</strong>)?\s*','',h)
                    back=f' <a href="#{s["id"]}-ref{n}" role="doc-backlink">↩</a>' if f'{s["id"]}-ref{n}' in refs else ''
                    body.append(f'<li id="{s["id"]}-note{n}" value="{n}"><p>{content}{back}</p></li>')
                elif body and body[-1].startswith('<li'):
                    body[-1]=body[-1].replace('</p></li>',' '+h+'</p></li>')
                continue
            if kind=='img':
                name,w,h,r=val
                body.append(('IMG',name,w,h)); continue
            if kind=='htmltable':
                body.append(val); continue
            if kind=='table':
                name,w,h,txt=val
                alt='Table. '+txt[:900]
                body.append(f'<figure><img src="images/{name}" alt="{E(alt)}"/></figure>'); continue
            h,txt=val
            if kind=='chaplabel' or (s['kind']=='part' and re.fullmatch(r'P\s*A\s*R\s*T\s*[IV\s]*',txt)): continue
            if kind=='chapnum': continue
            if kind=='dropcap': dropcap=re.sub(r'<[^>]+>','',h).strip(); continue
            if dropcap and kind in ('p','box'):
                h=dropcap+h.lstrip(); dropcap=''
            if kind=='h1':
                if not titled:
                    body.append(f'<h1>{E(s["title"])}</h1>'); titled=True
                continue
            if kind=='ital' and titled and s['kind'] in ('ch','part') and len(body)<6:
                if body and isinstance(body[-1],str) and body[-1].startswith('<p class="subtitle">'):
                    body[-1]=body[-1][:-4]+' '+h+'</p>'
                else: body.append(f'<p class="subtitle">{h}</p>')
                continue
            if kind=='ital':
                body.append(('CAP',h)); continue
            if kind in ('h2','h3','h4') and txt.strip() in ('THE DEVOTION DIVIDEND','APPENDIX'): continue
            if kind in ('h2','h3','h4'):
                body.append(f'<{kind}>{h}</{kind}>'); continue
            cls={'box':' class="box"','small':' class="small"'}.get(kind,'')
            plain=re.sub(r'<[^>]+>','',h)
            if body and isinstance(body[-1],str) and body[-1].startswith(('<p>- ','<p class="small">- ','<p>– ','<p class="small">– ')) \
               and re.match(r'[a-z(]',plain) and not re.search(r'[.!?]</p>$',body[-1]):
                body[-1]=body[-1][:-4]+' '+h+'</p>'; continue
            # merge with previous paragraph across a page break
            if body and isinstance(body[-1],str) and body[-1].startswith('<p') and not body[-1].startswith('<p class="subtitle"') \
               and re.match(r'[A-Za-z0-9(“‘]',plain) and body[-1].startswith('<p'+cls+'>') and not re.search(r'[.!?:”’)]\s*</p>$',body[-1]) and getattr(sys.modules[__name__],'_newpage',False):
                body[-1]=body[-1][:-4]+(' ' if not body[-1][:-4].endswith('-') else '')+h+'</p>'
            else:
                body.append(f'<p{cls}>{h}</p>')
            globals()['_newpage']=False
        globals()['_newpage']=True
    if in_notes: body.append('</ol></section>')
    # note numbers set as plain digits in the print text (e.g. "2026.3 Sixty")
    noteids=set(re.findall(r'<li id="'+s['id']+r'-note(\d+)"',' '.join(b for b in body if isinstance(b,str))))
    def plainref(mm):
        n=mm.group(2)
        rid=f"{s['id']}-ref{n}"
        if n not in noteids or rid in refs: return mm.group(0)
        refs.add(rid)
        return f'{mm.group(1)}<sup><a epub:type="noteref" href="#{s["id"]}-note{n}" id="{rid}">{n}</a></sup>'
    nb=[]
    for b in body:
        if isinstance(b,str) and b.startswith('<p') :
            b=re.sub(r'([A-Za-z%)”’][.,;:]?[”’]?|\d{4}[.,])(\d{1,2})(?=\s+[A-Z“‘]|</p>)',plainref,b)
        nb.append(b)
    body=nb
    body=[re.sub(r'(<li id="([\w-]+)-note(\d+)" value="\d+"><p>.*?)(</p></li>)$',lambda mm: mm.group(1)+(f' <a href="#{mm.group(2)}-ref{mm.group(3)}" role="doc-backlink">↩</a>' if f"{mm.group(2)}-ref{mm.group(3)}" in refs and 'doc-backlink' not in mm.group(1) else '')+mm.group(4),b) if isinstance(b,str) and b.startswith('<li') else b for b in body]
    body=[linkurls(b) if isinstance(b,str) and (b.startswith('<li') or b.startswith('<p')) else b for b in body]
    if s['id']=='copyright':
        body=[re.sub(r'(<p>ISBN: 979-8-9972747-0-2 \(paperback\)</p>)',r'<p>ISBN: 979-8-9972747-1-9 (ebook)</p>\n\1',b) if isinstance(b,str) else b for b in body]
        assert any('1-9 (ebook)' in b for b in body if isinstance(b,str)), 'ebook isbn not inserted'
    if not noteids:
        body=[re.sub(r'<sup><a epub:type="noteref"[^>]*>(\d+)</a></sup>',r'<sup>\1</sup>',b) if isinstance(b,str) else b for b in body]
    body=[b.replace('\u2011','-') if isinstance(b,str) else b for b in body]
    if not titled: body.insert(1,f'<h1>{E(s["title"])}</h1>')
    # images + captions -> figures (caption is the italic paragraph next to the picture)
    mb=[]
    for b in body:
        if isinstance(b,tuple) and b[0]=='CAP' and mb and isinstance(mb[-1],tuple) and mb[-1][0]=='CAP':
            mb[-1]=('CAP',mb[-1][1]+' '+b[1])
        else: mb.append(b)
    body=mb
    out=[]; i=0
    while i<len(body):
        b=body[i]
        if isinstance(b,tuple) and b[0]=='IMG':
            name,w,h=b[1],b[2],b[3]; cap=None
            small=max(w,h)<200
            if small: pass
            elif i+1<len(body) and isinstance(body[i+1],tuple) and body[i+1][0]=='CAP': cap=body[i+1][1]; i+=1
            elif out and out[-1].startswith('<p class="cap">'): cap=out.pop()[15:-4]
            alt='' if small else (re.sub(r'<[^>]+>','',cap) if cap else f'Illustration for {s["title"]}')
            out.append(f'<figure><img src="images/{name}" alt="{E(alt)}"/>' + (f'<figcaption>{cap}</figcaption>' if cap else '') + '</figure>')
        elif isinstance(b,tuple) and b[0]=='CAP':
            out.append(f'<p class="cap"><em>{b[1]}</em></p>' if not b[1].startswith('<em>') else f'<p class="cap">{b[1]}</p>')
        else: out.append(b)
        i+=1
    out=[o.replace('<p class="cap">','<p class="caption">') for o in out]
    out.append('</section>')
    files.append((s['id'],s['title'],xhtml(s['title'],'\n'.join(out))))

# ------------------------------------------------------------------ index: page numbers -> links to chapters
def short(sid,title):
    m=re.match(r'(\d+)\.',title); return f'Ch. {m.group(1)}' if m else title.split(':')[0].split(' by ')[0]
ix_lines=[]
for pno in range(P('576'),P('597')+1):
    page=d[pno-1]; H=page.rect.height; pl=[]
    for b in page.get_text('dict')['blocks']:
        for l in b.get('lines',[]):
            sp=[x for x in l['spans'] if not is_header(x,H) and not is_folio(x,H)]
            t=''.join(x['text'] for x in sp).strip()
            if t: pl.append([l['bbox'][0],t,fontclass(sp[0])])
    body_x=[x for x,t,fc in pl if not fc.get('arial') and not fc.get('ital')]
    base=min(body_x) if body_x else 0
    for x,t,fc in pl: ix_lines.append(((pno,x),t,fc))
entries=[]
start=None
for (pg,x),t,fc in ix_lines:
    cont = (start is not None and start[0]==pg and x>start[1]+4) or (entries and entries[-1][0]=='2' and re.match(r'[a-z0-9(]',t) and not fc.get('arial'))
    if t=='Index' or t.startswith('The Devotion Dividend ·'): continue
    if fc.get('arial') and len(t)<=2: entries.append(['L',t]); continue
    if fc.get('arial'): entries.append(['S',t]); continue
    if fc.get('ital') and not t.lower().startswith('see'):
        if entries and entries[-1][0]=='D': entries[-1][1]+=' '+t
        else: entries.append(['D',t])
        continue
    if entries and entries[-1][0] in ('1','2','A') and (cont or (re.search(r'[,–:;]$',entries[-1][1]) and not t.startswith(('–','-')))):
        entries[-1][1]+=('' if entries[-1][1].endswith(('–','-')) else ' ')+t; continue
    start=(pg,x)
    if t.lower().startswith('see'): entries.append(['A',t]); continue
    if t.startswith(('–','-')): entries.append(['2',t.lstrip('–- ').strip()]); continue
    entries.append(['1',t])
sec_by_page=lambda p: page_sec.get(p)
def linkify(txt):
    txt=re.sub(r'(\d)–\s+(\d)',r'\1–\2',re.sub(r'(\d)s$',r'\1',txt))
    m=re.match(r'(.*?)((?:,\s*(?:[ivxlc]+|\d{1,3})(?:–(?:[ivxlc]+|\d{1,3}))?)+)\s*$',txt)
    if not m: return E(txt)
    name=m.group(1); seen=[];
    for tok in re.findall(r'([ivxlc]+|\d{1,3})(?:–([ivxlc]+|\d{1,3}))?',m.group(2)):
        try: s_=sec_by_page(P(tok[0]))
        except Exception: s_=None
        if s_ and s_['id'] not in [x['id'] for x in seen]: seen.append(s_)
    if not seen: return E(name)
    links=', '.join(f'<a href="{x["id"]}.xhtml">{E(short(x["id"],x["title"]))}</a>' for x in seen)
    return f'{E(name)}, {links}'
ib=['<section epub:type="index" role="doc-index" aria-label="Index"><h1>Index</h1>',
    '<p class="small"><em>References point to the chapter or section where each subject is discussed.</em></p>']
for k,t in entries:
    if k=='S': ib.append(f'<h2>{E(t)}</h2>')
    elif k=='D': ib.append(f'<p class="small"><em>{E(t)}</em></p>')
    elif k=='L': ib.append(f'<p class="ixl">{E(t)}</p>')
    elif k=='1': ib.append(f'<p class="ix1">{linkify(t)}</p>')
    elif k=='2': ib.append(f'<p class="ix2">– {linkify(t)}</p>')
    elif k=='A': ib.append(f'<p class="ix2"><em>{E(t)}</em></p>')
ib.append('</section>')
idx_pos=[i for i,f in enumerate(files) if f[0]=='casestudies'][0]+1
files.insert(idx_pos,('index','Index',xhtml('Index','\n'.join(ib))))

# ------------------------------------------------------------------ cover, nav, ncx, opf
cover_xhtml=xhtml('Cover','<section epub:type="cover"><img src="images/cover.jpg" alt="Cover of The Devotion Dividend by Dr. Jens Thraenhart" style="width:100%"/></section>')
nav=['<nav epub:type="toc" id="toc" role="doc-toc"><h1>Contents</h1><ol>']
open_part=False
for fid,title,_ in files:
    if fid in ('title','copyright','epigraph'): continue
    if fid.startswith('part'):
        if open_part: nav.append('</ol></li>')
        nav.append(f'<li><a href="{fid}.xhtml">{E(title)}</a><ol>'); open_part=True
    elif fid.startswith('ch'):
        nav.append(f'<li><a href="{fid}.xhtml">{E(title)}</a></li>')
    else:
        if open_part: nav.append('</ol></li>'); open_part=False
        nav.append(f'<li><a href="{fid}.xhtml">{E(title)}</a></li>')
if open_part: nav.append('</ol></li>')
nav.append('</ol></nav>')
nav.append('<nav epub:type="landmarks" hidden=""><h2>Landmarks</h2><ol><li><a epub:type="cover" href="cover.xhtml">Cover</a></li><li><a epub:type="toc" href="nav.xhtml">Contents</a></li><li><a epub:type="bodymatter" href="part1.xhtml">Start of book</a></li><li><a epub:type="index" href="index.xhtml">Index</a></li></ol></nav>')
nav_x=xhtml('Contents','\n'.join(nav))

ISBN='9798997274719'; uid=f'urn:isbn:{ISBN}'
ncx=['<?xml version="1.0" encoding="UTF-8"?>','<ncx xmlns="http://www.daisy.org/z3986/2005/ncx/" version="2005-1">',
     f'<head><meta name="dtb:uid" content="{uid}"/></head><docTitle><text>The Devotion Dividend</text></docTitle><navMap>']
for i,(fid,title,_) in enumerate([f for f in files if f[0] not in ('title','copyright','epigraph')],1):
    ncx.append(f'<navPoint id="np{i}" playOrder="{i}"><navLabel><text>{E(title)}</text></navLabel><content src="{fid}.xhtml"/></navPoint>')
ncx.append('</navMap></ncx>')

mod=datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
manifest=['<item id="nav" href="nav.xhtml" media-type="application/xhtml+xml" properties="nav"/>',
          '<item id="ncx" href="toc.ncx" media-type="application/x-dtbncx+xml"/>',
          '<item id="css" href="style.css" media-type="text/css"/>',
          '<item id="cover" href="cover.xhtml" media-type="application/xhtml+xml"/>',
          '<item id="cover-image" href="images/cover.jpg" media-type="image/jpeg" properties="cover-image"/>']
for fid,_,_ in files: manifest.append(f'<item id="x_{fid}" href="{fid}.xhtml" media-type="application/xhtml+xml"/>')
for name,_ in images: manifest.append(f'<item id="i_{name.replace(".","_")}" href="images/{name}" media-type="{"image/png" if name.endswith(".png") else "image/jpeg"}"/>')
spine=['<itemref idref="cover" linear="yes"/>']+[f'<itemref idref="x_{fid}"/>' for fid,_,_ in files]
spine.insert(3,'<itemref idref="nav"/>')
opf=f'''<?xml version="1.0" encoding="UTF-8"?>
<package xmlns="http://www.idpf.org/2007/opf" version="3.0" unique-identifier="bookid" xml:lang="en-GB">
<metadata xmlns:dc="http://purl.org/dc/elements/1.1/">
<dc:identifier id="bookid">{uid}</dc:identifier>
<dc:title id="t1">The Devotion Dividend</dc:title>
<meta refines="#t1" property="title-type">main</meta>
<dc:title id="t2">Why Destinations Loved by Some Outperform Destinations Liked by Many</dc:title>
<meta refines="#t2" property="title-type">subtitle</meta>
<dc:creator id="a1">Dr. Jens Thraenhart</dc:creator>
<meta refines="#a1" property="role" scheme="marc:relators">aut</meta>
<meta refines="#a1" property="file-as">Thraenhart, Jens</meta>
<dc:publisher>Chameleon Strategies</dc:publisher>
<dc:language>en-GB</dc:language>
<dc:date>2026-12</dc:date>
<dc:rights>Copyright © 2026 by Dr. Jens Thraenhart. All rights reserved.</dc:rights>
<dc:subject>BUS081000 Business &amp; Economics / Industries / Hospitality, Travel &amp; Tourism</dc:subject>
<dc:subject>BUS068000 Business &amp; Economics / Development / Economic Development</dc:subject>
<dc:subject>BUS043000 Business &amp; Economics / Marketing / General</dc:subject>
<meta property="belongs-to-collection" id="c1">The Passion-Tourism Economy</meta>
<meta refines="#c1" property="collection-type">series</meta>
<meta refines="#c1" property="group-position">1</meta>
<meta property="dcterms:modified">{mod}</meta>
<meta property="schema:accessMode">textual</meta>
<meta property="schema:accessMode">visual</meta>
<meta property="schema:accessModeSufficient">textual</meta>
<meta property="schema:accessibilityFeature">alternativeText</meta>
<meta property="schema:accessibilityFeature">structuralNavigation</meta>
<meta property="schema:accessibilityFeature">tableOfContents</meta>
<meta property="schema:accessibilityFeature">readingOrder</meta>
<meta property="schema:accessibilityHazard">none</meta>
<meta property="schema:accessibilitySummary">Reflowable text with real headings, a linked table of contents, linked notes and text descriptions for images and tables.</meta>
<meta name="cover" content="cover-image"/>
</metadata>
<manifest>
{chr(10).join(manifest)}
</manifest>
<spine toc="ncx">
{chr(10).join(spine)}
</spine>
</package>'''

with zipfile.ZipFile(OUT,'w') as z:
    z.writestr(zipfile.ZipInfo('mimetype'),'application/epub+zip',compress_type=zipfile.ZIP_STORED)
    W=lambda n,s: z.writestr(n,s,compress_type=zipfile.ZIP_DEFLATED)
    W('META-INF/container.xml','<?xml version="1.0" encoding="UTF-8"?><container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container"><rootfiles><rootfile full-path="OEBPS/content.opf" media-type="application/oebps-package+xml"/></rootfiles></container>')
    W('OEBPS/content.opf',opf); W('OEBPS/nav.xhtml',nav_x); W('OEBPS/toc.ncx','\n'.join(ncx)); W('OEBPS/style.css',CSS)
    W('OEBPS/cover.xhtml',cover_xhtml); W('OEBPS/images/cover.jpg',open(COVER,'rb').read())
    for fid,_,x in files: W(f'OEBPS/{fid}.xhtml',x)
    for name,b in images: W(f'OEBPS/images/{name}',b)
print('sections',len(files),'images',len(images),'index entries',len(entries))
