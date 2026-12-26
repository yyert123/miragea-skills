#!/usr/bin/env python3
"""YouTube intro sting (3-6 s) + 20 s end-screen outro with safe element zones, voiced in a cloned Miragea voice."""
import argparse, json, os, re, subprocess, sys, tempfile, textwrap
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
W, H = 1920, 1080
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
# End-screen guide rectangles (x, y, w, h) on a 1920x1080 canvas, inside YouTube's allowed area; subscribe is a square guide (centre x, y, half size).
ZONES = {"video_left": (160, 280, 704, 396), "video_right": (1056, 280, 704, 396), "subscribe": (960, 820, 90)}


def parse(text):
    """'# Channel', then 'Tagline:', 'Intro:', 'Outro:', 'Accent:' lines."""
    d = {"name": "", "tagline": "", "intro": "", "outro": "", "accent": "#ff4d4d"}
    for line in text.splitlines():
        s = line.strip()
        if s.startswith("# ") and not d["name"]: d["name"] = s[2:].strip()
        elif ":" in s:
            k, v = s.split(":", 1)
            if k.strip().lower() in d: d[k.strip().lower()] = v.strip()
    return d


def lint(d):
    w = []
    if not d["name"]: w.append("no '# Channel name' line")
    if not re.fullmatch(r"#[0-9a-fA-F]{6}", d["accent"]): w.append(f"Accent must be #RRGGBB, got {d['accent']!r}")
    if len(d["name"]) > 32: w.append("channel name over 32 characters: it will be tiny on the card")
    n = len(d["intro"].split())
    if not d["intro"]: w.append("no 'Intro:' line to speak")
    elif n > 18: w.append(f"intro is {n} words (about {n/2.6:.0f}s): keep a sting under 6 s, 15 words or fewer")
    o = len(d["outro"].split())
    if not d["outro"]: w.append("no 'Outro:' line to speak")
    elif o / 2.6 > 18: w.append(f"outro is {o} words (about {o/2.6:.0f}s): it must fit the 20 s end screen, 45 words or fewer")
    return w


def zones_json():
    return {"canvas": [W, H], "duration_s": 20, "note": "Place YouTube end-screen elements on these guides in YouTube Studio (video, video, subscribe).",
            "elements": [{"type": "video", "x": z[0], "y": z[1], "w": z[2], "h": z[3]} for z in (ZONES["video_left"], ZONES["video_right"])]
            + [{"type": "subscribe", "cx": ZONES["subscribe"][0], "cy": ZONES["subscribe"][1], "half_size": ZONES["subscribe"][2]}]}


def srt_time(t):
    ms = int(round(t * 1000)); h, ms = divmod(ms, 3600000); m, ms = divmod(ms, 60000); s, ms = divmod(ms, 1000)
    return f"{h:02}:{m:02}:{s:02},{ms:03}"


def run(cmd):
    r = subprocess.run([str(c) for c in cmd], capture_output=True, text=True)
    if r.returncode: sys.exit("ffmpeg failed: " + r.stderr[-400:])
    return r.stdout


