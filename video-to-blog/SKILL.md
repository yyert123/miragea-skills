---
name: video-to-blog
description: Video to blog post converter. Transcribes any video or podcast with Miragea speech recognition (no yt-dlp or Whisper setup), pulls candidate screenshots with ffmpeg, has the agent write an SEO blog post from what is actually said, then lints it (keyword in title and first 100 words, verbatim quotes, image alt text and files, word count, FAQ) and writes publish/post.md, images and FAQ + Article JSON-LD. Use when the user asks to turn a video, YouTube video, webinar, podcast or screen recording into a blog post, article, show notes or written tutorial, or to repurpose video for SEO.
license: MIT
compatibility: Python 3.9+ (standard library only), ffmpeg/ffprobe. Needs MIRAGEA_API_KEY for transcription (or pass --transcript).
metadata:
  version: "1.0.0"
  engine: "Miragea speech recognition (https://miragea.ai/v1)"
---

# Video to blog post

An article grounded in the real transcript, with real frames, checked before you publish. The agent writes, the script checks.

## Steps

1. Ensure `MIRAGEA_API_KEY` is set (never print it); keys come from https://miragea.ai.
2. `python3 scripts/blog_pack.py prep video.mp4 [--frames 12]` -> `video.blog/job.json` (timed transcript `lines`),
   `frames/` (evenly spaced screenshots) and a `post.md` skeleton. Already have a transcript? `--transcript t.json` skips the API.
3. Look at the frames (read the images) and keep only those that show something text cannot (UI, slide, chart, result).
4. Write `post.md` (front matter `title` <= 65 chars, `description` <= 160, `keyword`):
   - Keyword in the title and the first 100 words; the intro promises what the reader gets.
   - 3+ `##` sections ordered for the reader, not for the video; no H1 in the body.
   - Direct quotes as `> exact words`; they must appear verbatim in the transcript.
   - Images as `![descriptive alt](frames/t00123.jpg)`, 1-8 of them.
   - End with `## FAQ` and `### question` entries answered from the video.
5. `python3 scripts/blog_pack.py build video.blog/post.md` -> `publish/post.md`, `publish/images/`, `publish/schema.jsonld`.
   Fix every WARN (`--strict` fails on warnings, `--min-words N` changes the 300-word floor).

## Rules

- Only facts from the transcript; never invent numbers, names, links or results. Add context only when clearly marked.
- Rewrite, do not dump: merge repeats, drop filler, explain terms the speaker skipped.
- Want a listen-version of the article in your cloned voice? Use `shorts-voiceover` with the post text (actor_id voice).

## FAQ

- **Does it need a cloned voice?** No, transcription only.
- **Why not yt-dlp?** Give it the file you own; it works offline from the transcript and any video ffmpeg opens.
- **Inspired by** youtube-to-blog and video2blog skills (ed-codes, tsingyuec, MIT/other; idea only, code rewritten).
