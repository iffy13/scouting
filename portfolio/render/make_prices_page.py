#!/usr/bin/env python3
"""Builds the price calculator page (site/prices.html) from site/prices.json.

   python3 make_prices_page.py

Change any price, pack tier, discount or combo in site/prices.json, then run this again. The page is not linked from the
menu until `LINK_IN_MENU` in contactbar.py is switched on, and it carries a noindex tag until `PUBLIC` below is True.
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
SITE = os.path.join(HERE, "..", "..", "site")
PUBLIC = False   # True = let search engines index the page

PAGE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>Prices and quote calculator | Iffy Studio</title>
<meta name="description" content="What Iffy Studio charges for thumbnails, game art, animation, 3D and game development, with a calculator for packs, combos and custom work.">
@@ROBOTS@@<link rel="canonical" href="https://portfolio.iffystudio.site/prices.html">
<meta property="og:type" content="website">
<meta property="og:site_name" content="Iffy Studio">
<meta property="og:title" content="Prices and quote calculator | Iffy Studio">
<meta property="og:description" content="Pick what you need and see the price. Pack prices and a mix discount are worked out for you.">
<meta property="og:url" content="https://portfolio.iffystudio.site/prices.html">
<meta property="og:image" content="https://portfolio.iffystudio.site/og/index.jpg?v=20261216">
<meta name="twitter:card" content="summary_large_image">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Luckiest+Guy&family=Outfit:wght@400;500;600;700&family=JetBrains+Mono:wght@500&display=swap">
<link rel="stylesheet" href="style.css">
</head>
<body class="prices">

<header class="top wrap">
  <a class="logo" href="index.html">IFFY <b>STUDIO</b></a>
  <nav class="nav" aria-label="Portfolio sections"></nav>
  <a class="btn small" href="#contact">See my quote</a>
</header>

<main class="wrap">
  <section class="pc-hero" aria-labelledby="h1">
    <p class="eyebrow">Prices</p>
    <h1 id="h1">See what it costs <span class="hl">before you ask</span></h1>
    <p class="lede">@@INTRO@@</p>
    <ul class="pc-rules">@@RULES@@</ul>
  </section>

  <div class="pc-layout">
    <div class="pc-main">
      <div id="pc-list"></div>
      <section class="pc-group" aria-labelledby="g-custom">
        <h2 id="g-custom">Something else?</h2>
        <p class="pc-desc">@@CUSTOMHINT@@</p>
        <div id="pc-customs"></div>
        <button type="button" class="btn ghost" id="pc-add">+ Add a custom service</button>
      </section>
    </div>

    <aside class="pc-summary" id="contact" aria-labelledby="sum-h">
      <h2 id="sum-h">Your quote</h2>
      <ul id="pc-rows" class="pc-rows"></ul>
      <ul id="pc-extra" class="pc-rows"></ul>
      <div class="pc-totalbox"><span>Total</span><b id="pc-total">$0</b></div>
      <p class="pc-note" id="pc-total-note"></p>
      <div class="pc-actions">
        <button type="button" class="btn" id="pc-mail" disabled>Email me this quote</button>
        <button type="button" class="btn ghost" id="pc-discord" disabled>Copy for Discord</button>
        <button type="button" class="pc-link" id="pc-copy" disabled>Copy as text</button>
        <button type="button" class="pc-link" id="pc-clear">Clear everything</button>
      </div>
      <p class="pc-note">Sending a quote request costs nothing. I reply with a fixed price and a delivery date.</p>
    </aside>
  </div>
</main>

<div class="pc-bar" aria-hidden="false"><span>Total <b id="pc-bar-total">$0</b></span><button type="button" class="btn small" id="pc-bar-go">View quote</button></div>
<div class="pc-toast" id="pc-toast" role="status"></div>

<footer class="wrap">Iffy Studio &middot; game art, animation, 3D and game development. Prices in USD.</footer>

<script type="application/json" id="prices-data">@@DATA@@</script>
<script src="config.js"></script>
<script src="app.js" defer></script>
<script src="prices.js" defer></script>
</body>
</html>
"""


def main():
    data = json.load(open(os.path.join(SITE, "prices.json"), encoding="utf-8"))
    S = data.get("symbol", "$")
    rules = []
    for r in data.get("mix_discount", []):
        rules.append(f"<li><b>{r['percent']}% off</b> when you pick {r['min_services']} or more different services</li>")
    rules.append("<li><b>Pack prices</b> drop the price per piece as you add more of the same thing</li>")
    rules.append(f"<li><b>Custom work</b> is {S}{data['custom']['rate']} per {data['custom']['unit']}, confirmed before I start</li>")
    html = (PAGE.replace("@@ROBOTS@@", "" if PUBLIC else '<meta name="robots" content="noindex">\n')
            .replace("@@INTRO@@", data["intro_note"]).replace("@@RULES@@", "".join(rules)).replace("@@CUSTOMHINT@@", data["custom"]["hint"])
            .replace("@@DATA@@", json.dumps(data, ensure_ascii=False).replace("</", "<\\/")))
    path = os.path.join(SITE, "prices.html")
    open(path, "w", encoding="utf-8").write(html)
    import contactbar, make_favicon
    contactbar.ensure(path)
    make_favicon.ensure(path)
    print("wrote site/prices.html (", len(data["services"]), "services )")


if __name__ == "__main__":
    main()
