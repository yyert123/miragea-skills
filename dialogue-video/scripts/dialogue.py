#!/usr/bin/env python3
"""Dialogue Video: a 'Speaker: line' script becomes a two-voice (or more) narrated video, one card per line, speaker name on screen, SRT."""
import argparse, os, re, subprocess, sys, tempfile, textwrap
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
SIZES = {"9:16": (1080, 1920), "16:9": (1920, 1080), "1:1": (1080, 1080)}
COLORS = ["0x1b1b2f", "0x2f1b2b", "0x13322d", "0x332a17"]
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
LINE = re.compile(r"^([A-Za-z][\w .'-]{0,23}):\s*(\S.*)$")


def parse(text):
    """'# Title' then 'Speaker: line'. Returns (title, [(speaker, line)])."""
    title, lines = "", []
    for raw in text.splitlines():
        s = raw.strip()
        if s.startswith("# ") and not title: title = s[2:].strip()
        elif (m := LINE.match(s)): lines.append((m.group(1).strip(), m.group(2).strip()))
        elif s and lines and not s.startswith("#"): lines[-1] = (lines[-1][0], lines[-1][1] + " " + s)
    return title, lines


def parse_voices(spec):
    out = {}
    for part in filter(None, (spec or "").split(",")):
        if "=" not in part: sys.exit(f"dialogue: --voices wants Name=ACTOR_ID pairs, got {part!r}")
        k, v = part.split("=", 1); out[k.strip()] = v.strip()
    return out


def lint(title, lines):
    w = []
    if not title: w.append("no '# Title' line")
    if not lines: w.append("no 'Speaker: line' lines")
    if len({s for s, _ in lines}) > 4: w.append("more than 4 speakers: viewers lose track")
    if len(lines) > 16: w.append("more than 16 lines: split into two videos")
    for s, l in lines:
        if len(l.split()) > 35: w.append(f"line over 35 words ({s}): {l[:30]}...")
    for a, b in zip(lines, lines[1:]):
        if a[0] == b[0]: w.append(f"same speaker twice in a row ({a[0]}): merge or alternate")
    return w


def srt_time(t):
    ms = int(round(t * 1000)); h, ms = divmod(ms, 3600000); m, ms = divmod(ms, 60000); s, ms = divmod(ms, 1000)
    return f"{h:02}:{m:02}:{s:02},{ms:03}"


def run(cmd):
    r = subprocess.run([str(c) for c in cmd], capture_output=True, text=True)
    if r.returncode: sys.exit("ffmpeg failed: " + r.stderr[-400:])
    return r.stdout


def duration(p):
    return float(run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", p]).strip())


def vf(tmp, i, speaker, line, w, h):
    cw = 24 if w < h else 44
    files = {}
    for k, v in (("s", speaker.upper()), ("l", "\n".join(textwrap.wrap(line, cw)))):
        p = tmp / f"{i}-{k}.txt"; p.write_text(v, encoding="utf-8"); files[k] = p
    return (f"drawtext=fontfile={FONT}:textfile={files['s']}:fontcolor=0xffd166:fontsize={int(w*0.05)}:x=(w-text_w)/2:y=h*0.25,"
            f"drawtext=fontfile={FONT}:textfile={files['l']}:fontcolor=white:fontsize={int(w*0.05)}:line_spacing=14:x=(w-text_w)/2:y=h*0.38,format=yuv420p")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("script"); ap.add_argument("-o", "--out", default="dialogue.mp4")
    ap.add_argument("--format", default="9:16", choices=SIZES)
    ap.add_argument("--voices", help="Speaker=ACTOR_ID,Speaker2=ACTOR_ID (default voice: MIRAGEA_ACTOR_ID)")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args(argv)
    title, lines = parse(Path(a.script).read_text(encoding="utf-8"))
    for p in lint(title, lines): print("warning:", p)
    names = sorted({s for s, _ in lines})
    print(f"{title!r}: {len(lines)} lines, speakers {names}, about {sum(len(l.split()) for _, l in lines) / 2.5:.0f}s")
    if a.dry_run: return 1 if not lines else 0
    if not lines: sys.exit("dialogue: no 'Speaker: line' lines found. See examples/dialogue.md.")
    voices, default = parse_voices(a.voices), os.environ.get("MIRAGEA_ACTOR_ID")
    missing = [n for n in names if n not in voices and not default]
    if missing:
        sys.exit(f"dialogue: no voice for {missing}. Pass --voices {missing[0]}=ACTOR_ID,... or set MIRAGEA_ACTOR_ID "
                 "(saved Miragea voices: https://miragea.ai, or POST /v1/actors with a 3-60 s clip you own).")
    from miragea_client import Client, MirageaError
    w, h = SIZES[a.format]; tmp = Path(tempfile.mkdtemp(prefix="dl-")); client = Client()
    colors = {n: COLORS[i % len(COLORS)] for i, n in enumerate(names)}; segs, cues, t = [], [], 0.0
    try:
        for i, (sp, line) in enumerate(lines):
            wav = tmp / f"{i}.wav"; client.speak(line, wav, actor_id=voices.get(sp, default))
            d = duration(wav) + 0.5; seg = tmp / f"{i}.mp4"
            run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"color=c={colors[sp]}:s={w}x{h}:r=30:d={d}", "-i", wav,
                 "-vf", vf(tmp, i, sp, line, w, h), "-af", "apad=pad_dur=0.5", "-t", d, "-c:v", "libx264", "-c:a", "aac", seg])
            cues.append((t, t + d - 0.5, f"{sp}: {line}")); t += d; segs.append(seg)
    except MirageaError as e:
        sys.exit(f"dialogue: {e}")
    lst = tmp / "all.txt"; lst.write_text("".join(f"file '{s}'\n" for s in segs))
    out = Path(a.out); out.with_suffix(".srt").write_text("".join(
        f"{n}\n{srt_time(x)} --> {srt_time(y)}\n{c}\n\n" for n, (x, y, c) in enumerate(cues, 1)))
    run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", 0, "-i", lst, "-c", "copy", out])
    print(f"wrote {out} and {out.with_suffix('.srt')} ({duration(str(out)):.1f}s)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
