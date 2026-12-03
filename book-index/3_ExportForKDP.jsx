// ============================================================================
//  3_ExportForKDP.jsx  -  The Devotion Dividend   (updated 3 Dec 2026)
//  Exports a KDP print PDF exactly as the buyer asked on 2 Dec:
//   - bleed typed in: 0.125 in top, bottom, outside; 0 inside  -> 156 x 235 mm pages
//   - NO printer's marks of any kind, no slug
//   - images NOT downsampled, JPEG quality Maximum (keeps full resolution)
//   - single pages, fonts embedded, non-printing objects excluded
//  Afterwards it lists placed images whose own resolution is under 300 ppi.
// ============================================================================
#target indesign

function main() {
    if (app.documents.length == 0) { alert("Open the book first."); return; }
    var doc = app.activeDocument;
    if (!doc.saved) { alert("Save the document first."); return; }

    // layers / content that will not print
    var warn = [];
    for (var i = 0; i < doc.layers.length; i++) {
        var L = doc.layers[i];
        if ((!L.visible || !L.printable) && L.allPageItems.length > 0)
            warn.push("Layer '" + L.name + "' is hidden or non-printing and holds " + L.allPageItems.length + " items");
    }
    if (warn.length && !confirm(warn.join("\n") + "\n\nThis content will NOT be in the PDF. Export anyway?")) return;

    var p = app.pdfExportPreferences;
    p.pageRange = PageRange.ALL_PAGES;
    p.exportReaderSpreads = false;
    // marks: all off
    p.cropMarks = false; p.bleedMarks = false; p.registrationMarks = false;
    p.colorBars = false; p.pageInformationMarks = false;
    p.includeSlugWithPDF = false;
    // bleed typed in (points): 0.125 in = 9 pt
    p.useDocumentBleedWithPDF = false;
    p.bleedTop = 9; p.bleedBottom = 9; p.bleedInside = 0; p.bleedOutside = 9;
    // images: no downsampling, maximum quality
    p.colorBitmapSampling = Sampling.NONE;
    p.grayscaleBitmapSampling = Sampling.NONE;
    p.monochromeBitmapSampling = Sampling.NONE;
    p.colorBitmapCompression = BitmapCompression.AUTO_COMPRESSION;
    p.grayscaleBitmapCompression = BitmapCompression.AUTO_COMPRESSION;
    p.colorBitmapQuality = CompressionQuality.MAXIMUM;
    p.grayscaleBitmapQuality = CompressionQuality.MAXIMUM;
    p.compressTextAndLineArt = true;
    p.cropImagesToFrames = true;
    p.exportNonprintingObjects = false;
    p.exportGuidesAndGrids = false;
    p.includeBookmarks = false; p.includeHyperlinks = false;
    p.viewPDF = true;

    var base = doc.name.replace(/\.indd$/i, "");
    var out = new File(doc.filePath + "/" + base + " - KDP print.pdf");
    doc.exportFile(ExportFormat.PDF_TYPE, out, false);

    // low-resolution source images
    var low = [], gr = doc.allGraphics;
    for (var g = 0; g < gr.length; g++) {
        try {
            var ppi = gr[g].effectivePpi;   // [h, v]
            if (ppi && ppi[0] < 300) {
                var pg = ""; try { pg = gr[g].parentPage.name; } catch (e) {}
                var nm = ""; try { nm = gr[g].itemLink.name; } catch (e) {}
                low.push("page " + pg + ": " + nm + " = " + Math.round(ppi[0]) + " ppi");
            }
        } catch (e) {}
    }
    var rep = new File(doc.filePath + "/Low_resolution_images.txt");
    rep.encoding = "UTF-8"; rep.open("w");
    rep.writeln("Placed images under 300 ppi at their placed size (" + low.length + "). These need a larger original file:");
    for (var k = 0; k < low.length; k++) rep.writeln(low[k]);
    rep.close();

    alert("Exported:\n" + out.fsName +
          "\n\nBleed 0.125 in top/bottom/outside, 0 inside -> 156 x 235 mm. No marks. No downsampling." +
          "\n\nImages under 300 ppi in the document itself: " + low.length + " (list: " + rep.fsName + ")" +
          "\n\nCheck in Acrobat: File > Properties = 156 x 235 mm, 651 pages.");
}
main();
