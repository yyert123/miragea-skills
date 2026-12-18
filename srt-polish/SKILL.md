---
name: srt-polish
description: "Subtitle QC and auto-fix for SRT files: reading speed (cps), 42-character lines, two-line limit, minimum and maximum cue duration, overlaps and spacing. Cleans up auto captions and Miragea ASR subtitles before YouTube, TikTok or Netflix-style delivery. Use for subtitle generator cleanup, fix SRT, caption reading speed, subtitle linter."
license: MIT
compatibility: "Python 3.9+, no dependencies, no API key. Pairs with Miragea ASR captions (video-captions skill, MIRAGEA_API_KEY)."
metadata: {"author":"yyert123","engine":"pure Python"}
---
# srt-polish: subtitle linter and fixer

Auto captions are often too fast, too long, or overlap. This skill checks an SRT against readability rules and repairs what can be repaired safely (timing is only extended into silence, never over the next cue).

## Usage
```bash
python3 scripts/srt_polish.py captions.srt --check      # lint, exit 1 if issues
python3 scripts/srt_polish.py captions.srt              # -> captions.polished.srt + JSON report
```
Rules: max 42 chars/line, 2 lines, 17 cps, cue 0.83-7 s, 80 ms gap, tidy spacing. Over-long cues are split at punctuation with time shared by length. Report issues_before/issues_after to the user and list `remaining` (cues that need a human, e.g. a 1-word cue at 20 cps with no silence to borrow).

Make the SRT first with the video-captions skill (Miragea ASR, https://miragea.ai for a key), then polish.

## FAQ
**What is a good subtitle reading speed?** About 17 characters per second for adults; 12-15 for children's content.
**Does it change my words?** No, only spacing around punctuation and line breaks.

Credit: thresholds follow public Netflix and BBC subtitle style guidance; code is an original rewrite.
