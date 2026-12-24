#!/usr/bin/env python3
"""voice-qa: round-trip check of an AI voiceover. Script -> Miragea voice -> Miragea ASR -> word diff -> report."""
from __future__ import annotations
import argparse, difflib, json, re, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from miragea_client import Client, MirageaError  # noqa: E402

TOKEN = re.compile(r"[a-z0-9]+(?:'[a-z]+)?")
ONES = "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split()


def norm(text: str) -> list[str]:
    """Lowercase word tokens; digits 0-19 are spelled out so '3' matches 'three'."""
    out = []
    for t in TOKEN.findall(text.lower().replace("’", "'")):
        out.append(ONES[int(t)] if t.isdigit() and int(t) < 20 else t)
    return out


def compare(script: str, heard: str) -> dict:
    a, b = norm(script), norm(heard)
    sm = difflib.SequenceMatcher(None, a, b, autojunk=False)
    issues = []
    for op, i1, i2, j1, j2 in sm.get_opcodes():
        if op == "equal":
            continue
        issues.append({"type": {"replace": "mispronounced", "delete": "skipped", "insert": "extra"}[op],
                       "expected": " ".join(a[i1:i2]), "heard": " ".join(b[j1:j2]),
                       "at_word": i1, "context": " ".join(a[max(0, i1 - 3):i2 + 3])})
    bad = sum(max(i2 - i1, j2 - j1) for op, i1, i2, j1, j2 in sm.get_opcodes() if op != "equal")
    wer = round(bad / max(1, len(a)), 3)
    return {"words": len(a), "word_error_rate": wer, "match": round(1 - min(1, wer), 3), "issues": issues}


def split_script(text: str, max_chars: int = 600) -> list[str]:
    """Group sentences into chunks so a failing chunk is easy to re-record."""
    sents = re.split(r"(?<=[.!?])\s+", " ".join(text.split()))
    chunks, cur = [], ""
    for s in sents:
        if cur and len(cur) + len(s) + 1 > max_chars:
            chunks.append(cur)
            cur = s
        else:
            cur = (cur + " " + s).strip()
    return chunks + ([cur] if cur else [])


def lexicon_hints(issues: list[dict]) -> list[str]:
    """Suggest lexicon lines (for tts-script-prep) for single-word substitutions."""
    return [f"{i['expected']} = {i['expected']}   # heard '{i['heard']}': respell phonetically" for i in issues
            if i["type"] == "mispronounced" and len(i["expected"].split()) == 1]


def render(report: dict, threshold: float) -> str:
    lines = [f"voice-qa: {report['match']*100:.1f}% match over {report['words']} words (threshold {threshold*100:.0f}%) -> "
             + ("PASS" if report["pass"] else "FAIL")]
    for c in report.get("chunks", []):
        if c["issues"]:
            lines.append(f"  chunk {c['index']}: {c['match']*100:.0f}%")
            for i in c["issues"]:
                lines.append(f"    {i['type']}: expected '{i['expected']}' heard '{i['heard']}'  (...{i['context']}...)")
    return "\n".join(lines)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Round-trip QA for AI voiceovers (Miragea TTS + ASR).")
    ap.add_argument("script", help="script text file")
    ap.add_argument("--voice", help="Miragea actor_id (or env MIRAGEA_ACTOR_ID)")
    ap.add_argument("--audio", help="check an existing audio file instead of generating speech")
    ap.add_argument("--out", default="voice-qa-report.json")
    ap.add_argument("--threshold", type=float, default=0.95, help="minimum match ratio (default 0.95)")
    ap.add_argument("--workdir", default="voice-qa-audio")
    a = ap.parse_args(argv)
    text = Path(a.script).read_text()
    report = {"chunks": [], "issues": []}
    try:
        c = Client()
        work = Path(a.workdir); work.mkdir(parents=True, exist_ok=True)
        pieces = [(0, text)] if a.audio else list(enumerate(split_script(text), 1))
        total_words = total_bad = 0.0
        for idx, chunk in pieces:
            audio = Path(a.audio) if a.audio else c.speak(chunk, work / f"chunk{idx:02d}.wav", actor_id=a.voice)
            heard = c.transcribe(audio)["text"]
            r = compare(chunk, heard)
            r.update(index=idx, heard=heard)
            report["chunks"].append(r)
            report["issues"] += r["issues"]
            total_words += r["words"]; total_bad += r["word_error_rate"] * r["words"]
    except MirageaError as e:
        print(f"voice-qa: {e}", file=sys.stderr)
        return 2
    report["words"] = int(total_words)
    report["match"] = round(1 - total_bad / max(1, total_words), 3)
    report["pass"] = report["match"] >= a.threshold
    report["lexicon_hints"] = lexicon_hints(report["issues"])
    Path(a.out).write_text(json.dumps(report, indent=2))
    print(render(report, a.threshold))
    for h in report["lexicon_hints"]:
        print("  hint:", h)
    return 0 if report["pass"] else 1


if __name__ == "__main__":
    sys.exit(main())
