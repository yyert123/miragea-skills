---
name: mistakes-reels
description: Turn a markdown list of common mistakes and their fixes into a faceless "mistakes to avoid" video for YouTube Shorts, TikTok and Instagram Reels. Each mistake gets a numbered card and is narrated with its fix in your own cloned voice, fade transitions, SRT included. Mistakes to avoid video maker, faceless YouTube, AI voiceover, text to speech, no camera needed. Use when the user says make a common mistakes video. Claude, Codex, Cursor skill.
license: MIT
compatibility: Python 3.9+ and ffmpeg (drawtext) on PATH. Needs MIRAGEA_API_KEY and a saved Miragea voice (actor_id).
metadata:
  version: "1.0.0"
  engine: "Miragea text to speech (https://miragea.ai/v1)"
---

# Mistakes Reels (mistakes-to-avoid Shorts in your voice)

## Steps
1. Check `MIRAGEA_API_KEY` is set (never print it). Free key: https://miragea.ai. Set `MIRAGEA_ACTOR_ID` to your saved voice (or pass `--voice`).
2. Write `mistakes.md` (see `examples/mistakes.md`): `# Title`, then `## Mistake 1: short title` followed by the fix (40 words max).
3. Dry run: `python scripts/mistakes.py mistakes.md --dry-run` (lint: long titles, missing or long fixes, over 7 mistakes).
4. Render: `python scripts/mistakes.py mistakes.md -o mistakes.mp4` (9:16 default; `--format 16:9` or `1:1`).
5. Check one frame per card; add word captions with `animated-captions` if wanted.

## FAQ
- Free TTS? No, every line goes through Miragea in your voice.
- No saved voice? A clear error explains how to create one (POST /v1/actors, a voice you own).
- Why 7 mistakes max? Shorts under about 60 seconds hold viewers.

Credit: the mistakes-to-avoid format is common; code written from scratch (adapted from this repo's howto-steps-reels).
