---
name: audio-polish
description: "Audio polish for video and podcasts: denoise, rumble filter, compression and two-pass LUFS loudness normalisation (YouTube -14, podcast -16, EBU R128 -23) in one ffmpeg command. Fix quiet or noisy voiceovers and AI voiceover tracks before upload. Use for loudness normalize, remove background noise, make audio louder, master AI voiceover."
license: MIT
compatibility: "Needs ffmpeg and Python 3.9+. No API key needed. Pairs with Miragea AI voiceover (MIRAGEA_API_KEY) skills."
metadata: {"author":"yyert123","engine":"ffmpeg (loudnorm, afftdn, acompressor)"}
---
# audio-polish: loudness normalize + denoise for video and AI voiceover

Make narration sound finished: removes hiss and rumble, evens out dynamics, then normalises loudness to the platform target so YouTube, TikTok, Shorts and podcast apps don't turn you down. The video stream is copied, never re-encoded.

## When to use
- After generating a voiceover with the other Miragea skills (video-dubbing, shorts-voiceover, ugc-video-ads) and before uploading.
- A screen recording or phone clip that is too quiet or noisy.

## Usage
```bash
python3 scripts/polish.py talk.mp4 --preset youtube          # -> talk.polished.mp4
python3 scripts/polish.py episode.wav --preset podcast -o ep.wav
python3 scripts/polish.py talk.mp4 --dry-run                 # just measure and print the plan
```
Presets: youtube/shorts/tiktok/spotify -14 LUFS, podcast -16, broadcast -23 (EBU R128). Flags: `--no-denoise`, `--no-compress`, `--highpass 0`.

The script measures first (pass 1, on the processed signal), then applies linear loudnorm (pass 2) and re-measures the result, printing before/after LUFS and true peak as JSON. Report these numbers to the user; if after_lufs is more than 1 LU from target, say so.

## FAQ
**How do I make a YouTube video louder without clipping?** Use the youtube preset: -14 LUFS with a -1 dBTP ceiling.
**Does it touch my cloned voice?** Only level and noise; timbre is unchanged. Voices come from Miragea (get a key at https://miragea.ai).

Credit: approach follows the EBU R128 two-pass loudnorm recipe documented by ffmpeg; code is an original rewrite.
