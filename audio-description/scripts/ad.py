#!/usr/bin/env python3
"""audio-description: add a WCAG-style audio description track (what is on screen, spoken in the gaps) to a video.

plan   : find speech gaps (ffmpeg silencedetect) + extract one frame per gap -> plan.json (the agent looks at frames)
lint   : check descriptions.md against the gaps (does each line fit?)
render : voice each line with Miragea (actor_id), place it in its gap, duck the original audio, write MP4 + AD-only WAV + WebVTT
"""
import argparse, json, re, subprocess, sys, tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
WPS = 2.6  # spoken words per second, used for pre-voice fit estimates


def ts(s):
    return f"{int(s // 60):02d}:{s % 60:06.3f}"


def parse_time(t):
    t = t.strip()
    if ":" in t:
        m, s = t.split(":")[-2:]
        return int(m) * 60 + float(s)
    return float(t)


def parse_descriptions(text):
    """Lines like `[00:12.5] A woman opens a laptop.` -> [(12.5, 'A woman ...')]. `#` lines are comments."""
    out = []
    for ln in text.splitlines():
        ln = ln.strip()
        if not ln or ln.startswith("#"):
            continue
        m = re.match(r"\[([\d:.]+)\]\s*(.+)$", ln)
        if not m:
            raise ValueError(f"bad line (expected '[mm:ss.s] description'): {ln[:60]}")
        out.append((parse_time(m.group(1)), m.group(2).strip()))
    return sorted(out)


def parse_silence(log, total):
    """ffmpeg silencedetect stderr -> [(start, end)] gaps."""
    gaps, start = [], None
    for ln in log.splitlines():
        a = re.search(r"silence_start: ([\d.]+)", ln)
        b = re.search(r"silence_end: ([\d.]+)", ln)
        if a:
            start = float(a.group(1))
        if b and start is not None:
            gaps.append((start, float(b.group(1)))); start = None
    if start is not None:
        gaps.append((start, total))
    return gaps


def est_len(text):
    return len(text.split()) / WPS


def lint(descs, gaps, total=None, slack=0.0):
    """Return problems: a line must start inside a gap and (estimated) end before the gap does."""
    probs = []
    for t, text in descs:
        g = next(((a, b) for a, b in gaps if a - 0.05 <= t < b), None)
        if g is None:
            probs.append(f"{ts(t)} is not inside a speech gap: move it to one of {', '.join(ts(a) for a, _ in gaps[:6])}")
            continue
        if t + est_len(text) > g[1] + slack:
            probs.append(f"{ts(t)} needs ~{est_len(text):.1f}s but gap ends at {ts(g[1])}: shorten to <= {int((g[1]-t)*WPS)} words")
        if len(text.split()) > 40:
            probs.append(f"{ts(t)} is over 40 words: split it")
        if re.search(r"\b(we see|you can see|the video shows|the screen shows)\b", text, re.I):
            probs.append(f"{ts(t)} says 'we see/the video shows': describe the action directly (present tense)")
    return probs


def vtt(items):
    """items: [(start, end, text)] -> WebVTT description track."""
    def f(s):
        return f"{int(s // 3600):02d}:{int(s % 3600 // 60):02d}:{s % 60:06.3f}"
    return "WEBVTT\n\n" + "\n".join(f"{f(a)} --> {f(b)}\n{t}\n" for a, b, t in items)


def build_mix_filter(n):
    """Inputs: 0 original audio, 1..n voiced lines (already adelay'd by caller via the filter). Returns filter_complex."""
    parts = [f"[{i+1}:a]adelay=@{i}@|@{i}@[v{i}]" for i in range(n)]
    labels = "".join(f"[v{i}]" for i in range(n))
    parts.append(f"{labels}amix=inputs={n}:normalize=0:duration=longest,apad[ad]" if n > 1 else "[v0]apad[ad]")
    parts.append("[ad]asplit=2[adm][adsc]")
    parts.append(f"[0:a]volume=1[o];[o][adsc]sidechaincompress=threshold=0.02:ratio=6:attack=15:release=300:makeup=1[d]")
    parts.append("[d]anull[dk]")
    parts.append("[dk][adm]amix=inputs=2:duration=first:normalize=0,alimiter=limit=0.95[out]")
    return ";".join(parts)


def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode:
        raise SystemExit("ffmpeg failed: " + r.stderr[-400:])
    return r.stderr


def duration(p):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=nw=1:nk=1", str(p)], capture_output=True, text=True)
    try:
        return float(r.stdout.strip())
    except ValueError:
        raise SystemExit(f"cannot read {p}: is it a valid media file?")


