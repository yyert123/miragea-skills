#!/usr/bin/env python3
"""repo-launch-video: a project README -> 30-50 s narrated launch video (hook, what it is, features, install, call to action) in a cloned voice, with SRT."""
import argparse, os, re, subprocess, sys, tempfile, textwrap
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
SIZES = {"16:9": (1920, 1080), "9:16": (1080, 1920), "1:1": (1080, 1080)}
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
MONO = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf"
FEAT = re.compile(r"^(features?|highlights?|why|what you get|key features)", re.I)
INST = re.compile(r"^(install|installation|quick ?start|getting started|usage)", re.I)


def clean(s):
    s = re.sub(r"!\[[^\]]*\]\([^)]*\)|<[^>]+>", "", s)
    s = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", s)
    return re.sub(r"[`*_]|\s+", lambda m: " " if m.group().isspace() else "", s).strip()


def parse(text):
    """Returns dict: name, tagline, features[], install (one command) ."""
    name, tagline, feats, inst, sec, fence, cmd = "", "", [], "", "", False, []
    for line in text.splitlines():
        s = line.strip()
        if s.startswith("```"):
            if fence and sec and INST.match(sec) and not inst and cmd: inst = cmd[0]
            fence, cmd = not fence, []
            continue
        if fence:
            if s and not s.startswith("#"): cmd.append(s.lstrip("$ "))
            continue
        if s.startswith("# ") and not name: name = clean(s[2:]); sec = ""; continue
        if s.startswith("#"): sec = clean(s.lstrip("#")); continue
        if not s or s.startswith(("|", ">", "---", "[!")) or re.match(r"\[!?\[", s): continue
        if re.match(r"[-*] ", s) and sec and FEAT.match(sec): feats.append(clean(s[2:]))
        elif not sec and name and not tagline and not re.match(r"[-*] ", s) and len(clean(s).split()) >= 4: tagline = clean(s)
    return {"name": name, "tagline": tagline, "features": feats, "install": inst}


def first_sentence(s):
    m = re.match(r"(.+?[.!?])(\s|$)", s)
    return (m.group(1) if m else s).rstrip(".")


def lint(d):
    w = []
    if not d["name"]: w.append("no '# Name' heading")
    if not d["tagline"]: w.append("no tagline paragraph right under the title")
    if len(d["features"]) < 2: w.append("fewer than 2 bullets under a Features/Highlights heading")
    if len(d["features"]) > 5: w.append("more than 5 features: only the first 4 are used")
    if not d["install"]: w.append("no install command in a fenced block under Install/Quick start")
    for f in d["features"][:4]:
        if len(f.split()) > 14: w.append(f"feature over 14 words: {f[:30]}...")
    return w


def cards(d):
    """(label, body, spoken, mono)"""
    n, t = d["name"], first_sentence(d["tagline"])
    out = [("INTRODUCING", n, f"Introducing {n}.", False), ("WHAT IT IS", t, t + ".", False)]
    for f in d["features"][:4]: out.append(("FEATURE", f, f.rstrip(".") + ".", False))
    if d["install"]: out.append(("INSTALL", d["install"], f"Get started with one command: {spoken_cmd(d['install'])}.", True))
    out.append(("TRY IT", n, f"Try {n} today. Link in the description.", False))
    return out


def spoken_cmd(c):
    return re.sub(r"\s+", " ", c.replace("-", " ").replace("_", " ").replace("==", " version "))


def srt_time(t):
    ms = int(round(t * 1000)); h, ms = divmod(ms, 3600000); m, ms = divmod(ms, 60000); s, ms = divmod(ms, 1000)
    return f"{h:02}:{m:02}:{s:02},{ms:03}"


def run(cmd):
    r = subprocess.run([str(c) for c in cmd], capture_output=True, text=True)
    if r.returncode: sys.exit("ffmpeg failed: " + r.stderr[-400:])
    return r.stdout


def duration(p):
    return float(run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", p]).strip())


def vf(tmp, i, label, body, mono, w, h):
    cw = (30 if mono else 24) if w >= h else (14 if mono else 16)
    paths = {}
    for k, v in (("l", label), ("b", "\n".join(textwrap.wrap(body, cw) or [" "]))):
        p = tmp / f"{i}-{k}.txt"; p.write_text(v, encoding="utf-8"); paths[k] = p
    fs = int(w * (0.04 if mono else 0.055))
    return (f"drawtext=fontfile={FONT}:textfile={paths['l']}:fontcolor=0x7dd3fc:fontsize={int(w*0.03)}:x=(w-text_w)/2:y=h*0.28,"
            f"drawtext=fontfile={MONO if mono else FONT}:textfile={paths['b']}:fontcolor=white:fontsize={fs}:line_spacing=14:x=(w-text_w)/2:y=(h-text_h)/2+h*0.03,format=yuv420p")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("readme"); ap.add_argument("-o", "--out", default="launch.mp4")
    ap.add_argument("--format", default="16:9", choices=SIZES); ap.add_argument("--voice"); ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args(argv)
    if not Path(a.readme).is_file(): print(f"launch: file not found: {a.readme}", file=sys.stderr); return 2
    d = parse(Path(a.readme).read_text(encoding="utf-8"))
    for p in lint(d): print("warning:", p)
    cs = cards(d)
    print(f"{d['name']!r}: {len(cs)} cards, about {sum(len(c[2].split()) for c in cs) / 2.5 + 0.8 * len(cs):.0f}s")
    if a.dry_run:
        for c in cs: print(f"  [{c[0]}] {c[2]}")
        return 0 if d["name"] and d["tagline"] else 1
    if not d["name"] or not d["tagline"]: sys.exit("launch: README needs a '# Name' and a tagline paragraph under it. See examples/README.md.")
    a.voice = a.voice or os.environ.get("MIRAGEA_ACTOR_ID")
    if not a.voice:
        sys.exit("launch: no voice. Pass --voice ACTOR_ID (a saved Miragea voice; create one at https://miragea.ai "
                 "or POST /v1/actors with a 3-60 s clip you own), or set MIRAGEA_ACTOR_ID.")
    from miragea_client import Client, MirageaError
    w, h = SIZES[a.format]; tmp = Path(tempfile.mkdtemp(prefix="rl-")); client = Client(); segs, cues, t = [], [], 0.0
    try:
        for i, (lab, body, say, mono) in enumerate(cs):
            wav = tmp / f"{i}.wav"; client.speak(say, wav, actor_id=a.voice)
            dur = duration(wav) + 0.7; seg = tmp / f"{i}.mp4"
            run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"color=c=0x0f172a:s={w}x{h}:r=30:d={dur}", "-i", wav,
                 "-vf", vf(tmp, i, lab, body, mono, w, h) + f",fade=in:d=0.3,fade=out:st={dur-0.3}:d=0.3", "-af", "apad=pad_dur=0.7",
                 "-t", dur, "-c:v", "libx264", "-c:a", "aac", seg])
            cues.append((t, t + dur - 0.7, say)); t += dur; segs.append(seg)
    except MirageaError as e:
        sys.exit(f"launch: {e}")
    lst = tmp / "all.txt"; lst.write_text("".join(f"file '{s}'\n" for s in segs))
    out = Path(a.out); out.with_suffix(".srt").write_text("".join(
        f"{n}\n{srt_time(x)} --> {srt_time(y)}\n{c}\n\n" for n, (x, y, c) in enumerate(cues, 1)))
    run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", 0, "-i", lst, "-c", "copy", out])
    print(f"wrote {out} and {out.with_suffix('.srt')} ({duration(str(out)):.1f}s)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
