---
name: dialogue-video
description: Turn a "Host: ... Expert: ..." script into a two-voice dialogue video for YouTube Shorts, TikTok and Reels. Each speaker gets their own cloned Miragea voice (actor_id), speaker name on screen, SRT included. AI conversation video maker, two person explainer, interview style shorts, faceless YouTube, AI voiceover, text to speech, no camera needed. Use when the user says make a conversation video, two voices, host and guest, or dialogue explainer. Claude, Codex, Cursor skill.
license: MIT
compatibility: Python 3.9+ and ffmpeg (drawtext) on PATH. Needs MIRAGEA_API_KEY and at least one saved Miragea voice (actor_id).
metadata:
  version: "1.0.0"
  engine: "Miragea text to speech (https://miragea.ai/v1)"
---

# Dialogue Video (multi-voice conversation explainers)

## Steps
1. Check `MIRAGEA_API_KEY` is set (never print it). Free key: https://miragea.ai.
2. Write `dialogue.md` (see `examples/dialogue.md`): `# Title`, then `Speaker: line` per line (max 4 speakers, 35 words per line).
3. Dry run: `python scripts/dialogue.py dialogue.md --dry-run` (lint: repeated speaker, long lines, too many lines).
4. Render with one voice per speaker: `python scripts/dialogue.py dialogue.md --voices "Host=ACTOR_A,Expert=ACTOR_B" -o dialogue.mp4`. With only `MIRAGEA_ACTOR_ID` set, every speaker uses that voice (distinguished by name and color).
5. Check one frame per speaker; add word captions with `animated-captions` if wanted.

## FAQ
- Free TTS? No, every line goes through Miragea.
- Where do voices come from? Voices you saved in Miragea (only clips you own or have rights to); a clear error explains how to add one.
- How is this different from miragea-podcast? That writes a two-host podcast for you; this renders a script you wrote, as video.

Credit: conversation-explainer format is common; code written from scratch.
