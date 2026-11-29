import json, zipfile, unicodedata
from xml.sax.saxutils import escape as X
exec(open('lab.py').read())
data=json.load(open('index_data.json'))
lab={p['pdf']:p['L'] for p in pages}
def fmt(refs):
    pdfs=[r[0] for r in refs]; out=[];i=0
    while i<len(pdfs):
        j=i
        while j+1<len(pdfs) and pdfs[j+1]==pdfs[j]+1: j+=1
        out.append(lab[pdfs[i]] if i==j else lab[pdfs[i]]+'–'+lab[pdfs[j]]); i=j+1
    return ', '.join(out)
INTRO={1:"Named destinations appearing as anchor cases, mini cases, or substantive references. Destinations mentioned briefly in passing or in list form only are excluded.",
2:"Every passion category covered as an anchor or mini case. Sub-entries list specific destinations and their chapter references.",
3:"Every named framework introduced or substantially applied. Chapter of introduction listed first. Cross-references show chapters where the framework is applied or cited.",
4:"Terms and concepts recurring across multiple chapters. Entries limited to concepts with substantive treatment across two or more chapters."}
key=lambda n: unicodedata.normalize('NFKD',n).encode('ascii','ignore').decode().lower()
paras=[('Index Title','Index'),('Index Subtitle','The Devotion Dividend · The Passion-Tourism Economy, Book 1')]
secs={}
for d in data: secs.setdefault((d['so'],d['sec']),[]).append(d)
for (so,sec),items in sorted(secs.items()):
    paras+= [('Index Section',sec),('Index Section Intro',INTRO[so])]
    cur=None
    for d in sorted(items,key=lambda x:key(x['name'])):
        L=key(d['name'])[0].upper()
        if not L.isalpha(): L='Numerals'
        if L!=cur: cur=L; paras.append(('Index Letter',L))
        paras.append(('Index Level 1', d['name']+(', '+fmt(d['refs']) if d['refs'] else '')))
        if d['see']: paras.append(('Index See Also','see also: '+d['see']))
        for s in d['subs']: paras.append(('Index Level 2','– '+s['name']+', '+fmt(s['refs'])))
NP=22; W,H=432,648; ML,MR,MT,MB=42,42,46,62
NS='xmlns:idPkg="http://ns.adobe.com/AdobeInDesign/idml/1.0/packaging" DOMVersion="18.0"'
HDR='<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
def pstyle(name,font,fstyle,size,lead,just='LeftJustified',li=0,fi=0,sb=0,sa=0,color='Color/Black',kwn=0,extra=''):
    return (f'<ParagraphStyle Self="ParagraphStyle/{name}" Name="{name}" PointSize="{size}" FontStyle="{fstyle}" Justification="{just}" '
            f'LeftIndent="{li}" FirstLineIndent="{fi}" SpaceBefore="{sb}" SpaceAfter="{sa}" FillColor="{color}" KeepWithNext="{kwn}" Hyphenation="false" {extra}>'
            f'<Properties><BasedOn type="string">$ID/[No paragraph style]</BasedOn><Leading type="unit">{lead}</Leading>'
            f'<AppliedFont type="string">{font}</AppliedFont></Properties></ParagraphStyle>')
