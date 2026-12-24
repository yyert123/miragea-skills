---
name: voice-qa
description: "Quality-check an AI voiceover before you publish: generates speech with your Miragea cloned voice (actor_id), transcribes it back with Miragea ASR, and diffs it against the script to catch mispronounced, skipped and extra words. Gives a match score, per-chunk report and lexicon hints. Use for ai voiceover QA, text to speech proofreading, faceless youtube pipelines, ai dubbing checks, add voiceover to video."
license: MIT
compatibility: "Python 3.9+, standard library only. Needs MIRAGEA_API_KEY and a saved Miragea voice (actor_id)."
metadata: {"author":"yyert123","engine":"Miragea TTS + ASR"}
---
# voice-qa: round-trip test for AI voiceovers

Listening to every take is slow. voice-qa speaks your script in your cloned voice, transcribes the audio back, and diffs the two. Anything the voice skipped or mangled shows up as a line with context, so you re-record only that chunk.

## Usage
```bash
export MIRAGEA_API_KEY=...            # https://miragea.ai, API section
export MIRAGEA_ACTOR_ID=...           # saved voice
python3 scripts/qa.py script.txt                       # speak + transcribe + diff, exit 1 below 95%
python3 scripts/qa.py script.txt --audio narration.wav # check an existing recording
python3 scripts/qa.py script.txt --threshold 0.98 --out report.json
```
Output: console summary, `voice-qa-report.json` (per chunk: heard text, issues `mispronounced|skipped|extra`, context) and `hint:` lines to paste into a tts-script-prep lexicon. Exit codes: 0 pass, 1 below threshold, 2 API error. Works in CI as a gate before you render a video.

Notes: digits 0-19 match their spelled-out form; punctuation and case are ignored; scripts are split into ~600 character chunks. Each chunk costs one TTS and one ASR call.

## Compared with
| | voice-qa | Listening yourself | Plain WER scripts |
|---|---|---|---|
| Uses your actual cloned voice | yes | yes | no, you supply audio |
| Finds the exact word and context | yes | slow | partly |
| CI gate (exit code) | yes | no | sometimes |
| Pairs with a pronunciation lexicon | yes (hints) | manual | no |

## FAQ
**Can it catch a wrong tone?** No, only words. A clean transcript does not prove good emotion.
**Why does a correct word fail?** ASR can mis-hear rare names too; check the heard text before changing the script.
**English only?** Tested on English scripts.

Credit: the round-trip (TTS then ASR, word error rate) idea is standard speech QA practice; code is an original rewrite.
