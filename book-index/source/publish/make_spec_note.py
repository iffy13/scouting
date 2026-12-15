"""Builds the production spec note for 3_Source (DevotionDividend_Spec-Note_v-final.docx)."""
import sys
from docx import Document
from docx.shared import Pt
from docx.enum.text import WD_ALIGN_PARAGRAPH

OUT = sys.argv[1]
doc = Document()
st = doc.styles['Normal']; st.font.name = 'Calibri'; st.font.size = Pt(10.5)

def h(t, lvl=1): doc.add_heading(t, level=lvl)
def p(t, bold=False):
    para = doc.add_paragraph(); r = para.add_run(t); r.bold = bold; return para
def bullets(items):
    for it in items: doc.add_paragraph(it, style='List Bullet')
def table(rows, widths=None):
    t = doc.add_table(rows=len(rows), cols=len(rows[0])); t.style = 'Light Grid Accent 1'
    for i, row in enumerate(rows):
        for j, val in enumerate(row):
            c = t.cell(i, j); c.text = str(val)
            for para in c.paragraphs:
                for r in para.runs:
                    r.font.size = Pt(9.5); r.bold = (i == 0)
    doc.add_paragraph()

title = doc.add_heading('The Devotion Dividend: production note', 0)
p('Book One of The Passion-Tourism Economy · Dr. Jens Thraenhart · Chameleon Strategies')
p('File set: v-final · 15 December 2026')

h('1. Files delivered')
table([
    ['Folder', 'File', 'What it is'],
    ['1_Print', 'DevotionDividend_KDP-Interior_v-final.pdf', 'KDP paperback interior, 6.125 × 9.25 in (6 × 9 + bleed), 651 pages'],
    ['1_Print', 'DevotionDividend_KDP-Cover_v-final.pdf', 'KDP cover, 13.716 × 9.25 in, spine 1.466 in, barcode area left clear'],
    ['1_Print', 'DevotionDividend_BookVault-Interior_v-final.pdf', 'BookVault interior, 158.4 × 234.6 mm, 3 mm bleed all edges, 659 pages'],
    ['1_Print', 'DevotionDividend_BookVault-Cover_v-final.pdf', 'BookVault cover, 346.2 × 235 mm, spine 36.2 mm, barcode box left clear'],
    ['1_Print', 'DevotionDividend_IngramSpark-Cover_v-final.pdf', 'IngramSpark cover with ISBN/price barcode (USD 39.95)'],
    ['2_Digital', 'DevotionDividend_Reader-PDF_v-final.pdf', 'Full-colour reader PDF, covers first and last, links and bookmarks'],
    ['2_Digital', 'DevotionDividend_EPUB_v-final.epub', 'EPUB 3, reflowable, passes EPUBCheck 5.4.0 with 0 errors and 0 warnings'],
    ['2_Digital', 'DevotionDividend_Ebook-Cover_1600x2560_v-final.jpg', 'Ebook cover, JPEG, RGB, 1,600 × 2,560 px'],
    ['3_Source', 'DevotionDividend_Metadata_v-final.xlsx', 'Titles, ISBNs, prices, BISAC, keywords, descriptions by platform'],
    ['3_Source', 'DevotionDividend_Spec-Note_v-final.docx', 'This note'],
])

h('2. Book specifications')
table([
    ['', 'KDP', 'IngramSpark', 'BookVault'],
    ['ISBN (paperback)', '979-8-9972747-0-2', '979-8-9972747-0-2', '979-8-9972747-0-2'],
    ['Trim', '6 × 9 in', '6 × 9 in', 'US Royal 152.4 × 228.6 mm (6 × 9 in)'],
    ['Binding', 'Paperback, perfect bound', 'Paperback, perfect bound', 'Paperback, perfect bound'],
    ['Interior', 'Black & white', 'Black & white', 'Black & white'],
    ['Paper', 'White', 'White', 'White 80 gsm Bond'],
    ['Cover finish', 'Matte', 'Matte', 'Matte'],
    ['Page count', '651', '651 (Ingram bills 652, even count)', '659 (651 + 8 blank at back)'],
    ['Spine width', '1.466 in (651 × 0.002252 in)', 'About 1.468 in: confirm in Ingram\'s cover template generator for 652 pages', '36.2 mm (BookVault sizing calculator, 659 pages)'],
    ['Full cover size', '13.716 × 9.25 in', 'From Ingram template', '346.2 × 235 mm incl. 3 mm bleed'],
    ['List price', 'USD 39.95 / GBP 30.95', 'USD 39.95, no returns', 'USD 39.95 / GBP 30.95'],
])
p('Ebook ISBN: 979-8-9972747-1-9 (EPUB and reader PDF). Kindle needs no ISBN. Curios ebook price USD 24.95.')
p('EPUB file size: 15.9 MB (15,868,185 bytes). Amazon charges a delivery fee per megabyte on the 70% royalty option, '
  'so use this figure when setting the Kindle price. Amazon converts the file, so the size it reports after upload may differ slightly.')

