#!/usr/bin/env python3
"""Video to blog post. prep: video -> Miragea transcript + candidate frames. build: agent-written post.md -> linted post, used images, FAQ JSON-LD."""
from __future__ import annotations
import argparse, json, re, shutil, subprocess, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from miragea_client import Client  # noqa: E402

TITLE_MAX, DESC_MAX, MAX_IMAGES = 65, 160, 8

def ts(t: float) -> str:
    t = int(t); h, m, s = t // 3600, t % 3600 // 60, t % 60
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m}:{s:02d}"

def lines(tr: dict, gap: float = 1.0) -> list:
    out, cur = [], None
    for s in tr.get("segments", []):
        if cur and s["start"] - cur["end"] < gap and len(cur["text"]) < 200:
            cur["text"] += " " + s["text"].strip(); cur["end"] = s["end"]
        else:
            if cur: out.append(cur)
            cur = {"start": round(s["start"], 2), "end": s["end"], "text": s["text"].strip()}
    if cur: out.append(cur)
    return out

def norm(s: str) -> str:
    return re.sub(r"[^a-z0-9 ]", "", re.sub(r"\s+", " ", s.lower().replace("-", " "))).strip()

def parse(md: str):
    """-> (front matter dict, body). Front matter is simple `key: value` lines between --- fences."""
    m = re.match(r"\A---\n(.*?)\n---\n?(.*)\Z", md, re.S)
    if not m: return {}, md
    fm = {k.strip(): v.strip().strip('"') for k, v in (l.split(":", 1) for l in m.group(1).splitlines() if ":" in l)}
    return fm, m.group(2)

def faq(body: str) -> list:
    sec = re.split(r"^## FAQ.*$", body, flags=re.M | re.I)
    if len(sec) < 2: return []
    rest = re.split(r"^## ", sec[1], flags=re.M)[0]
    return [(q.strip(), " ".join(a.split())) for q, a in re.findall(r"^### (.+?)\n(.*?)(?=^### |\Z)", rest, re.S | re.M) if a.strip()]

def lint(md: str, transcript: str, frames_dir: Path, min_words: int = 300) -> list:
    fm, body = parse(md); w = []
    title, desc, kw = fm.get("title", ""), fm.get("description", ""), fm.get("keyword", "").lower()
    if not title: w.append("front matter: missing title")
    if len(title) > TITLE_MAX: w.append(f"title {len(title)} chars (>{TITLE_MAX}, cut off in search)")
    if not desc: w.append("front matter: missing description")
    if len(desc) > DESC_MAX: w.append(f"description {len(desc)} chars (>{DESC_MAX})")
    if not kw: w.append("front matter: missing keyword")
    else:
        if kw not in title.lower(): w.append("keyword not in title")
        if kw not in " ".join(body.split()[:100]).lower(): w.append("keyword not in first 100 words")
    words = len(re.sub(r"```.*?```", "", body, flags=re.S).split())
    if words < min_words: w.append(f"only {words} words (<{min_words}); thin posts rarely rank")
    if len(re.findall(r"^## ", body, flags=re.M)) < 3: w.append("need at least 3 H2 sections")
    if re.search(r"^# ", body, flags=re.M): w.append("body has an H1; the title comes from front matter")
    imgs = re.findall(r"!\[([^\]]*)\]\(([^)]+)\)", body)
    if len(imgs) > MAX_IMAGES: w.append(f"{len(imgs)} images (>{MAX_IMAGES}); pick only frames that show something")
    for alt, src in imgs:
        if not alt.strip(): w.append(f"image {src} has no alt text")
        if not src.startswith("http") and not (frames_dir / Path(src).name).exists(): w.append(f"image not found in frames: {src}")
    t = norm(transcript)
    for q in re.findall(r"^> (.+)$", body, flags=re.M):
        if norm(re.sub(r"\s*[-—–]\s.*$", "", q).strip('"“” ')) not in t: w.append(f"quote not found verbatim in transcript: {q[:60]}")
    if not faq(body): w.append("no '## FAQ' with '### question' entries (FAQ rich results and AI answers)")
    if "[TODO" in md or "TODO" in body: w.append("leftover TODO")
    return w

