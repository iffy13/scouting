from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment
SHORT = """Tourism boards count arrivals. The Devotion Dividend asks a different question: who loves us? Who plans their whole year around coming here? Dr. Jens Thraenhart argues that destinations loved by some outperform destinations liked by many, because devoted visitors choose on irreplaceability rather than price. They spend more, stay longer, return more often and bring others from their own community.

The book shows tourism board leaders how to find their devoted communities, compare the yield of devoted and casual visitors, and see how much of each visitor’s spending stays local. Twenty-one chapters in five parts cover the economics of devotion, the four modes of passion travel, the Discovery to Advocacy Arc, SOAR, the 4D Model, the 5Ps and the Passion Purpose Index. Forewords by Bruce Poon Tip and Bill Bensley.

Book One of The Passion-Tourism Economy series, for tourism executives, ministers and destination managers who want a defensible alternative to volume-led strategy."""
LONG = """The first question tourism boards almost never ask is: who loves us? Not who visits. Not who books the cheapest package. Who plans their whole year around coming here?

In The Devotion Dividend, Dr. Jens Thraenhart argues that destinations built around devoted communities create more lasting value than destinations that chase arrivals. Drawing on case studies from destinations around the world, he shows why arrivals are the wrong measure of success, where tourism revenue leaks away, and how places can grow value without growing volume.

The book introduces practical tools that destination leaders can apply directly:

• The Four Modes of Passion Travel: Practitioner, Witness, Pilgrim and Scholar
• The Discovery to Advocacy Arc, which turns first-time visitors into lifetime advocates
• The SOAR Framework, the 4D Model and the 5Ps Implementation Framework
• Passion Clusters, the Ambassador Economy and conservation as a business model

Written for tourism ministers, destination organisation leaders, tourism board teams and operators, it is a practitioner’s guide to moving from volume to value.

With forewords by Bruce Poon Tip, founder of G Adventures and the Planeterra Foundation, and Bill Bensley, founder of BENSLEY, and afterwords by Ambassador Alain St. Ange and Héctor Coronel.

“Getting from mass tourism to passionate tourism is not quick, and it cannot happen without political commitment at the top. Reading this book will make that a whole lot easier.” Bruce Poon Tip

Book 1 of The Passion-Tourism Economy series. Book 2, The Depth Advantage, follows in 2027."""
KW = ["passion tourism","destination marketing strategy","destination management","overtourism solutions","sustainable tourism development","special interest travel","tourism board strategy"]
BISAC = ["BUS081000  Business & Economics / Industries / Hospitality, Travel & Tourism",
         "BUS068000  Business & Economics / Development / Economic Development",
         "BUS043000  Business & Economics / Marketing / General"]
