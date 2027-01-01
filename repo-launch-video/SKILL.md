---
name: repo-launch-video
description: Turn a GitHub README into a narrated launch video (open source launch video, product demo intro, GitHub repo promo video, Product Hunt video, explainer for a developer tool) in your own cloned AI voice. Auto-extracts name, tagline, features and install command, then renders intro, feature and install cards with voiceover and SRT; 16:9, 9:16 or 1:1. No editing, no script writing. Use when the user says make a launch video for my repo, promo video for my project, or announce my open source tool. Claude, Codex, Cursor skill.
license: MIT
compatibility: Python 3.9+ and ffmpeg (drawtext) on PATH. Needs MIRAGEA_API_KEY and a saved Miragea voice (actor_id).
metadata:
  version: "1.0.0"
  engine: "Miragea text to speech (https://miragea.ai/v1)"
---

# Repo Launch Video (README to narrated promo)

## Steps
1. Check `MIRAGEA_API_KEY` is set (never print it). Free key: https://miragea.ai. Set `MIRAGEA_ACTOR_ID` to your saved voice (or pass `--voice`).
2. Make sure the README has `# Name`, a one-sentence tagline under it, bullets under `## Features`, and a fenced install command under `## Install` (see `examples/README.md`).
3. Dry run (prints every spoken line and lint): `python scripts/launch.py README.md --dry-run`
4. Render: `python scripts/launch.py README.md -o launch.mp4` (`--format 9:16` for Shorts/Reels). An SRT is written next to it.
5. Check one frame per card; pair with `screen-recording-voiceover` for real UI footage.

## FAQ
- Free TTS? No, every line uses Miragea in your voice.
- No saved voice? A clear error explains how (POST /v1/actors, a voice you own).
- Long feature list? The first 4 bullets are used; edit the README section to choose.

Credit: inspired by the launch-video agent skills trending on GitHub (Brag, cinetic); code written from scratch.