h('3. Fonts')
table([
    ['Font', 'Used for', 'Source', 'Licence'],
    ['Palatino Linotype (Roman, Italic, Bold, Bold Italic)', 'Body text, captions, notes', 'Supplied with Microsoft Windows (Linotype design)',
     'Windows system font. Embedding permission: editable (fsType 8), which allows embedding in PDF for print and distribution.'],
    ['Arial (Regular, Bold, Italic, Bold Italic)', 'Headings, chapter openers, tables', 'Supplied with Microsoft Windows (Monotype)',
     'Windows system font. Embedding permission: editable (fsType 8), which allows embedding in PDF.'],
])
p('All fonts are fully embedded and subset in every PDF. The EPUB does not embed fonts; it uses the reader\'s own serif and sans-serif fonts, '
  'which is normal for reflowable ebooks and avoids font licensing questions for ebook distribution.')

h('4. Print interiors')
bullets([
    'KDP interior: the InDesign export itself, delivered byte for byte. No Ghostscript, no conversion, no recompression, no downsampling. Images stay as exported; fonts embedded; no crop marks.',
    'BookVault interior: built from the same file without re-encoding any image (images are identical to the KDP file). Each page is placed centred on a 158.4 × 234.6 mm page with exactly 3 mm bleed on all four edges. 64 pages were moved by at most 1.06 mm so that text stays at least 20 mm from the spine, as BookVault requires. 8 blank pages added at the end (659 pages, last page blank).',
    'IngramSpark interior: the KDP file matches Ingram\'s size, bleed and page count, but it is not labelled PDF/X. Ingram asks for PDF/X-1a or PDF/X-3, so export it from InDesign with the included script 5_ExportAllPlatforms.jsx (PDF/X-1a:2001 preset, no marks, 0.125 in bleed).',
    'Checked on the KDP file: 651 pages; inside margin at least 0.75 in on every page; all fonts embedded; chapter-opening text is real selectable text; a search for "office" finds 63 matches; the only blank pages are 510, 514 and 518, as in the approved layout.',
])

h('5. Covers')
bullets([
    'All three covers are built from the supplied cover PDF. Its images are kept byte-identical (no resampling).',
    'KDP: the 2 × 1.2 in area at the bottom right of the back cover is kept clear for Amazon\'s barcode. The website line and QR code were moved up slightly.',
    'BookVault: their barcode box is left clear (BookVault adds the barcode).',
    'IngramSpark: EAN-13 barcode for ISBN 979-8-9972747-0-2 with price add-on 53995 (USD 39.95). The barcode and QR code were scan-tested.',
    'Trim box and bleed box are set in each cover PDF. The PDF/X label still needs to be added in Acrobat Pro (Preflight > Convert to PDF/X) or by exporting from InDesign.',
    'Front cover artwork in the supplied cover PDF is about 107 ppi at print size. The original "Devotion Dividend Book Cover_Hi8K.png" will give a sharper print; once it is available, the covers and the ebook cover will be rebuilt from it.',
])

h('6. Digital files')
bullets([
    'Reader PDF: 653 pages (front cover, 651 book pages, back cover); no bleed or crop marks; full colour; images about 150 ppi; fonts embedded; searchable; 54 bookmarks; clickable contents (51 links) and 828 clickable web and email links; ebook ISBN added to the copyright page.',
    'EPUB 3: reflowable; cover image inside; real chapter and section headings; linked contents (EPUB 3 navigation plus NCX for older readers); endnote numbers link to the notes and back; images have alt text (decorative icons are marked as decorative); tables are real text tables, not pictures; web addresses are clickable; the index links each entry to the chapters instead of page numbers; ebook ISBN on the copyright page; language en-GB; accessibility metadata included.',
    'EPUB validation: EPUBCheck 5.4.0, result "No errors or warnings detected".',
])

h('7. Changes made to the approved layout')
bullets([
    'Roman numeral page numbers added to front-matter pages xxviii to xlviii.',
    'Heading spacing corrected on printed page 564.',
    'Index Section 2: each entry now names its destination, as agreed.',
    'Text changes of 15 December kept. No other text was changed.',
    'Ebook only: ebook ISBN added to the copyright page.',
])

h('8. Points to check')
bullets([
    '153 of the 184 interior images are below 300 ppi in the InDesign file (most about 112 ppi, the lowest 47 ppi). KDP and Ingram may warn about this. Only higher-resolution originals can fix it; the files were left as they are, as agreed.',
    'Print index typo: Section 2, "Textile heritage", sub-entry "Outer Hebrides, Scotland …" reads "162s". It should probably be "162". The EPUB index links to the chapter, so the typo does not show there.',
    'Some chapters (for example Chapter 21) list endnotes but cite sources in author-date form in the text, so those notes have no numbered references. This is how the print book is set; the EPUB keeps it.',
    'IngramSpark spine: please confirm the width in Ingram\'s cover template generator for 652 pages before uploading the cover.',
])

h('9. Records still to add (from InDesign)')
bullets([
    'InDesign package (File > Package): .indd, .idml, Links folder, Document fonts, package report.',
    'Cover source files and all original illustrations at full resolution.',
    'PDF export presets (.joboptions) used for the print files.',
])
doc.save(OUT)
print('saved', OUT)