def vid_duration(v: Path) -> float:
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(v)], capture_output=True, text=True)
    try: return float(r.stdout.strip())
    except ValueError: return 0.0

def even(video: Path, out: Path, n: int, duration: float) -> list:
    res = []; out.mkdir(parents=True, exist_ok=True)
    for i in range(n):
        t = duration * (i + 0.5) / n; f = out / f"t{int(t):05d}.jpg"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{t:.2f}", "-i", str(video), "-frames:v", "1", "-vf", "scale=1280:-2", str(f)], capture_output=True)
        if f.exists(): res.append({"t": round(t, 1), "file": f.name})
    return res

def prep(a) -> int:
    src = Path(a.video); out = Path(a.out or src.with_suffix(".blog")); out.mkdir(parents=True, exist_ok=True)
    tr = json.loads(Path(a.transcript).read_text()) if a.transcript else Client().transcribe(src)
    ls = lines(tr); dur = ls[-1]["end"] if ls else 0
    vd = vid_duration(src) or dur
    fr = even(src, out / "frames", a.frames, vd) if src.exists() else []
    job = {"duration": dur, "transcript": tr.get("text", ""), "lines": [{"i": i, **l} for i, l in enumerate(ls)], "frames": fr}
    (out / "job.json").write_text(json.dumps(job, indent=2, ensure_ascii=False))
    (out / "post.md").write_text('---\ntitle: ""\ndescription: ""\nkeyword: ""\n---\n\nWrite the intro here (keyword in the first 100 words).\n\n## Section\n\n## FAQ\n\n### Question?\nAnswer.\n')
    print(f"wrote {out}/job.json ({len(ls)} timed lines, {len(fr)} frames) and a post.md skeleton; write post.md from the transcript, then run build")
    return 0

def build(a) -> int:
    p = Path(a.post); d = p.parent; md = p.read_text(); job = json.loads((d / "job.json").read_text())
    w = lint(md, job["transcript"], d / "frames", a.min_words)
    for x in w: print("WARN", x)
    fm, body = parse(md); pub = d / "publish"; (pub / "images").mkdir(parents=True, exist_ok=True)
    for _, src in re.findall(r"!\[([^\]]*)\]\(([^)]+)\)", body):
        f = d / "frames" / Path(src).name
        if f.exists(): shutil.copy(f, pub / "images" / f.name)
    (pub / "post.md").write_text(re.sub(r"\]\((?:\./)?(?:frames/)?([^/)]+\.jpg)\)", r"](images/\1)", md))
    qa = faq(body)
    ld = {"@context": "https://schema.org", "@graph": [{"@type": "Article", "headline": fm.get("title", ""), "description": fm.get("description", "")},
          {"@type": "FAQPage", "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": x}} for q, x in qa]}]}
    (pub / "schema.jsonld").write_text(json.dumps(ld, indent=2, ensure_ascii=False))
    print(f"wrote {pub}/post.md, images/, schema.jsonld ({len(qa)} FAQ)" + (f" with {len(w)} warnings" if w else ""))
    return 1 if w and a.strict else 0

def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__); sub = ap.add_subparsers(dest="cmd", required=True)
    pp = sub.add_parser("prep"); pp.add_argument("video"); pp.add_argument("--out"); pp.add_argument("--transcript"); pp.add_argument("--frames", type=int, default=12)
    bp = sub.add_parser("build"); bp.add_argument("post"); bp.add_argument("--strict", action="store_true"); bp.add_argument("--min-words", type=int, default=300)
    a = ap.parse_args(argv)
    return prep(a) if a.cmd == "prep" else build(a)

if __name__ == "__main__":
    sys.exit(main())
