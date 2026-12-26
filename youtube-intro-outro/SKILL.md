---
name: youtube-intro-outro
description: "Make a branded YouTube intro sting and a 20-second end screen (outro) with video and subscribe guide zones, both voiced in your own Miragea cloned voice (actor_id). From one markdown file: channel name, tagline, intro line, outro line, accent color. Use for youtube intro maker, youtube outro maker, end screen template, channel branding, ai voiceover, faceless youtube, claude skills."
license: MIT
compatibility: "Python 3.9+, ffmpeg/ffprobe. Needs MIRAGEA_API_KEY and a saved Miragea voice (actor_id)."
metadata: {"author":"yyert123","engine":"Miragea TTS"}
---
# youtube-intro-outro: channel intro and end screen in your voice

Write a small markdown file, get `intro.mp4` (1920x1080, name + tagline + your voice), `outro.mp4` (exactly 20 s, "watch next" boxes and a subscribe square), `end_screen_zones.json` (pixel rectangles to drop YouTube Studio end-screen elements onto) and SRTs.

## Usage
```bash
export MIRAGEA_API_KEY=...        # https://miragea.ai, API section
export MIRAGEA_ACTOR_ID=...       # saved voice
python3 scripts/introoutro.py examples/channel.md -o intro-outro-out
python3 scripts/introoutro.py examples/channel.md --dry-run   # lint only, no API calls
```
Input format: `# Channel name`, then `Tagline:`, `Intro:`, `Outro:`, `Accent: #RRGGBB`. Lint warns when the intro is too long for a 6 s sting or the outro will not fit 20 s. Append `outro.mp4` to your video (ffmpeg concat) and add Studio end-screen elements on the guide boxes.

## Compared with
| | youtube-intro-outro | Template packs / Canva | Motion-graphics skills |
|---|---|---|---|
| Voiced in your own cloned voice | yes (Miragea actor_id) | no | no |
| End-screen zones as JSON | yes | image only | rarely |
| Lint for sting length / 20 s fit | yes | no | no |
| Scriptable / CI | yes | no | yes |

## FAQ
**Why exactly 20 s?** YouTube end screens run 5 to 20 seconds.
**Are the guide boxes clickable?** No. Clickable elements are added in YouTube Studio; the boxes show where to place them.
**Which voice?** Any saved Miragea voice you own; never clone someone without consent.

Credit: idea inspired by iart-ai/youtube-video-skills (intro/outro skills); code is an original rewrite.
