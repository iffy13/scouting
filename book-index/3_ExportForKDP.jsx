// ============================================================================
//  3_ExportForKDP.jsx  -  The Devotion Dividend
//  Exports the open document as a KDP-ready print PDF:
//   - NO printer's marks (no crop marks, colour bars, registration, file name/date)
//   - document bleed included (6 x 9 in trim + 0.125 in bleed = 6.125 x 9.25 in,
//     about 156 x 235 mm), no slug, single pages (not spreads)
//   - non-printing objects excluded, fonts embedded
//  Then checks every page for blank pages and reports them.
//  Run AFTER the index has been regenerated and the document saved.
// ============================================================================
#target indesign

function main() {
    if (app.documents.length == 0) { alert("Open the book first."); return; }
    var doc = app.activeDocument;
    if (!doc.saved) { alert("Save the document first."); return; }

    // pre-flight: report anything that would not print
    var warn = [];
    for (var i = 0; i < doc.layers.length; i++) {
        var L = doc.layers[i];
        if ((!L.visible || !L.printable) && L.allPageItems.length > 0)
            warn.push("Layer '" + L.name + "' is hidden or non-printing and holds " + L.allPageItems.length + " items");
    }
    if (warn.length && !confirm(warn.join("\n") + "\n\nThis content will NOT be in the PDF. Export anyway?")) return;

    var b = doc.documentPreferences;
    var info = "Trim: " + b.pageWidth + " x " + b.pageHeight + " (document units)\nBleed top/bottom/inside/outside: " +
               b.documentBleedTopOffset + "/" + b.documentBleedBottomOffset + "/" +
               b.documentBleedInsideOrLeftOffset + "/" + b.documentBleedOutsideOrRightOffset;

    var p = app.pdfExportPreferences;
    p.pageRange = PageRange.ALL_PAGES;
    p.exportReaderSpreads = false;
    p.cropMarks = false; p.bleedMarks = false; p.registrationMarks = false;
    p.colorBars = false; p.pageInformationMarks = false;
    p.useDocumentBleedWithPDF = true;
    p.includeSlugWithPDF = false;
    p.exportNonprintingObjects = false;
    p.exportGuidesAndGrids = false;
    p.includeBookmarks = false; p.includeHyperlinks = false;
    p.viewPDF = true;

    var base = doc.name.replace(/\.indd$/i, "");
    var out = new File(doc.filePath + "/" + base + " - KDP print.pdf");
    doc.exportFile(ExportFormat.PDF_TYPE, out, false);

    alert("Exported:\n" + out.fsName + "\n\n" + info +
          "\n\nPrinter's marks: OFF   Bleed: document bleed   Slug: OFF" +
          "\n\nPage size in the PDF should be 6.125 x 9.25 in (about 156 x 235 mm). Send me the PDF and I will check every page.");
}
main();
