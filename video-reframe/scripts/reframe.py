#!/usr/bin/env python3
"""video-reframe: turn a landscape video into 9:16 / 4:5 / 1:1 with a blurred fill or a focus crop, safe-zone captions.

Pure ffmpeg, no API key. Probe first, then build one filter graph. Optional SRT is burned inside the platform safe zone
(clear of the Shorts/Reels/TikTok bottom UI). Pair with video-captions (Miragea ASR) to make the SRT.
"""
import argparse, json, subprocess, sys
from pathlib import Path

PRESETS = {"9:16": (1080, 1920), "4:5": (1080, 1350), "1:1": (1080, 1080), "16:9": (1920, 1080)}
SAFE_BOTTOM = {"9:16": 0.22, "4:5": 0.08, "1:1": 0.06, "16:9": 0.05}  # share of height kept free for platform UI


def probe(path):
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height",
                        "-of", "json", str(path)], capture_output=True, text=True)
    try:
        s = json.loads(r.stdout)["streams"][0]
        return int(s["width"]), int(s["height"])
    except (KeyError, IndexError, ValueError):
        raise SystemExit(f"cannot read video size of {path}: is it a valid video file?")


def crop_window(src_w, src_h, out_w, out_h, focus=0.5):
    """Largest window with the target aspect inside the source; focus 0..1 slides it horizontally (or vertically)."""
    if not 0.0 <= focus <= 1.0:
        raise ValueError("--focus must be between 0 and 1")
    ar = out_w / out_h
    if src_w / src_h > ar:
        w, h = int(src_h * ar) // 2 * 2, src_h
    else:
        w, h = src_w, int(src_w / ar) // 2 * 2
    x = int(round((src_w - w) * focus)) // 2 * 2
    y = int(round((src_h - h) * focus)) // 2 * 2
    return w, h, x, y


def subtitle_style(ratio, out_h, font_size=None):
    fs = font_size or max(28, out_h // 36)
    margin = int(out_h * SAFE_BOTTOM[ratio]) + fs // 2
    k = 288 / out_h  # SRT is rendered on libass's default 384x288 canvas, so style values are in that unit
    return (f"FontSize={round(fs * k)},Bold=1,Outline={max(1, round(3 * k))},Shadow=0,Alignment=2,"
            f"MarginV={round(margin * k)},MarginL={round(60 * k)},MarginR={round(60 * k)}")


def build_filter(src_w, src_h, ratio="9:16", mode="blur", focus=0.5, srt=None, blur=24):
    if ratio not in PRESETS:
        raise ValueError(f"--ratio must be one of {', '.join(PRESETS)}")
    if mode not in ("blur", "crop", "fit"):
        raise ValueError("--mode must be blur, crop or fit")
    ow, oh = PRESETS[ratio]
    if mode == "crop":
        w, h, x, y = crop_window(src_w, src_h, ow, oh, focus)
        g = f"[0:v]crop={w}:{h}:{x}:{y},scale={ow}:{oh},setsar=1[v]"
    elif mode == "fit":
        g = (f"[0:v]scale={ow}:{oh}:force_original_aspect_ratio=decrease,"
             f"pad={ow}:{oh}:(ow-iw)/2:(oh-ih)/2:black,setsar=1[v]")
    else:
        w, h, x, y = crop_window(src_w, src_h, ow, oh, focus)
        g = (f"[0:v]split[a][b];[a]crop={w}:{h}:{x}:{y},scale={ow}:{oh},boxblur={blur}:2,eq=brightness=-0.08[bg];"
             f"[b]scale={ow}:{oh}:force_original_aspect_ratio=decrease[fg];[bg][fg]overlay=(W-w)/2:(H-h)/2,setsar=1[v]")
    if srt:
        esc = str(srt).replace("\\", "/").replace(":", "\\:").replace("'", "\\'")
        g = g.replace("[v]", "[pre]") + f";[pre]subtitles='{esc}':force_style='{subtitle_style(ratio, oh)}'[v]"
    return g


def main(argv=None):
    ap = argparse.ArgumentParser(description="Reframe a video to vertical/square with blurred fill or crop.")
    ap.add_argument("input")
    ap.add_argument("-o", "--output")
    ap.add_argument("--ratio", default="9:16", choices=list(PRESETS))
    ap.add_argument("--mode", default="blur", choices=["blur", "crop", "fit"])
    ap.add_argument("--focus", type=float, default=0.5, help="0 left/top .. 1 right/bottom for crop window")
    ap.add_argument("--srt", help="burn this SRT inside the platform safe zone")
    ap.add_argument("--dry-run", action="store_true", help="print the ffmpeg command only")
    a = ap.parse_args(argv)
    src = Path(a.input)
    if not src.exists():
        raise SystemExit(f"input not found: {src}")
    w, h = probe(src)
    try:
        g = build_filter(w, h, a.ratio, a.mode, a.focus, a.srt)
    except ValueError as e:
        raise SystemExit(str(e))
    out = a.output or str(src.with_suffix("")) + f".{a.ratio.replace(':', 'x')}.mp4"
    cmd = ["ffmpeg", "-y", "-v", "error", "-i", str(src), "-filter_complex", g, "-map", "[v]", "-map", "0:a?",
           "-c:v", "libx264", "-crf", "20", "-preset", "medium", "-pix_fmt", "yuv420p", "-c:a", "copy", "-movflags", "+faststart", out]
    if a.dry_run:
        print(" ".join(cmd))
        return 0
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode:
        raise SystemExit("ffmpeg failed: " + r.stderr[-400:])
    print(out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