styles=HDR+f'''<idPkg:Styles {NS}>
<RootCharacterStyleGroup Self="u_rcs"><CharacterStyle Self="CharacterStyle/$ID/[No character style]" Name="$ID/[No character style]"/></RootCharacterStyleGroup>
<RootParagraphStyleGroup Self="u_rps">
<ParagraphStyle Self="ParagraphStyle/$ID/[No paragraph style]" Name="$ID/[No paragraph style]"/>
<ParagraphStyle Self="ParagraphStyle/$ID/NormalParagraphStyle" Name="$ID/NormalParagraphStyle"><Properties><BasedOn type="string">$ID/[No paragraph style]</BasedOn></Properties></ParagraphStyle>
{pstyle('Index Title','Arial','Bold',24,28,'CenterAlign',sa=2)}
{pstyle('Index Subtitle','Palatino Linotype','Italic',11,13,'CenterAlign',sa=12,color='Color/Grey')}
{pstyle('Index Section','Arial','Bold',14,17,sb=14,sa=4,kwn=2)}
{pstyle('Index Section Intro','Palatino Linotype','Italic',11,13,'LeftJustified',sa=6,color='Color/Grey')}
{pstyle('Index Letter','Arial','Bold',13,16,sb=10,sa=2,kwn=1)}
{pstyle('Index Level 1','Palatino Linotype','Regular',11,13,'LeftJustified',li=10,fi=-10,sb=6,kwn=1)}
{pstyle('Index Level 2','Palatino Linotype','Regular',11,13,'LeftJustified',li=20,fi=-10,sb=3.6)}
{pstyle('Index See Also','Palatino Linotype','Regular',11,13,'LeftJustified')}
{pstyle('Folio','Palatino Linotype','Regular',10,12,'CenterAlign')}
</RootParagraphStyleGroup>
<RootCellStyleGroup Self="u_rcell"><CellStyle Self="CellStyle/$ID/[None]" Name="$ID/[None]"/></RootCellStyleGroup>
<RootTableStyleGroup Self="u_rtab"><TableStyle Self="TableStyle/$ID/[No table style]" Name="$ID/[No table style]"/><TableStyle Self="TableStyle/$ID/[Basic Table]" Name="$ID/[Basic Table]"/></RootTableStyleGroup>
<RootObjectStyleGroup Self="u_robj">
<ObjectStyle Self="ObjectStyle/$ID/[None]" Name="$ID/[None]"/>
<ObjectStyle Self="ObjectStyle/$ID/[Normal Graphics Frame]" Name="$ID/[Normal Graphics Frame]"/>
<ObjectStyle Self="ObjectStyle/$ID/[Normal Text Frame]" Name="$ID/[Normal Text Frame]" FillColor="Swatch/None" StrokeColor="Swatch/None"/>
<ObjectStyle Self="ObjectStyle/$ID/[Normal Grid]" Name="$ID/[Normal Grid]"/>
</RootObjectStyleGroup>
</idPkg:Styles>'''
graphic=HDR+f'''<idPkg:Graphic {NS}>
<Color Self="Color/Black" Model="Process" Space="CMYK" ColorValue="0 0 0 100" ColorOverride="Specialblack" Name="Black" ColorEditable="false" ColorRemovable="false" Visible="true" SwatchCreatorID="7937"/>
<Color Self="Color/Grey" Model="Process" Space="CMYK" ColorValue="0 0 0 55" ColorOverride="Normal" Name="Grey" ColorEditable="true" ColorRemovable="true" Visible="true"/>
<Color Self="Color/Paper" Model="Process" Space="CMYK" ColorValue="0 0 0 0" ColorOverride="Specialpaper" Name="Paper" ColorEditable="true" ColorRemovable="false" Visible="true" SwatchCreatorID="7937"/>
<Color Self="Color/Registration" Model="Registration" Space="CMYK" ColorValue="100 100 100 100" ColorOverride="Specialregistration" Name="Registration" ColorEditable="false" ColorRemovable="false" Visible="true" SwatchCreatorID="7937"/>
<Swatch Self="Swatch/None" Name="None" ColorEditable="false" ColorRemovable="false" Visible="true" SwatchCreatorID="7937"/>
<StrokeStyle Self="StrokeStyle/$ID/Solid" Name="$ID/Solid"/>
</idPkg:Graphic>'''
fonts=HDR+f'<idPkg:Fonts {NS}/>'
prefs=HDR+f'''<idPkg:Preferences {NS}>
<DocumentPreference PageHeight="{H}" PageWidth="{W}" PagesPerDocument="{NP}" FacingPages="true" DocumentBleedTopOffset="9" DocumentBleedBottomOffset="9" DocumentBleedInsideOrLeftOffset="0" DocumentBleedOutsideOrRightOffset="9" DocumentBleedUniformSize="false" StartPageNumber="576" AllowPageShuffle="true" Intent="PrintIntent"/>
<MarginPreference ColumnCount="1" ColumnGutter="12" Top="{MT}" Bottom="{MB}" Left="{ML}" Right="{MR}" ColumnDirection="Horizontal"/>
<ViewPreference HorizontalMeasurementUnits="Points" VerticalMeasurementUnits="Points"/>
<TextFramePreference TextColumnCount="1"/>
</idPkg:Preferences>'''
def rect(x0,y0,x1,y1):
    return (f'<Properties><PathGeometry><GeometryPathType PathOpen="false"><PathPointArray>'
            f'<PathPointType Anchor="{x0} {y0}" LeftDirection="{x0} {y0}" RightDirection="{x0} {y0}"/>'
            f'<PathPointType Anchor="{x0} {y1}" LeftDirection="{x0} {y1}" RightDirection="{x0} {y1}"/>'
            f'<PathPointType Anchor="{x1} {y1}" LeftDirection="{x1} {y1}" RightDirection="{x1} {y1}"/>'
            f'<PathPointType Anchor="{x1} {y0}" LeftDirection="{x1} {y0}" RightDirection="{x1} {y0}"/>'
            f'</PathPointArray></GeometryPathType></PathGeometry></Properties>')
