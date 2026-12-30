#!/usr/bin/env python3
"""video-stitch: join clips into one video with crossfades; normalizes size/fps/audio (ffmpeg only)."""
import argparse, json, shutil, subprocess, sys
from pathlib import Path

SIZES = {"landscape": (1920, 1080), "vertical": (1080, 1920), "square": (1080, 1080)}
TRANS = {"fade", "wipeleft", "wiperight", "slideleft", "slideright", "dissolve", "fadeblack", "circleopen"}


def probe(path):
    r = subprocess.run(["ffprobe", "-v", "error", "-print_format", "json", "-show_streams", "-show_format", str(path)],
                       capture_output=True, text=True)
    if r.returncode:
        raise RuntimeError(f"ffprobe failed for {path}")
    j = json.loads(r.stdout)
    return {"dur": float(j["format"]["duration"]), "audio": any(s["codec_type"] == "audio" for s in j["streams"])}


def offsets(durs, xf):
    """xfade offsets: clip i+1 starts xf seconds before clip i ends (in the running output)."""
    out, total = [], durs[0]
    for d in durs[1:]:
        out.append(round(total - xf, 3)); total += d - xf
    return out, round(total, 3)


def graph(infos, size, fps, xf, trans):
    w, h = size
    n = len(infos)
    parts = []
    for i, c in enumerate(infos):
        parts.append(f"[{i}:v]scale={w}:{h}:force_original_aspect_ratio=decrease,pad={w}:{h}:(ow-iw)/2:(oh-ih)/2:black,"
                     f"setsar=1,fps={fps},format=yuv420p[v{i}]")
        a = f"[{i}:a]aresample=44100,aformat=channel_layouts=stereo" if c["audio"] else \
            f"anullsrc=r=44100:cl=stereo,atrim=0:{c['dur']}"
        parts.append(f"{a},asetpts=N/SR/TB[a{i}]")
    if n == 1:
        return ";".join(parts), "[v0]", "[a0]"
    offs, _ = offsets([c["dur"] for c in infos], xf)
    vl, al = "[v0]", "[a0]"
    for i in range(1, n):
        parts.append(f"{vl}[v{i}]xfade=transition={trans}:duration={xf}:offset={offs[i-1]}[x{i}]")
        parts.append(f"{al}[a{i}]acrossfade=d={xf}[y{i}]")
        vl, al = f"[x{i}]", f"[y{i}]"
    return ";".join(parts), vl, al


def check(infos, xf):
    if xf < 0:
        raise ValueError("--fade must be >= 0")
    for i, c in enumerate(infos):
        if xf and c["dur"] <= 2 * xf and len(infos) > 1:
            raise ValueError(f"clip {i+1} is {c['dur']:.1f}s, too short for a {xf}s fade (needs > {2*xf}s)")


def command(files, infos, out, fmt="landscape", fps=30, xf=0.5, trans="fade"):
    if len(files) < 1:
        raise ValueError("give at least one clip")
    if fmt not in SIZES:
        raise ValueError(f"--format must be one of {sorted(SIZES)}")
    if trans not in TRANS:
        raise ValueError(f"--transition must be one of {sorted(TRANS)}")
    check(infos, xf)
    if xf == 0:  # hard cuts: tiny fade keeps the graph uniform
        xf = 0.04
    fc, v, a = graph(infos, SIZES[fmt], fps, xf, trans)
    cmd = ["ffmpeg", "-y", "-v", "error"]
    for f in files:
        cmd += ["-i", str(f)]
    return cmd + ["-filter_complex", fc, "-map", v, "-map", a, "-c:v", "libx264", "-crf", "20", "-c:a", "aac",
                  "-b:a", "160k", "-movflags", "+faststart", str(out)]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("clips", nargs="+")
    ap.add_argument("-o", "--out", default="stitched.mp4")
    ap.add_argument("--format", default="landscape", help="landscape vertical square")
    ap.add_argument("--fps", type=int, default=30)
    ap.add_argument("--fade", type=float, default=0.5, help="crossfade seconds (0 = hard cut)")
    ap.add_argument("--transition", default="fade")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args(argv)
    miss = [c for c in a.clips if not Path(c).exists()]
    if miss:
        print(f"error: not found: {', '.join(miss)}", file=sys.stderr); return 2
    if not (shutil.which("ffmpeg") and shutil.which("ffprobe")):
        print("error: ffmpeg/ffprobe not found; install ffmpeg", file=sys.stderr); return 2
    try:
        infos = [probe(c) for c in a.clips]
        cmd = command(a.clips, infos, a.out, a.format, a.fps, a.fade, a.transition)
    except (ValueError, RuntimeError) as e:
        print(f"error: {e}", file=sys.stderr); return 2
    if a.dry_run:
        print(" ".join(cmd)); return 0
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode:
        print(f"error: ffmpeg failed: {r.stderr.strip()[-300:]}", file=sys.stderr); return 1
    print(a.out); return 0


if __name__ == "__main__":
    sys.exit(main())
