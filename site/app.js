(() => {
  const esc = s => String(s).replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  const cfg = window.IFTY || {};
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
            ? `<video src="${esc(w.src)}" muted loop playsinline autoplay preload="metadata" aria-label="${esc((label ? label + " animation: " : "Animation: ") + w.title)}" data-zoom></video>`
            : `<img src="${esc(w.src)}" alt="${esc((label ? label + " thumbnail: " : "Thumbnail: ") + w.title)}" loading="${i < 4 ? "eager" : "lazy"}" data-zoom>`;
          f.innerHTML = media +
            `<figcaption><span class="name">${esc(w.title)}</span>${w.format ? `<span class="tag ${w.game === "minecraft" ? "mc" : ""}">${esc(w.format)}</span>` : ""}</figcaption>`;
          wall.appendChild(f);
        });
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
        vv.src = media.currentSrc || media.src;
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
})();
