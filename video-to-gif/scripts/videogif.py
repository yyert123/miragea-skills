#!/usr/bin/env python3
"""video-to-gif: clip a video into a small, good-looking GIF / WebP / looping MP4 (ffmpeg only)."""
import argparse, json, shutil, subprocess, sys
from pathlib import Path

FORMATS = ("gif", "webp", "mp4")


def parse_time(s):
    """'12', '1:05', '00:01:05.5' -> seconds."""
    parts = [float(x) for x in str(s).split(":")]
    if not 1 <= len(parts) <= 3 or any(p < 0 for p in parts):
        raise ValueError(f"bad time: {s!r}")
    t = 0.0
    for p in parts:
        t = t * 60 + p
    return t


def filters(width, fps, crop=None):
    f = [f"fps={fps}", f"scale={width}:-2:flags=lanczos"]
    if crop:
        f.insert(0, f"crop={crop}")
    return ",".join(f)


def command(src, out, fmt, start=0.0, dur=5.0, width=480, fps=12, loop=True, crop=None):
    if fmt not in FORMATS:
        raise ValueError(f"format must be one of {FORMATS}")
    if dur <= 0 or width < 16 or not 1 <= fps <= 60:
        raise ValueError("need dur>0, width>=16, 1<=fps<=60")
    base = ["ffmpeg", "-y", "-v", "error", "-ss", f"{start:.3f}", "-t", f"{dur:.3f}", "-i", str(src)]
    vf = filters(width, fps, crop)
    if fmt == "gif":
        g = f"{vf},split[a][b];[a]palettegen=max_colors=128:stats_mode=diff[p];[b][p]paletteuse=dither=bayer:bayer_scale=4"
        return base + ["-an", "-filter_complex", g, "-loop", "0" if loop else "-1", str(out)]
    if fmt == "webp":
        return base + ["-an", "-vf", vf, "-c:v", "libwebp", "-q:v", "60", "-loop", "0" if loop else "1", str(out)]
    return base + ["-an", "-vf", vf, "-c:v", "libx264", "-crf", "26", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(out)]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("video")
    ap.add_argument("--start", default="0")
    ap.add_argument("--dur", type=float, default=5.0)
    ap.add_argument("--width", type=int, default=480)
    ap.add_argument("--fps", type=int, default=12)
    ap.add_argument("--formats", default="gif")
    ap.add_argument("--max-mb", type=float, default=0, help="warn if a file is bigger (e.g. 10 for GitHub README)")
    ap.add_argument("--crop", help="w:h:x:y")
    ap.add_argument("-o", "--out", default="gifs")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args(argv)
    src = Path(a.video)
    if not src.exists():
        print(f"error: {src} not found", file=sys.stderr); return 2
    try:
        start = parse_time(a.start)
        fmts = [x.strip() for x in a.formats.split(",") if x.strip()]
        cmds = [(f, command(src, Path(a.out) / f"{src.stem}.{f}", f, start, a.dur, a.width, a.fps, True, a.crop)) for f in fmts]
    except ValueError as e:
        print(f"error: {e}", file=sys.stderr); return 2
    if a.dry_run:
        for _, c in cmds: print(" ".join(c))
        return 0
    if not shutil.which("ffmpeg"):
        print("error: ffmpeg not found; install it (brew/apt install ffmpeg)", file=sys.stderr); return 2
    Path(a.out).mkdir(parents=True, exist_ok=True)
    rep = []
    for f, c in cmds:
        r = subprocess.run(c, capture_output=True, text=True)
        if r.returncode:
            print(f"error: ffmpeg failed for {f}: {r.stderr.strip()[-300:]}", file=sys.stderr); return 1
        mb = Path(c[-1]).stat().st_size / 1048576
        rep.append({"format": f, "file": c[-1], "mb": round(mb, 2), "too_big": bool(a.max_mb and mb > a.max_mb)})
        if rep[-1]["too_big"]:
            print(f"warning: {c[-1]} is {mb:.1f} MB (> {a.max_mb}); lower --width/--fps/--dur or use mp4/webp", file=sys.stderr)
    (Path(a.out) / "gif_report.json").write_text(json.dumps(rep, indent=2))
    print(json.dumps(rep, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
