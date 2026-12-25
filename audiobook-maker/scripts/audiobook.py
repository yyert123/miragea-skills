#!/usr/bin/env python3
"""audiobook-maker: markdown book -> chapter audio in your Miragea cloned voice -> chaptered M4B (ffmpeg)."""
from __future__ import annotations
import argparse, json, re, subprocess, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from miragea_client import Client, MirageaError  # noqa: E402


def parse_book(md: str) -> dict:
    """'# Title', optional 'Author: x', then '## Chapter' sections -> {title, author, chapters[{title,text}]}."""
    title, author, chapters, cur = "Untitled", "", [], None
    for line in md.splitlines():
        if line.startswith("## "):
            cur = {"title": line[3:].strip(), "text": ""}
            chapters.append(cur)
        elif line.startswith("# ") and not chapters:
            title = line[2:].strip()
        elif cur is None:
            m = re.match(r"author:\s*(.+)", line, re.I)
            if m:
                author = m.group(1).strip()
        else:
            cur["text"] += line + "\n"
    for c in chapters:
        c["text"] = " ".join(c["text"].split())
    return {"title": title, "author": author, "chapters": chapters}


def lint(book: dict) -> list[str]:
    out = []
    if not book["chapters"]:
        out.append("no '## Chapter' headings found")
    for i, c in enumerate(book["chapters"], 1):
        if len(c["text"].split()) < 5:
            out.append(f"chapter {i} '{c['title']}' has fewer than 5 words")
    return out


def split_text(text: str, max_chars: int = 900) -> list[str]:
    sents, chunks, cur = re.split(r"(?<=[.!?])\s+", text), [], ""
    for s in sents:
        if cur and len(cur) + len(s) + 1 > max_chars:
            chunks.append(cur); cur = s
        else:
            cur = (cur + " " + s).strip()
    return chunks + ([cur] if cur else [])


def ffmetadata(book: dict, durations_ms: list[int]) -> str:
    """FFMETADATA1 file with one [CHAPTER] per chapter (millisecond timebase)."""
    esc = lambda s: re.sub(r"([=;#\\\n])", r"\\\1", s)
    lines = [";FFMETADATA1", f"title={esc(book['title'])}"]
    if book["author"]:
        lines.append(f"artist={esc(book['author'])}")
    t = 0
    for c, d in zip(book["chapters"], durations_ms):
        lines += ["[CHAPTER]", "TIMEBASE=1/1000", f"START={t}", f"END={t + d}", f"title={esc(c['title'])}"]
        t += d
    return "\n".join(lines) + "\n"


def chapter_list(book: dict, durations_ms: list[int]) -> str:
    out, t = [], 0
    for c, d in zip(book["chapters"], durations_ms):
        s = t // 1000
        out.append(f"{s // 3600:02d}:{s % 3600 // 60:02d}:{s % 60:02d} {c['title']}")
        t += d
    return "\n".join(out) + "\n"


def duration_ms(path: Path) -> int:
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
                       capture_output=True, text=True, check=True)
    return round(float(r.stdout.strip()) * 1000)


def build_m4b(parts: list[Path], book: dict, out: Path, cover: str | None = None) -> list[int]:
    durs = [duration_ms(p) for p in parts]
    work = out.parent
    (work / "concat.txt").write_text("".join(f"file '{p.resolve()}'\n" for p in parts))
    (work / "chapters.ffmeta").write_text(ffmetadata(book, durs))
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(work / "concat.txt"),
           "-i", str(work / "chapters.ffmeta")]
    if cover:
        cmd += ["-i", cover]
    cmd += ["-map", "0:a", "-map_metadata", "1", "-map_chapters", "1"]
    if cover:
        cmd += ["-map", "2:v", "-c:v", "mjpeg", "-disposition:v", "attached_pic"]
    cmd += ["-c:a", "aac", "-b:a", "64k", "-ac", "1", str(out)]
    subprocess.run(cmd, check=True)
    (work / "chapters.txt").write_text(chapter_list(book, durs))
    return durs


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Markdown book -> chaptered M4B audiobook with a Miragea cloned voice.")
    ap.add_argument("book")
    ap.add_argument("--voice", help="Miragea actor_id (or env MIRAGEA_ACTOR_ID)")
    ap.add_argument("--out-dir", default="audiobook-out")
    ap.add_argument("--cover", help="cover image (jpg/png)")
    ap.add_argument("--lint-only", action="store_true")
    ap.add_argument("--audio-dir", help="use existing chapter01.wav... instead of calling the API (dry run)")
    a = ap.parse_args(argv)
    book = parse_book(Path(a.book).read_text())
    problems = lint(book)
    for p in problems:
        print("lint:", p, file=sys.stderr)
    if problems or a.lint_only:
        return 1 if problems else 0
    out = Path(a.out_dir); out.mkdir(parents=True, exist_ok=True)
    parts = []
    try:
        c = None if a.audio_dir else Client()
        for i, ch in enumerate(book["chapters"], 1):
            if a.audio_dir:
                parts.append(Path(a.audio_dir) / f"chapter{i:02d}.wav"); continue
            pieces = []
            for j, chunk in enumerate(split_text(ch["text"]), 1):
                pieces.append(c.speak(chunk, out / f"chapter{i:02d}_{j:02d}.wav", actor_id=a.voice))
            lst = out / f"chapter{i:02d}.txt"
            lst.write_text("".join(f"file '{p.resolve()}'\n" for p in pieces))
            wav = out / f"chapter{i:02d}.wav"
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(lst),
                            "-ar", "24000", "-ac", "1", str(wav)], check=True)
            parts.append(wav)
            print(f"chapter {i}/{len(book['chapters'])}: {ch['title']}")
    except MirageaError as e:
        print(f"audiobook-maker: {e}", file=sys.stderr)
        return 2
    m4b = out / (re.sub(r"[^A-Za-z0-9]+", "-", book["title"]).strip("-").lower() + ".m4b")
    durs = build_m4b(parts, book, m4b, a.cover)
    (out / "book.json").write_text(json.dumps({**book, "durations_ms": durs}, indent=2))
    print(f"wrote {m4b} ({sum(durs)/60000:.1f} min, {len(durs)} chapters) and chapters.txt")
    return 0


if __name__ == "__main__":
    sys.exit(main())