def pagexml(pid,name,left,master=None):
    tx=-W if left else 0
    am=f' AppliedMaster="{master}"' if master else ''
    return (f'<Page Self="{pid}" Name="{name}" GeometricBounds="0 0 {H} {W}" ItemTransform="1 0 0 1 {tx} {-H/2}"{am} OverrideList="">'
            f'<MarginPreference ColumnCount="1" ColumnGutter="12" Top="{MT}" Bottom="{MB}" Left="{ML}" Right="{MR}"/></Page>')
def frame(fid,story,left,y0,y1,prev='n',nxt='n'):
    x0=(-W+ML) if left else ML; x1=(-MR) if left else (W-MR)
    return (f'<TextFrame Self="{fid}" ParentStory="{story}" PreviousTextFrame="{prev}" NextTextFrame="{nxt}" ContentType="TextType" '
            f'ItemLayer="u_layer" AppliedObjectStyle="ObjectStyle/$ID/[Normal Text Frame]" ItemTransform="1 0 0 1 0 0">'
            f'{rect(x0,y0,x1,y1)}<TextFramePreference TextColumnCount="1" AutoSizingType="Off"/></TextFrame>')
master=HDR+(f'<idPkg:MasterSpread {NS}><MasterSpread Self="um" Name="A-Index" NamePrefix="A" BaseName="Index" PageCount="2" ItemTransform="1 0 0 1 0 0">'
  +pagexml('um_p1','A',True)+pagexml('um_p2','A',False)
  +frame('um_fL','u_folL',True,H/2-62+10,H/2-62+24).replace(f'{-W+ML} ',f'{-W+ML} ')
  +frame('um_fR','u_folR',False,H/2-62+10,H/2-62+24)
  +'</MasterSpread></idPkg:MasterSpread>')
