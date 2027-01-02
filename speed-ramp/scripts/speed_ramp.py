#!/usr/bin/env python3
"""Speed up chosen ranges (or auto-detected silence) of a video with pitch-safe audio. ffmpeg only."""
import argparse, re, shutil, subprocess, sys


def ts(s):
    """'12.5', '1:05', '0:01:05.5' -> seconds."""
    p = str(s).strip().split(":")
    if not 1 <= len(p) <= 3:
        raise ValueError(f"bad time {s!r}")
    t = 0.0
    for x in p:
        t = t * 60 + float(x)
    return t


def parse_ranges(specs):
    """['10-20:4x', '1:00-1:10:8x'] -> [(10,20,4.0), ...] sorted, non-overlapping."""
    out = []
    for s in specs:
        m = re.fullmatch(r"\s*([\d:.]+)\s*-\s*([\d:.]+)\s*:\s*([\d.]+)x?\s*", s)
        if not m:
            raise ValueError(f"bad range {s!r}, use START-END:SPEEDx e.g. 10-20:4x")
        a, b, k = ts(m[1]), ts(m[2]), float(m[3])
        if b <= a or k <= 0:
            raise ValueError(f"bad range {s!r}: end must follow start and speed must be > 0")
        out.append((a, b, k))
    out.sort()
    for x, y in zip(out, out[1:]):
        if y[0] < x[1]:
            raise ValueError(f"ranges overlap: {x[0]:g}-{x[1]:g} and {y[0]:g}-{y[1]:g}")
    return out


def silences(stderr, min_len):
    """Parse ffmpeg silencedetect log into [(start, end)] of at least min_len seconds."""
    st, res = None, []
    for line in stderr.splitlines():
        m = re.search(r"silence_start: (-?[\d.]+)", line)
        if m:
            st = max(float(m[1]), 0.0)
        m = re.search(r"silence_end: ([\d.]+)", line)
        if m and st is not None:
            if float(m[1]) - st >= min_len:
                res.append((st, float(m[1])))
            st = None
    return res


def plan(dur, ranges):
    """Full timeline of (start, end, speed) covering 0..dur."""
    segs, pos = [], 0.0
    for a, b, k in ranges:
        a, b = min(a, dur), min(b, dur)
        if b <= a:
            continue
        if a > pos:
            segs.append((pos, a, 1.0))
        segs.append((a, b, k)); pos = b
    if pos < dur:
        segs.append((pos, dur, 1.0))
    return segs


def atempo(k):
    """Chain atempo filters (each 0.5..2.0) for any speed."""
    f = []
    while k > 2.0:
        f.append("atempo=2.0"); k /= 2.0
    while k < 0.5:
        f.append("atempo=0.5"); k /= 0.5
    f.append(f"atempo={k:.4f}")
    return ",".join(f)


def out_duration(segs):
    return sum((b - a) / k for a, b, k in segs)


def filt(segs, audio=True, mute_fast=False):
    parts, cat = [], ""
    for i, (a, b, k) in enumerate(segs):
        parts.append(f"[0:v]trim=start={a:.3f}:end={b:.3f},setpts=(PTS-STARTPTS)/{k:g}[v{i}]")
        cat += f"[v{i}]"
        if audio:
            src = f"[0:a]atrim=start={a:.3f}:end={b:.3f},asetpts=PTS-STARTPTS"
            chain = src + ("" if k == 1 else "," + atempo(k))
            if mute_fast and k != 1:
                chain += ",volume=0"
            parts.append(chain + f"[a{i}]"); cat += f"[a{i}]"
    n = len(segs)
    parts.append(f"{cat}concat=n={n}:v=1:a={1 if audio else 0}[v]" + ("[a]" if audio else ""))
    return ";".join(parts)


def probe(path):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration:stream=codec_type",
                        "-of", "csv=p=0", path], capture_output=True, text=True)
    words = r.stdout.split()
    dur = [float(x) for x in words if re.fullmatch(r"[\d.]+", x)]
    if not dur:
        raise ValueError(f"cannot read {path}")
    return dur[-1], "audio" in r.stdout


def main(argv=None):
    a = argparse.ArgumentParser(description=__doc__)
    a.add_argument("video"); a.add_argument("-o", dest="o")
    a.add_argument("--range", action="append", default=[], help="START-END:SPEEDx (repeatable)")
    a.add_argument("--auto-silence", action="store_true", help="speed up detected silent gaps")
    a.add_argument("--silence-speed", type=float, default=4.0)
    a.add_argument("--min-silence", type=float, default=1.0, help="seconds")
    a.add_argument("--noise-db", type=float, default=-35)
    a.add_argument("--mute-fast", action="store_true", help="silence audio in sped-up parts")
    a.add_argument("--dry-run", action="store_true")
    n = a.parse_args(argv)
    if not (shutil.which("ffmpeg") and shutil.which("ffprobe")):
        print("ffmpeg/ffprobe not found; install ffmpeg first", file=sys.stderr); return 2
    try:
        dur, has_a = probe(n.video)
        rng = parse_ranges(n.range)
        if n.auto_silence:
            if not has_a:
                raise ValueError("--auto-silence needs an audio track")
            r = subprocess.run(["ffmpeg", "-i", n.video, "-af", f"silencedetect=noise={n.noise_db}dB:d={n.min_silence}",
                                "-f", "null", "-"], capture_output=True, text=True)
            rng = parse_ranges(n.range) + [(s, e, n.silence_speed) for s, e in silences(r.stderr, n.min_silence)
                                           if not any(s < y and e > x for x, y, _ in rng)]
            rng.sort()
        if not rng:
            raise ValueError("nothing to do: pass --range START-END:4x or --auto-silence")
        segs = plan(dur, rng)
    except (ValueError, OSError) as e:
        print(f"error: {e}", file=sys.stderr); return 2
    out = n.o or n.video.rsplit(".", 1)[0] + "_ramp.mp4"
    cmd = ["ffmpeg", "-y", "-i", n.video, "-filter_complex", filt(segs, has_a, n.mute_fast), "-map", "[v]"]
    cmd += ["-map", "[a]", "-c:a", "aac"] if has_a else []
    cmd += ["-c:v", "libx264", "-crf", "20", "-pix_fmt", "yuv420p", out]
    print(f"{dur:.1f}s -> {out_duration(segs):.1f}s ({len([s for s in segs if s[2] != 1])} sped-up parts)", file=sys.stderr)
    if n.dry_run:
        print(" ".join(cmd)); return 0
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode:
        print(r.stderr[-600:], file=sys.stderr); return 1
    print(out); return 0


if __name__ == "__main__":
    sys.exit(main())
