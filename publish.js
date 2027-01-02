/* Review and publish: after an upload is saved to the inbox, this reads the sample (type, length, shape, a few frames,
   the file name and your note) and fills in where it goes on the portfolio, a title, a short label and a caption.
   With a free Google Gemini key (saved on this device) it also looks at the frames and writes them itself.
   You check or change anything, tap Publish, and the "Publish a sample" job puts it on the site (publish_sample.py).
   Used by the dashboard's Upload tab and upload.html: the uploader sends a "ul-saved" event when a file is saved. */
(function () {
  if (window.__publishReady) return; window.__publishReady = true;
  var REPO = "iffy13/scouting", SITE = "https://portfolio.iffystudio.site";
  // where a sample can go: [key, page, section, label, kind of work for the guess, new section title (when the page doesn't have it yet)]
  var T = [
    ["aiv-spots", "ai-video.html", "spots", "AI video: product spots", "product spot reveal gadget tech"],
    ["aiv-drinks", "ai-video.html", "drinks", "AI video: drink and food ads", "drink soda juice coffee food snack can bottle restaurant"],
    ["aiv-ugc", "ai-video.html", "ugc", "AI video: UGC-style ads", "ugc presenter creator ad testimonial"],
    ["aiv-cinematic", "ai-video.html", "cinematic", "AI video: cinematic scenes", "cinematic film scene short movie"],
    ["aiv-vertical", "ai-video.html", "vertical", "AI video: vertical shorts and music videos", "music video song vertical short reel"],
    ["aiv-stories", "ai-video.html", "stories", "AI video: animated story shorts", "story animated narrative"],
    ["aiv-book", "ai-video.html", "book-trailers", "AI video: book trailers (new section)", "book novel author trailer", "Book trailers"],
    ["aiv-beauty", "ai-video.html", "beauty-fashion", "AI video: beauty and fashion ads (new section)", "beauty skincare cosmetic fashion jewelry perfume", "Beauty and fashion ads"],
    ["aiv-estate", "ai-video.html", "real-estate", "AI video: real estate (new section)", "real estate property listing house tour", "Real estate videos"],
    ["aiv-app", "ai-video.html", "app-promos", "AI video: app and software promos (new section)", "app software saas startup explainer", "App and software promos"],
    ["aiv-events", "ai-video.html", "events", "AI video: event teasers (new section)", "event festival concert conference teaser", "Event teasers"],
    ["aiv-fitness", "ai-video.html", "fitness", "AI video: fitness and coaches (new section)", "fitness gym coach workout", "Fitness and coaching"],
    ["aiv-faceless", "ai-video.html", "faceless", "AI video: faceless YouTube channels (new section)", "faceless narration explainer reddit history facts", "For faceless channels"],
    ["anim-showcase", "animation.html", "showcase", "Animation: combat, cinematics and rigs", "animation combat vfx rig fight sword ability"],
    ["anim-videos", "animation.html", "videos", "Animation: finished clips and intros", "intro outro countdown vs clip emote dance"],
    ["dev-games", "dev.html", "games", "Game dev: built from scratch", "roblox game obby simulator tycoon studio"],
    ["dev-more", "dev.html", "more", "Game dev: more projects", "prototype unity unreal game project"],
    ["dev-fivem", "dev.html", "fivem", "Game dev: FiveM (new section)", "fivem gta qbcore esx", "FiveM development"],
    ["dev-uefn", "dev.html", "uefn", "Game dev: Fortnite UEFN (new section)", "uefn fortnite verse island", "Fortnite UEFN islands"],
    ["dev-discord", "dev.html", "discord-bots", "Game dev: Discord bots (new section)", "discord bot", "Discord bots"],
    ["dev-mc", "dev.html", "minecraft-servers", "Game dev: Minecraft servers (new section)", "minecraft plugin server spigot paper hub", "Minecraft server development"],
    ["char-models", "characters.html", "models", "3D characters: finished models", "character model sculpt rigged game ready"],
    ["char-2d", "characters.html", "rigged2d", "Characters: rigged 2D / Live2D", "live2d 2d rig"],
    ["char-vtuber", "characters.html", "vtuber-3d", "3D VTuber models (new section)", "vtuber vseeface vtube vrm", "3D VTuber models"],
    ["char-vrchat", "characters.html", "vrchat", "VRChat avatars (new section)", "vrchat avatar", "VRChat avatars"],
    ["3d-realistic", "3d.html", "realistic", "3D: ray-traced renders", "render raytraced realistic"],
    ["3d-product", "3d.html", "product", "3D: product renders", "product render bottle packaging"],
    ["3d-minis", "3d.html", "minis", "3D: tabletop miniatures", "miniature mini stl tabletop figurine"],
    ["3d-env", "3d.html", "environment", "3D: environments and asset kits", "environment kit asset scene town"],
    ["steam-trailers", "steam.html", "trailers", "Steam: game trailers", "trailer steam indie launch"],
    ["mc-builds", "minecraft.html", "builds", "Minecraft: build videos", "minecraft build house timelapse"],
    ["gal-roblox", "games.html", "", "Thumbnails: Roblox gallery", "roblox thumbnail", "", "roblox"],
    ["gal-minecraft", "minecraft.html", "", "Thumbnails: Minecraft gallery", "minecraft thumbnail", "", "minecraft"],
    ["gaming-thumbs", "gaming.html", "fortnite-thumbnails", "Thumbnails: Fortnite and gaming (new section)", "fortnite valorant gaming thumbnail", "Fortnite and gaming thumbnails"],
  ];
  // the upload's page choice (Upload form) narrows the guess
  var CAT_HINT = { "ai-video": "aiv-", "3d": "3d-", "roblox-animation": "anim-", "roblox-dev": "dev-", "thumbnails": "gal-", "steam": "steam-" };
  var CAPTION = { "aiv": "Made with AI, from the brief to the final cut.", "anim": "Animation by Iffy Studio.", "dev": "Built by our team.",
    "char": "Modelled by Iffy Studio.", "3d": "Rendered by Iffy Studio.", "steam": "Trailer by Iffy Studio.", "mc": "Built and filmed by Iffy Studio.", "gal": "", "gaming": "" };

  function esc(s) { return String(s == null ? "" : s).replace(/[&<>"]/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]; }); }
  function local(k, v) { try { if (v === undefined) return localStorage.getItem(k) || ""; v ? localStorage.setItem(k, v) : localStorage.removeItem(k); } catch (e) { return ""; } }
  // password/key: session storage only, never localStorage; clear copies saved by older versions
  function sess(k) { try { return sessionStorage.getItem(k) || ""; } catch (e) { return ""; } }
  local("scout-dash-pw", ""); local("scout-dash-gh", "");
  function api(path, opts) {
    var token = sess("scout-dash-gh"), pw = (window.__hqPass && window.__hqPass()) || sess("scout-dash-pw");
    var url = token ? "https://api.github.com/repos/" + REPO + path : "/api/gh" + path;
    var h = { Accept: "application/vnd.github+json", "Content-Type": "application/json" };
    if (token) h.Authorization = "Bearer " + token; else h["X-Dash-Pass"] = pw;
    return fetch(url, Object.assign({}, opts || {}, { headers: h }));
  }
  function pretty(name) {
    var n = String(name || "").replace(/\.[a-z0-9]+$/i, "").replace(/^\d{4}-\d{2}-\d{2}-/, "").replace(/[-_]+/g, " ").replace(/\s+/g, " ").trim();
    return n ? n.charAt(0).toUpperCase() + n.slice(1) : "New sample";
  }
  function fmtDur(d) { if (!d) return ""; d = Math.round(d); return d < 60 ? d + " s" : Math.floor(d / 60) + ":" + String(d % 60).padStart(2, "0"); }

  // what the file itself tells us: kind, length, shape, and three frames (for the preview and the optional AI look)
  function inspect(file) {
    return new Promise(function (ok) {
      var isVid = /^video\//.test(file.type) || /\.(mp4|mov|webm|m4v|mkv)$/i.test(file.name);
      var isImg = /^image\//.test(file.type) || /\.(png|jpe?g|webp|gif)$/i.test(file.name);
      var info = { kind: isVid ? "video" : isImg ? "image" : "other", frames: [], w: 0, h: 0, d: 0 };
      if (!isVid && !isImg) return ok(info);
      var url = URL.createObjectURL(file), done = function () { URL.revokeObjectURL(url); ok(info); };
      var shot = function (el, w, h) { var c = document.createElement("canvas"), s = Math.min(1, 512 / Math.max(w, h)); c.width = Math.round(w * s); c.height = Math.round(h * s);
        c.getContext("2d").drawImage(el, 0, 0, c.width, c.height); return c.toDataURL("image/jpeg", 0.7); };
      if (isImg) {
        var im = new Image(); im.onload = function () { info.w = im.naturalWidth; info.h = im.naturalHeight; try { info.frames.push(shot(im, info.w, info.h)); } catch (e) {} done(); };
        im.onerror = done; im.src = url; return;
      }
      var v = document.createElement("video"), marks = [0.15, 0.5, 0.85], k = 0;
      v.muted = true; v.playsInline = true; v.preload = "auto"; v.src = url;
      var t = setTimeout(done, 15000);
      v.addEventListener("loadedmetadata", function () { info.w = v.videoWidth; info.h = v.videoHeight; info.d = v.duration || 0; v.currentTime = (info.d || 1) * marks[0]; });
      v.addEventListener("seeked", function () {
        try { info.frames.push(shot(v, info.w, info.h)); } catch (e) {}
        k++; if (k < marks.length && info.d) v.currentTime = info.d * marks[k]; else { clearTimeout(t); done(); }
      });
      v.addEventListener("error", function () { clearTimeout(t); done(); });
    });
  }

  // a best guess from the words in the file name, your note and the page you picked when uploading
  function guess(d, info) {
    var words = (d.name + " " + (d.note || "")).toLowerCase().replace(/[-_.]/g, " "), pref = CAT_HINT[d.cat] || "", best = null, score = -1;
    T.forEach(function (t) {
      if (t[0].indexOf("gal-") === 0 && info.kind !== "image") return;
      var s = t[4].split(" ").reduce(function (a, w) { return a + (w && words.indexOf(w) >= 0 ? 2 : 0); }, 0) + (pref && t[0].indexOf(pref) === 0 ? 3 : 0);
      if (/new section/.test(t[3])) s -= 1;   // an existing section wins a tie
      if (s > score) { score = s; best = t; }
    });
    if (score <= 0) best = info.kind === "image" ? T.filter(function (t) { return t[0] === "3d-realistic"; })[0] : T.filter(function (t) { return t[0] === "anim-videos"; })[0];
    var note = (d.note || "").trim(), first = note.split(/[.!?]\s/)[0];
    var vertical = info.h > info.w * 1.2;
    return { key: best[0], title: (note && first.length <= 60 ? first.replace(/[.!?]$/, "") : pretty(d.name)).slice(0, 60),
      meta: [fmtDur(info.d), vertical ? "Vertical" : ""].filter(Boolean).join(" · "),
      caption: note && note.length > 60 ? note.slice(0, 280) : (note && first.length < note.length ? note.slice(first.length + 1).trim() : CAPTION[best[0].split("-")[0]] || "") };
  }

  // optional: a free Gemini key on this device lets the AI look at the frames and fill everything in
  // Cloudflare Workers AI (on this site, /api/ai) reads the frames first; a Gemini key saved on this device is the backup
  var AI_BY = "";
  function aiFill(d, info, g) {
    if (!info.frames.length) return Promise.resolve(null);
    var list = T.map(function (t) { return t[0] + ": " + t[3]; }).join("\n");
    var prompt = "You help publish a portfolio sample for Iffy Studio (game development, animation, 3D, AI video). Look at the frames" +
      (info.kind === "video" ? " from a " + fmtDur(info.d) + " video" : " of an image") + ". File name: " + d.name + ". The owner's note: " + (d.note || "none") +
      ". Pick where it belongs from this list (use the key):\n" + list + "\nReply with JSON only: {\"key\": \"...\", \"title\": \"2-5 words, what it is\", " +
      "\"meta\": \"very short label like '15 s · Concept ad' or 'Game-ready'\", \"caption\": \"one plain sentence describing what is shown, no hype, no claims you can't see\"}";
    var ok = function (o) { if (!o || typeof o !== "object") return null; if (!T.some(function (t) { return t[0] === o.key; })) o.key = g.key; o.title = String(o.title || g.title).slice(0, 60); o.meta = String(o.meta || "").slice(0, 40); o.caption = String(o.caption || "").slice(0, 280); return o; };
    var pw = (window.__hqPass && window.__hqPass()) || sess("scout-dash-pw");
    var cf = pw ? fetch("/api/ai", { method: "POST", headers: { "Content-Type": "application/json", "X-Dash-Pass": pw }, body: JSON.stringify({ prompt: prompt, frames: info.frames }) })
      .then(function (r) { return r.ok ? r.json() : null; }).then(function (j) { var o = j && ok(j.result); if (o) AI_BY = "Cloudflare AI"; return o; }).catch(function () { return null; })
      : Promise.resolve(null);
    return cf.then(function (o) { return o || geminiFill(d, info, g).then(function (x) { if (x) AI_BY = "Gemini"; return x; }); });
  }
  function geminiFill(d, info, g) {
    var key = local("scout-gemini-key"); if (!key || !info.frames.length) return Promise.resolve(null);
    var list = T.map(function (t) { return t[0] + ": " + t[3]; }).join("\n");
    var prompt = "You help publish a portfolio sample for Iffy Studio (game development, animation, 3D, AI video). Look at the frames" +
      (info.kind === "video" ? " from a " + fmtDur(info.d) + " video" : " of an image") + ". File name: " + d.name + ". The owner's note: " + (d.note || "none") +
      ". Pick where it belongs from this list (use the key):\n" + list + "\nReply with JSON only: {\"key\": \"...\", \"title\": \"2-5 words, what it is\", " +
      "\"meta\": \"very short label like '15 s · Concept ad' or 'Game-ready'\", \"caption\": \"one plain sentence describing what is shown, no hype, no claims you can't see\"}";
    var parts = [{ text: prompt }].concat(info.frames.map(function (f) { return { inline_data: { mime_type: "image/jpeg", data: f.split(",")[1] } }; }));
    return fetch("https://generativelanguage.googleapis.com/v1beta/models/gemini-2.0-flash:generateContent?key=" + encodeURIComponent(key), {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ contents: [{ parts: parts }], generationConfig: { responseMimeType: "application/json", temperature: 0.3 } })
    }).then(function (r) { return r.ok ? r.json() : null; }).then(function (j) {
      try { var o = JSON.parse(j.candidates[0].content.parts[0].text); if (!T.some(function (t) { return t[0] === o.key; })) o.key = g.key; return o; } catch (e) { return null; }
    }).catch(function () { return null; });
  }

  var CSS = ".pub{border:1px solid var(--accent,#8b7bff);border-radius:14px;padding:12px;margin:10px 0;background:var(--panel-2,rgba(255,255,255,.04));display:grid;gap:8px}" +
    ".pub h4{margin:0;font-size:14px}.pub .fr{display:flex;gap:6px;overflow-x:auto}.pub .fr img{height:64px;border-radius:8px}" +
    ".pub label{display:grid;gap:3px;font-size:12px;color:var(--mute,#999)}.pub input,.pub select,.pub textarea{font:inherit;font-size:14px;width:100%;box-sizing:border-box}" +
    ".pub textarea{min-height:56px}.pub .row{display:flex;gap:8px;flex-wrap:wrap;align-items:center}.pub .st{font-size:13px}";
  function addCss() { if (document.getElementById("pub-css")) return; var s = document.createElement("style"); s.id = "pub-css"; s.textContent = CSS; document.head.appendChild(s); }

  function review(d) {
    addCss();
    var box = document.createElement("div"); box.className = "pub";
    box.innerHTML = "<h4>Review and publish: " + esc(d.name.replace(/^\d{4}-\d{2}-\d{2}-/, "")) + "</h4><div class=\"st\">Reading the sample…</div>";
    var at = d.el && d.el.parentNode ? d.el : null;
    if (at) at.parentNode.insertBefore(box, at.nextSibling); else (document.getElementById("ul-queue") || document.body).appendChild(box);
    inspect(d.file).then(function (info) {
      if (info.kind === "other") { box.querySelector(".st").textContent = "This kind of file can't go on the portfolio page directly (videos and images only). It stays in the inbox for Claude."; return; }
      var g = guess(d, info);
      aiFill(d, info, g).then(function (ai) {
        var v = ai || g, used = ai ? "Filled in by " + (AI_BY || "AI") + " from what's in the " + (info.kind === "video" ? "video" : "image") + ". Check it, then publish." : "Filled in from the file, its name and your note (the AI couldn't look at it this time). Check it, then publish.";
        var opts = T.filter(function (t) { return !(t[7] && info.kind !== "image"); }).map(function (t) { return "<option value=\"" + t[0] + "\"" + (t[0] === v.key ? " selected" : "") + ">" + esc(t[3]) + "</option>"; }).join("");
        box.innerHTML = "<h4>Review and publish: " + esc(d.name.replace(/^\d{4}-\d{2}-\d{2}-/, "")) + "</h4>" +
          (info.frames.length ? "<div class=\"fr\">" + info.frames.map(function (f) { return "<img src=\"" + f + "\" alt=\"\">"; }).join("") + "</div>" : "") +
          "<p class=\"st\" style=\"margin:0\">" + esc(used) + "</p>" +
          "<label>Where it goes<select data-f=\"key\">" + opts + "</select></label>" +
          "<label>Title<input data-f=\"title\" maxlength=\"60\" value=\"" + esc(v.title) + "\"></label>" +
          "<label>Short label<input data-f=\"meta\" maxlength=\"40\" value=\"" + esc(v.meta || "") + "\" placeholder=\"15 s · Concept ad\"></label>" +
          "<label>Caption<textarea data-f=\"caption\" maxlength=\"280\">" + esc(v.caption || "") + "</textarea></label>" +
          "<label style=\"display:flex;gap:8px;align-items:center\"><input type=\"checkbox\" data-f=\"first\" checked style=\"width:auto\"> Show it first in its section</label>" +
          (window.__hqUnlock ? "<label>This sample is for a pitch on hold (optional)<select data-f=\"unlock\"><option value=\"\">No</option>" + window.__hqUnlock.options().map(function (o) { return "<option value=\"" + esc(o[0]) + "\">" + esc(o[1]) + "</option>"; }).join("") + "</select></label>" : "") +
          "<div class=\"row\"><button class=\"btn primary\" type=\"button\" data-a=\"pub\">Publish to my portfolio</button><button class=\"btn\" type=\"button\" data-a=\"skip\">Not now</button></div>" +
          "<details><summary class=\"st\" style=\"cursor:pointer\">Backup AI (optional Gemini key)</summary><p class=\"st\">Cloudflare AI reads your samples already. A free Gemini key (aistudio.google.com, Get API key) is only used if Cloudflare can't. It's kept on this device only.</p>" +
          "<div class=\"row\"><input data-f=\"gkey\" type=\"password\" placeholder=\"Gemini API key\" style=\"flex:1\"><button class=\"btn sm\" type=\"button\" data-a=\"gsave\">Save</button></div></details>" +
          "<div class=\"st\" data-f=\"status\"></div>";
        box.addEventListener("click", function (e) {
          var a = e.target.closest("[data-a]"); if (!a) return;
          var f = function (n) { return box.querySelector("[data-f=\"" + n + "\"]"); }, st = f("status");
          if (a.dataset.a === "skip") { box.remove(); return; }
          if (a.dataset.a === "gsave") { local("scout-gemini-key", f("gkey").value.trim()); st.textContent = "Saved on this device. New uploads are filled in by AI."; return; }
          var t = T.filter(function (x) { return x[0] === f("key").value; })[0], title = f("title").value.trim();
          if (!title) { st.textContent = "Give it a title first."; return; }
          var spec = { src: d.src, title: title, meta: f("meta").value.trim(), caption: f("caption").value.trim(), first: f("first").checked };
          if (t[7]) spec.gallery = t[7]; else { spec.page = t[1]; spec.section = t[2]; if (t[5]) spec.section_title = t[5]; }
          a.disabled = true; st.textContent = "Publishing… (it's on your site in about 3 minutes)";
          var t0 = Date.now();
          api("/actions/workflows/publish_sample.yml/dispatches", { method: "POST", body: JSON.stringify({ ref: "main", inputs: { spec: JSON.stringify(spec) } }) })
            .then(function (r) { if (!r.ok && r.status !== 204) throw new Error("GitHub said " + r.status); if (f("unlock") && f("unlock").value && window.__hqUnlock) window.__hqUnlock.release(f("unlock").value); return watch(t0, st, t); })
            .catch(function (err) { a.disabled = false; st.textContent = "Didn't start: " + err.message; });
        });
      });
    });
  }
  function watch(t0, st, t) {
    var n = 0;
    (function poll() {
      if (++n > 90) { st.textContent = "Still publishing. A notification comes when it's done."; return; }
      api("/actions/workflows/publish_sample.yml/runs?per_page=5").then(function (r) { return r.json(); }).then(function (j) {
        var run = (j.workflow_runs || []).filter(function (x) { return new Date(x.created_at) >= t0 - 60000; }).pop();
        if (!run || run.status !== "completed") { setTimeout(poll, 6000); return; }
        if (run.conclusion === "success") st.innerHTML = "✓ Published. The site updates in a minute or two: <a href=\"" + SITE + "/" + t[1] + (t[2] ? "#" + t[2] : "") + "\" target=\"_blank\" rel=\"noopener\">see it</a>";
        else st.textContent = "Didn't publish (the job failed). Try again, or ask Claude to look.";
      }).catch(function () { setTimeout(poll, 8000); });
    })();
  }
  document.addEventListener("ul-saved", function (e) { try { review(e.detail); } catch (err) { console.error(err); } });
})();
