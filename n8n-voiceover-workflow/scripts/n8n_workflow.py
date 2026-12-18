#!/usr/bin/env python3
"""Generate an importable n8n workflow that voices text (and optionally captions it) with the Miragea API.

Usage: python3 n8n_workflow.py -o voiceover.workflow.json [--captions] [--actor-id ID] [--name NAME]
Standard library only. The API key never goes in the file: n8n uses a Header Auth credential you create once.
"""
import argparse
import json
import sys
import uuid

BASE = "https://miragea.ai/v1"
UA = "n8n-miragea-voiceover/1.0"
CRED = {"httpHeaderAuth": {"id": "REPLACE_ME", "name": "Miragea API key"}}


def http(name, pos, method, url, extra=None, headers=None):
    p = {"method": method, "url": url, "authentication": "genericCredentialType", "genericAuthType": "httpHeaderAuth",
         "sendHeaders": True, "headerParameters": {"parameters": [{"name": "User-Agent", "value": UA}] + (headers or [])},
         "options": {}}
    p.update(extra or {})
    return {"id": str(uuid.uuid5(uuid.NAMESPACE_URL, name)), "name": name, "type": "n8n-nodes-base.httpRequest",
            "typeVersion": 4.2, "position": pos, "parameters": p, "credentials": CRED}


def poll_loop(prefix, x, y, task_expr, conns, first_in):
    """wait -> GET /tasks/{id} -> IF succeeded (true: out; false: back to wait). Returns (nodes, out_name)."""
    w, g, i = f"{prefix} Wait", f"{prefix} Task Status", f"{prefix} Done?"
    nodes = [
        {"id": str(uuid.uuid5(uuid.NAMESPACE_URL, w)), "name": w, "type": "n8n-nodes-base.wait", "typeVersion": 1.1,
         "position": [x, y], "parameters": {"amount": 3, "unit": "seconds"}, "webhookId": str(uuid.uuid5(uuid.NAMESPACE_URL, w + "h"))},
        http(g, [x + 220, y], "GET", f"={BASE}/tasks/{{{{ {task_expr} }}}}"),
        {"id": str(uuid.uuid5(uuid.NAMESPACE_URL, i)), "name": i, "type": "n8n-nodes-base.if", "typeVersion": 2.2,
         "position": [x + 440, y], "parameters": {"conditions": {"options": {"caseSensitive": True, "typeValidation": "loose"},
            "combinator": "and", "conditions": [{"id": "ok", "leftValue": "={{ $json.status }}", "rightValue": "succeeded",
            "operator": {"type": "string", "operation": "equals"}}]}}},
    ]
    conns[first_in] = w
    conns[w] = g
    conns[g] = i
    conns[(i, 1)] = w          # not finished -> wait again (failed tasks surface via the error output of the status node)
    return nodes, i


