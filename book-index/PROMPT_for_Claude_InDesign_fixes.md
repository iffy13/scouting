# Prompt to give Claude (paste everything below the line)

**Attach these files to the chat with the prompt:**
1. `The Devotion Dividend - corrected.pdf`: the approved reference
2. `1_FixBook.jsx`
3. `2_AddIndexMarkers.jsx`: holds the full corrected index data
4. `3_ExportForKDP.jsx`
5. Your InDesign book, as an `.idml` (File → Save As → InDesign Markup) or the packaged ZIP, if that Claude can receive files. If it can control your computer instead, just tell it where the `.indd` is.

---

You are helping me finish the interior of a 651-page book in Adobe InDesign 18.1 (Windows): **"The Devotion Dividend" by Dr. Jens Thraenhart**, 6 × 9 in trim, Palatino Linotype body text, Arial Bold headings.

The attached PDF **"The Devotion Dividend - corrected.pdf"** is the APPROVED reference. My InDesign file must end up matching it exactly, and then be exported for Amazon KDP. Do **not** change anything else in the book: no text edits, no reflow, no style changes, no moved images. When unsure, stop and ask me.

## The fixes to make in the InDesign file (and only these)

**1. Blank pages.** The author reported that these pages exported blank, with only the InDesign file name and date printed: **iv, v, vi, vii, viii, ix, xxii, xxiii, 8, 9** (Contents, Dedication, Advance Praise, the first Foreword page "I have known Jens Thraenhart…", and the Rwanda case study). In the reference PDF these pages have their full text, so the text exists but is hidden at export. The likely causes are a hidden or non-printing layer, or frames set to Nonprinting (Window → Output → Attributes). Make that content print again. If any of those pages are truly empty in the InDesign file, tell me; do not retype anything.

**2. Roman numerals on pages xxviii to xlviii** (PDF pages 28–48: end of the Preface, the Introduction, Methodology Note and Disclaimer). In the reference PDF they carry folios **xxviii, xxix … xlviii**. In the InDesign file they have none. Fix it by giving those pages the **same parent (master) page as page xxvii**. Folio style must match xxvii exactly: Palatino Linotype 9 pt, black, same baseline, centred like the existing even/odd pages. Page i (title) and page 1 (Part I opener) stay without numbers.

**3. Heading on printed page 564** (PDF page 612): **"Case Studies - Digital Companion Index"**. The words touch because the line is justified with negative word spacing (about −4.75 pt per space). Restore normal word spacing (tracking 0, word spacing 80/100/133%) so the spaces look normal. The line stays centred, same font (Arial Bold 22 pt), same position. Compare with page 564 of the reference PDF.

**4. Index (printed pages 576–597).** The old hand-typed index is wrong. The corrected index (113 main entries, 250 sub-entries, 4 sections: Destinations, Passion Categories, Frameworks and Models, Key Concepts) is in the reference PDF on pages 576–597, and all its data is inside `2_AddIndexMarkers.jsx`. Run that script: it adds real index markers at the right words on the right pages, and it is one undo step. Answer **Yes** to removing old topics. Then go to **Index panel → Generate Index**: Replace Existing Index ON, Nested, Include Index Section Headings OFF. Place it on page 576 in place of the old typed index. It must fit pages 576–597 so the pages after it keep their numbers (Illustration p.598, About the Author p.599 …). Compare the result against the reference PDF index.

**5. Export for KDP.** Run `3_ExportForKDP.jsx`, or export by hand with these settings:
- Adobe PDF (Print), all pages, single pages (not spreads)
- **No printer's marks at all**: no crop marks, bleed marks, registration, colour bars or page information/file name
- **Use Document Bleed Settings** ON; Include Slug Area OFF; non-printing objects OFF; fonts embedded
- The resulting page size must be **6.125 × 9.25 in (≈156 × 235 mm)**, i.e. 6 × 9 trim plus 0.125 in bleed. 26 pages have photos running to the edge (Part and chapter openers), so the bleed must be included.

`1_FixBook.jsx` automates fixes 1–3 as one undo step and writes a report (`FixBook_report.txt`). Use it, then check each page by eye.

## How to work
- Before anything: make me save a **backup copy** of the .indd.
- Do the fixes **one at a time, in order 1 → 5**. After each one, tell me exactly which pages to look at in InDesign so I can confirm before you continue.
- Never edit body text, never change styles globally, never move or resize frames except as stated above.

## Final check (do this after exporting, against the reference PDF)
- 651 pages, page size 6.125 × 9.25 in, no marks anywhere.
- No blank pages except intentional ones (the reference has blank pages at PDF 510, 514, 518 and 645 only).
- Folios xxviii–xlviii present; none on page i or page 1.
- Page 564 heading has normal spacing.
- Index on 576–597 matches the reference: same entries, same page numbers.
- Every other page looks the same as the reference PDF; only the bleed area differs.

Report each item as ✅ or ❌ with the page number.
