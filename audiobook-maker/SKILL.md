---
name: audiobook-maker
description: "Turn a markdown manuscript into a chaptered M4B audiobook narrated in your own Miragea cloned voice (actor_id). Per-chapter text to speech, real chapter markers, title/author tags, optional cover art, and a YouTube-ready chapter list. Use for ai audiobook maker, text to speech audiobook, ebook to audiobook, ai voiceover, ai narrator, faceless youtube audiobook channel, claude skills."
license: MIT
compatibility: "Python 3.9+, ffmpeg/ffprobe. Needs MIRAGEA_API_KEY and a saved Miragea voice (actor_id)."
metadata: {"author":"yyert123","engine":"Miragea TTS"}
---
# audiobook-maker: manuscript to chaptered M4B in your voice

Write chapters as `## Heading` sections under a `# Title` (optional `Author: name` line). The skill narrates each chapter with your Miragea voice, joins them, and writes an M4B whose chapters show up in Apple Books, VLC, Audiobookshelf and Plex.

## Usage
```bash
export MIRAGEA_API_KEY=...        # https://miragea.ai, API section
export MIRAGEA_ACTOR_ID=...       # saved voice
python3 scripts/audiobook.py examples/book.md --cover cover.jpg
python3 scripts/audiobook.py book.md --lint-only          # check structure, no API calls
python3 scripts/audiobook.py book.md --audio-dir wavs/    # dry run with existing chapterNN.wav
```
Output in `audiobook-out/`: `<title>.m4b`, `chapters.txt` (paste into a YouTube description), `book.json`, per-chapter WAVs (reuse them or re-record one chapter). Text is sent in sentence-safe chunks of at most 900 characters. Run tts-script-prep first for numbers and acronyms, voice-qa afterwards to proof the audio.

## Compared with
| | audiobook-maker | Generic TTS reader apps | Hand-editing in a DAW |
|---|---|---|---|
| Your own cloned voice | yes (Miragea actor_id) | stock voices | yes, you record |
| Real chapter markers | yes | rarely | manual |
| Re-record one chapter | yes | no | yes |
| Scriptable / CI | yes | no | no |

## FAQ
**Which players show chapters?** Apple Books, VLC, Audiobookshelf, Plex and most podcast apps read M4B chapters.
**Do I need a cover?** No; it is optional.
**Rights?** Only narrate text you own or that is public domain.

Credit: M4B chapter metadata uses ffmpeg's FFMETADATA format; code is an original rewrite.
