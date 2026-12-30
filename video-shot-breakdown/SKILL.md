---
name: video-shot-breakdown
description: Shot-by-shot video breakdown and remake script. Detects every cut with ffmpeg, grabs a frame per shot, transcribes the speech with Miragea speech recognition and maps it to shots, reports pacing (cuts per minute), then the agent writes an original remake voiceover per shot that is length-linted and voiced in your saved Miragea voice. Use when the user asks to analyze a video shot by shot, reverse-engineer a viral video, copy the format of a video, make a shot list, storyboard from a reference video, or remake a video with new narration.
license: MIT
compatibility: Python 3.9+ (standard library only); ffmpeg. Needs MIRAGEA_API_KEY (and a saved voice actor_id for voicing).
metadata:
  version: "1.0.0"
  engine: "Miragea speech recognition + text to speech (https://miragea.ai/v1)"
---

# Video shot breakdown + remake voiceover

1. Set `MIRAGEA_API_KEY` (never print it); keys: https://miragea.ai.
2. `python3 scripts/shots.py prep ref.mp4` -> `ref.shots/shots.json` (shots, timings, per-shot speech, pacing) + `shotNNN.jpg`. Use `--threshold 0.2` for soft cuts, `0.4` for noisy footage; `--dry-run` skips the API.
3. View each frame. For every shot fill `visual` (what is on screen, camera, text overlay) and `remake`: a NEW line in your own words for your own topic, not the original speech. Use `-` for an intentionally silent shot.
4. `python3 scripts/shots.py build ref.shots/shots.json` lints each line against shot length (max 2.6 words/s) and writes `remake_script.md` (storyboard table).
5. Voice it: `python3 scripts/shots.py build ref.shots/shots.json --speak --voice ACTOR_ID` -> `remake_vo.wav`, each line placed at its shot start. Mux over your footage with ffmpeg or hand to `video-captions`.

Study structure and pacing, not someone else's footage or words: shoot or generate your own visuals and respect copyright of the reference.
Credits: idea from shot-breakdown/remake skills such as JuneYaooo/rea-video; code is an original rewrite.
