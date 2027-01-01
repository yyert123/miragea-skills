#!/usr/bin/env python3
"""punch-zoom: add smooth Hormozi-style punch-in zooms on chosen moments or keywords from an SRT (ffmpeg only)."""
import argparse, json, re, shutil, subprocess, sys
from pathlib import Path

TS = re.compile(r"(\d+):(\d+):(\d+)[,.](\d+)\s*-->\s*(\d+):(\d+):(\d+)[,.](\d+)")


def parse_srt(text):
    cues = []
    for blk in re.split(r"\n\s*\n", text.strip().replace("\r", "")):
        lines = blk.split("\n")
        for i, ln in enumerate(lines):
            m = TS.search(ln)
            if m:
                g = [int(x) for x in m.groups()]
                s = g[0] * 3600 + g[1] * 60 + g[2] + g[3] / 1000
                e = g[4] * 3600 + g[5] * 60 + g[6] + g[7] / 1000
                cues.append((s, e, " ".join(lines[i + 1:])))
                break
    return cues


def keyword_times(cues, words):
    """Start time of each cue containing a keyword; position inside the cue is estimated by character share."""
    out = []
    for s, e, txt in cues:
        low = txt.lower()
        for w in words:
            m = re.search(r"\b" + re.escape(w.lower()) + r"\b", low)
            if m:
                out.append(round(s + (e - s) * m.start() / max(len(low), 1), 2)); break
    return out


def thin(times, gap):
    keep = []
    for t in sorted(times):
        if not keep or t - keep[-1] >= gap:
            keep.append(t)
    return keep


def zoom_expr(times, dur, strength):
    if not times:
        raise ValueError("no zoom moments: give --at or --srt with --words")
    if not 1.0 < strength <= 1.5:
        raise ValueError("--strength must be in (1.0, 1.5]")
    if dur <= 0.1:
        raise ValueError("--dur must be > 0.1")
    pulses = "+".join(f"between(t,{t},{t + dur})*sin(PI*(t-{t})/{dur})" for t in times)
    return f"1+{round(strength - 1, 3)}*({pulses})"


def probe(src):
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height", "-of", "json", str(src)],
                       capture_output=True, text=True)
    s = json.loads(r.stdout)["streams"][0]
    return int(s["width"]), int(s["height"])


def command(src, out, w, h, times, dur=0.7, strength=1.15):
    z = zoom_expr(times, dur, strength)
    vf = f"scale=w='trunc({w}*({z})/2)*2':h='trunc({h}*({z})/2)*2':eval=frame,crop={w}:{h}"
    return ["ffmpeg", "-y", "-v", "error", "-i", str(src), "-vf", vf, "-c:v", "libx264", "-crf", "20", "-pix_fmt", "yuv420p",
            "-map", "0:v", "-map", "0:a?", "-c:a", "copy", "-movflags", "+faststart", str(out)]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("video")
    ap.add_argument("--at", help="comma list of seconds, e.g. 1.2,4.8,9")
    ap.add_argument("--srt"); ap.add_argument("--words", help="comma keywords to punch on, e.g. free,never,secret")
    ap.add_argument("--dur", type=float, default=0.7); ap.add_argument("--strength", type=float, default=1.15)
    ap.add_argument("--min-gap", type=float, default=2.0)
    ap.add_argument("-o", "--out"); ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args(argv)
    src = Path(a.video)
    if not src.exists():
        print(f"error: {src} not found", file=sys.stderr); return 2
    times = [float(x) for x in a.at.split(",") if x.strip()] if a.at else []
    try:
        if a.srt:
            if not Path(a.srt).exists():
                print(f"error: {a.srt} not found", file=sys.stderr); return 2
            times += keyword_times(parse_srt(Path(a.srt).read_text(encoding="utf-8")), [w.strip() for w in (a.words or "").split(",") if w.strip()])
        times = thin(times, max(a.min_gap, a.dur))
        out = a.out or str(src.with_name(src.stem + "_zoom.mp4"))
        if not shutil.which("ffmpeg"):
            print("error: ffmpeg not found; install it (brew/apt install ffmpeg)", file=sys.stderr); return 2
        w, h = probe(src)
        cmd = command(src, out, w, h, times, a.dur, a.strength)
    except (ValueError, KeyError, IndexError) as e:
        print(f"error: {e}", file=sys.stderr); return 2
    print(f"{len(times)} punch-ins at {times}", file=sys.stderr)
    if a.dry_run:
        print(" ".join(cmd)); return 0
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode:
        print(f"error: ffmpeg failed: {r.stderr.strip()[-300:]}", file=sys.stderr); return 1
    print(out); return 0


if __name__ == "__main__":
    sys.exit(main())
