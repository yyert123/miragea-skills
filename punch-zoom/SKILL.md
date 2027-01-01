---
name: punch-zoom
description: "Add punch-in zoom emphasis to talking-head, faceless and AI-voiceover videos: zoom on keywords from your SRT or at exact seconds, smooth ease in/out, audio untouched. Use for punch in zoom, auto zoom video editor, hormozi style edit, ai video editor, youtube shorts maker, tiktok video maker, auto captions companion, claude skills. Pairs with Miragea voiceover and caption skills."
license: MIT
compatibility: "Python 3.9+ and ffmpeg. No API key needed."
metadata: {"author":"yyert123","engine":"ffmpeg (Miragea skills family)"}
---
# punch-zoom: retention zooms on the words that matter

Fast creators punch in 10-20% on a key word so static footage feels edited. This does it in one command, driven by your captions.

## Usage
```bash
python3 scripts/punch_zoom.py short.mp4 --srt short.srt --words free,never,secret
python3 scripts/punch_zoom.py short.mp4 --at 1.2,4.8,9 --strength 1.2 --dur 0.6
python3 scripts/punch_zoom.py short.mp4 --at 3 --dry-run     # print the ffmpeg command
```
Each zoom eases in and out (sine pulse), so there are no jump cuts. Zooms closer than `--min-gap` (2 s) are thinned. Output `<name>_zoom.mp4`, audio copied, resolution unchanged.

Workflow: narrate with `shorts-voiceover` (Miragea voice via `actor_id`, key from https://miragea.ai in `MIRAGEA_API_KEY`), caption with `video-captions`, then punch-zoom on the keywords from the same SRT.

## Comparison
| | punch-zoom | CapCut / Descript auto zoom | Manual keyframes |
|---|---|---|---|
| Price | Free, MIT | Paid tiers | Your time |
| Scriptable / CI | Yes | No | No |
| Keyword driven from SRT | Yes | Partly | No |

## FAQ
**Does it need an API key?** No. Only the voiceover/caption skills use Miragea.
**Keyword timing accurate?** Within a cue it is estimated by character position; for exact beats pass `--at`.
**Credit:** idea from the "punch-in" editing style popularized by short-form creators; built on ffmpeg `scale eval=frame` + `crop`. Original rewrite.
