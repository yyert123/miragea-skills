#!/usr/bin/env python3
"""Shot-by-shot video breakdown + remake voiceover. prep: scene cuts, frames, per-shot transcript, pacing.
build: lint the remake lines against shot length, write remake_script.md, optionally voice them in a saved Miragea voice."""
from __future__ import annotations
import argparse, json, re, subprocess, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from miragea_client import Client, MirageaError  # noqa: E402

WPS_MAX = 2.6  # comfortable spoken English words per second

def parse_cuts(stderr: str) -> list:
    """Scene-change timestamps from ffmpeg `select+showinfo` stderr (pts_time:12.34)."""
    return sorted({round(float(m), 2) for m in re.findall(r"pts_time:([0-9.]+)", stderr)})

def shots_from_cuts(cuts: list, duration: float, min_len: float = 0.8) -> list:
    pts = [0.0]
    for c in cuts:
        if c - pts[-1] >= min_len and duration - c >= min_len: pts.append(c)
    pts.append(round(duration, 2))
    return [{"id": i + 1, "start": pts[i], "end": pts[i + 1], "dur": round(pts[i + 1] - pts[i], 2)} for i in range(len(pts) - 1)]

def attach_speech(shots: list, segments: list) -> list:
    for s in shots:
        said = [g["text"].strip() for g in segments if g["start"] < s["end"] and g["end"] > s["start"]]
        s["said"] = " ".join(said)
    return shots

def pacing(shots: list) -> dict:
    d = [s["dur"] for s in shots] or [0]
    return {"shots": len(shots), "avg_shot_s": round(sum(d) / len(d), 2), "shortest_s": min(d), "longest_s": max(d),
            "cuts_per_min": round(len(shots) / (sum(d) / 60), 1) if sum(d) else 0}

def lint(shot: dict) -> list:
    w = []; line = (shot.get("remake") or "").strip()
    if not line: return ["no remake line (silent shot is fine; add '-' to mark it intentional)"] if shot.get("remake") is None else []
    if line == "-": return []
    n = len(line.split())
    if n / max(shot["dur"], 0.1) > WPS_MAX: w.append(f"{n} words in {shot['dur']}s = {n / shot['dur']:.1f} w/s (max {WPS_MAX}); shorten or merge shots")
    if line.lower() == (shot.get("said") or "").strip().lower(): w.append("remake line copies the original speech; rewrite in your own words")
    return w

def probe(path) -> float:
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)], capture_output=True, text=True)
    return float(r.stdout.strip() or 0)

def detect(path, threshold: float) -> list:
    r = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(path), "-vf", f"select='gt(scene,{threshold})',showinfo", "-an", "-f", "null", "-"], capture_output=True, text=True)
    return parse_cuts(r.stderr)

def prep(a) -> int:
    src = Path(a.video)
    if not src.is_file(): print(f"error: no such file {src}", file=sys.stderr); return 2
    out = Path(a.out or src.with_suffix(".shots")); out.mkdir(parents=True, exist_ok=True)
    dur = probe(src); shots = shots_from_cuts(detect(src, a.threshold), dur)
    segs = [] if a.dry_run else Client().transcribe(src).get("segments", [])
    attach_speech(shots, segs)
    for s in shots:
        f = out / f"shot{s['id']:03d}.jpg"; s["frame"] = f.name; s["remake"] = ""
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", str(round(s["start"] + s["dur"] / 2, 2)), "-i", str(src), "-frames:v", "1", "-vf", "scale=640:-2", "-q:v", "4", str(f)], check=True)
    job = {"source": src.name, "duration": round(dur, 2), "pacing": pacing(shots), "shots": shots}
    (out / "shots.json").write_text(json.dumps(job, indent=2, ensure_ascii=False))
    print(f"{len(shots)} shots -> {out}/shots.json. Look at each shotNNN.jpg, note what is on screen in 'visual', write a 'remake' line, then run build.")
    return 0

def write_md(job: dict, path: Path) -> None:
    p = job["pacing"]; L = [f"# Shot breakdown: {job['source']}", "", f"{p['shots']} shots, avg {p['avg_shot_s']}s, {p['cuts_per_min']} cuts/min", "",
         "| # | time | visual | original speech | remake line |", "|---|---|---|---|---|"]
    for s in job["shots"]:
        L.append(f"| {s['id']} | {s['start']}-{s['end']}s | {s.get('visual', '')} | {s.get('said', '')} | {s.get('remake', '')} |")
    path.write_text("\n".join(L) + "\n")

def voice(job: dict, d: Path, actor: str | None) -> Path:
    """One clip per line, placed at each shot start with adelay, mixed into remake_vo.wav."""
    c = Client(); clips = []
    for s in job["shots"]:
        line = (s.get("remake") or "").strip()
        if line and line != "-":
            f = d / f"vo{s['id']:03d}.wav"; c.speak(line, f, actor_id=actor); clips.append((s["start"], f))
    if not clips: raise MirageaError("No remake lines to voice.", "Fill the 'remake' field in shots.json first.")
    cmd = ["ffmpeg", "-y", "-loglevel", "error"]
    for _, f in clips: cmd += ["-i", str(f)]
    fl = ";".join(f"[{i}:a]adelay={int(t * 1000)}|{int(t * 1000)}[a{i}]" for i, (t, _) in enumerate(clips))
    fl += ";" + "".join(f"[a{i}]" for i in range(len(clips))) + f"amix=inputs={len(clips)}:normalize=0[o]"
    out = d / "remake_vo.wav"; subprocess.run(cmd + ["-filter_complex", fl, "-map", "[o]", str(out)], check=True)
    return out

def build(a) -> int:
    p = Path(a.job)
    if not p.is_file(): print(f"error: no such file {p}", file=sys.stderr); return 2
    job = json.loads(p.read_text()); bad = 0
    for s in job["shots"]:
        w = lint(s); bad += bool(w)
        for x in w: print(f"[shot {s['id']}] {x}")
    write_md(job, p.parent / "remake_script.md")
    print(f"{len(job['shots'])} shots, {bad} with warnings -> remake_script.md")
    if a.voice or a.speak:
        if bad and not a.force: print("fix warnings first (or --force)", file=sys.stderr); return 1
        print("voiceover:", voice(job, p.parent, a.voice))
    return 0

def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__); s = ap.add_subparsers(dest="cmd", required=True)
    q = s.add_parser("prep"); q.add_argument("video"); q.add_argument("--out"); q.add_argument("--threshold", type=float, default=0.3); q.add_argument("--dry-run", action="store_true"); q.set_defaults(f=prep)
    q = s.add_parser("build"); q.add_argument("job"); q.add_argument("--voice", help="Miragea actor_id (or env MIRAGEA_ACTOR_ID with --speak)"); q.add_argument("--speak", action="store_true"); q.add_argument("--force", action="store_true"); q.set_defaults(f=build)
    a = ap.parse_args(argv)
    try: return a.f(a)
    except MirageaError as e: print(f"error: {e}" + (f"\nhint: {e.hint}" if getattr(e, "hint", "") else ""), file=sys.stderr); return 1

if __name__ == "__main__": sys.exit(main())
