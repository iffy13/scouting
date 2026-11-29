import json
data=json.load(open('index_data.json'))
js_data=json.dumps(data,ensure_ascii=True)
JSX=r'''// ============================================================================
//  AddIndexMarkers.jsx  —  The Devotion Dividend (Book One)
//  Adds every index topic and page-reference marker to the open InDesign book.
//
//  HOW TO RUN
//   1. Open "Full book tourism indesign.indd" in InDesign. Save a backup copy first.
//   2. Window > Utilities > Scripts. In the Scripts panel, right-click "User"
//      > Reveal in Explorer/Finder, and copy this file into that folder.
//   3. Double-click "AddIndexMarkers.jsx" in the Scripts panel.
//   4. When it finishes: Window > Type & Tables > Index > panel menu > Generate Index.
//
//  Everything the script does is ONE undo step (Edit > Undo).
//  A log of anything it had to place approximately is saved next to the .indd.
// ============================================================================
#target indesign

var DATA = __DATA__;
var EXPECTED_PAGES = 651;
// true  = consecutive pages print as a range (227–230), one marker spanning the run
// false = one marker per page (prints 227, 228, 229, 230)
var COMBINE_RUNS = true;

function esc(s) {
    var out = "", specials = "\\^$.|?*+()[]{}~";
    for (var i = 0; i < s.length; i++) {
        var c = s.charAt(i);
        if (c == " ") { out += "\\s+"; }
        else if (specials.indexOf(c) >= 0) { out += "\\" + c; }
        else { out += c; }
    }
    return "(?i)" + out;
}

function childTopic(parent, name, sortKey) {
    var t = parent.topics.itemByName(name);
    if (!t.isValid) { t = parent.topics.add(name); }
    if (sortKey) { try { t.sortOrder = sortKey; } catch (e) {} }
    return t;
}

function pad(n) { n = String(n); while (n.length < 3) n = "0" + n; return n; }

function frameTexts(page) {
    var res = [], items = page.allPageItems;
    for (var i = 0; i < items.length; i++) {
        if (items[i] instanceof TextFrame) {
            try { if (items[i].texts[0].contents.length > 0) res.push(items[i]); } catch (e) {}
        }
    }
    return res;
}

function findOnPage(page, anchor) {
    var frames = frameTexts(page), tries = [anchor];
    var words = anchor.split(" ");
    for (var w = 0; w < words.length; w++) if (words[w].length >= 4 && words[w] != anchor) tries.push(words[w]);
    for (var t = 0; t < tries.length; t++) {
        app.findGrepPreferences = NothingEnum.NOTHING;
        app.changeGrepPreferences = NothingEnum.NOTHING;
        app.findGrepPreferences.findWhat = esc(tries[t]);
        for (var f = 0; f < frames.length; f++) {
            var found = frames[f].texts[0].findGrep();
            if (found.length > 0) return { text: found[0], exact: (t == 0) };
        }
    }
    // last resort: start of the largest text frame on the page
    var best = null, len = -1;
    for (var f2 = 0; f2 < frames.length; f2++) {
        var L = frames[f2].texts[0].contents.length;
        if (L > len) { len = L; best = frames[f2]; }
    }
    if (best) return { text: best.texts[0].insertionPoints[0], exact: false, fallback: true };
    return null;
}

function main() {
    if (app.documents.length == 0) { alert("Open the book first, then run this script."); return; }
    var doc = app.activeDocument;
    if (doc.pages.length != EXPECTED_PAGES) {
        if (!confirm("This document has " + doc.pages.length + " pages, but the index was built from the " +
            EXPECTED_PAGES + "-page PDF of 29 Nov 2026.\n\nIf pages were added or removed since then, markers may land " +
            "a few pages off. Continue anyway?")) return;
    }
    var idx = doc.indexes.length ? doc.indexes[0] : doc.indexes.add();
    if (idx.topics.length > 0) {
        if (confirm("This book already has " + idx.topics.length + " index topics (from earlier manual work).\n\n" +
            "Remove them first so nothing is duplicated? (Recommended: Yes)")) {
            idx.topics.everyItem().remove();
        }
    }

    var log = [], placed = 0, approx = 0, missing = 0;
    var total = 0;
    for (var a = 0; a < DATA.length; a++) { total += DATA[a].refs.length; for (var b = 0; b < DATA[a].subs.length; b++) total += DATA[a].subs[b].refs.length; }

    var w = new Window("palette", "Adding index markers");
    var bar = w.add("progressbar", undefined, 0, total); bar.preferredSize.width = 360;
    var lbl = w.add("statictext", undefined, ""); lbl.preferredSize.width = 360;
    w.show();
    var done = 0;

    function addRefs(topic, refsIn, label) {
        // group consecutive pages into runs
        var refs = [];
        for (var x = 0; x < refsIn.length; x++) {
            var cur = refsIn[x];
            if (COMBINE_RUNS && refs.length && cur[0] == refs[refs.length - 1].last + 1) {
                refs[refs.length - 1].last = cur[0]; refs[refs.length - 1].n++; done++;
            } else { refs.push({ ref: cur, last: cur[0], n: 1 }); }
        }
        for (var r = 0; r < refs.length; r++) {
            var pdf = refs[r].ref[0], pageLabel = refs[r].ref[1], anchor = refs[r].ref[2], runLen = refs[r].n;
            done++; bar.value = done; if (done % 10 == 0) { lbl.text = label.substr(0, 60); w.update(); }
            var page = doc.pages[pdf - 1];
            if (!page || !page.isValid) { missing++; log.push("MISSING PAGE\t" + pageLabel + "\t" + label); continue; }
            var hit = findOnPage(page, anchor);
            if (!hit) { missing++; log.push("NOT PLACED\tp." + pageLabel + "\t" + label + "\t(" + anchor + ")"); continue; }
            try {
                if (runLen > 1) topic.pageReferences.add(hit.text, PageReferenceType.FOR_NEXT_N_PAGES, runLen);
                else topic.pageReferences.add(hit.text, PageReferenceType.CURRENT_PAGE);
                placed++;
                if (!hit.exact) { approx++; log.push((hit.fallback ? "TOP OF PAGE" : "NEARBY WORD") + "\tp." + pageLabel + "\t" + label + "\t(" + anchor + ")"); }
                if (page.name != pageLabel) log.push("PAGE NAME CHECK\tpdf " + pdf + " expected '" + pageLabel + "' found '" + page.name + "'\t" + label);
            } catch (e) { missing++; log.push("ERROR\tp." + pageLabel + "\t" + label + "\t" + e); }
        }
    }

    var topicsByName = {};
    for (var i = 0; i < DATA.length; i++) {
        var d = DATA[i];
        var sec = childTopic(idx, d.sec, String(d.so));
        var main = childTopic(sec, d.name, null);
        topicsByName[d.name.toLowerCase()] = main;
        addRefs(main, d.refs, d.name);
        for (var s = 0; s < d.subs.length; s++) {
            var sub = childTopic(main, d.subs[s].name, pad(s + 1));
            addRefs(sub, d.subs[s].refs, d.name + " > " + d.subs[s].name);
        }
    }
    // "see also" cross-references
    for (var j = 0; j < DATA.length; j++) {
        if (!DATA[j].see) continue;
        var targets = DATA[j].see.split("; ");
        for (var k = 0; k < targets.length; k++) {
            var tgt = topicsByName[targets[k].toLowerCase()];
            if (!tgt) { log.push("SEE ALSO NOT FOUND\t" + DATA[j].name + " -> " + targets[k]); continue; }
            try { topicsByName[DATA[j].name.toLowerCase()].crossReferences.add(tgt, CrossReferenceType.SEE_ALSO); }
            catch (e2) { log.push("SEE ALSO ERROR\t" + DATA[j].name + " -> " + targets[k] + "\t" + e2); }
        }
    }
    w.close();
    app.findGrepPreferences = NothingEnum.NOTHING;

    var logFile = null;
    try {
        var folder = doc.saved ? doc.filePath : Folder.desktop;
        logFile = new File(folder + "/Index_marker_log.txt");
        logFile.encoding = "UTF-8"; logFile.open("w");
        logFile.writeln("Index markers added: " + placed + " (" + approx + " placed on a nearby word or top of page), not placed: " + missing);
        logFile.writeln(""); for (var q = 0; q < log.length; q++) logFile.writeln(log[q]);
        logFile.close();
    } catch (e3) {}

    alert("Done.\n\nIndex markers added: " + placed + "\nOn a nearby word / top of page: " + approx +
          "\nNot placed: " + missing +
          (logFile ? "\n\nDetails: " + logFile.fsName : "") +
          "\n\nNext: Window > Type & Tables > Index, then the panel menu > Generate Index.");
}

app.doScript(main, ScriptLanguage.JAVASCRIPT, undefined, UndoModes.ENTIRE_SCRIPT, "Add index markers");
'''
open('/home/user/scouting/book-index/AddIndexMarkers.jsx','w').write(JSX.replace('__DATA__',js_data))
import copy
tdata=copy.deepcopy(data)
for d in tdata:
    d['refs']=[]
    for x in d['subs']: x['refs']=[]
T=JSX.replace('__DATA__',json.dumps(tdata,ensure_ascii=True)).replace('AddIndexMarkers.jsx','CreateIndexTopics.jsx').replace(
 'Adds every index topic and page-reference marker to the open InDesign book.',
 'Creates ONLY the index topics (sections, main entries, sub-entries, see-also).\n//  You then add page references by hand: select a word, New Page Reference,\n//  and double-click the topic in the list. See Index_Manual_Guide.xlsx.').replace(
 '"Done.\\n\\nIndex markers added: " + placed','"Done. All index topics are created.\\nNow add page references with the guide.\\n\\nMarkers added by script: " + placed').replace(
 '"Add index markers")','"Create index topics")')
open('/home/user/scouting/book-index/CreateIndexTopics.jsx','w').write(T)
