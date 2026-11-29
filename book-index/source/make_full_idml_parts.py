import zipfile, urllib.parse
ns={}
src=open('make_idml.py').read().split("out='/home/user/scouting")[0]   # reuse styles, graphic, prefs, story(), folio(), paras
exec(src,ns)
g=lambda k: ns[k]
HDR,NS,W,H,ML,MR,MT,MB=g('HDR'),g('NS'),432,648,42,42,46,62
PDFNAME="The Devotion Dividend - corrected.pdf"; NPAGES=651
IDX_FIRST,IDX_LAST=624,645          # pdf page numbers that hold the live-text index
rect,frame,pagexml=g('rect'),g('frame'),g('pagexml')
prefs=g('prefs').replace('PagesPerDocument="22"',f'PagesPerDocument="{NPAGES}"').replace(' StartPageNumber="576"','')
import json
PARTS=json.load(open('/home/user/scouting/book-index/drive_parts/parts.json'))
def loc(n):
    for name,a,b in PARTS:
        if a<=n<=b: return 'file:'+urllib.parse.quote(name), n-a+1

def placed(n,left):
    x0=-W if left else 0; y0=-H/2
    uri,pn=loc(n)
    return (f'<Rectangle Self="u_r{n}" ContentType="GraphicType" ItemLayer="u_layer" AppliedObjectStyle="ObjectStyle/$ID/[None]" '
            f'StrokeWeight="0" FillColor="Swatch/None" StrokeColor="Swatch/None" ItemTransform="1 0 0 1 0 0">{rect(x0,y0,x0+W,y0+H)}'
            f'<PDF Self="u_pdf{n}" ItemTransform="1 0 0 1 {x0} {y0}"><Properties><GraphicBounds Left="0" Top="0" Right="{W}" Bottom="{H}"/></Properties>'
            f'<PDFAttribute PageNumber="{pn}" PDFCrop="CropMedia" TransparentBackground="true"/>'
            f'<Link Self="u_lk{n}" AssetURL="$ID/" AssetID="$ID/" LinkResourceURI="{uri}" LinkResourceFormat="$ID/Adobe Portable Document Format (PDF)" '
            f'StoredState="Normal" LinkClassID="35906" LinkClientID="257" LinkResourceModified="false" LinkObjectModified="false" ShowInUI="true" '
            f'CanEmbed="true" CanUnembed="true" CanPackage="true" ImportPolicy="NoAutoImport" ExportPolicy="NoAutoExport" LinkImportStamp="" LinkImportModificationTime="" LinkImportTime=""/>'
            f'</PDF></Rectangle>')
# spreads: page 1 alone on the right, then pairs
layout=[[1]]+[[a,a+1] for a in range(2,NPAGES,2)]
if layout[-1][-1]!=NPAGES: layout.append([NPAGES])
idx_pages=list(range(IDX_FIRST,IDX_LAST+1))
fid=lambda n:f'u_f{n}'
spreads=[]
for s,grp in enumerate(layout):
    body=''
    for n in grp:
        left=(n%2==0)
        if n in idx_pages:
            body+=pagexml(f'u_p{n}',str(n),left,'um')
            i=idx_pages.index(n)
            prev=fid(idx_pages[i-1]) if i>0 else 'n'; nxt=fid(idx_pages[i+1]) if i<len(idx_pages)-1 else 'n'
            body+=frame(fid(n),'u_story',left,-H/2+MT,H/2-MB,prev,nxt)
        else:
            body+=pagexml(f'u_p{n}',str(n),left,None).replace('<Page ','<Page AppliedMaster="n" ',1)
            body+=placed(n,left)
    spreads.append(HDR+f'<idPkg:Spread {NS}><Spread Self="u_s{s}" PageCount="{len(grp)}" BindingLocation="{0 if len(grp)==1 and grp[0]%2 else 1}" ItemTransform="1 0 0 1 0 0">{body}</Spread></idPkg:Spread>')
design=HDR+'<?aid style="50" type="document" readerVersion="6.0" featureSet="257" product="18.1(8)" ?>\n'+(
 f'<Document {NS} Self="d" StoryList="u_story u_folL u_folR" Name="The Devotion Dividend.indd" ZeroPoint="0 0" ActiveLayer="u_layer">'
 '<idPkg:Graphic src="Resources/Graphic.xml"/><idPkg:Fonts src="Resources/Fonts.xml"/><idPkg:Styles src="Resources/Styles.xml"/>'
 '<idPkg:Preferences src="Resources/Preferences.xml"/>'
 '<Layer Self="u_layer" Name="Layer 1" Visible="true" Locked="false" IgnoreWrap="false" ShowGuides="true" LockGuides="false" UI="true" Expendable="true" Printable="true"><Properties><LayerColor type="enumeration">LightBlue</LayerColor></Properties></Layer>'
 '<idPkg:MasterSpread src="MasterSpreads/MasterSpread_um.xml"/>'
 +''.join(f'<idPkg:Spread src="Spreads/Spread_u_s{s}.xml"/>' for s in range(len(spreads)))+
 '<Section Self="u_secA" Length="48" Name="" ContinueNumbering="false" IncludeSectionPrefix="false" Marker="" PageNumberStyle="LowerRoman" PageStart="u_p1" SectionPrefix="" PageNumberStart="1"/>'
 f'<Section Self="u_secB" Length="{NPAGES-48}" Name="" ContinueNumbering="false" IncludeSectionPrefix="false" Marker="" PageNumberStyle="Arabic" PageStart="u_p49" SectionPrefix="" PageNumberStart="1"/>'
 '<idPkg:Story src="Stories/Story_u_story.xml"/><idPkg:Story src="Stories/Story_u_folL.xml"/><idPkg:Story src="Stories/Story_u_folR.xml"/>'
 '</Document>')
out='/home/user/scouting/book-index/drive_parts/The Devotion Dividend - full book (Drive version).idml'
with zipfile.ZipFile(out,'w') as z:
    z.writestr(zipfile.ZipInfo('mimetype'),'application/vnd.adobe.indesign-idml-package',compress_type=zipfile.ZIP_STORED)
    w=lambda n,s: z.writestr(n,s,compress_type=zipfile.ZIP_DEFLATED)
    w('META-INF/container.xml',g('container')); w('designmap.xml',design)
    w('Resources/Graphic.xml',g('graphic')); w('Resources/Fonts.xml',g('fonts')); w('Resources/Styles.xml',g('styles')); w('Resources/Preferences.xml',prefs)
    w('MasterSpreads/MasterSpread_um.xml',g('master'))
    for s,x in enumerate(spreads): w(f'Spreads/Spread_u_s{s}.xml',x)
    w('Stories/Story_u_story.xml',g('story')('u_story',g('paras'))); w('Stories/Story_u_folL.xml',g('folio')('u_folL')); w('Stories/Story_u_folR.xml',g('folio')('u_folR'))
print('spreads',len(spreads),'pages',sum(len(x) for x in layout))
