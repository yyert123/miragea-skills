#!/usr/bin/env python3
"""Animated lower-third name titles from a markdown list: one .ass file, optional ffmpeg burn. No API needed."""
import argparse, json, re, subprocess, sys
from pathlib import Path
ROW = re.compile(r"^[-*]\s*(\d+(?::\d+){0,2}(?:\.\d+)?)\s*-\s*(\d+(?::\d+){0,2}(?:\.\d+)?)\s*\|\s*(.+?)\s*(?:\|\s*(.*?))?\s*$")


def secs(t):
    p = [float(x) for x in t.split(":")]
    s = 0.0
    for x in p: s = s * 60 + x
    return s


def parse(text):
    d = {"title": "", "accent": "#ff4d4d", "style": "bar", "items": []}
    for n, line in enumerate(text.splitlines(), 1):
        s = line.strip()
        if s.startswith("# ") and not d["title"]: d["title"] = s[2:].strip()
        elif s[:1] in "-*" and s:
            m = ROW.match(s)
            if m: d["items"].append({"start": secs(m[1]), "end": secs(m[2]), "name": m[3], "sub": m[4] or "", "line": n})
            else: d["items"].append({"bad": n, "raw": s})
        elif ":" in s:
            k, v = s.split(":", 1)
            if k.strip().lower() in ("accent", "style"): d[k.strip().lower()] = v.strip()
    return d


def lint(d, duration=None):
    w = []
    if not re.fullmatch(r"#[0-9a-fA-F]{6}", d["accent"]): w.append(f"Accent must be #RRGGBB, got {d['accent']!r}")
    if d["style"] not in ("bar", "box"): w.append("Style must be bar or box")
    if not d["items"]: w.append("no '- 00:02-00:07 | Name | Subtitle' rows")
    last = None
    for i in sorted([x for x in d["items"] if "bad" not in x], key=lambda x: x["start"]):
        L = i["line"]
        if i["end"] <= i["start"]: w.append(f"line {L}: end is not after start")
        elif i["end"] - i["start"] < 2: w.append(f"line {L}: under 2 s is too short to read")
        elif i["end"] - i["start"] > 8: w.append(f"line {L}: over 8 s, lower thirds feel stale after about 6 s")
        if len(i["name"]) > 34: w.append(f"line {L}: name over 34 characters will be cut off")
        if len(i["sub"]) > 48: w.append(f"line {L}: subtitle over 48 characters")
        if last and i["start"] < last["end"]: w.append(f"line {L}: overlaps the previous title")
        if duration and i["end"] > duration: w.append(f"line {L}: ends after the video ({duration:.1f}s)")
        last = i
    w += [f"line {x['bad']}: cannot parse {x['raw']!r}" for x in d["items"] if "bad" in x]
    return w


def ts(s):
    return f"{int(s//3600)}:{int(s%3600//60):02d}:{s%60:05.2f}"


def bgr(hexc):
    h = hexc.lstrip("#")
    return f"&H{h[4:6]}{h[2:4]}{h[0:2]}&".upper()


def ass(d, w=1920, h=1080):
    """Bar slides in from the left, text fades in; box style has a dark panel. Positions scale with the frame."""
    k = h / 1080
    x, y = int(w * 0.06), int(h * 0.80)
    bh, ac = int(110 * k), bgr(d["accent"])
    out = [f"[Script Info]\nScriptType: v4.00+\nPlayResX: {w}\nPlayResY: {h}\nWrapStyle: 2\n",
           "[V4+ Styles]\nFormat: Name,Fontname,Fontsize,PrimaryColour,SecondaryColour,OutlineColour,BackColour,Bold,Italic,Underline,StrikeOut,ScaleX,ScaleY,Spacing,Angle,BorderStyle,Outline,Shadow,Alignment,MarginL,MarginR,MarginV,Encoding",
           f"Style: Default,DejaVu Sans,{int(46*k)},&H00FFFFFF,&H00FFFFFF,&H00000000,&H80000000,1,0,0,0,100,100,0,0,1,2,1,7,0,0,0,1",
           f"Style: Sub,DejaVu Sans,{int(30*k)},&H00E6E6E6,&H00FFFFFF,&H00000000,&H80000000,0,0,0,0,100,100,0,0,1,1,1,7,0,0,0,1",
           f"Style: Shape,DejaVu Sans,20,{ac},{ac},&H00000000,&H00000000,0,0,0,0,100,100,0,0,1,0,0,7,0,0,0,1",
           "Style: Panel,DejaVu Sans,20,&H00000000,&H00000000,&H00000000,&H00000000,0,0,0,0,100,100,0,0,1,0,0,7,0,0,0,1\n",
           "[Events]\nFormat: Layer,Start,End,Style,Name,MarginL,MarginR,MarginV,Effect,Text"]
    for i in sorted([x for x in d["items"] if "bad" not in x], key=lambda x: x["start"]):
        s, e = ts(i["start"]), ts(i["end"])
        bw = int(w * 0.44)
        if d["style"] == "box":
            out.append(f"Dialogue: 0,{s},{e},Panel,,0,0,0,,{{\\pos(0,0)\\alpha&H55&\\fad(250,250)\\p1}}m {x-20} {y-12} l {x-20+bw} {y-12} l {x-20+bw} {y-12+bh+24} l {x-20} {y-12+bh+24}{{\\p0}}")
        out.append(f"Dialogue: 1,{s},{e},Shape,,0,0,0,,{{\\move({x-60},0,{x},0,0,350)\\fad(0,250)\\p1}}m 0 {y} l {int(8*k)} {y} l {int(8*k)} {y+bh} l 0 {y+bh}{{\\p0}}")
        out.append(f"Dialogue: 2,{s},{e},Default,,0,0,0,,{{\\pos({x+int(26*k)},{y+int(6*k)})\\fad(300,250)}}{i['name'].replace(chr(10), ' ')}")
        if i["sub"]: out.append(f"Dialogue: 2,{s},{e},Sub,,0,0,0,,{{\\pos({x+int(26*k)},{y+int(66*k)})\\fad(450,250)}}{i['sub']}")
    return "\n".join(out) + "\n"


def probe(video):
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height:format=duration", "-of", "json", video], capture_output=True, text=True)
    j = json.loads(r.stdout)
    return int(j["streams"][0]["width"]), int(j["streams"][0]["height"]), float(j["format"]["duration"])


def main(argv=None):
    ap = argparse.ArgumentParser(description="Animated lower thirds (.ass) from markdown, optional burn into a video.")
    ap.add_argument("titles"); ap.add_argument("--video"); ap.add_argument("-o", "--out", default="lower-thirds-out")
    ap.add_argument("--dry-run", action="store_true", help="lint only")
    a = ap.parse_args(argv)
    d = parse(Path(a.titles).read_text())
    w, h, dur = (1920, 1080, None)
    if a.video: w, h, dur = probe(a.video)
    issues = lint(d, dur)
    for i in issues: print("WARN", i)
    if a.dry_run: return 1 if any("cannot parse" in i or "no '-" in i for i in issues) else 0
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    (out / "lower_thirds.ass").write_text(ass(d, w, h))
    print("wrote", out / "lower_thirds.ass")
    if a.video:
        dest = out / "with_lower_thirds.mp4"
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", a.video, "-vf", f"ass={out/'lower_thirds.ass'}", "-c:a", "copy", str(dest)], check=True)
        print("wrote", dest)
    return 0


if __name__ == "__main__":
    sys.exit(main())
