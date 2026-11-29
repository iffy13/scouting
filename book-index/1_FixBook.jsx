// ============================================================================
//  1_FixBook.jsx  -  The Devotion Dividend
//  Fixes, in the open InDesign document:
//    A. Content that will not print (hidden / non-printing layers, non-printing
//       frames) on pages iv-ix, xxii-xxiii, 8-9 and anywhere else in the book.
//    B. Missing roman numerals on pages xxviii-xlviii: applies the same parent
//       page that page xxvii uses.
//    C. "Case Studies - Digital Companion Index" heading (page 564): words
//       touching. Resets tracking / word spacing and replaces odd space characters.
//  Everything is ONE undo step (Edit > Undo). A report is saved next to the .indd.
//  Save a backup copy of the .indd before running.
// ============================================================================
#target indesign

function main() {
    if (app.documents.length == 0) { alert("Open the book first."); return; }
    var doc = app.activeDocument, log = [];

    // ---------- A. Non-printing content ----------
    log.push("A. CONTENT THAT WOULD NOT PRINT");
    var lyrFixed = 0;
    for (var i = 0; i < doc.layers.length; i++) {
        var L = doc.layers[i];
        if (!L.visible || !L.printable) {
            // only fix layers that actually hold page items on document pages
            var used = false, items = L.allPageItems;
            for (var k = 0; k < items.length; k++) {
                try { if (items[k].parentPage && items[k].parentPage.parent instanceof Spread) { used = true; break; } } catch (e) {}
            }
            log.push("  Layer '" + L.name + "': visible=" + L.visible + ", printable=" + L.printable +
                     ", has content on pages=" + used + (used ? "  -> made visible + printable" : "  -> left as is"));
            if (used) { L.visible = true; L.printable = true; lyrFixed++; }
        }
    }
    var npFixed = 0, all = doc.allPageItems;
    for (var j = 0; j < all.length; j++) {
        var it = all[j];
        try {
            if (it.nonprinting === true && it.parentPage && it.parentPage.parent instanceof Spread) {
                log.push("  Non-printing frame on page " + it.parentPage.name + " (" + it.constructor.name + ") -> set to print");
                it.nonprinting = false; npFixed++;
            }
        } catch (e) {}
    }
    // report what is on the pages the author listed
    var check = ["iv","v","vi","vii","viii","ix","xxii","xxiii","8","9"];
    for (var c = 0; c < check.length; c++) {
        var pg = doc.pages.itemByName(check[c]);
        if (!pg.isValid) { log.push("  Page " + check[c] + ": NOT FOUND by name"); continue; }
        var chars = 0, frames = pg.allPageItems;
        for (var f = 0; f < frames.length; f++) {
            if (frames[f] instanceof TextFrame) { try { chars += frames[f].texts[0].contents.length; } catch (e) {} }
        }
        log.push("  Page " + check[c] + ": " + frames.length + " items, " + chars + " characters of text" +
                 (chars < 50 ? "   <-- STILL LOOKS EMPTY: copy the text back from the 14 Nov file" : ""));
    }
    log.push("  Layers fixed: " + lyrFixed + ", non-printing frames fixed: " + npFixed);

    // ---------- B. Roman numerals xxviii-xlviii ----------
    log.push("");
    log.push("B. ROMAN NUMERALS xxviii-xlviii");
    var ref = doc.pages.itemByName("xxvii");
    if (!ref.isValid) { log.push("  Page xxvii not found by name - skipped"); }
    else {
        var master = ref.appliedMaster;
        log.push("  Page xxvii uses parent: " + (master ? master.name : "[None]"));
        var names = ["xxviii","xxix","xxx","xxxi","xxxii","xxxiii","xxxiv","xxxv","xxxvi","xxxvii","xxxviii","xxxix",
                     "xl","xli","xlii","xliii","xliv","xlv","xlvi","xlvii","xlviii"];
        for (var n = 0; n < names.length; n++) {
            var p = doc.pages.itemByName(names[n]);
            if (!p.isValid) { log.push("  " + names[n] + ": not found by name"); continue; }
            var before = p.appliedMaster ? p.appliedMaster.name : "[None]";
            if (master && before != master.name) { p.appliedMaster = master; log.push("  " + names[n] + ": parent " + before + " -> " + master.name); }
            else log.push("  " + names[n] + ": already " + before + " (if no numeral shows, the parent has no page-number box)");
        }
    }

    // ---------- C. Heading spacing ----------
    log.push("");
    log.push("C. HEADING 'Case Studies - Digital Companion Index'");
    app.findGrepPreferences = NothingEnum.NOTHING;
    app.findGrepPreferences.findWhat = "Case[\\s\\x{00A0}\\x{2000}-\\x{200A}\\x{202F}]*Studies[^\\r]{0,12}Digital[\\s\\x{00A0}\\x{2000}-\\x{200A}\\x{202F}]*Companion";
    var hits = doc.findGrep();
    if (hits.length == 0) log.push("  Heading not found - fix by hand on page 564");
    for (var h = 0; h < hits.length; h++) {
        var para = hits[h].paragraphs[0];
        var where = ""; try { where = hits[h].parentTextFrames[0].parentPage.name; } catch (e) {}
        log.push("  Found on page " + where + ": tracking was " + para.tracking + ", word spacing min/des/max was " +
                 para.minimumWordSpacing + "/" + para.desiredWordSpacing + "/" + para.maximumWordSpacing);
        // replace any special/narrow spaces with a normal space
        app.findGrepPreferences = NothingEnum.NOTHING; app.changeGrepPreferences = NothingEnum.NOTHING;
        app.findGrepPreferences.findWhat = "[\\x{00A0}\\x{2000}-\\x{200A}\\x{202F}]";
        app.changeGrepPreferences.changeTo = " ";
        var ch = para.changeGrep();
        para.tracking = 0;
        para.minimumWordSpacing = 80; para.desiredWordSpacing = 100; para.maximumWordSpacing = 133;
        if (para.justification == Justification.FULLY_JUSTIFIED) para.justification = Justification.CENTER_ALIGN;
        log.push("  -> tracking 0, word spacing 80/100/133, " + ch.length + " special space(s) replaced");
    }
    app.findGrepPreferences = NothingEnum.NOTHING; app.changeGrepPreferences = NothingEnum.NOTHING;

    // ---------- report ----------
    var out = (doc.saved ? doc.filePath : Folder.desktop) + "/FixBook_report.txt";
    var fl = new File(out); fl.encoding = "UTF-8"; fl.open("w");
    for (var q = 0; q < log.length; q++) fl.writeln(log[q]); fl.close();
    alert("Done.\n\n" + log.join("\n").substr(0, 1500) + "\n\nFull report: " + fl.fsName);
}
app.doScript(main, ScriptLanguage.JAVASCRIPT, undefined, UndoModes.ENTIRE_SCRIPT, "Fix book");
