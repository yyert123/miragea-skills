---
name: youtube-seo-pack
description: YouTube SEO metadata maker. Transcribes your video with Miragea speech recognition, has the agent write a keyword-first title, description, chapters (timestamps), tags and hashtags from what is actually said, then lints every YouTube limit (title length, 3+ chapters starting at 0:00, tags under 500 characters, 3 hashtags) and writes title.txt, description.txt and tags.txt ready to paste. Use when the user asks for YouTube SEO, video title and description, chapters or timestamps, tags and hashtags, or to upload-ready metadata for a video or Short.
license: MIT
compatibility: Python 3.9+ (standard library only). Needs MIRAGEA_API_KEY for transcription (or pass --transcript).
metadata:
  version: "1.0.0"
  engine: "Miragea speech recognition (https://miragea.ai/v1)"
---

# YouTube SEO pack

Upload-ready metadata from the real transcript, not from guesses. The agent writes, the script checks.

## Steps

1. Ensure `MIRAGEA_API_KEY` is set (never print it); keys come from https://miragea.ai.
2. `python3 scripts/seo_pack.py prep video.mp4` -> `video.seo/pack.json` with timed transcript `lines`.
   Already have a transcript JSON? add `--transcript t.json` (no API call).
3. Edit `pack.json`:
   - `keyword`: one primary search phrase the video truly answers (e.g. "faceless youtube").
   - `title`: <= 70 chars, keyword near the front, a clear promise, no clickbait the video cannot keep.
   - `description`: first 2 sentences carry the keyword and the payoff (only ~150 chars show before "more").
   - `chapters`: `at` taken from the `lines` start times at real topic changes; first is `0:00`, 3+ total, 10 s+ apart.
   - `tags`: 8-15 focused tags; `hashtags`: at most 3; `links`: optional.
4. `python3 scripts/seo_pack.py build video.seo/pack.json` -> `title.txt`, `description.txt` (chapters, links, hashtags
   appended in YouTube format) and `tags.txt`. Fix every WARN; add `--strict` to fail on warnings.
5. Give the user the three files' contents to paste into YouTube Studio.

## Rules

- Use only facts from the transcript; never invent claims, numbers or links.
- Chapter titles are short (2-5 words) and describe content, not "Part 2".
- Never fabricate view or ranking promises. Voiceover for the video itself: see `shorts-voiceover` (actor_id voice).

## FAQ

- **Does it need a cloned voice?** No, transcription only.
- **Why chapters?** YouTube needs 3+ timestamps from 0:00, at least 10 s apart, to show video chapters.
- **Inspired by** the YouTube SEO skills on skills.sh and ClawHub (idea only; code rewritten).
