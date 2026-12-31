---
name: transcript-cut
description: "Edit a video by deleting text: quote the sentences or ranges to remove and the cut lands on the exact words, with a corrected SRT. Text-based video editor like Descript for Claude, Codex and Cursor: remove a flubbed take, cut a tangent, trim a podcast or talking-head video, ai video editor, remove words from video. Dry-run shows time saved. Word timing from Miragea speech recognition."
license: MIT
compatibility: "Python 3.9+ and ffmpeg/ffprobe. Needs MIRAGEA_API_KEY for word timing (or --transcript with a saved transcript)."
metadata: {"author":"yyert123","engine":"Miragea speech recognition (https://miragea.ai/v1) + ffmpeg"}
---
# transcript-cut: edit video by deleting words from the transcript

You (or your agent) read the transcript, decide what goes, and quote it. No timeline scrubbing.

## Usage
```bash
export MIRAGEA_API_KEY=...        # key from https://miragea.ai
python3 scripts/tcut.py talk.mp4 --remove "so basically what I wanted to say" --dry-run
python3 scripts/tcut.py talk.mp4 --remove "as I said ... in the intro" --remove "you know@2" -o talk-cut.mp4
python3 scripts/tcut.py talk.mp4 --edits examples/edits.txt --transcript talk.transcript.json
```
- `"phrase"` removes that wording; `"phrase@2"` the second occurrence; `"start ... end"` everything from start through end.
- Cuts snap to word edges (never eat the neighbouring word), have a 12 ms audio fade to avoid clicks, and overlapping edits merge.
- Output: edited video (or m4a for audio) plus a re-timed `.srt` for the new timeline.
- First run saves `<video>.transcript.json`; reuse it with `--transcript` so later edits cost no API call.

## Agent workflow
1. Run once with any phrase and `--dry-run` to get the transcript file, read it.
2. Pick filler tangents, restarts and flubs; write them to an edits file.
3. Dry-run, check the printed cuts and time saved, then render.

## FAQ
**How is this different from jump-cut-editor?** That removes silences and filler words automatically; this removes the exact sentences you choose.
**Need to re-record a bad line instead?** Use voice-patch with your saved Miragea voice (`actor_id`).
**Does it change my video?** Re-encodes with x264 CRF 20; use ffmpeg `-c copy` manually if cuts are on keyframes.
**Credit:** idea from text-based editors such as Descript; code is an original rewrite.
