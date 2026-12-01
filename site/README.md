# Portfolio site

Live at **https://iffy13.github.io/scouting/** after a push to `main` (the Portfolio site workflow publishes `site/` to gh-pages).

## Pages

| File | Buyer | What it says |
|---|---|---|
| `index.html` | everyone | Hub: four buyer cards, full gallery, before and afters, contact |
| `games.html` | Roblox game teams | Game thumbnails, icons, key art; says plainly there are no live-listing or CTR numbers yet |
| `animation.html` | Shorts and trailer channels | The two loops, plus the honest note that 35 to 50 second pieces are new |
| `minecraft.html` | Minecraft servers and channels | Server key art, thumbnails, showcase animation |
| `thumbnails.html` | YouTube channels | Channel thumbnails, the phone-feed rules, quoted-not-posted pricing |

All pages share `style.css` and `app.js`. The Discord handle lives in `config.js`; leave it empty and the contact block hides the Discord line.

Prices are deliberately not published. Every page offers one free first piece instead.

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
