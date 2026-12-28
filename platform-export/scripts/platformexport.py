#!/usr/bin/env python3
"""platform-export: one master video -> upload-ready files for YouTube, TikTok, Reels, Shorts, X, LinkedIn.
Checks size/duration limits, picks bitrate to fit, writes ffmpeg commands. No API key needed."""
import argparse, json, shutil, subprocess, sys
from pathlib import Path

# w,h, max seconds, max MB, video kbps cap, audio kbps, fps cap (limits as published by each platform; re-check yearly)
PRESETS = {
    "youtube":  dict(w=1920, h=1080, sec=43200, mb=256000, vk=12000, ak=192, fps=60),
    "shorts":   dict(w=1080, h=1920, sec=180,   mb=500,    vk=8000,  ak=128, fps=60),
    "tiktok":   dict(w=1080, h=1920, sec=600,   mb=287,    vk=6000,  ak=128, fps=60),
    "reels":    dict(w=1080, h=1920, sec=180,   mb=250,    vk=5000,  ak=128, fps=30),
    "x":        dict(w=1280, h=720,  sec=140,   mb=512,    vk=6000,  ak=128, fps=60),
    "linkedin": dict(w=1920, h=1080, sec=600,   mb=200,    vk=8000,  ak=128, fps=30),
}

def plan(name, duration, src_w, src_h, src_fps=30.0):
    """Return dict with target size, bitrate fitted to the size cap, and warnings."""
    p = PRESETS[name]
    warns = []
    if duration > p["sec"]:
        warns.append(f"{name}: video is {duration:.0f}s, limit {p['sec']}s; trim or split it")
    portrait_target = p["h"] > p["w"]
    if (src_h > src_w) != portrait_target:
        warns.append(f"{name}: wants {'vertical' if portrait_target else 'horizontal'} video; will letterbox (use video-reframe for a proper crop)")
    budget_kbit = p["mb"] * 8 * 1024 * 0.95  # 5% container headroom
    fit = int(budget_kbit / max(duration, 1)) - p["ak"]
    vk = max(300, min(p["vk"], fit))
    if fit < 800:
        warns.append(f"{name}: only {fit} kbps fits the {p['mb']} MB cap; quality will be low")
    return dict(preset=name, w=p["w"], h=p["h"], vkbps=vk, akbps=p["ak"], fps=min(round(src_fps), p["fps"]), warnings=warns)

def command(src, out, pl):
    vf = (f"scale={pl['w']}:{pl['h']}:force_original_aspect_ratio=decrease,"
          f"pad={pl['w']}:{pl['h']}:(ow-iw)/2:(oh-ih)/2:black,setsar=1")
    return ["ffmpeg", "-y", "-i", str(src), "-vf", vf, "-r", str(pl["fps"]), "-c:v", "libx264", "-preset", "medium",
            "-b:v", f"{pl['vkbps']}k", "-maxrate", f"{int(pl['vkbps']*1.4)}k", "-bufsize", f"{pl['vkbps']*2}k",
            "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", f"{pl['akbps']}k", "-ar", "48000", "-movflags", "+faststart", str(out)]

def probe(src):
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height,r_frame_rate:format=duration",
                        "-of", "json", str(src)], capture_output=True, text=True)
    if r.returncode:
        raise SystemExit(f"ffprobe could not read {src}: {r.stderr.strip()[:200]}")
    j = json.loads(r.stdout)
    s = j["streams"][0]; n, d = (s["r_frame_rate"].split("/") + ["1"])[:2]
    return float(j["format"]["duration"]), int(s["width"]), int(s["height"]), float(n) / float(d or 1)

def main(argv=None):
    a = argparse.ArgumentParser(description=__doc__)
    a.add_argument("video"); a.add_argument("-o", "--out", default="export")
    a.add_argument("--for", dest="targets", default="youtube,shorts,tiktok,reels,x,linkedin", help="comma list of: " + ",".join(PRESETS))
    a.add_argument("--dry-run", action="store_true", help="print plan and commands only")
    a = a.parse_args(argv)
    names = [t.strip() for t in a.targets.split(",") if t.strip()]
    bad = [n for n in names if n not in PRESETS]
    if bad:
        print(f"unknown preset(s): {', '.join(bad)}. choose from {', '.join(PRESETS)}", file=sys.stderr); return 2
    if not Path(a.video).exists():
        print(f"file not found: {a.video}", file=sys.stderr); return 2
    if not shutil.which("ffmpeg"):
        print("ffmpeg not found on PATH", file=sys.stderr); return 2
    dur, w, h, fps = probe(a.video)
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    report = []
    for n in names:
        pl = plan(n, dur, w, h, fps); dst = out / f"{Path(a.video).stem}_{n}.mp4"
        cmd = command(a.video, dst, pl); pl["file"] = str(dst); report.append(pl)
        print(f"[{n}] {pl['w']}x{pl['h']} {pl['vkbps']}k {pl['fps']}fps" + "".join(f"\n   ! {x}" for x in pl["warnings"]))
        if a.dry_run: print("   " + " ".join(cmd)); continue
        r = subprocess.run(cmd, capture_output=True, text=True)
        if r.returncode: print(f"   ffmpeg failed: {r.stderr[-300:]}", file=sys.stderr); return 1
        pl["bytes"] = dst.stat().st_size
    (out / "export_report.json").write_text(json.dumps(report, indent=2))
    return 0

if __name__ == "__main__":
    sys.exit(main())
