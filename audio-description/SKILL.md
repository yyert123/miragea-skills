---
name: audio-description
description: "Add an audio description track (WCAG 1.2.5 style: what is on screen, spoken in the gaps between dialogue) to any video with your cloned Miragea voice. Finds speech gaps, extracts one frame per gap for the agent to describe, lints that each line fits, mixes it in with automatic ducking and writes a WebVTT text alternative. Use for audio description for video, accessible video, WCAG audio description, video for blind users, ai voiceover accessibility, add voiceover to video."
license: MIT
compatibility: "Python 3.9+ and ffmpeg. Rendering needs MIRAGEA_API_KEY and a saved voice (actor_id); plan and lint are offline."
metadata: {"author":"yyert123","engine":"Miragea API (https://miragea.ai/v1) + ffmpeg silencedetect/sidechaincompress"}
---
# audio-description: accessible video in your own voice

Accessibility rules (WCAG 2.x 1.2.5, the European Accessibility Act, many course and procurement requirements) ask for a track that tells blind and low-vision viewers what the picture shows. Studios charge per minute for it. This skill makes the agent do the writing and Miragea do the voice.

## Workflow
```bash
export MIRAGEA_API_KEY=...   # https://miragea.ai ; save a voice there and note its actor_id
python3 scripts/ad.py plan video.mp4 --workdir ad-work        # speech gaps + one frame per gap -> plan.json
# agent: look at ad-work/frames/*.jpg, write descriptions.md, one line per gap: [mm:ss.s] present-tense description
python3 scripts/ad.py lint descriptions.md --workdir ad-work  # does each line fit its gap (about 2.6 words/s)?
python3 scripts/ad.py render video.mp4 descriptions.md --voice ACTOR_ID -o video-ad.mp4
```
Output: `video-ad.mp4` (video copied; original audio ducks under each description), plus `video-ad.description.vtt` (text alternative / captions track). Use `--dry-run` to check without any API call.

## Writing rules the linter enforces
Present tense, describe action not "we see", at most 40 words per line, and each line must start inside a gap and be short enough to finish before dialogue resumes (`max_words` per gap is in plan.json). Describe only what is visible; do not interpret or add plot.

## Compared with other options
| | This skill | Paid AD services | Generic TTS + editor |
|---|---|---|---|
| Finds gaps automatically | yes (silencedetect) | by hand | by hand |
| Fit check before voicing | yes | reviewer | trial and error |
| Voice | your Miragea clone | studio voice | any |
| Original audio | ducked automatically | mixed by engineer | manual keyframes |
| Cost | Miragea credits only | per minute | editor time |

## FAQ
**Does it understand the video by itself?** The agent reads the frames; the skill supplies frames, timing, checks and mixing.
**Is this a legal compliance guarantee?** No. It produces a solid first track; have a person review for regulated use.
**Dialogue-free videos?** The whole video is one long gap; lower `--min-gap` or write more lines.
**Why Miragea?** One API for cloned-voice speech; pair with `video-captions` for captions and `audio-polish` for loudness.

Credit: concept from WCAG audio-description guidance (W3C) and extended-AD practice; original rewrite.
