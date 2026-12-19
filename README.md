# Portfolio site

Live at **https://portfolio.iffystudio.site/** after a push to `main` (the Portfolio site workflow publishes `site/` to gh-pages).

## Pages

| File | Buyer | What it says |
|---|---|---|
| `index.html` | everyone | Hub: five buyer cards, full gallery, before and afters, contact |
| `games.html` | Roblox game teams | Game thumbnails, icons, key art; says plainly there are no live-listing or CTR numbers yet |
| `animation.html` | Shorts and trailer channels | The two loops, plus the honest note that 35 to 50 second pieces are new |
| `minecraft.html` | Minecraft servers and channels | Server key art, thumbnails, showcase animation |
| `thumbnails.html` | YouTube channels | Channel thumbnails, the phone-feed rules, quoted-not-posted pricing |
| `steam.html` | Steam indie developers | 22 key art and pack board pieces, plus seven invented games each with a full pack (capsules, hero, logo, stills, pack board) and a trailer with a synthesised soundtrack. Says plainly the seven games are fictional |

All pages share `style.css` and `app.js`. The Discord handle lives in `config.js`; leave it empty and the contact block hides the Discord line.

Prices are not shown on the portfolio pages; every page offers one free first piece instead. `prices.html` is a price calculator built from `site/prices.json` by `portfolio/render/make_prices_page.py`. It is not in the menu and is marked noindex until you flip `LINK_IN_MENU` in `contactbar.py` and `PUBLIC` in `make_prices_page.py`.

## Add a new thumbnail (works from your phone)
1. On GitHub open the `site/work` folder, tap **Add file -> Upload files**, pick the image, tap **Commit changes**.
2. Name it like `09-roblox-tower-of-doom.jpg` or `10-minecraft-100-days-skyblock.png`:
   the number sets the order, the first word sets the game filter, the rest becomes the caption.
3. About a minute later it is live.

Before and afters go in `site/before-after` the same way.
For a nicer caption or a format label ("VS duel", "Countdown"), add the file name to `captions.json`.
To remove a piece, delete its file.

## One time setup
Pages is on and serves the gh-pages branch, which the Portfolio site workflow updates. To publish by hand, run
**Actions -> Portfolio site -> Run workflow** once (or upload any file to `site/`).

Locally: `python site/build.py` rebuilds `works.json`, then serve `site/` with any static server.

## Steam packs
`steam.html` is written by `portfolio/render/make_steam_page.py` from the renders in `portfolio/render/out_steam` (see `portfolio/render/run_steam.js`).
The pieces live in `site/steam/` and are deliberately not in `works.json`, so they do not open the Unreal / Steam email hold in `roblox_outreach.unreal_ready()`.

## Site icon
The browser-tab icon (gold tile, dark stacked "IF over FY" in the logo font) is made by `portfolio/render/make_favicon.py` and linked from every page's head. Re-run it to change the letters (`ICON_TEXT=...`). Browsers cache icons hard, so a new one can take a while to appear.

## 3D page
`3d.html` (product renders, tabletop miniatures, environment kits) and `characters.html` (character art, finished character models, behind the model) show concept 3D work for the niches the scout targets. Both are built by `portfolio/render/make_3d_page.py` from renders made with `portfolio/render/studio3d.html` (`node run_3d.js all both`); the files live in `site/3d/`.
The designed banners (product ads, a miniatures campaign banner, stream screens) are made by `portfolio/render/premium.py` from 4K plates (`node run_plates.js`): supersampled, finished with bloom, grade, vignette and grain, then typeset. Change the copy or layout in `premium.py` and run it again, then `make_3d_page.py`.
The 3D scout's emails and ready-made messages link to these pages (character and VTuber leads go to `characters.html`) (`PAGE_FOR` in `roblox_outreach.py`, `format_3d` in `roblox_scout.py`).
The 3D pieces are deliberately NOT in `works.json`, so `threed_ready()` stays false and the 3D emails stay held. Before opening them, check that the email wording matches the page: the emails say "photoreal" product renders, "rigged VTuber models for VSeeFace and VTube Studio" and a team, while the page honestly shows stylised concept renders and says rigged models and printable sculpts are not offered yet. To open the gate on purpose, set `THREED_READY=1`.


## AI video page and character models (added)
- `ai-video.html` is built by `portfolio/render/make_ai_video_page.py` from the clips in `site/ai-video/` (an .mp4 and a poster .jpg each; edit `GROUPS` in the script to change what is shown). The page states plainly that the clips are AI generated sample work (a few concept pieces use well-known brand names as a test, and the page says so), and the clips keep their sound. `RATIO` and `CONTAIN` in the script set each clip's real frame shape.
- The "Finished character models" section of `characters.html` comes from `make_3d_page.py`. The stills and loops of the knight, anime character, harpy and rigged runner are rendered by `portfolio/render/models/run.js` from the .glb files in the iffy-portfolio repo (`MODELS=<folder with the .glb files> node run.js`). The Naija Life cast still and clip are copied from the same repo.
- `contactbar.ensure()` now also adds the "AI Video" nav link after "3D", so rebuilding any page from its template keeps it.
