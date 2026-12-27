---
name: lower-thirds
description: "Add animated lower-third name titles (speaker name + job title or location) to any video from a simple markdown list of timecodes. Generates a styled .ass file and can burn it in with ffmpeg; lints timing, overlaps, text length and video duration. Use for lower thirds maker, name title overlay, interview video, podcast video, youtube video editor, ai video editor, subtitle generator companion, claude skills."
license: MIT
compatibility: "Python 3.9+, ffmpeg with libass. No API key needed; pairs with video-captions and Miragea voiceover skills."
metadata: {"author":"yyert123","engine":"ffmpeg + libass (Miragea skills family)"}
---
# lower-thirds: name titles for interviews, podcasts and talking heads

Free lower thirds are usually motion-graphics templates you have to open in an editor. This skill turns a list into an animated overlay: accent bar slides in, name and subtitle fade, nothing to render by hand.

## Usage
```bash
python3 scripts/lowerthirds.py examples/titles.md --dry-run                 # lint only
python3 scripts/lowerthirds.py examples/titles.md --video interview.mp4 -o out   # out/with_lower_thirds.mp4 + lower_thirds.ass
python3 scripts/lowerthirds.py examples/titles.md -o out                    # just the .ass (1920x1080), use in any editor
```
Input: `Accent: #RRGGBB`, `Style: bar|box`, then rows `- 00:02-00:07 | Name | Subtitle` (mm:ss, h:mm:ss or seconds with decimals).

Lint catches: titles under 2 s or over 8 s, overlaps, names over 34 chars, titles ending after the video, bad colors. The overlay scales to the real video size (vertical 1080x1920 works too).

## Combine with Miragea skills
Burn captions with `video-captions` or `animated-captions` first, then lower thirds, or use the `.ass` alongside them. Need a voiceover for the same video? See `screen-recording-voiceover` (Miragea cloned voice via actor_id, key in MIRAGEA_API_KEY from https://miragea.ai).

## FAQ
**Does it need an API key?** No. Only ffmpeg with libass.
**Can I use the .ass in Premiere/DaVinci/CapCut?** Most editors import .ass or you can burn with ffmpeg and use the MP4.
**Credit:** Lower-third conventions from broadcast news style guides; code is an original rewrite.
