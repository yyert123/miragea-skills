#!/usr/bin/env python3
"""video-watermark: stamp a logo (PNG) or text on a video with corner, margin, opacity, size and timing (ffmpeg only)."""
import argparse, shutil, subprocess, sys
from pathlib import Path

CORNERS = {"tl": ("{m}", "{m}"), "tr": ("W-w-{m}", "{m}"), "bl": ("{m}", "H-h-{m}"),
           "br": ("W-w-{m}", "H-h-{m}"), "c": ("(W-w)/2", "(H-h)/2")}


def position(corner, margin):
    if corner not in CORNERS:
        raise ValueError(f"corner must be one of {sorted(CORNERS)}")
    x, y = CORNERS[corner]
    return x.format(m=margin), y.format(m=margin)


def enable(start=None, end=None):
    if start is None and end is None:
        return ""
    s = 0 if start is None else start
    if end is not None and end <= s:
        raise ValueError("--end must be after --start")
    return f":enable='between(t,{s},{end})'" if end is not None else f":enable='gte(t,{s})'"


def esc(t):
    return t.replace("\\", "\\\\").replace(":", "\\:").replace("'", "\u2019").replace("%", "\\%")


def command(src, out, logo=None, text=None, corner="br", margin=24, opacity=0.8, scale=0.15, start=None, end=None, size=36):
    if bool(logo) == bool(text):
        raise ValueError("give exactly one of --logo or --text")
    if not 0 < opacity <= 1 or not 0 < scale <= 1:
        raise ValueError("opacity and scale must be in (0, 1]")
    x, y = position(corner, margin)
    en = enable(start, end)
    tail = ["-c:a", "copy", "-c:v", "libx264", "-crf", "20", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(out)]
    if logo:
        fc = (f"[1:v][0:v]scale2ref=w=iw*{scale}:h=-1[l][v];[l]format=rgba,colorchannelmixer=aa={opacity}[w];"
              f"[v][w]overlay={x}:{y}{en}[o]")
        return ["ffmpeg", "-y", "-v", "error", "-i", str(src), "-i", str(logo), "-filter_complex", fc, "-map", "[o]", "-map", "0:a?"] + tail
    dx, dy = x.replace("W-w", "w-text_w").replace("H-h", "h-text_h").replace("(W-w)", "(w-text_w)").replace("(H-h)", "(h-text_h)"), \
        y.replace("H-h", "h-text_h").replace("(H-h)", "(h-text_h)")
    vf = f"drawtext=text='{esc(text)}':fontsize={size}:fontcolor=white@{opacity}:shadowcolor=black@0.6:shadowx=2:shadowy=2:x={dx}:y={dy}{en}"
    return ["ffmpeg", "-y", "-v", "error", "-i", str(src), "-vf", vf, "-map", "0:v", "-map", "0:a?"] + tail


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("video")
    ap.add_argument("--logo"); ap.add_argument("--text")
    ap.add_argument("--corner", default="br", help="tl tr bl br c")
    ap.add_argument("--margin", type=int, default=24)
    ap.add_argument("--opacity", type=float, default=0.8)
    ap.add_argument("--scale", type=float, default=0.15, help="logo width as fraction of video width")
    ap.add_argument("--start", type=float); ap.add_argument("--end", type=float)
    ap.add_argument("-o", "--out")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args(argv)
    src = Path(a.video)
    if not src.exists():
        print(f"error: {src} not found", file=sys.stderr); return 2
    if a.logo and not Path(a.logo).exists():
        print(f"error: logo {a.logo} not found", file=sys.stderr); return 2
    out = a.out or str(src.with_name(src.stem + "_wm.mp4"))
    try:
        cmd = command(src, out, a.logo, a.text, a.corner, a.margin, a.opacity, a.scale, a.start, a.end)
    except ValueError as e:
        print(f"error: {e}", file=sys.stderr); return 2
    if a.dry_run:
        print(" ".join(cmd)); return 0
    if not shutil.which("ffmpeg"):
        print("error: ffmpeg not found; install it (brew/apt install ffmpeg)", file=sys.stderr); return 2
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode:
        print(f"error: ffmpeg failed: {r.stderr.strip()[-300:]}", file=sys.stderr); return 1
    print(out); return 0


if __name__ == "__main__":
    sys.exit(main())
