/* Samples published from the dashboard (Upload, Review and publish). Each page shows the ones meant for it, in the
   right section, in the same card style as the samples already there. A section that doesn't exist yet is added above
   the contact section, so a new kind of work (a book trailer, a FiveM script...) gets its own place. The list is
   samples.json, written by the publish job (publish_sample.py). */
(function () {
  var page = (location.pathname.split("/").pop() || "index.html").replace(/\?.*$/, "") || "index.html";
  function esc(s) { return String(s == null ? "" : s).replace(/[&<>"]/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]; }); }
  function section(it) {
    var sec = it.section && document.getElementById(it.section);
    if (sec) return sec;
    sec = document.createElement("section");
    sec.id = it.section || "more-work"; sec.setAttribute("aria-labelledby", sec.id + "-h");
    sec.innerHTML = '<div class="head"><div>' + (it.eyebrow ? '<p class="eyebrow">' + esc(it.eyebrow) + '</p>' : "") +
      '<h2 id="' + esc(sec.id) + '-h">' + esc(it.section_title || "More work") + '</h2></div></div><div class="videos"></div>';
    var contact = document.getElementById("contact");
    (contact && contact.parentNode ? contact.parentNode : document.querySelector("main") || document.body).insertBefore(sec, contact || null);
    return sec;
  }
  function card(it, sec) {
    var fig = document.createElement("figure"), cap = it.caption ? '<p class="cap">' + esc(it.caption) + "</p>" : "";
    var imgWall = sec.querySelector("figure.piece");
    if (it.type === "video") {
      fig.className = "vidcard";
      fig.innerHTML = '<video src="' + esc(it.src) + '"' + (it.poster ? ' poster="' + esc(it.poster) + '"' : "") +
        ' controls playsinline preload="none"' + (it.loop ? " muted loop" : "") + ' aria-label="' + esc(it.title) + '"></video>' +
        '<div class="meta"><b>' + esc(it.title) + "</b>" + (it.meta ? "<span>" + esc(it.meta) + "</span>" : "") + "</div>" + cap;
    } else if (imgWall) {
      fig.className = "piece";
      fig.innerHTML = '<img src="' + esc(it.src) + '" alt="' + esc(it.title) + '" loading="lazy" data-zoom><figcaption><span class="name">' +
        esc(it.title) + "</span>" + (it.meta ? '<span class="tag">' + esc(it.meta) + "</span>" : "") + "</figcaption>";
    } else {
      fig.className = "vidcard";
      fig.innerHTML = '<img src="' + esc(it.src) + '" alt="' + esc(it.title) + '" loading="lazy" style="width:100%;display:block;border-radius:inherit">' +
        '<div class="meta"><b>' + esc(it.title) + "</b>" + (it.meta ? "<span>" + esc(it.meta) + "</span>" : "") + "</div>" + cap;
    }
    fig.setAttribute("data-published", it.id || "");
    return fig;
  }
  function place(items) {
    items.forEach(function (it) {
      if ((it.page || "") !== page || document.querySelector('[data-published="' + (it.id || "") + '"]')) return;
      var sec = section(it), grid = (sec.querySelector("figure") || {}).parentNode || sec.querySelector(".videos, .wall, .charcards") || sec;
      var fig = card(it, sec);
      if (it.first && grid.firstChild) grid.insertBefore(fig, grid.firstChild); else grid.appendChild(fig);
    });
  }
  fetch("samples.json?t=" + Math.floor(Date.now() / 6e4), { cache: "no-store" })
    .then(function (r) { return r.ok ? r.json() : []; })
    .then(function (d) { place(Array.isArray(d) ? d : d.items || []); })
    .catch(function () {});
})();