def build(captions=False, actor_id="", name="Miragea voiceover"):
    nodes, c = [], {}
    nodes.append({"id": str(uuid.uuid4()), "name": "Webhook", "type": "n8n-nodes-base.webhook", "typeVersion": 2,
                  "position": [0, 0], "webhookId": str(uuid.uuid5(uuid.NAMESPACE_URL, name)),
                  "parameters": {"httpMethod": "POST", "path": "miragea-voiceover", "responseMode": "responseNode"}})
    nodes.append(http("Generate Speech", [220, 0], "POST", f"{BASE}/audio/generations",
                      {"sendBody": True, "specifyBody": "json"},
                      [{"name": "Idempotency-Key", "value": "={{ $execution.id }}-speech"}]))
    nodes[-1]["parameters"]["jsonBody"] = ('={ "text": {{ JSON.stringify($json.body.text) }}, "actor_id": '
                                           + ('"%s"' % actor_id if actor_id else '{{ JSON.stringify($json.body.actor_id) }}')
                                           + ', "model": "expressive", "format": "mp3" }')
    c["Webhook"] = "Generate Speech"
    pn, out = poll_loop("Speech", 440, 0, "$('Generate Speech').item.json.task_id", c, "Generate Speech")
    nodes += pn
    nodes.append(http("Download Audio", [1100, 0], "GET", "={{ $json.result.audio_url }}", {"options": {"response": {"response": {"responseFormat": "file"}}}}))
    nodes[-1]["parameters"]["authentication"] = "none"
    nodes[-1]["parameters"].pop("genericAuthType", None)
    nodes[-1].pop("credentials")
    c[(out, 0)] = "Download Audio"
    last = "Download Audio"
    if captions:
        nodes.append(http("Recognize Speech", [1320, 0], "POST", f"{BASE}/subtitles/recognitions",
                          {"sendBody": True, "contentType": "multipart-form-data",
                           "bodyParameters": {"parameters": [{"name": "file", "parameterType": "formBinaryData", "inputDataFieldName": "data"}]}},
                          [{"name": "Idempotency-Key", "value": "={{ $execution.id }}-asr"}]))
        c[last] = "Recognize Speech"
        pn, out2 = poll_loop("Captions", 1540, 0, "$('Recognize Speech').item.json.task_id", c, "Recognize Speech")
        nodes += pn
        nodes.append({"id": str(uuid.uuid4()), "name": "Respond", "type": "n8n-nodes-base.respondToWebhook", "typeVersion": 1.1,
                      "position": [2200, 0], "parameters": {"respondWith": "json", "responseBody":
                      "={{ { audio_url: $('Speech Done?').item.json.result.audio_url, srt: $json.result.srt, language: $json.result.language } }}"}})
        c[(out2, 0)] = "Respond"
    else:
        nodes.append({"id": str(uuid.uuid4()), "name": "Respond", "type": "n8n-nodes-base.respondToWebhook", "typeVersion": 1.1,
                      "position": [1320, 0], "parameters": {"respondWith": "binary"}})
        c[last] = "Respond"
    conns = {}
    for k, v in c.items():
        src, idx = (k if isinstance(k, tuple) else (k, 0))
        conns.setdefault(src, {"main": []})
        lst = conns[src]["main"]
        while len(lst) <= idx:
            lst.append([])
        lst[idx].append({"node": v, "type": "main", "index": 0})
    return {"name": name, "nodes": nodes, "connections": conns, "settings": {"executionOrder": "v1", "executionTimeout": 900}, "active": False,
            "meta": {"templateCredsSetupCompleted": False}}


def validate(wf):
    names = {n["name"] for n in wf["nodes"]}
    probs = []
    if len(names) != len(wf["nodes"]):
        probs.append("duplicate node names")
    for s, d in wf["connections"].items():
        if s not in names:
            probs.append("unknown source " + s)
        for out in d["main"]:
            for t in out:
                if t["node"] not in names:
                    probs.append("unknown target " + t["node"])
    if "MIRAGEA_API_KEY" in json.dumps(wf) and "Bearer" in json.dumps(wf):
        probs.append("key leaked")
    return probs


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("-o", "--out", default="miragea-voiceover.workflow.json")
    ap.add_argument("--captions", action="store_true", help="also return SRT captions from Miragea ASR")
    ap.add_argument("--actor-id", default="", help="fix the voice; default reads actor_id from the webhook body")
    ap.add_argument("--name", default="Miragea voiceover")
    a = ap.parse_args(argv)
    wf = build(a.captions, a.actor_id, a.name)
    p = validate(wf)
    if p:
        print("invalid workflow: " + "; ".join(p), file=sys.stderr)
        return 1
    json.dump(wf, open(a.out, "w"), indent=2)
    print(json.dumps({"workflow": a.out, "nodes": len(wf["nodes"]), "captions": a.captions,
                      "next": "n8n: Import from file, create Header Auth credential (Authorization: Bearer <MIRAGEA_API_KEY>), activate."}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
