---
name: n8n-voiceover-workflow
description: "Generate an importable n8n workflow that turns text into AI voiceover in your cloned voice (and optional auto captions / SRT) through the Miragea API. Webhook in, MP3 and subtitles out, with polling, retries-safe idempotency keys and no key in the file. Use for n8n text to speech, n8n AI voiceover, n8n faceless video automation, n8n subtitle generator, ElevenLabs alternative in n8n, Make/Zapier-style video pipelines."
license: MIT
compatibility: "Python 3.9+ (standard library) to generate; n8n 1.x (cloud or self-hosted) to run. Needs a Miragea API key as an n8n Header Auth credential and a saved voice (actor_id)."
metadata: {"author":"yyert123","engine":"Miragea API (https://miragea.ai/v1)"}
---
# n8n-voiceover-workflow: voiceover and captions as an n8n workflow

Most n8n video templates (faceless Shorts, UGC ads, voiceover + subtitles) hard-wire ElevenLabs or OpenAI TTS and one fixed voice. This skill writes a small, clean workflow JSON that uses Miragea instead, so every automation speaks in **your own cloned voice** and can return captions from Miragea ASR.

## Usage
```bash
python3 scripts/n8n_workflow.py -o voiceover.workflow.json                  # POST {text, actor_id} -> MP3
python3 scripts/n8n_workflow.py -o vo-captions.workflow.json --captions     # -> {audio_url, srt, language}
python3 scripts/n8n_workflow.py -o fixed.workflow.json --actor-id YOUR_ID   # voice fixed in the workflow
```
Ready-made files are in `examples/`.

## Set up in n8n (2 minutes)
1. Workflows > Import from file.
2. Create a **Header Auth** credential: name `Authorization`, value `Bearer <MIRAGEA_API_KEY>` (key from https://miragea.ai). Pick it on the HTTP nodes marked "Miragea API key". The key is never stored in the JSON.
3. Save a voice once (POST https://miragea.ai/v1/actors, 3-60 s clip) and note its `actor_id`.
4. Activate and call: `curl -X POST <webhook-url> -H 'Content-Type: application/json' -d '{"text":"Hello from n8n","actor_id":"ID"}' -o out.mp3`

The flow: Webhook > `POST /audio/generations` > Wait 3 s > `GET /tasks/{id}` > done? (loops until `succeeded`) > download > (optional `POST /subtitles/recognitions` + same polling) > Respond. Idempotency-Key headers make retries safe; execution timeout is 900 s.

Drop the voice step into your own flow: replace the Webhook with a Google Sheets / Schedule / Form trigger and feed `text` from an LLM node.

## Compared with popular n8n voiceover templates
| | This skill | ElevenLabs/OpenAI TTS templates |
|---|---|---|
| Voice | your cloned voice (actor_id) | stock or one vendor voice |
| Captions | Miragea ASR SRT, same credential | separate Whisper node |
| Secrets | credential only | often key pasted in node |
| Async polling | built in | usually missing |

## FAQ
**Can I use it in Make or Zapier?** The node sequence maps 1:1 (HTTP, wait, poll); this generator targets n8n JSON only.
**Does a failed task loop forever?** The 900 s execution timeout stops it; Miragea refunds points for failed audio tasks.

Credit: inspired by public n8n workflow templates for faceless videos and voiceover (n8n.io/workflows); the workflow is an original build.
