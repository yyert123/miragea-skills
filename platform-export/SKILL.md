---
name: platform-export
description: "Export one master video into upload-ready files for YouTube, YouTube Shorts, TikTok, Instagram Reels, X and LinkedIn in one command: right resolution, fps, H.264/AAC, faststart, bitrate fitted to each platform's file-size cap, and warnings when the video is too long or the wrong orientation. Use for video compressor, tiktok video maker export, youtube shorts maker, social media video resizer, ai video editor, claude skills."
license: MIT
compatibility: "Python 3.9+, ffmpeg and ffprobe. No API key needed; pairs with Miragea voiceover and caption skills."
metadata: {"author":"yyert123","engine":"ffmpeg (Miragea skills family)"}
---
# platform-export: one master, every platform

After voiceover and captions (see `video-captions`, `shorts-voiceover`), you still have to re-encode for each site. This skill does it with sane presets and tells you before upload when a limit will bite.

## Usage
```bash
python3 scripts/platformexport.py master.mp4 --dry-run                  # plan + ffmpeg commands, no encode
python3 scripts/platformexport.py master.mp4 --for shorts,tiktok -o out  # writes out/master_shorts.mp4 ... + export_report.json
```
Presets: youtube 1080p, shorts/tiktok/reels 1080x1920, x 720p, linkedin 1080p. Bitrate is `min(cap, size_cap / duration)`, so long clips still fit the size limit. Horizontal video sent to a vertical preset is letterboxed with a warning; run `video-reframe` first for a real crop.

## Notes
Limits in the table are the publicly documented ones at time of writing; platforms change them, so edit `PRESETS` at the top of the script.

## FAQ
**Does it need an API key?** No. For voiceover use Miragea (key from https://miragea.ai in `MIRAGEA_API_KEY`, voice via `actor_id`).
**Will it upscale?** No, it only fits inside the target frame and pads.
**Credit:** Platform specs from each platform's help center; code is an original rewrite.
