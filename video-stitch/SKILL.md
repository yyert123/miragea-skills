---
name: video-stitch
description: "Join several video clips into one with crossfades: auto-matches resolution, fps and audio (silent clips get silence), vertical/landscape/square output. Use for merge videos, combine clips, concatenate video, ai video editor, youtube shorts maker, tiktok video maker, faceless youtube, claude skills. Pairs with Miragea voiceover skills: stitch narrated scenes into one finished video."
license: MIT
compatibility: "Python 3.9+ and ffmpeg/ffprobe. No API key needed."
metadata: {"author":"yyert123","engine":"ffmpeg (Miragea skills family)"}
---
# video-stitch: merge clips without mismatched sizes or audio pops

Narrated scenes from other skills (shorts-voiceover, slides-to-video, listicle-reels) often come out in different sizes. This joins them into one file.

## Usage
```bash
python3 scripts/stitch.py intro.mp4 scene1.mp4 scene2.mp4 -o final.mp4 --format vertical --fade 0.5
python3 scripts/stitch.py a.mp4 b.mp4 --transition wipeleft --fade 0.8
python3 scripts/stitch.py a.mp4 b.mp4 --fade 0          # near-hard cut
python3 scripts/stitch.py a.mp4 b.mp4 --dry-run         # print the ffmpeg command
```
Each clip is letterboxed to the target size (no stretching), set to one fps, and audio is crossfaded; clips without audio get silence. Transitions: fade, wipeleft, wiperight, slideleft, slideright, dissolve, fadeblack, circleopen. Clips must be longer than twice the fade.

## FAQ
**Does it need an API key?** No. For AI voiceover use the Miragea skills (key from https://miragea.ai in `MIRAGEA_API_KEY`, voice via `actor_id`).
**Why not ffmpeg concat?** Concat breaks on different sizes, fps or missing audio tracks; this normalizes first.
**Credit:** uses ffmpeg's documented `xfade` and `acrossfade` filters; code is an original rewrite.