def cmd_plan(a):
    total = duration(a.video)
    log = subprocess.run(["ffmpeg", "-hide_banner", "-i", a.video, "-af", f"silencedetect=n={a.noise}dB:d={a.min_gap}", "-f", "null", "-"],
                         capture_output=True, text=True).stderr
    gaps = [g for g in parse_silence(log, total)]
    out = Path(a.workdir); (out / "frames").mkdir(parents=True, exist_ok=True)
    items = []
    for i, (s, e) in enumerate(gaps):
        fr = out / "frames" / f"gap{i:02d}.jpg"
        run(["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{min(s + 0.3, total - 0.1):.2f}", "-i", a.video, "-frames:v", "1", "-vf", "scale=640:-2", str(fr)])
        items.append({"start": round(s, 2), "end": round(e, 2), "seconds": round(e - s, 2), "max_words": int((e - s - 0.3) * WPS), "frame": str(fr)})
    (out / "plan.json").write_text(json.dumps({"video": a.video, "duration": total, "gaps": items}, indent=1))
    print(json.dumps({"gaps": len(items), "plan": str(out / "plan.json"),
                      "next": "Look at each frame, write descriptions.md lines '[mm:ss.s] text' inside the gaps, then run lint and render."}))
    return 0


def load_plan(workdir):
    p = Path(workdir) / "plan.json"
    if not p.exists():
        raise SystemExit(f"{p} missing: run `plan` first")
    d = json.loads(p.read_text())
    return d, [(g["start"], g["end"]) for g in d["gaps"]]


def cmd_lint(a):
    _, gaps = load_plan(a.workdir)
    probs = lint(parse_descriptions(Path(a.descriptions).read_text()), gaps)
    print("\n".join(probs) or "OK: every description fits a speech gap")
    return 1 if probs else 0


def cmd_render(a):
    plan, gaps = load_plan(a.workdir)
    descs = parse_descriptions(Path(a.descriptions).read_text())
    probs = lint(descs, gaps)
    if probs and not a.force:
        print("\n".join(probs), "\nfix these or pass --force", sep="\n", file=sys.stderr); return 2
    if a.dry_run:
        print(json.dumps({"lines": len(descs), "words": sum(len(t.split()) for _, t in descs)}))
        return 0
    from miragea_client import Client, MirageaError
    tmp = Path(a.workdir); cl = Client(); wavs, cues = [], []
    try:
        for i, (t, text) in enumerate(descs):
            w = tmp / f"ad{i:02d}.wav"
            cl.speak(text, w, actor_id=a.voice)
            d = duration(w); wavs.append(w); cues.append((t, t + d, text))
    except MirageaError as e:
        print(e, file=sys.stderr); return 2
    fc = build_mix_filter(len(wavs))
    for i, (t, _, _) in enumerate(cues):
        fc = fc.replace(f"@{i}@", str(int(t * 1000)))
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-i", a.video]
    for w in wavs:
        cmd += ["-i", str(w)]
    cmd += ["-filter_complex", fc, "-map", "0:v", "-map", "[out]", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", a.out]
    run(cmd)
    Path(a.out).with_suffix(".description.vtt").write_text(vtt(cues))
    print(json.dumps({"out": a.out, "vtt": str(Path(a.out).with_suffix(".description.vtt")), "lines": len(cues),
                      "overruns": [ts(s) for s, e, _ in cues if not any(g0 - 0.05 <= s and e <= g1 + 0.3 for g0, g1 in gaps)]}))
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sp = ap.add_subparsers(dest="cmd", required=True)
    p = sp.add_parser("plan"); p.add_argument("video"); p.add_argument("--workdir", default="ad-work")
    p.add_argument("--noise", type=int, default=-35); p.add_argument("--min-gap", type=float, default=1.5); p.set_defaults(f=cmd_plan)
    p = sp.add_parser("lint"); p.add_argument("descriptions"); p.add_argument("--workdir", default="ad-work"); p.set_defaults(f=cmd_lint)
    p = sp.add_parser("render"); p.add_argument("video"); p.add_argument("descriptions"); p.add_argument("--workdir", default="ad-work")
    p.add_argument("--voice"); p.add_argument("-o", "--out", default="video-ad.mp4"); p.add_argument("--force", action="store_true")
    p.add_argument("--dry-run", action="store_true"); p.set_defaults(f=cmd_render)
    a = ap.parse_args(argv)
    return a.f(a)


if __name__ == "__main__":
    sys.exit(main())
