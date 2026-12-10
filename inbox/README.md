# Inbox: drop your big samples here

Upload full-size videos, renders, images and models here. Tell Claude "check the inbox" and it will look at every
file, sort each one into the right page (AI Video, 3D, Animation, Steam, Roblox, Minecraft, YouTube), compress it for the web,
add it to the site and clear it out of this folder.

## How to upload
- **GitHub website:** open this folder, Add file, Upload files, drag them in, Commit. The website allows **25 MB per file**.
- **Bigger files (up to 100 MB each):** use GitHub Desktop or git: copy the files into `inbox/`, commit, push to `main`.
- Over 100 MB: trim or compress the file first, or split it in two parts.
- Put each file in `inbox/` itself or in a sub-folder named for what it is (for example `inbox/ai-video/` or `inbox/3d/`). A sub-folder is only a hint; Claude checks the content too.

## Good to know
- **Nothing here goes on the website.** The site publishes only `site/`. A file reaches the site after it has been checked and compressed.
- **This repository is public**, so anyone who finds the repo can open files in `inbox/`. Do not upload anything private, client-confidential or unreleased.
- Git keeps every file you ever commit, even after it is deleted, so the repo grows. Upload each file once and keep it to the finished cut.
- Add a note file (`inbox/notes.txt`) if you want to say who made a clip, which client it was for, or what it should be called. Without one I will use a plain placeholder title and ask you.
- Third-party work (other studios' credits, stock watermarks, real brand names) is flagged before it is published.

## Upload from the dashboard
The Portfolio tab of the dashboard has an **Upload samples** card. Pick a page (or "not sure"), add an optional note, choose files (up to about 60 MB each). Up to 100 MB each; files over 40 MB upload in parts and are joined again. They land on a separate branch named `inbox` (so big files stay out of the main history), in a sub-folder named for the page you picked. After Claude has sorted them, use **Clear the inbox** in the card to delete that branch. Your GitHub key in the Controls tab needs **Contents: Read and write** permission for this. Then tell Claude "check the inbox".

## Upload history
The upload page (`upload.html`) keeps a permanent list of every file you have uploaded (names, sizes, dates only, in `inbox-log/uploads.json`). It warns you before you upload the same file twice. **Waiting** means it is in the inbox for Claude; **Processed** means it has been sorted or the inbox was cleared.

## Marking what has been added
When Claude puts one of your clips on a page, it uses `portfolio/render/add_clip.py`, which encodes the clip for the web and **marks it "Added to portfolio"** (page, title, date, link) in your upload list in the same step. You can also mark any file yourself: tap its status in the list. Files Claude decides not to publish (a duplicate, or something that shows another creator's name or a real actor's likeness) are marked **Skipped** with the reason shown in the list.
