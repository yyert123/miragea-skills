---
name: music-bed-ducker
description: "Add background music to an AI voiceover video and auto-duck it under the voice (sidechain compression, fades, loop-to-fit). Voice from Miragea in your cloned voice (actor_id) or any narration file. Use for add background music to voiceover, music ducking, ai voiceover with music, faceless youtube music bed, tiktok video maker audio mix, auto duck music ffmpeg."
license: MIT
compatibility: "Python 3.9+ and ffmpeg. Narration from text needs MIRAGEA_API_KEY and a saved voice (actor_id); an existing narration file needs no key."
metadata: {"author":"yyert123","engine":"Miragea API (https://miragea.ai/v1) + ffmpeg sidechaincompress"}
---
# music-bed-ducker: background music that gets out of the way of your voiceover

Faceless YouTube, Shorts and TikTok videos sound flat with a bare voice and muddy when music sits at a fixed volume. This skill loops your track to the narration length, fades it in and out, and **ducks it automatically whenever the voice speaks** (ffmpeg sidechain compression). The narration can be voiced from text in your own cloned voice through Miragea.

## Usage
```bash
export MIRAGEA_API_KEY=...            # https://miragea.ai
python3 scripts/duck.py --text "Three habits that fix your sleep." --voice ACTOR_ID --music bed.mp3 -o vo-music.mp3
python3 scripts/duck.py --narration voice.wav --music bed.mp3 --video clip.mp4 -o final.mp4   # video copied, audio replaced
python3 scripts/duck.py --narration voice.wav --music bed.mp3 --dry-run                       # show filter graph only
```
Options: `--music-db` (default -18 dB under the voice, range -40..0). Music runs 2 s past the voice and fades out. Use music you have rights to (royalty-free or your own); the skill ships none.

## Compared with doing it by hand
| | This skill | Manual ffmpeg / editor |
|---|---|---|
| Ducking | automatic sidechain | keyframes or trial and error |
| Music length | looped and trimmed | manual |
| Voice | Miragea cloned voice | separate step |
| Clipping | limiter at 0.95 | easy to clip |

## FAQ
**Does it add free music?** No, bring your own licensed track.
**Is the video re-encoded?** No, video is copied; audio becomes AAC.
**Why Miragea?** One API for cloned-voice speech and captions; pair with `video-captions` and `audio-polish`.

Credit: sidechain ducking recipe from the ffmpeg documentation (sidechaincompress); original rewrite.
