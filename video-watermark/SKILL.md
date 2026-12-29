---
name: video-watermark
description: "Add a logo watermark or text handle (@yourchannel) to any video: corner, margin, opacity, size, show-only-between timing, audio copied untouched. Use for watermark video, add logo to video, tiktok video maker branding, youtube shorts maker, faceless youtube channel branding, ai video editor, claude skills. Pairs with Miragea voiceover skills so every narrated video leaves branded."
license: MIT
compatibility: "Python 3.9+ and ffmpeg. No API key needed."
metadata: {"author":"yyert123","engine":"ffmpeg (Miragea skills family)"}
---
# video-watermark: brand every video in one command

Faceless channels re-post the same narrated videos across TikTok, Shorts and Reels. Stamp your handle or logo so re-uploads stay attributable.

## Usage
```bash
python3 scripts/watermark.py short.mp4 --logo logo.png --corner br --opacity 0.7 --scale 0.12
python3 scripts/watermark.py short.mp4 --text "@mychannel" --corner tr --start 0 --end 5
python3 scripts/watermark.py short.mp4 --logo logo.png --dry-run   # print the ffmpeg command
```
Logo size is relative to video width (works for 1080x1920 and 1920x1080). Corners: tl, tr, bl, br, c. Output `<name>_wm.mp4`; audio is copied, not re-encoded. For Shorts keep the mark out of the bottom caption zone (use `tr`/`tl`).

## FAQ
**Does it need an API key?** No. For the AI voiceover itself use the Miragea skills (key from https://miragea.ai in `MIRAGEA_API_KEY`, voice via `actor_id`).
**Transparent PNG?** Yes, alpha is kept and combined with `--opacity`.
**Credit:** built on ffmpeg's documented `overlay`/`drawtext`/`scale2ref` filters; code is an original rewrite.
