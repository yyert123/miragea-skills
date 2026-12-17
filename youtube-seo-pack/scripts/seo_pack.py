#!/usr/bin/env python3
"""YouTube SEO pack. prep: video -> timed transcript lines. build: agent-written pack.json -> linted description, chapters, tags."""
from __future__ import annotations
import argparse, json, re, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from miragea_client import Client  # noqa: E402

TITLE_MAX, DESC_MAX, TAGS_MAX, MIN_CH_GAP, MAX_TAGS_HINT = 70, 5000, 500, 10.0, 15

def ts(t: float) -> str:
    t = int(t); h, m, s = t // 3600, t % 3600 // 60, t % 60
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m}:{s:02d}"

def parse_ts(v) -> float:
    if isinstance(v, (int, float)): return float(v)
    p = [float(x) for x in str(v).split(":")]
    return sum(x * 60 ** i for i, x in enumerate(reversed(p)))

def lines(transcript: dict, gap: float = 1.0) -> list:
    """Group ASR segments into ~sentence lines with start times (for picking chapter starts)."""
    out, cur = [], None
    for s in transcript.get("segments", []):
        if cur and s["start"] - cur["end"] < gap and len(cur["text"]) < 160:
            cur["text"] += " " + s["text"].strip(); cur["end"] = s["end"]
        else:
            if cur: out.append(cur)
            cur = {"start": round(s["start"], 2), "end": s["end"], "text": s["text"].strip()}
    if cur: out.append(cur)
    return out

def lint(p: dict, duration: float = 0) -> list:
    w, t = [], p.get("title", "")
    if not t: w.append("missing title")
    if len(t) > TITLE_MAX: w.append(f"title {len(t)} chars (>{TITLE_MAX}, cut off in search)")
    kw = (p.get("keyword") or "").lower()
    if kw and kw not in t.lower(): w.append("primary keyword not in title")
    if kw and kw not in " ".join(p.get("description", "").split()[:40]).lower(): w.append("primary keyword not in first 40 words of description")
    ch = p.get("chapters", [])
    if ch:
        times = [parse_ts(c["at"]) for c in ch]
        if times[0] != 0: w.append("first chapter must start at 0:00")
        if len(ch) < 3: w.append("YouTube needs at least 3 chapters")
        if times != sorted(times): w.append("chapters not in time order")
        if any(b - a < MIN_CH_GAP for a, b in zip(times, times[1:])): w.append(f"chapters closer than {int(MIN_CH_GAP)}s")
        if duration and times[-1] > duration: w.append("chapter after end of video")
    tags = p.get("tags", [])
    if len(",".join(tags)) > TAGS_MAX: w.append(f"tags {len(','.join(tags))} chars (>{TAGS_MAX})")
    if len({x.lower() for x in tags}) != len(tags): w.append("duplicate tags")
    if len(tags) > MAX_TAGS_HINT: w.append(f"{len(tags)} tags; 8-15 focused tags beat a long list")
    ht = [h for h in p.get("hashtags", [])]
    if len(ht) > 3: w.append("more than 3 hashtags (YouTube ignores all if over 15, shows only first 3)")
    if any(not h.startswith("#") or " " in h for h in ht): w.append("hashtags must start with # and have no spaces")
    d = render_description(p)
    if len(d) > DESC_MAX: w.append(f"description {len(d)} chars (>{DESC_MAX})")
    return w

def render_description(p: dict) -> str:
    parts = [p.get("description", "").strip()]
    if p.get("chapters"):
        parts.append("\n".join(f"{ts(parse_ts(c['at']))} {c['title']}" for c in p["chapters"]))
    if p.get("links"): parts.append("\n".join(p["links"]))
    if p.get("hashtags"): parts.append(" ".join(p["hashtags"]))
    return "\n\n".join(x for x in parts if x)

def prep(a) -> int:
    src = Path(a.video); out = Path(a.out or src.with_suffix(".seo")); out.mkdir(parents=True, exist_ok=True)
    tr = json.loads(Path(a.transcript).read_text()) if a.transcript else Client().transcribe(src)
    ls = lines(tr)
    job = {"duration": ls[-1]["end"] if ls else 0, "transcript": tr.get("text", ""), "lines": [{"i": i, **l} for i, l in enumerate(ls)],
           "keyword": "", "title": "", "description": "", "chapters": [{"at": "0:00", "title": ""}], "tags": [], "hashtags": [], "links": []}
    (out / "pack.json").write_text(json.dumps(job, indent=2, ensure_ascii=False))
    print(f"wrote {out}/pack.json ({len(ls)} timed lines): fill keyword, title (<= {TITLE_MAX}), description, chapters (at from lines), tags, hashtags, then run build")
    return 0

def build(a) -> int:
    p = Path(a.pack); d = p.parent; pack = json.loads(p.read_text())
    w = lint(pack, pack.get("duration", 0))
    (d / "description.txt").write_text(render_description(pack) + "\n")
    (d / "tags.txt").write_text(",".join(pack.get("tags", [])) + "\n")
    (d / "title.txt").write_text(pack.get("title", "") + "\n")
    for x in w: print("WARN", x)
    print(f"wrote title.txt, description.txt, tags.txt in {d}" + ("" if not w else f" ({len(w)} warnings)"))
    return 1 if w and a.strict else 0

def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__); sub = ap.add_subparsers(dest="cmd", required=True)
    pp = sub.add_parser("prep"); pp.add_argument("video"); pp.add_argument("--out"); pp.add_argument("--transcript", help="reuse a Miragea transcript JSON (skips the API)")
    bp = sub.add_parser("build"); bp.add_argument("pack"); bp.add_argument("--strict", action="store_true")
    a = ap.parse_args(argv)
    return prep(a) if a.cmd == "prep" else build(a)

if __name__ == "__main__":
    sys.exit(main())
