// ============================================================================
//  4_Fix_2Dec.jsx  -  The Devotion Dividend  (buyer's report of 2 Dec 2026)
//   A. Heading "Case Studies - Digital Companion Index" (page 564): retyped with
//      normal spaces; tracking 0, horizontal scale 100%, word spacing 80/100/133.
//   B. Spine margin: any TEXT frame closer than 0.75 in to the spine is moved
//      away from the spine by exactly the missing amount (no resizing, no reflow).
//      Expected: left-hand pages xxviii-xlviii (~0.04 in) and the heading on 242.
//      Picture frames are never moved. Moves larger than 0.1 in are only reported.
//  One undo step. Report saved next to the .indd as Fix_2Dec_report.txt.
// ============================================================================
#target indesign

function main() {
    if (app.documents.length == 0) { alert("Open the book first."); return; }
    var doc = app.activeDocument, log = [];
    var oldUnits = app.scriptPreferences.measurementUnit;
    app.scriptPreferences.measurementUnit = MeasurementUnits.POINTS;
    var NEED = 54;          // 0.75 in
    var MAXMOVE = 7.2;      // 0.1 in: larger moves are reported, not made

    // ---------- A. heading ----------
    log.push("A. HEADING 'Case Studies - Digital Companion Index'");
    app.findGrepPreferences = NothingEnum.NOTHING;
    app.findGrepPreferences.findWhat = "Case\\W*Studies\\W*Digital\\W*Companion\\W*Index";
    var hits = doc.findGrep();
    if (hits.length == 0) log.push("  NOT FOUND - fix by hand on page 564");
    for (var h = hits.length - 1; h >= 0; h--) {
        var t = hits[h], para = t.paragraphs[0], pg = "";
        try { pg = t.parentTextFrames[0].parentPage.name; } catch (e) {}
        log.push("  Page " + pg + ": tracking " + para.tracking + ", h-scale " + para.horizontalScale +
                 ", word spacing " + para.minimumWordSpacing + "/" + para.desiredWordSpacing + "/" + para.maximumWordSpacing +
                 ", justification " + para.justification);
        t.contents = "Case Studies - Digital Companion Index";
        para = t.paragraphs[0];
        para.tracking = 0; para.horizontalScale = 100;
        para.minimumWordSpacing = 80; para.desiredWordSpacing = 100; para.maximumWordSpacing = 133;
        if (para.justification == Justification.FULLY_JUSTIFIED || para.justification == Justification.LEFT_JUSTIFIED)
            para.justification = Justification.CENTER_ALIGN;
        log.push("  -> retyped with normal spaces, tracking 0, scale 100%, word spacing 80/100/133");
    }
    app.findGrepPreferences = NothingEnum.NOTHING;

    // ---------- B. spine margin ----------
    log.push(""); log.push("B. TEXT CLOSER THAN 0.75 in TO THE SPINE");
    var moved = 0, flagged = 0;
    for (var p = 0; p < doc.pages.length; p++) {
        var page = doc.pages[p], b = page.bounds;   // [top, left, bottom, right]
        var left = (page.side == PageSideOptions.LEFT_HAND);
        var items = page.textFrames;
        for (var i = 0; i < items.length; i++) {
            var tf = items[i];
            try { if (tf.texts[0].contents.length == 0) continue; } catch (e) { continue; }
            var gb = tf.geometricBounds;   // [y1, x1, y2, x2]
            var gap = left ? (b[3] - gb[3]) : (gb[1] - b[1]);
            if (gap < NEED - 0.05 && gap > -1) {
                var dx = NEED - gap + 0.3;   // tiny safety over 0.75 in
                if (dx <= MAXMOVE) {
                    tf.move(undefined, [left ? -dx : dx, 0]);
                    moved++;
                    log.push("  Page " + page.name + ": frame was " + (gap / 72).toFixed(3) + " in from spine -> moved " + (dx / 72).toFixed(3) + " in away");
                } else {
                    flagged++;
                    log.push("  Page " + page.name + ": frame is " + (gap / 72).toFixed(3) + " in from spine -> NOT moved (too big a move, check by hand)");
                }
            }
        }
    }
    log.push("  Frames moved: " + moved + ", left for you to check: " + flagged);
    app.scriptPreferences.measurementUnit = oldUnits;

    var out = (doc.saved ? doc.filePath : Folder.desktop) + "/Fix_2Dec_report.txt";
    var f = new File(out); f.encoding = "UTF-8"; f.open("w");
    for (var q = 0; q < log.length; q++) f.writeln(log[q]); f.close();
    alert("Done.\n\n" + log.join("\n").substr(0, 1600) + "\n\nFull report: " + f.fsName);
}
app.doScript(main, ScriptLanguage.JAVASCRIPT, undefined, UndoModes.ENTIRE_SCRIPT, "Fix 2 Dec");
