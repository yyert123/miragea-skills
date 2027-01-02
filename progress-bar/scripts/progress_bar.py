#!/usr/bin/env python3
"""Burn a retention progress bar onto a video (ffmpeg only, audio copied)."""
import argparse, shutil, subprocess, sys

POS = {"bottom": "H-{h}-{m}", "top": "{m}"}


def color(c):
    c = c.lstrip("#")
    if len(c) != 6 or any(x not in "0123456789abcdefABCDEF" for x in c):
        raise ValueError(f"bad color {c!r}, use RRGGBB")
    return "0x" + c


def filt(dur, w, h=8, pos="bottom", bg="000000", bg_alpha=0.35, margin=0):
    """filter_complex: track drawbox + moving bar input [1:v] slid in by overlay x(t)."""
    if dur <= 0 or w < 1:
        raise ValueError("duration and width must be > 0")
    if pos not in POS:
        raise ValueError("pos must be top or bottom")
    if h < 1:
        raise ValueError("height must be >= 1")
    y = POS[pos].format(h=h, m=margin).replace("H", "main_h")
    return (f"[0:v]drawbox=x=0:y={POS[pos].format(h=h, m=margin).replace("H", "ih")}:w=iw:h={h}:color={color(bg)}@{bg_alpha}:t=fill[t];"
            f"[t][1:v]overlay=x='-{w}+{w}*min(t/{dur:g},1)':y={y}:eval=frame[v]")


def probe(path):
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                        "stream=width:format=duration", "-of", "csv=p=0:s=,", path], capture_output=True, text=True)
    vals = [x for x in r.stdout.replace("\n", ",").split(",") if x.strip()]
    return float(vals[1]), int(vals[0])  # duration, width


def command(src, out, f, dur, w, h, fg):
    return ["ffmpeg", "-y", "-i", src, "-f", "lavfi", "-i", f"color=c={color(fg)}:s={w}x{h}:d={dur:g}:r=30",
            "-filter_complex", f, "-map", "[v]", "-map", "0:a?", "-c:a", "copy", "-c:v", "libx264",
            "-crf", "20", "-pix_fmt", "yuv420p", "-shortest", out]


def main(argv=None):
    a = argparse.ArgumentParser(description=__doc__)
    a.add_argument("video"); a.add_argument("-o", dest="o")
    a.add_argument("--height", type=int, default=8)
    a.add_argument("--pos", default="bottom")
    a.add_argument("--color", default="ffffff"); a.add_argument("--track", default="000000")
    a.add_argument("--margin", type=int, default=0, help="px gap from the edge (keep clear of Shorts UI)")
    a.add_argument("--duration", type=float, help="override probed duration")
    a.add_argument("--dry-run", action="store_true")
    n = a.parse_args(argv)
    if not shutil.which("ffmpeg"):
        print("ffmpeg not found; install it first", file=sys.stderr); return 2
    try:
        d, w = probe(n.video)
        d = n.duration or d
        f = filt(d, w, n.height, n.pos, n.track, 0.35, n.margin)
    except (ValueError, IndexError, OSError) as e:
        print(f"error: {e}", file=sys.stderr); return 2
    out = n.o or n.video.rsplit(".", 1)[0] + "_bar.mp4"
    cmd = command(n.video, out, f, d, w, n.height, n.color)
    if n.dry_run:
        print(" ".join(cmd)); return 0
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode:
        print(r.stderr[-600:], file=sys.stderr); return 1
    print(out); return 0


if __name__ == "__main__":
    sys.exit(main())
