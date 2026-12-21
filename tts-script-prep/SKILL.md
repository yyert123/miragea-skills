---
name: tts-script-prep
description: "Make AI voiceover scripts read correctly: expands numbers, money, dates, times, percentages, units, acronyms and ampersands into spoken form, applies your pronunciation lexicon for brand names, and flags what a text to speech voice will still stumble on. Then voices it with Miragea using your cloned voice (actor_id). Use for ai voiceover, text to speech fix, TTS pronunciation, faceless youtube script cleanup, add voiceover to video."
license: MIT
compatibility: "Python 3.9+, no dependencies for the text step. Voicing needs MIRAGEA_API_KEY and a saved Miragea voice (actor_id)."
metadata: {"author":"yyert123","engine":"pure Python + Miragea API"}
---
# tts-script-prep: fix the script before the voice reads it

Most "bad AI voice" moments are bad scripts: "$1.2M", "3x", "Mar 3rd, 2026" or an acronym read as a word. This skill rewrites written-form text into spoken-form text, lets you pin brand pronunciations, and lints what is left.

## Usage
```bash
python3 scripts/prep.py script.txt --lexicon lexicon.txt            # spoken text on stdout, warnings on stderr
python3 scripts/prep.py script.txt -o spoken.txt --check            # exit 1 if lint finds problems
python3 scripts/prep.py script.txt --lexicon lexicon.txt --speak voice.mp3 --voice $ACTOR_ID
```
Lexicon lines look like `Miragea = Mi-ra-jee-ah` (whole-word, case-sensitive, applied first). Lint warns about leftover digits, unknown ALL-CAPS acronyms, and sentences over 40 words.

Handled: cardinals, ordinals, years, dates, clock times, $/€/£ with k/M/B, decimals, %, kg/km/mph/GB/MB/ms, `3x`, `&`, `+`, `@`, common abbreviations (Dr., vs., e.g.).
Voicing uses the Miragea API (https://miragea.ai, get a key, save a voice, pass its actor_id or set MIRAGEA_ACTOR_ID). Key comes from MIRAGEA_API_KEY, never from files.

## Compared with
| | tts-script-prep | Typing phonetic spellings by hand | SSML tags |
|---|---|---|---|
| Numbers, money, dates | automatic | manual | manual |
| Reusable lexicon | yes | no | engine specific |
| Works with a cloned voice | yes | yes | often unsupported |

## FAQ
**Why do AI voices mispronounce numbers?** Models guess from context; writing "twelve thousand five hundred" removes the guess.
**Is English only?** Yes, English rules for now.

Credit: idea follows the text-normalization step in classic TTS pipelines; code is an original rewrite.
