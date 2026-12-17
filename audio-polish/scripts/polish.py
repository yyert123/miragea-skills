#!/usr/bin/env python3
"""audio-polish: denoise + EQ + compress + two-pass loudness normalisation for video/audio.

Pure ffmpeg (no network). Video stream is copied untouched. Platform presets set the
integrated-loudness target (LUFS) and true-peak ceiling.
"""
import argparse, json, re, shutil, subprocess, sys
from pathlib import Path

PRESETS = {  # name: (integrated LUFS, true peak dBTP, LRA)
    "youtube": (-14.0, -1.0, 11.0),
    "shorts": (-14.0, -1.0, 9.0),
    "tiktok": (-14.0, -1.0, 9.0),
    "podcast": (-16.0, -1.5, 11.0),
    "spotify": (-14.0, -1.0, 11.0),
    "broadcast": (-23.0, -1.0, 7.0),  # EBU R128
}


def chain(denoise=True, highpass=80, compress=True):
    f = []
    if highpass:
        f.append(f"highpass=f={int(highpass)}")
    if denoise:
        f.append("afftdn=nr=12:nf=-40")
    if compress:
        f.append("acompressor=threshold=-21dB:ratio=3:attack=15:release=180:makeup=2")
    return f


def parse_loudnorm(stderr):
    m = re.findall(r"\{[^{}]*\"input_i\"[^{}]*\}", stderr, re.S)
    if not m:
        raise RuntimeError("could not read loudnorm statistics from ffmpeg output")
    d = json.loads(m[-1])
    return {k: float(v) for k, v in d.items() if k.startswith(("input_", "output_", "target_"))}


def ln_filter(target, measured=None):
    i, tp, lra = target
    base = f"loudnorm=I={i}:TP={tp}:LRA={lra}"
    if measured:
        base += (f":measured_I={measured['input_i']}:measured_TP={measured['input_tp']}"
                 f":measured_LRA={measured['input_lra']}:measured_thresh={measured['input_thresh']}"
                 f":offset={measured['target_offset']}:linear=true")
    return base + ":print_format=json"


def run(cmd):
    p = subprocess.run(cmd, capture_output=True, text=True)
    if p.returncode:
        sys.exit("ffmpeg failed: " + p.stderr[-600:])
    return p.stderr


def has_video(src):
    p = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v", "-show_entries",
                        "stream=codec_type", "-of", "csv=p=0", src], capture_output=True, text=True)
    return "video" in p.stdout


def measure(src, filters=None):
    af = ",".join((filters or []) + [ln_filter((-14, -1, 11))])
    return parse_loudnorm(run(["ffmpeg", "-hide_banner", "-nostats", "-i", src, "-vn", "-af", af, "-f", "null", "-"]))


def polish(src, out, preset="youtube", denoise=True, highpass=80, compress=True, dry=False):
    if preset not in PRESETS:
        sys.exit(f"unknown preset {preset!r}; choose from {', '.join(PRESETS)}")
    if not shutil.which("ffmpeg"):
        sys.exit("ffmpeg not found on PATH")
    target = PRESETS[preset]
    pre = chain(denoise, highpass, compress)
    before = parse_loudnorm(run(["ffmpeg", "-hide_banner", "-nostats", "-i", src, "-vn", "-af",
                                 ln_filter(target), "-f", "null", "-"]))
    # pass 1 on the processed signal so the measurement matches what we normalise
    m = parse_loudnorm(run(["ffmpeg", "-hide_banner", "-nostats", "-i", src, "-vn", "-af",
                            ",".join(pre + [ln_filter(target)]), "-f", "null", "-"]))
    plan = {"preset": preset, "target_lufs": target[0], "true_peak": target[1],
            "before_lufs": before["input_i"], "before_peak": before["input_tp"], "filters": pre}
    if dry:
        return plan
    af = ",".join(pre + [ln_filter(target, m)])
    cmd = ["ffmpeg", "-y", "-hide_banner", "-nostats", "-i", src]
    if has_video(src):
        cmd += ["-map", "0:v", "-map", "0:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k"]
    else:
        cmd += ["-vn"]
    cmd += ["-af", af, "-ar", "48000", out]
    run(cmd)
    after = parse_loudnorm(run(["ffmpeg", "-hide_banner", "-nostats", "-i", out, "-vn", "-af",
                                ln_filter(target), "-f", "null", "-"]))
    plan.update(after_lufs=after["input_i"], after_peak=after["input_tp"], output=out)
    return plan


def main(argv=None):
    ap = argparse.ArgumentParser(description="Denoise, compress and loudness-normalise audio/video.")
    ap.add_argument("input")
    ap.add_argument("-o", "--out")
    ap.add_argument("--preset", default="youtube", help=", ".join(PRESETS))
    ap.add_argument("--no-denoise", action="store_true")
    ap.add_argument("--no-compress", action="store_true")
    ap.add_argument("--highpass", type=int, default=80, help="Hz, 0 disables")
    ap.add_argument("--dry-run", action="store_true", help="measure only, write nothing")
    a = ap.parse_args(argv)
    src = Path(a.input)
    if not src.exists():
        sys.exit(f"input not found: {src}")
    out = a.out or str(src.with_name(src.stem + ".polished" + (src.suffix or ".mp4")))
    r = polish(str(src), out, a.preset, not a.no_denoise, a.highpass, not a.no_compress, a.dry_run)
    print(json.dumps(r, indent=2))


if __name__ == "__main__":
    main()
