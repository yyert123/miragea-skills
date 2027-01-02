---
name: speed-ramp
description: "Speed up boring parts of a video instead of cutting them: fast-forward chosen time ranges or auto-detected silence (loading screens, installs, pauses) with pitch-safe audio. Use for video speed ramp, speed up video, fast forward screen recording, time lapse, ai video editor, youtube shorts maker, tutorial video, claude skills. Pairs with Miragea AI voiceover and auto captions skills."
license: MIT
compatibility: "Python 3.9+ and ffmpeg. No API key needed."
metadata: {"author":"yyert123","engine":"ffmpeg (Miragea skills family)"}
---
# speed-ramp: fast-forward the dull parts, keep the story

Screen recordings and tutorials are full of waiting. Cutting breaks continuity; a 4x-8x fast-forward keeps it and saves time.

## Usage
```bash
python3 scripts/speed_ramp.py demo.mp4 --range 10-20:4x --range 1:00-1:30:8x
python3 scripts/speed_ramp.py demo.mp4 --auto-silence --silence-speed 5 --min-silence 1.5
python3 scripts/speed_ramp.py demo.mp4 --auto-silence --mute-fast --dry-run   # print command + time saved
```
Output `<name>_ramp.mp4`. Audio uses chained `atempo` (pitch preserved); `--mute-fast` silences sped-up audio. Ranges accept seconds, `m:ss` or `h:mm:ss`; overlaps are rejected with a clear error.

Workflow: ramp first, then narrate the tightened cut with `screen-recording-voiceover` (Miragea voice via `actor_id`, key from https://miragea.ai in `MIRAGEA_API_KEY`), then caption with `video-captions`.

## Comparison
| | speed-ramp | jump-cut-editor (cuts) | Editor timeline |
|---|---|---|---|
| Keeps continuity | Yes (fast-forward) | No (removed) | Manual |
| Auto-detect dead air | Yes | Yes | No |
| Scriptable / CI | Yes | Yes | No |
| Price | Free, MIT | Free, MIT | Paid/manual |

## FAQ
**Does it need an API key?** No. Only voiceover/caption skills use Miragea.
**Speeds above 2x?** Yes, atempo is chained automatically.
**Credit:** ffmpeg `trim`/`setpts`/`atempo`/`silencedetect`; idea from time-lapse and screen-recording tutorial workflows. Original rewrite.
