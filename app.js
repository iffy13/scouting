(() => {
  const esc = s => String(s).replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  const cfg = window.IFTY || {};
  // Page views for the dashboard, counted on this site itself (/api/hit): no cookies, no outside service. The r= code in
  // links from your emails tells the dashboard which lead opened your samples; it's a short hash, never the email itself.
  try {
    const ref = new URLSearchParams(location.search).get("r");
    const page = location.pathname.replace(/^\/scouting/, "") || "/";
    const body = JSON.stringify({ p: page, r: ref && /^[0-9a-f]{7}$/.test(ref) ? ref : "", f: document.referrer || "" });
    if (location.protocol === "https:" && !/github\.io$/.test(location.hostname)) {
      if (!(navigator.sendBeacon && navigator.sendBeacon("/api/hit", new Blob([body], { type: "text/plain" }))))
        fetch("/api/hit", { method: "POST", body, keepalive: true }).catch(() => {});
    }
  } catch (e) {}
  const GAMEDEV = new Set(["unreal", "steam", "key-art", "3d"]);
  const GAMING = new Set(["fortnite", "valorant", "gaming"]);
  document.querySelectorAll("[data-discord]").forEach(el => {
    if (cfg.discord) el.textContent = cfg.discord;
    else { const holder = el.closest(".dc"); if (holder) holder.hidden = true; }
  });

  const here = location.pathname.split("/").pop() || "index.html";
  document.querySelectorAll(".nav a").forEach(a => {
    if (a.getAttribute("href") === here) a.setAttribute("aria-current", "page");
  });
  { /* the menu: dropdown groups on desktop; on phones a Menu button opens a full-screen list */
    const dds = [...document.querySelectorAll(".nav .dd")], top = document.querySelector("header.top"), btn = document.querySelector(".menu-btn");
    const phone = window.matchMedia("(max-width: 720px)");
    dds.forEach(d => { if (d.querySelector('a[aria-current="page"]')) d.classList.add("cur"); d.addEventListener("toggle", () => { if (!phone.matches && d.open) dds.forEach(o => { if (o !== d) o.open = false; }); }); });
    const setMenu = open => {
      if (!top || !btn) return;
      top.classList.toggle("menu-open", open); document.body.classList.toggle("menu-lock", open);
      btn.setAttribute("aria-expanded", String(open)); btn.setAttribute("aria-label", open ? "Close menu" : "Open menu");
      if (open) document.documentElement.style.setProperty("--hdr", Math.round(top.getBoundingClientRect().bottom) + "px");
      dds.forEach(d => { d.open = open && phone.matches; });
    };
    if (btn) btn.addEventListener("click", () => setMenu(!top.classList.contains("menu-open")));
    document.querySelectorAll(".nav a").forEach(l => l.addEventListener("click", () => { if (phone.matches) setMenu(false); }));
    phone.addEventListener("change", () => setMenu(false));
    document.addEventListener("click", e => { if (!phone.matches && !e.target.closest(".nav")) dds.forEach(o => { o.open = false; }); });
    document.addEventListener("keydown", e => { if (e.key !== "Escape") return; if (phone.matches) { setMenu(false); if (btn) btn.focus(); } else dds.forEach(o => { if (o.open) { o.open = false; const s = o.querySelector("summary"); if (s) s.focus(); } }); });
  }

  fetch("works.json", { cache: "no-store" }).then(r => r.json()).then(d => {
    if ((d.work || []).some(w => GAMING.has(w.game))) document.querySelectorAll('[data-needs="gaming"]').forEach(el => { el.hidden = false; });
  }).catch(() => {});

  const page = document.body.dataset.gallery || "all";
  const skip = document.body.dataset.skip || "";
  const wall = document.getElementById("wall");
  const ba = document.getElementById("ba");
  const keep = w => {
    if (skip && w.src === skip) return false;
    if (page === "roblox") return w.game === "roblox" && !w.video;
    if (page === "minecraft") return w.game === "minecraft" && !w.video;
    if (page === "channel") return !w.video;
    if (page === "gaming") return GAMING.has(w.game) && !w.video;
    return true;
  };

  if (wall || ba) {
    fetch("works.json", { cache: "no-store" }).then(r => r.json()).then(data => {
      if (wall) {
        let s = 20261201;
        const rnd = () => (s = (s * 1664525 + 1013904223) >>> 0) / 4294967296;
        const pool = (data.work || []).filter(keep);
        const hs = document.getElementById("heroShot"); if (hs && pool[0]) { hs.querySelector("img").src = pool[0].src; hs.hidden = false; }
        const gd = document.getElementById("chip-gamedev"); if (gd) gd.hidden = !(data.work || []).some(w => GAMEDEV.has(w.game));
        for (let i = pool.length - 1; i > 0; i--) {
          const j = Math.floor(rnd() * (i + 1));
          [pool[i], pool[j]] = [pool[j], pool[i]];
        }
        pool.forEach((w, i) => {
          const f = document.createElement("figure");
          f.className = "piece";
          f.dataset.game = w.game;
          const label = w.game === "minecraft" ? "Minecraft" : (w.game === "roblox" ? "Roblox" : (GAMEDEV.has(w.game) ? "Unreal & Steam" : (w.game === "fortnite" ? "Fortnite" : (w.game === "valorant" ? "Valorant" : ""))));
          const media = w.video
            ? `<video data-src="${esc(w.src)}" muted loop playsinline preload="none" aria-label="${esc((label ? label + " animation: " : "Animation: ") + w.title)}" data-zoom></video>`
            : `<img src="${esc(w.src)}" alt="${esc((label ? label + " thumbnail: " : "Thumbnail: ") + w.title)}" loading="${i < 4 ? "eager" : "lazy"}" data-zoom>`;
          f.innerHTML = media +
            `<figcaption><span class="name">${esc(w.title)}</span>${w.format ? `<span class="tag ${w.game === "minecraft" ? "mc" : ""}">${esc(w.format)}</span>` : ""}</figcaption>`;
          wall.appendChild(f);
        });
        lazyClips(wall);
      }
      if (ba) {
        (data.beforeAfter || [])
          .filter(b => page === "roblox" ? b.game === "roblox" : page === "minecraft" ? b.game === "minecraft" : true)
          .forEach(b => {
          const im = document.createElement("img");
          im.src = b.src;
          im.alt = "Before and after: " + b.title;
          im.loading = "lazy";
          im.dataset.zoom = "";
          ba.appendChild(im);
        });
      }
    }).catch(() => {
      if (wall) wall.innerHTML = '<p class="lede">The gallery could not load. Refresh the page to try again.</p>';
    });
  }

  /* animation clips load and play only when they scroll near the screen, and pause when they leave it.
     They are muted demo loops, which are the content of the page, so they play even when the phone has "remove animations" on.
     A tap pauses or plays one; if the browser blocks autoplay, the normal player controls appear instead. */
  function tryPlay(v) { const p = v.play(); if (p && p.catch) p.catch(() => { v.controls = true; }); }
  function lazyClips(root) {
    const clips = root.querySelectorAll("video[data-src]");
    if (!clips.length) return;
    clips.forEach(v => v.addEventListener("click", () => { if (v.controls) return; if (v.paused) tryPlay(v); else v.pause(); }));
    if (!("IntersectionObserver" in window)) { clips.forEach(v => { v.src = v.dataset.src; v.autoplay = true; }); return; }
    const io = new IntersectionObserver(es => es.forEach(e => {
      const v = e.target;
      if (e.isIntersecting) { if (!v.getAttribute("src")) v.src = v.dataset.src; tryPlay(v); }
      else v.pause();
    }), { rootMargin: "200px" });
    clips.forEach(v => { v.style.cursor = "pointer"; io.observe(v); });
  }
  lazyClips(document);

  const chips = document.querySelectorAll(".chip");
  chips.forEach(c => c.addEventListener("click", () => {
    chips.forEach(x => x.setAttribute("aria-pressed", String(x === c)));
    document.querySelectorAll("#wall .piece").forEach(p => {
      const f = c.dataset.f;
      p.hidden = f !== "all" && (f === "video" ? !p.querySelector("video") : f === "gamedev" ? !GAMEDEV.has(p.dataset.game) : p.dataset.game !== f);
    });
  }));

  const dlg = document.getElementById("viewer");
  if (dlg) {
    const vi = document.getElementById("viewerImg");
    const vv = document.getElementById("viewerVid");
    document.addEventListener("click", e => {
      const media = e.target.closest("[data-zoom]");
      if (!media) return;
      if (media.tagName === "VIDEO") {
        vi.hidden = true;
        vv.hidden = false;
        const full = media.dataset.full;
        vv.src = full || media.currentSrc || media.src || media.dataset.src;
        vv.muted = !full;
        vv.loop = !full;
        vv.play().catch(() => {});
      } else {
        vv.hidden = true;
        vv.pause();
        vi.hidden = false;
        vi.src = media.src;
        vi.alt = media.alt || "";
      }
      if (dlg.showModal) dlg.showModal(); else dlg.setAttribute("open", "");
    });
    const close = document.getElementById("close");
    if (close) close.addEventListener("click", () => { dlg.close ? dlg.close() : dlg.removeAttribute("open"); });
    dlg.addEventListener("click", e => { if (e.target === dlg) dlg.close(); });
    dlg.addEventListener("close", () => { vv.pause(); vv.removeAttribute("src"); vv.load(); });
  }

  const copy = document.getElementById("copy");
  if (copy) copy.addEventListener("click", () => {
    const t = document.getElementById("addr").textContent;
    const n = document.getElementById("copyNote");
    const select = () => {
      const r = document.createRange();
      r.selectNodeContents(document.getElementById("addr"));
      const s = getSelection();
      s.removeAllRanges();
      s.addRange(r);
      n.textContent = "Selected. Press Copy on your keyboard or menu.";
    };
    try {
      navigator.clipboard.writeText(t).then(() => { n.textContent = "Email copied."; }, select);
    } catch (_) { select(); }
  });

  const playBtn = document.querySelector("[data-play]");
  if (playBtn) playBtn.addEventListener("click", () => {
    const v = document.getElementById("leadVid");
    if (v) { v.play().catch(() => {}); }
  });

  /* hero reel: auto-advancing best work, dots, swipe; stops for reduced motion, hover, focus and hidden tabs */
  document.querySelectorAll("[data-reel]").forEach(reel => {
    const slides = [...reel.querySelectorAll(".slide")], label = reel.querySelector(".reel-label"), box = reel.querySelector(".reel-dots");
    const reduce = matchMedia("(prefers-reduced-motion: reduce)").matches;
    let i = 0, timer = null, paused = false, swiped = false, x0 = null;
    slides.forEach((s, k) => {
      const b = document.createElement("button");
      b.type = "button"; b.className = "reel-dot"; b.setAttribute("aria-label", "Show " + s.dataset.label);
      b.addEventListener("click", () => { show(k); restart(); });
      box.appendChild(b);
      const v = s.querySelector("video");
      if (v) { s.classList.add("is-video"); if (!v.dataset.full) s.classList.add("silent"); }
    });
    const dots = [...box.children];
    function show(n) {
      i = (n + slides.length) % slides.length;
      slides.forEach((s, k) => {
        const on = k === i, v = s.querySelector("video");
        s.classList.toggle("is-on", on); s.setAttribute("aria-hidden", String(!on));
        if (v) { if (on) { v.preload = "auto"; v.play().catch(() => {}); } else v.pause(); }
      });
      dots.forEach((d, k) => d.setAttribute("aria-current", String(k === i)));
      label.textContent = slides[i].dataset.label;
    }
    function restart() { clearInterval(timer); if (reduce || slides.length < 2) return; timer = setInterval(() => { if (!paused && !document.hidden) show(i + 1); }, 5500); }
    ["mouseenter", "focusin"].forEach(t => reel.addEventListener(t, () => { paused = true; }));
    ["mouseleave", "focusout"].forEach(t => reel.addEventListener(t, () => { paused = false; }));
    reel.addEventListener("pointerdown", e => { x0 = e.clientX; swiped = false; });
    reel.addEventListener("pointerup", e => { if (x0 !== null && Math.abs(e.clientX - x0) > 40) { swiped = true; show(i + (e.clientX < x0 ? 1 : -1)); restart(); } x0 = null; });
    reel.addEventListener("click", e => { if (swiped) { e.stopPropagation(); e.preventDefault(); swiped = false; } }, true);
    show(0); restart();
  });

  /* contact bar: values from config.js, empty ones hidden, copy buttons */
  document.querySelectorAll(".contactbar .cb-item").forEach(it => {
    const code = it.querySelector("code"), btn = it.querySelector(".cb-copy"), v = cfg[it.dataset.kind];
    if (v) code.textContent = v;
    it.hidden = !code.textContent.trim();
    btn.addEventListener("click", () => {
      const text = code.textContent.trim(), done = () => { btn.textContent = "Copied"; setTimeout(() => { btn.textContent = "Copy"; }, 1600); };
      const select = () => { const r = document.createRange(); r.selectNodeContents(code); const s = getSelection(); s.removeAllRanges(); s.addRange(r); btn.textContent = "Selected"; setTimeout(() => { btn.textContent = "Copy"; }, 1600); };
      try { navigator.clipboard.writeText(text).then(done, select); } catch (_) { select(); }
    });
  });

  /* "Send a brief": an email with the useful questions already in it, so buyers do not face a blank message */
  document.querySelectorAll("[data-brief]").forEach(a => {
    const to = cfg.email || "samuel@iffystudio.site", topic = a.dataset.topic || "Game art";
    const dev = topic === "Game development";
    const body = ["Hi,", "", "I'd like help with: " + topic, "", dev ? "Platform (Roblox, FiveM, UEFN, Minecraft, Unreal, Discord):" : "My game or channel (link):", "",
      dev ? "What I need built or fixed (scripts, systems, a whole game):" : "What I need (for example capsule, thumbnail, trailer, animation):", "",
      "Deadline:", "", "Budget in USD (optional):", "", "Anything I should look at (references, style, existing art):", "", "Thanks,"].join("\r\n");
    a.href = "mailto:" + to + "?subject=" + encodeURIComponent("Brief: " + topic) + "&body=" + encodeURIComponent(body);
  });

  /* Discord button in the header: copies the handle */
  document.querySelectorAll(".hdr-discord").forEach((b) => {
    const k = b.querySelector(".hd-k"), v = b.querySelector(".hd-v");
    if (cfg.discord) v.textContent = cfg.discord;
    b.addEventListener("click", () => {
      const done = () => { k.textContent = "Copied"; setTimeout(() => { k.textContent = "Discord"; }, 1600); };
      try { navigator.clipboard.writeText(v.textContent.trim()).then(done, () => { k.textContent = "Select it"; }); } catch (_) { k.textContent = "Select it"; }
    });
  });

  /* sticky contact bar on phones: appears once the top contact bar has scrolled away */
  const sticky = document.getElementById("stickybar"), topbar = document.querySelector(".contactbar");
  if (sticky && topbar && "IntersectionObserver" in window) {
    const sd = sticky.querySelector(".sb-discord"), scode = sd.querySelector("code"), scopy = sd.querySelector(".sb-copy");
    if (cfg.discord) scode.textContent = cfg.discord;
    sd.addEventListener("click", () => {
      const text = scode.textContent.trim(), done = () => { scopy.textContent = "Copied"; setTimeout(() => { scopy.textContent = "Copy"; }, 1600); };
      try { navigator.clipboard.writeText(text).then(done, () => { scopy.textContent = "Select"; }); } catch (_) { scopy.textContent = "Select"; }
    });
    new IntersectionObserver(([e]) => {
      const on = !e.isIntersecting && e.boundingClientRect.top < 0;
      sticky.classList.toggle("on", on); document.body.classList.toggle("has-sticky", on);
    }).observe(topbar);
  }
})();
