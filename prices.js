/* Price calculator. Reads the prices from the JSON embedded in the page (written from site/prices.json). */
(function () {
  const DATA = JSON.parse(document.getElementById("prices-data").textContent);
  const S = DATA.symbol || "$";
  const $ = id => document.getElementById(id);
  const money = n => S + (Math.round(n * 100) / 100).toLocaleString("en-US", { minimumFractionDigits: Number.isInteger(Math.round(n * 100) / 100) ? 0 : 2, maximumFractionDigits: 2 });
  const BY = Object.fromEntries(DATA.services.map(s => [s.id, s]));
  const state = { qty: {}, custom: [] };

  const tierFor = (s, q) => { let t = s.tiers[0]; for (const x of s.tiers) if (q >= x.qty) t = x; return t; };
  const nextTier = (s, q) => s.tiers.find(x => x.qty > q);
  const separately = s => Object.entries(s.includes || {}).reduce((sum, [id, n]) => sum + n * tierFor(BY[id], n).unit, 0);

  /* ---- work out the quote ---- */
  function quote() {
    const lines = []; let sub = 0, list = 0;
    for (const s of DATA.services) {
      const q = state.qty[s.id] || 0; if (!q) continue;
      const t = tierFor(s, q), total = q * t.unit, atFirst = q * s.tiers[0].unit;
      lines.push({ s, q, unit: t.unit, total, saved: atFirst - total });
      sub += total; list += atFirst;
    }
    const kinds = lines.length;
    let pct = 0; for (const r of (DATA.mix_discount || [])) if (kinds >= r.min_services && r.percent > pct) pct = r.percent;
    const mix = Math.round(sub * pct) / 100;
    const customs = state.custom.filter(c => c.hours > 0).map(c => ({ name: (c.name || "Custom service").trim() || "Custom service", hours: c.hours, total: c.hours * DATA.custom.rate }));
    const customTotal = customs.reduce((a, c) => a + c.total, 0);
    return { lines, sub, list, volumeSaved: list - sub, kinds, pct, mix, customs, customTotal, total: sub - mix + customTotal, afterMix: sub - mix };
  }

  /* ---- paint ---- */
  function build() {
    const wrap = $("pc-list"); let html = "";
    for (const g of DATA.groups) {
      const items = DATA.services.filter(s => s.group === g.id); if (!items.length) continue;
      html += `<section class="pc-group" aria-labelledby="g-${g.id}"><h2 id="g-${g.id}">${g.name}</h2><div class="pc-cards">`;
      for (const s of items) {
        const tiers = s.tiers.map((t, i) => `<li data-t="${s.id}:${i}"><b>${i === 0 ? "1" : t.qty + "+"}</b> ${S}${t.unit} each</li>`).join("");
        const combo = s.includes ? `<p class="pc-save" data-combo="${s.id}"></p>` : "";
        html += `<article class="pc-card" id="c-${s.id}" data-id="${s.id}">
          <div class="pc-top"><div><h3>${s.name}</h3><p class="pc-desc">${s.desc}</p></div>
            <div class="pc-qty" role="group" aria-label="Quantity of ${s.name}"><button type="button" data-act="dec" aria-label="Fewer">&minus;</button><output data-out="${s.id}">0</output><button type="button" data-act="inc" aria-label="More">+</button></div></div>
          <ul class="pc-tiers">${tiers}</ul>${combo}
          <p class="pc-line" data-line="${s.id}"></p></article>`;
      }
      html += `</div></section>`;
    }
    wrap.innerHTML = html;
    document.querySelectorAll("[data-combo]").forEach(p => { const s = BY[p.dataset.combo], save = separately(s) - s.tiers[0].unit; p.textContent = save > 0 ? `Saves ${money(save)} compared with buying the parts separately.` : ""; });
  }

  function paint() {
    const q = quote();
    for (const s of DATA.services) {
      const n = state.qty[s.id] || 0, card = $("c-" + s.id);
      card.classList.toggle("on", n > 0); card.querySelector(`[data-out="${s.id}"]`).textContent = n;
      const t = tierFor(s, Math.max(n, 1)); card.querySelectorAll("[data-t]").forEach(li => { const [, i] = li.dataset.t.split(":"); li.classList.toggle("now", n > 0 && s.tiers[+i] === t); });
      const line = card.querySelector(`[data-line="${s.id}"]`);
      if (!n) { line.textContent = ""; continue; }
      const total = n * t.unit, nt = nextTier(s, n);
      let msg = `${n} &times; ${S}${t.unit} = <b>${money(total)}</b>`;
      if (nt) { const more = nt.qty - n, cur = n * t.unit, then = nt.qty * nt.unit; msg += ` <span class="pc-hint">Add ${more} more and each costs ${S}${nt.unit} (${nt.qty} for ${money(then)}).</span>`; }
      line.innerHTML = msg;
    }
    /* summary */
    const rows = [];
    q.lines.forEach(l => rows.push(`<li><span>${l.q} &times; ${l.s.name}${l.saved > 0 ? ` <em>pack price ${S}${l.unit} each</em>` : ""}</span><b>${money(l.total)}</b></li>`));
    q.customs.forEach(c => rows.push(`<li><span>${esc(c.name)} <em>${c.hours} ${DATA.custom.unit}${c.hours === 1 ? "" : "s"} &times; ${S}${DATA.custom.rate}, to be confirmed</em></span><b>${money(c.total)}</b></li>`));
    $("pc-rows").innerHTML = rows.join("") || `<li class="pc-empty">Pick something on the left and the price appears here.</li>`;
    const extra = [];
    if (q.volumeSaved > 0) extra.push(`<li class="pc-good"><span>Pack prices already save you</span><b>${money(q.volumeSaved)}</b></li>`);
    if (q.pct) extra.push(`<li class="pc-good"><span>Mix discount, ${q.kinds} different services (${q.pct}% off)</span><b>&minus;${money(q.mix)}</b></li>`);
    else { const nr = (DATA.mix_discount || []).find(r => r.min_services > q.kinds); if (q.kinds && nr) extra.push(`<li class="pc-nudge">Add ${nr.min_services - q.kinds} more kind${nr.min_services - q.kinds === 1 ? "" : "s"} of service to get ${nr.percent}% off.</li>`); }
    $("pc-extra").innerHTML = extra.join("");
    const any = q.lines.length || q.customs.length;
    $("pc-total").textContent = any ? money(q.total) : S + "0";
    $("pc-total-note").textContent = q.customs.length ? "Includes custom work estimated by the hour. I confirm the final price before any work starts." : (any ? "Fixed quote. I confirm it before any work starts." : "");
    $("pc-bar-total").textContent = any ? money(q.total) : S + "0";
    document.body.classList.toggle("pc-has", !!any);
    ["pc-copy", "pc-mail", "pc-discord"].forEach(id => { $(id).disabled = !any; $(id).classList.toggle("off", !any); });
    save(); return q;
  }
  const esc = t => String(t).replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));

  /* ---- custom services ---- */
  function paintCustom() {
    const box = $("pc-customs");
    box.innerHTML = state.custom.map((c, i) => `<div class="pc-cust" data-i="${i}">
      <input type="text" maxlength="120" placeholder="What do you need? e.g. Logo for my channel" value="${esc(c.name || "")}" data-f="name" aria-label="Custom service description">
      <div class="pc-qty"><button type="button" data-f="hdec" aria-label="Fewer hours">&minus;</button><output>${c.hours}</output><button type="button" data-f="hinc" aria-label="More hours">+</button></div>
      <span class="pc-unit">${DATA.custom.unit}s</span><button type="button" class="pc-x" data-f="del" aria-label="Remove">&times;</button></div>`).join("");
  }

  /* ---- share and remember ---- */
  function save() {
    const p = new URLSearchParams();
    for (const [k, v] of Object.entries(state.qty)) if (v) p.set(k, v);
    state.custom.forEach((c, i) => p.set("c" + i, (c.name || "").replace(/[~&=#]/g, " ") + "~" + c.hours));
    const h = p.toString();
    try { history.replaceState(null, "", h ? "#" + h : location.pathname + location.search); localStorage.setItem("if-quote", h); } catch (e) {}
  }
  function load() {
    let h = location.hash.replace(/^#/, ""); if (!h) { try { h = localStorage.getItem("if-quote") || ""; } catch (e) {} }
    const p = new URLSearchParams(h);
    for (const [k, v] of p) {
      if (BY[k]) state.qty[k] = Math.max(0, Math.min(99, parseInt(v, 10) || 0));
      else if (/^c\d+$/.test(k)) { const [name, hrs] = v.split("~"); state.custom.push({ name: name || "", hours: Math.max(1, Math.min(200, parseInt(hrs, 10) || 1)) }); }
    }
  }

  /* ---- the quote as text ---- */
  function text() {
    const q = quote(); const L = [];
    L.push("Quote request from the Iffy Studio price page", "");
    q.lines.forEach(l => L.push(`- ${l.q} x ${l.s.name}: ${money(l.total)} (${S}${l.unit} each)`));
    q.customs.forEach(c => L.push(`- Custom: ${c.name}, ${c.hours} ${DATA.custom.unit}${c.hours === 1 ? "" : "s"}: about ${money(c.total)} (to be confirmed)`));
    if (q.volumeSaved > 0) L.push("", `Pack prices save: ${money(q.volumeSaved)}`);
    if (q.pct) L.push(`Mix discount (${q.pct}%): -${money(q.mix)}`);
    L.push("", `Total: ${money(q.total)}${q.customs.length ? " (custom work to be confirmed)" : ""}`, "", "My project / links:");
    return L.join("\n");
  }
  const toast = m => { const t = $("pc-toast"); t.textContent = m; t.classList.add("on"); clearTimeout(toast.h); toast.h = setTimeout(() => t.classList.remove("on"), 2600); };
  async function copy(s, okMsg) { try { await navigator.clipboard.writeText(s); toast(okMsg); } catch (e) { const ta = document.createElement("textarea"); ta.value = s; document.body.appendChild(ta); ta.select(); try { document.execCommand("copy"); toast(okMsg); } catch (x) { toast("Could not copy. Select the text in the quote instead."); } ta.remove(); } }

  /* ---- events ---- */
  document.addEventListener("click", e => {
    const b = e.target.closest("button"); if (!b) return;
    const card = b.closest(".pc-card");
    if (card && b.dataset.act) { const id = card.dataset.id, n = state.qty[id] || 0; state.qty[id] = Math.max(0, Math.min(99, n + (b.dataset.act === "inc" ? 1 : -1))); paint(); return; }
    const row = b.closest(".pc-cust");
    if (row) { const c = state.custom[+row.dataset.i];
      if (b.dataset.f === "hinc") c.hours = Math.min(200, c.hours + 1);
      else if (b.dataset.f === "hdec") c.hours = Math.max(1, c.hours - 1);
      else if (b.dataset.f === "del") state.custom.splice(+row.dataset.i, 1);
      paintCustom(); paint(); return; }
    if (b.id === "pc-add") { state.custom.push({ name: "", hours: 2 }); paintCustom(); paint(); const i = document.querySelector(".pc-cust:last-child input"); if (i) i.focus(); return; }
    if (b.id === "pc-clear") { state.qty = {}; state.custom = []; paintCustom(); paint(); return; }
    if (b.id === "pc-copy") copy(text(), "Quote copied. Paste it in a message to me.");
    if (b.id === "pc-discord") copy(text(), "Quote copied. Now paste it to iffy_studio on Discord.");
    if (b.id === "pc-bar-go") $("contact").scrollIntoView({ behavior: "smooth", block: "start" });
  });
  document.addEventListener("input", e => { const row = e.target.closest(".pc-cust"); if (row && e.target.dataset.f === "name") { state.custom[+row.dataset.i].name = e.target.value; paint(); } });
  $("pc-mail").addEventListener("click", () => { const email = (window.IFTY && window.IFTY.email) || "samuel@iffystudio.site"; location.href = `mailto:${email}?subject=${encodeURIComponent("Quote request: " + $("pc-total").textContent)}&body=${encodeURIComponent(text())}`; });

  load(); build(); paintCustom(); paint();
})();