def duration(p):
    return float(run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", p]).strip())


def txt(tmp, name, s):
    p = tmp / name; p.write_text(s, encoding="utf-8"); return p


def intro_vf(tmp, d, dur):
    acc = "0x" + d["accent"][1:]
    t = txt(tmp, "n.txt", "\n".join(textwrap.wrap(d["name"], 22))); g = txt(tmp, "g.txt", d["tagline"] or " ")
    return (f"drawbox=x=(iw-760)/2:y=640:w='760*min(t/0.8\\,1)':h=8:color={acc}:t=fill,"
            f"drawtext=fontfile={FONT}:textfile={t}:fontcolor=white:fontsize=110:line_spacing=12:x=(w-text_w)/2:y=380-text_h/2:alpha='min(t/0.5\\,1)',"
            f"drawtext=fontfile={FONT}:textfile={g}:fontcolor=white@0.85:fontsize=48:x=(w-text_w)/2:y=700:alpha='min(max(t-0.5\\,0)/0.5\\,1)',"
            f"fade=out:st={dur-0.4}:d=0.4,format=yuv420p")


def outro_vf(tmp, d):
    acc = "0x" + d["accent"][1:]; v = ZONES["video_left"], ZONES["video_right"]
    boxes = ",".join(f"drawbox=x={x}:y={y}:w={w}:h={h}:color={acc}@0.9:t=6,drawbox=x={x}:y={y}:w={w}:h={h}:color=white@0.06:t=fill" for x, y, w, h in v)
    cx, cy, r = ZONES["subscribe"]
    sub = txt(tmp, "s.txt", "SUBSCRIBE"); head = txt(tmp, "h.txt", d["name"]); nxt = txt(tmp, "x.txt", "WATCH NEXT")
    return (f"{boxes},drawbox=x={cx-r}:y={cy-r}:w={2*r}:h={2*r}:color={acc}:t=6,"
            f"drawtext=fontfile={FONT}:textfile={head}:fontcolor=white:fontsize=72:x=(w-text_w)/2:y=100,"
            f"drawtext=fontfile={FONT}:textfile={nxt}:fontcolor=white@0.8:fontsize=40:x=(w-text_w)/2:y=200,"
            f"drawtext=fontfile={FONT}:textfile={sub}:fontcolor=white:fontsize=30:x={cx}-text_w/2:y={cy+r+24},format=yuv420p")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("script"); ap.add_argument("-o", "--outdir", default="intro-outro-out")
    ap.add_argument("--voice"); ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args(argv)
    d = parse(Path(a.script).read_text(encoding="utf-8"))
    for p in lint(d): print("warning:", p)
    print(f"{d['name']!r}: intro about {len(d['intro'].split())/2.6+1.2:.0f}s, outro fixed 20s")
    if a.dry_run: return 1 if not d["name"] or not d["intro"] or not d["outro"] else 0
    if not (d["name"] and d["intro"] and d["outro"]): sys.exit("introoutro: need '# Name', 'Intro:' and 'Outro:'. See examples/channel.md.")
    a.voice = a.voice or os.environ.get("MIRAGEA_ACTOR_ID")
    if not a.voice:
        sys.exit("introoutro: no voice. Pass --voice ACTOR_ID (a saved Miragea voice; add one at https://miragea.ai "
                 "or POST /v1/actors with a 3-60 s clip you own), or set MIRAGEA_ACTOR_ID.")
    from miragea_client import Client, MirageaError
    out = Path(a.outdir); out.mkdir(parents=True, exist_ok=True); tmp = Path(tempfile.mkdtemp(prefix="io-")); c = Client()
    try:
        wi, wo = tmp / "i.wav", tmp / "o.wav"; c.speak(d["intro"], wi, actor_id=a.voice); c.speak(d["outro"], wo, actor_id=a.voice)
    except MirageaError as e:
        sys.exit(f"introoutro: {e}")
    di, do = duration(wi), duration(wo)
    if do > 19: print(f"warning: outro speech is {do:.1f}s; it will be cut at 20 s: shorten the Outro line")
    ti = min(max(di + 1.2, 3.0), 8.0)
    bg = "0x0f0f1a"
    run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"color=c={bg}:s={W}x{H}:r=30:d={ti}", "-i", wi, "-vf", intro_vf(tmp, d, ti),
         "-af", "adelay=500|500,apad", "-t", ti, "-c:v", "libx264", "-c:a", "aac", out / "intro.mp4"])
    run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"color=c={bg}:s={W}x{H}:r=30:d=20", "-i", wo, "-vf", outro_vf(tmp, d),
         "-af", "adelay=500|500,apad", "-t", 20, "-c:v", "libx264", "-c:a", "aac", out / "outro.mp4"])
    (out / "end_screen_zones.json").write_text(json.dumps(zones_json(), indent=2))
    (out / "intro.srt").write_text(f"1\n{srt_time(0.5)} --> {srt_time(0.5 + di)}\n{d['intro']}\n\n")
    (out / "outro.srt").write_text(f"1\n{srt_time(0.5)} --> {srt_time(min(0.5 + do, 20))}\n{d['outro']}\n\n")
    print(f"wrote {out}/intro.mp4 ({ti:.1f}s), outro.mp4 (20s), end_screen_zones.json, SRTs")
    return 0


if __name__ == "__main__":
    sys.exit(main())
