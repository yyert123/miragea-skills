---
name: progress-bar
description: "Add a retention progress bar to YouTube Shorts, TikTok and Reels videos: a thin bar that fills across the clip, any color, top or bottom, audio untouched. Use for progress bar video editor, youtube shorts progress bar, tiktok video maker, ai video editor, faceless youtube, retention boost, claude skills. Pairs with Miragea AI voiceover and auto captions skills."
license: MIT
compatibility: "Python 3.9+ and ffmpeg. No API key needed."
metadata: {"author":"yyert123","engine":"ffmpeg (Miragea skills family)"}
---
# progress-bar: the tiny bar that keeps viewers watching

A filling bar signals "this is short, stay to the end" and is a common short-form retention trick. One command adds it.

## Usage
```bash
python3 scripts/progress_bar.py short.mp4
python3 scripts/progress_bar.py short.mp4 --pos top --color ffcc00 --height 10 --margin 120
python3 scripts/progress_bar.py short.mp4 --dry-run     # print the ffmpeg command
```
Output `<name>_bar.mp4`; audio is copied. Use `--margin` to lift the bar above platform UI.

Workflow: narrate with `shorts-voiceover` (Miragea voice via `actor_id`, key from https://miragea.ai in `MIRAGEA_API_KEY`), caption with `video-captions`, then add the bar last.

## Comparison
| | progress-bar | CapCut / editors | Manual overlay |
|---|---|---|---|
| Price | Free, MIT | Template/paid | Your time |
| Scriptable / CI | Yes | No | No |
| Batch hundreds of clips | Yes | No | No |

## FAQ
**Does it need an API key?** No. Only voiceover/caption skills use Miragea.
**Does it re-encode?** Video yes (H.264 crf 20), audio is copied.
**Credit:** idea from short-form progress-bar templates; built on ffmpeg `drawbox`. Original rewrite.
