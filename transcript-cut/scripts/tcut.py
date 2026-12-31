#!/usr/bin/env python3
"""transcript-cut: edit a video by deleting text. Quote the words to remove; the cut lands on the words.

    python3 tcut.py talk.mp4 --remove "so basically what I wanted to say" --remove "as I said ... in the intro" --dry-run
    python3 tcut.py talk.mp4 --edits edits.txt -o talk-cut.mp4

Phrase syntax: "words" | "words@2" (2nd occurrence) | "start words ... end words" (everything from start through end).
Word timing: Miragea speech recognition (env MIRAGEA_API_KEY) or --transcript saved.json. Writes edited SRT too.
"""
from __future__ import annotations
import argparse, json, re, subprocess, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from cues import words as get_words, build_cues, to_srt  # noqa: E402


def norm(w):
    return re.sub(r"[^a-z0-9']", "", w.lower())


def toks(s):
    return [norm(t) for t in s.split() if norm(t)]


def find(ws, target, occ=1, start=0):
    n, seen = len(target), 0
    for i in range(start, len(ws) - n + 1):
        if [norm(w["text"]) for w in ws[i:i + n]] == target:
            seen += 1
            if seen == occ:
                return i
    raise ValueError(f"Not found in transcript: {' '.join(target)!r} (occurrence {occ}, saw {seen}).")


def resolve(ws, spec):
    """spec -> (first word index, last word index)."""
    occ = 1
    m = re.search(r"@(\d+)\s*$", spec)
    if m:
        occ, spec = int(m.group(1)), spec[:m.start()]
    if "..." in spec:
        a, b = [toks(x) for x in spec.split("...", 1)]
        if not a or not b:
            raise ValueError(f"Both sides of '...' need words: {spec!r}")
        i = find(ws, a, occ)
        j = find(ws, b, 1, i + len(a) - 1)
        return i, j + len(b) - 1
    t = toks(spec)
    if not t:
        raise ValueError("Empty phrase to remove.")
    i = find(ws, t, occ)
    return i, i + len(t) - 1


def load_specs(a):
    specs = list(a.remove or [])
    if a.edits:
        for line in Path(a.edits).read_text().splitlines():
            line = line.strip()
            if line and not line.startswith("#"):
                specs.append(re.sub(r"^(-|delete:|remove:)\s*", "", line).strip().strip('"'))
    if not specs:
        raise ValueError("Nothing to remove. Use --remove \"phrase\" or --edits edits.txt.")
    return specs


def plan(ws, specs, total, pad=0.03):
    """Cut intervals (merged) and keep segments, in seconds."""
    cuts = []
    for sp in specs:
        i, j = resolve(ws, sp)
        s = ws[i]["start"] - pad
        if i > 0:
            s = max(s, ws[i - 1]["end"])
        e = ws[j]["end"] + pad
        if j + 1 < len(ws):
            e = min(e, ws[j + 1]["start"])
        cuts.append([max(0.0, s), min(total, e), (i, j), sp])
    cuts.sort(key=lambda c: c[0])
    merged = []
    for c in cuts:
        if merged and c[0] <= merged[-1][1] + 0.05:
            merged[-1][1] = max(merged[-1][1], c[1])
            merged[-1][2] = (merged[-1][2][0], max(merged[-1][2][1], c[2][1]))
        else:
            merged.append(c)
    keeps, t = [], 0.0
    for c in merged:
        if c[0] - t > 0.05:
            keeps.append((round(t, 3), round(c[0], 3)))
        t = c[1]
    if total - t > 0.05:
        keeps.append((round(t, 3), round(total, 3)))
    if not keeps:
        raise ValueError("Those edits would remove the whole video.")
    return merged, keeps


def ffmpeg_cmd(src, keeps, out, video, fade=0.012):
    parts, ins = [], ""
    for k, (s, e) in enumerate(keeps):
        d = e - s
        f = min(fade, d / 2)
        if video:
            parts.append(f"[0:v]trim={s}:{e},setpts=PTS-STARTPTS[v{k}]")
            ins += f"[v{k}]"
        parts.append(f"[0:a]atrim={s}:{e},asetpts=PTS-STARTPTS,afade=t=in:d={f:.3f},afade=t=out:st={d - f:.3f}:d={f:.3f}[a{k}]")
        ins += f"[a{k}]"
    n = len(keeps)
    parts.append(f"{ins}concat=n={n}:v={1 if video else 0}:a=1" + ("[v][a]" if video else "[a]"))
    cmd = ["ffmpeg", "-y", "-v", "error", "-i", src, "-filter_complex", ";".join(parts)]
    cmd += (["-map", "[v]", "-map", "[a]", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k"]
            if video else ["-map", "[a]", "-c:a", "aac", "-b:a", "160k"])
    return cmd + [out]


def remap(ws, merged, keeps):
    """Words that survive, with times shifted to the edited timeline."""
    cut_idx = {k for c in merged for k in range(c[2][0], c[2][1] + 1)}
    out = []
    for idx, w in enumerate(ws):
        if idx in cut_idx:
            continue
        shift, pos = 0.0, 0.0
        for s, e in keeps:
            if w["start"] >= s - 1e-6 and w["start"] < e:
                out.append({**w, "start": round(pos + w["start"] - s, 3), "end": round(pos + min(w["end"], e) - s, 3)})
                break
            pos += e - s
    return out


def probe(path):
    r = subprocess.run(["ffprobe", "-v", "error", "-print_format", "json", "-show_streams", "-show_format", path], capture_output=True, text=True)
    if r.returncode:
        raise RuntimeError(f"ffprobe failed for {path}")
    j = json.loads(r.stdout)
    return float(j["format"]["duration"]), any(s["codec_type"] == "video" for s in j["streams"])


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("media"); ap.add_argument("--remove", action="append"); ap.add_argument("--edits")
    ap.add_argument("--transcript"); ap.add_argument("-o", "--out"); ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args(argv)
    from miragea_client import Client, MirageaError
    try:
        if not Path(a.media).exists():
            raise ValueError(f"File not found: {a.media}")
        specs = load_specs(a)
        total, video = probe(a.media)
        if a.transcript:
            tr = json.loads(Path(a.transcript).read_text())
        else:
            tr = Client().transcribe(a.media)
            Path(a.media).with_suffix(".transcript.json").write_text(json.dumps(tr))
        ws = get_words(tr)
        merged, keeps = plan(ws, specs, total)
        saved = sum(c[1] - c[0] for c in merged)
        for c in merged:
            print(f"cut {c[0]:.2f}-{c[1]:.2f}s  {' '.join(w['text'] for w in ws[c[2][0]:c[2][1] + 1])!r}")
        print(f"Removes {saved:.1f}s of {total:.1f}s -> {total - saved:.1f}s")
        if a.dry_run:
            return 0
        out = a.out or str(Path(a.media).with_name(Path(a.media).stem + "-cut" + (".mp4" if video else ".m4a")))
        subprocess.run(ffmpeg_cmd(a.media, keeps, out, video), check=True)
        srt = Path(out).with_suffix(".srt")
        srt.write_text(to_srt(build_cues(remap(ws, merged, keeps), "standard")))
        print("Wrote", out, "and", srt, f"({probe(out)[0]:.1f}s)")
        return 0
    except (MirageaError, ValueError) as e:
        print("Error:", e, getattr(e, "hint", ""), file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
