---
name: video-to-gif
description: "Turn any video clip into a small, sharp GIF, animated WebP or silent looping MP4 with a two-pass palette, start/duration trimming, crop and a file-size warning. Use for video to gif, gif maker, product demo gif for a GitHub README, screen recording to gif, tiktok video maker previews, ai video editor, claude skills. Pairs with Miragea voiceover skills for the narrated master."
license: MIT
compatibility: "Python 3.9+ and ffmpeg. No API key needed."
metadata: {"author":"yyert123","engine":"ffmpeg (Miragea skills family)"}
---
# video-to-gif: README-ready loops from your video

Narrated demos (see `screen-recording-voiceover`, `shorts-voiceover`) are silent where people first see them: GitHub READMEs, docs, X and email. This skill cuts a loop from the master.

## Usage
```bash
python3 scripts/videogif.py demo.mp4 --start 1:05 --dur 4 --formats gif,webp,mp4 --max-mb 10 -o out
python3 scripts/videogif.py demo.mp4 --crop 800:450:100:50 --width 640 --dry-run
```
GIF uses `palettegen` + `paletteuse` (much better colors than one-pass). WebP and MP4 are 3-10x smaller; use them wherever the page allows. `--max-mb` warns when a file is too big for the host and says what to lower. Writes `gif_report.json`.

## FAQ
**Why is my GIF huge?** GIF is inefficient: lower `--width` (480 default), `--fps` (12) or `--dur`, or ship WebP/MP4.
**Does it need an API key?** No. For the voiceover on the master video use Miragea (key from https://miragea.ai in `MIRAGEA_API_KEY`, voice via `actor_id`).
**Credit:** Two-pass palette technique from ffmpeg's documented GIF recipe; code is an original rewrite.