spreads=[]; fids=[f'u_f{i}' for i in range(NP)]
for s in range(NP//2):
    body=''
    for k,left in ((0,True),(1,False)):
        i=2*s+k
        body+=pagexml(f'u_p{i}',str(576+i),left,'um')
        body+=frame(fids[i],'u_story',left,-H/2+MT,H/2-MB,fids[i-1] if i>0 else 'n',fids[i+1] if i<NP-1 else 'n')
    spreads.append(HDR+f'<idPkg:Spread {NS}><Spread Self="u_s{s}" PageCount="2" BindingLocation="1" ItemTransform="1 0 0 1 0 0">{body}</Spread></idPkg:Spread>')
def story(sid,plist):
    b=''.join(f'<ParagraphStyleRange AppliedParagraphStyle="ParagraphStyle/{st}"><CharacterStyleRange AppliedCharacterStyle="CharacterStyle/$ID/[No character style]">'
              f'<Content>{X(t)}</Content>{"<Br/>" if n<len(plist)-1 else ""}</CharacterStyleRange></ParagraphStyleRange>' for n,(st,t) in enumerate(plist))
    return HDR+f'<idPkg:Story {NS}><Story Self="{sid}" AppliedTOCStyle="n" TrackChanges="false" StoryTitle="$ID/" AppliedNamedGrid="n"><StoryPreference OpticalMarginAlignment="false" StoryOrientation="Horizontal" StoryDirection="LeftToRightDirection"/>{b}</Story></idPkg:Story>'
folio=lambda sid: HDR+f'<idPkg:Story {NS}><Story Self="{sid}" AppliedTOCStyle="n" TrackChanges="false" StoryTitle="$ID/" AppliedNamedGrid="n"><ParagraphStyleRange AppliedParagraphStyle="ParagraphStyle/Folio"><CharacterStyleRange AppliedCharacterStyle="CharacterStyle/$ID/[No character style]"><Content><?ACE 18?></Content></CharacterStyleRange></ParagraphStyleRange></Story></idPkg:Story>'
design=HDR+'<?aid style="50" type="document" readerVersion="6.0" featureSet="257" product="18.1(8)" ?>\n'+(
 f'<Document {NS} Self="d" StoryList="u_story u_folL u_folR" Name="Devotion Dividend Index.indd" ZeroPoint="0 0" ActiveLayer="u_layer">'
 '<idPkg:Graphic src="Resources/Graphic.xml"/><idPkg:Fonts src="Resources/Fonts.xml"/><idPkg:Styles src="Resources/Styles.xml"/>'
 '<idPkg:Preferences src="Resources/Preferences.xml"/>'
 '<Layer Self="u_layer" Name="Layer 1" Visible="true" Locked="false" IgnoreWrap="false" ShowGuides="true" LockGuides="false" UI="true" Expendable="true" Printable="true"><Properties><LayerColor type="enumeration">LightBlue</LayerColor></Properties></Layer>'
 '<idPkg:MasterSpread src="MasterSpreads/MasterSpread_um.xml"/>'
 +''.join(f'<idPkg:Spread src="Spreads/Spread_u_s{s}.xml"/>' for s in range(NP//2))+
 f'<Section Self="u_sec" Length="{NP}" Name="" ContinueNumbering="false" IncludeSectionPrefix="false" Marker="" PageNumberStyle="Arabic" PageStart="u_p0" SectionPrefix="" PageNumberStart="576"/>'
 '<idPkg:Story src="Stories/Story_u_story.xml"/><idPkg:Story src="Stories/Story_u_folL.xml"/><idPkg:Story src="Stories/Story_u_folR.xml"/>'
 '</Document>')
container='<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n<container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container"><rootfiles><rootfile full-path="designmap.xml" media-type="text/xml"/></rootfiles></container>'
out='/home/user/scouting/book-index/Devotion Dividend - Index pages 576-597.idml'
with zipfile.ZipFile(out,'w') as z:
    z.writestr(zipfile.ZipInfo('mimetype'),'application/vnd.adobe.indesign-idml-package',compress_type=zipfile.ZIP_STORED)
    def w(n,s): z.writestr(n,s,compress_type=zipfile.ZIP_DEFLATED)
    w('META-INF/container.xml',container); w('designmap.xml',design)
    w('Resources/Graphic.xml',graphic); w('Resources/Fonts.xml',fonts); w('Resources/Styles.xml',styles); w('Resources/Preferences.xml',prefs)
    w('MasterSpreads/MasterSpread_um.xml',master)
    for s,x in enumerate(spreads): w(f'Spreads/Spread_u_s{s}.xml',x)
    w('Stories/Story_u_story.xml',story('u_story',paras)); w('Stories/Story_u_folL.xml',folio('u_folL')); w('Stories/Story_u_folR.xml',folio('u_folR'))
print('paragraphs',len(paras))
