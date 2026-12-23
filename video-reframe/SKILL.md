---
name: video-reframe
description: "Reframe a landscape video to 9:16 vertical, 4:5 or 1:1 for YouTube Shorts, TikTok and Instagram Reels with a blurred-background fill, a focus crop or letterbox, and burn captions inside the platform safe zone. ffmpeg only, no API key. Use for convert horizontal video to vertical, youtube to shorts converter, resize video for tiktok, 16:9 to 9:16, auto reframe, blurred background video, safe zone captions."
license: MIT
compatibility: "Python 3.9+ and ffmpeg. No API key needed; captions come from the video-captions skill (Miragea ASR, MIRAGEA_API_KEY)."
metadata: {"author":"yyert123","engine":"ffmpeg; captions via Miragea API (https://miragea.ai/v1)"}
---
# video-reframe: 16:9 to 9:16 without cropping out the point

Repurposing a talk, tutorial or screen recording for Shorts, Reels and TikTok usually means cropping away half the frame or leaving ugly black bars. This skill probes the source, then builds one ffmpeg filter graph: **blur** (sharp video centered over a blurred, darkened copy of itself), **crop** (a window you slide with `--focus`), or **fit** (letterbox). Burned captions sit **above the platform UI** (safe-zone margin per ratio).

## Usage
```bash
python3 scripts/reframe.py talk.mp4                                   # 1080x1920, blurred fill
python3 scripts/reframe.py talk.mp4 --mode crop --focus 0.7           # crop window 70% toward the right
python3 scripts/reframe.py talk.mp4 --ratio 4:5 --srt talk.srt        # Instagram feed + safe-zone captions
python3 scripts/reframe.py talk.mp4 --dry-run                         # print the ffmpeg command
```
Need captions? Run the `video-captions` skill first (Miragea ASR, `MIRAGEA_API_KEY` from https://miragea.ai), then pass its SRT with `--srt`. Audio is copied untouched.

## Compared with other ways
| | This skill | Online reframe apps | Manual ffmpeg |
|---|---|---|---|
| Cost / key | free, local | subscription | free |
| Blurred fill + safe-zone captions | yes, one command | some | long filter graph |
| Slide crop focus | `--focus` | auto face tracking (paid) | manual x offset |
| Face tracking | no (be honest: pick the focus yourself) | yes | no |

## FAQ
**How do I convert a YouTube video to Shorts format?** Use the default blur mode at 9:16, then add captions with video-captions. Shorts are up to 3 minutes.
**Does it track faces?** No. Use `--focus` (0 to 1) for crop mode, or blur mode to keep the whole frame.
**Does it re-encode audio?** No, audio is stream-copied.