P = ["KDP paperback","IngramSpark","BookVault","Curios (direct)","EPUB stores (Apple, Kobo, Google, D2D)","Kindle ebook (KDP)"]
rows = [
 ("Title", ["The Devotion Dividend"]*6),
 ("Subtitle", ["Why Destinations Loved by Some Outperform Destinations Liked by Many"]*6),
 ("Series / number", ["The Passion-Tourism Economy, Book 1"]*6),
 ("Author", ["Dr. Jens Thraenhart"]*6),
 ("Publisher / imprint", ["Chameleon Strategies"]*6),
 ("Language", ["English (UK spelling)"]*6),
 ("ISBN", ["979-8-9972747-0-2 (choose 'Use my own ISBN')","979-8-9972747-0-2","979-8-9972747-0-2","Print: 979-8-9972747-0-2 · EPUB: 979-8-9972747-1-9","979-8-9972747-1-9","None needed"]),
 ("Format", ["Paperback 6 x 9 in, B&W interior, WHITE paper, MATTE cover, bleed: YES"]+["Paperback 6 x 9 in, perfect bound, B&W, white paper, matte laminate, no hardcover"]+["Paperback 152 x 229 mm, B&W, white paper, matte cover"]+["Print via BookVault + EPUB/PDF via BookFunnel","Reflowable EPUB 3","Reflowable EPUB (KDP converts)"]),
 ("Page count", ["651","651","659 (needs 12n − 1)  — CONFIRM, see note","as BookVault","—","—"]),
 ("Interior file", ["Interior - KDP and IngramSpark.pdf","Interior - KDP and IngramSpark.pdf","Interior - BookVault.pdf","BookVault files","EPUB v9 (still to check)","same EPUB"]),
 ("Cover file", ["Cover - KDP (white paper, 651 pages).pdf","Cover - IngramSpark (white paper, 651 pages).pdf","Cover - BookVault … .pdf (spine to confirm)","BookVault cover","Front cover JPEG, RGB, ≥1600 x 2400 px (to make)","Front cover JPEG, RGB, 1600 x 2560 px (to make)"]),
 ("Barcode on cover", ["ISBN + 53995 (USD 39.95) — tick 'my cover has a barcode'","ISBN + 53995 (USD 39.95)","ISBN only","—","—","—"]),
 ("List price", ["USD 39.95 · GBP 30.95 (Amazon UK) · others: auto from USD","USD 39.95 (GBP 30.95 if a UK price is asked)","GBP 30.95","Ebook USD 24.95","set per store","US price: Jens to confirm after EPUB file size"]),
 ("Returns", ["—","Policy to follow (Jens)","—","—","—","—"]),
 ("Programme", ["Do NOT enrol in KDP Select","—","—","—","—","Do NOT enrol in KDP Select"]),
 ("BISAC / categories", ["\n".join(BISAC)]*6),
 ("Keywords", ["One per box (7 boxes):\n"+"\n".join(KW)]+["; ".join(KW)]*5),
 ("Short description", ["see Descriptions tab"]*6),
 ("Long description", ["see Descriptions tab"]*6),
]
wb = Workbook(); ws = wb.active; ws.title = "Metadata by platform"
ws.append(["Field"] + P)
for f, vals in rows: ws.append([f] + vals)
d = wb.create_sheet("Descriptions")
d.append(["Version","Text","Characters","Use for"])
d.append(["Short", SHORT, len(SHORT), "Curios, BookVault, store blurbs, Amazon A+ intro"])
d.append(["Long", LONG, len(LONG), "KDP (limit 4,000), IngramSpark, Apple/Kobo/Google"])
k = wb.create_sheet("Keywords & BISAC")
k.append(["#","Keyword (master record, chosen by Jens)","Characters"])
for i, w in enumerate(KW, 1): k.append([i, w, len(w)])
k.append([]); k.append(["#","BISAC (chosen by Jens)"])
for i, b in enumerate(BISAC, 1): k.append([i, b])
n = wb.create_sheet("Open points")
for line in [
 "1. PAGE COUNT: Jens says 647 (643 + 4 blank). The final PDF has 651 pages, all content (index ends p.645, author illustration p.646, About the Author p.647–648, series pages p.649–651). 647 is only possible by deleting 4 content pages. BookVault needs 12n − 1: 659 (651 + 8 blank) works without cutting anything. Decide before upload.",
 "2. BOOKVAULT SPINE: enter the final page count in BookVault's spine calculator (white paper) and send the mm figure; cover is rebuilt in minutes.",
 "3. KINDLE PRICE: Jens wants the EPUB file size first. The EPUB (Full Version v9) is not in our files yet — send it to check size and quality.",
 "4. EBOOK COVERS: front-cover JPEGs (RGB) for EPUB stores and Kindle still to be made from the cover.",
 "5. INGRAMSPARK RETURNS: Jens will confirm the returns policy.",
 "6. BISAC: Jens's list is BUS081000, BUS068000, BUS043000 (the 'our metadata sheet' column). The master record had BUS072000 instead of BUS068000; Jens's message uses BUS068000.",
]: n.append([line])
hdr = PatternFill("solid", fgColor="3D7A4A")
for sh, widths in ((ws,[20]+[42]*6),(d,[10,110,12,40]),(k,[5,60,12]),(n,[160])):
    for i,wd in enumerate(widths): sh.column_dimensions[chr(65+i)].width = wd
    for c in sh[1]:
        if sh is not n: c.font = Font(bold=True, color="FFFFFF"); c.fill = hdr
    for r in sh.iter_rows():
        for c in r: c.alignment = Alignment(wrap_text=True, vertical="top")
    sh.freeze_panes = "B2" if sh is ws else "A2"
wb.save("/home/user/scouting/book-index/publish/Devotion Dividend - Platform metadata.xlsx")
print("short", len(SHORT), "long", len(LONG))
