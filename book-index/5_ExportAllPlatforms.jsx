// ============================================================================
//  5_ExportAllPlatforms.jsx  -  The Devotion Dividend
//  Exports the interior three times, one PDF per platform, from the open book:
//    "<name> - KDP.pdf"                 High Quality Print base
//    "<name> - IngramSpark PDFX-1a.pdf" PDF/X-1a:2001 (IngramSpark's recommended standard)
//    "<name> - BookVault PDFX-3.pdf"    PDF/X-3:2002 (BookVault's recommended standard)
//  All three: 6 x 9 in trim + 0.125 in (3.175 mm) bleed on top, bottom and outside,
//  0 on the spine side  ->  6.125 x 9.25 in (156 x 235 mm) pages, single pages,
//  no printer's marks, no slug, fonts embedded.
//  Uses temporary copies of InDesign's built-in presets and deletes them afterwards,
//  so your own presets are not changed.
// ============================================================================
#target indesign

function makePreset(baseName, newName) {
    var base = app.pdfExportPresets.itemByName(baseName);
    if (!base.isValid) throw "InDesign preset not found: " + baseName;
    var old = app.pdfExportPresets.itemByName(newName);
    if (old.isValid) old.remove();
    var props = base.properties;
    delete props.name; delete props.id; delete props.index; delete props.parent; delete props.isValid;
    var p = app.pdfExportPresets.add({name: newName});
    try { p.properties = props; } catch (e) {}
    p.exportReaderSpreads = false;
    p.cropMarks = false; p.bleedMarks = false; p.registrationMarks = false;
    p.colorBars = false; p.pageInformationMarks = false;
    p.includeSlugWithPDF = false;
    p.useDocumentBleedWithPDF = false;
    p.bleedTop = 9; p.bleedBottom = 9; p.bleedInside = 0; p.bleedOutside = 9;   // points
    p.exportNonprintingObjects = false;
    p.exportGuidesAndGrids = false;
    try { p.includeBookmarks = false; p.includeHyperlinks = false; } catch (e) {}
    return p;
}

function main() {
    if (app.documents.length == 0) { alert("Open the book first."); return; }
    var doc = app.activeDocument;
    if (!doc.saved) { alert("Save the document first."); return; }
    var oldUnits = app.scriptPreferences.measurementUnit;
    app.scriptPreferences.measurementUnit = MeasurementUnits.POINTS;
    app.pdfExportPreferences.pageRange = PageRange.ALL_PAGES;
    app.pdfExportPreferences.viewPDF = false;

    var jobs = [
        ["[High Quality Print]", "TMP KDP",         " - KDP.pdf"],
        ["[PDF/X-1a:2001]",      "TMP IngramSpark", " - IngramSpark PDFX-1a.pdf"],
        ["[PDF/X-3:2002]",       "TMP BookVault",   " - BookVault PDFX-3.pdf"]
    ];
    var base = doc.name.replace(/\.indd$/i, ""), done = [], errs = [];
    for (var j = 0; j < jobs.length; j++) {
        var preset = null;
        try {
            preset = makePreset(jobs[j][0], jobs[j][1]);
            var f = new File(doc.filePath + "/" + base + jobs[j][2]);
            doc.exportFile(ExportFormat.PDF_TYPE, f, false, preset);
            done.push(f.fsName);
        } catch (e) { errs.push(jobs[j][2] + ": " + e); }
        try { if (preset) preset.remove(); } catch (e) {}
    }
    app.scriptPreferences.measurementUnit = oldUnits;
    alert("Exported:\n" + done.join("\n") + (errs.length ? "\n\nProblems:\n" + errs.join("\n") : "") +
          "\n\nEach should be 651 pages, 6.125 x 9.25 in (156 x 235 mm), no marks." +
          "\nSend them to me and I will check all three before upload.");
}
main();
