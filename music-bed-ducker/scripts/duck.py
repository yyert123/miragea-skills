#!/usr/bin/env python3
"""music-bed-ducker: put background music under an AI voiceover and auto-duck it while the voice speaks.

Narration comes from a file or from text voiced with the Miragea API (actor_id). Music is looped/trimmed to fit,
faded in/out and sidechain-compressed by the voice. Optional video input: video stream copied, audio replaced.
"""
import argparse, json, os, subprocess, sys, tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))


def duration(p):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=nw=1:nk=1", str(p)],
                       capture_output=True, text=True)
    try:
        return float(r.stdout.strip())
    except ValueError:
        raise SystemExit(f"cannot read duration of {p}: is it a valid media file?")


def build_filter(total, music_db=-18.0, fade=1.5, tail=2.0, ratio=8.0, threshold=0.03):
    """filter_complex: [0] narration, [1] music -> [out]. Music runs `tail` s after voice, fades in/out."""
    if not (-40 <= music_db <= 0):
        raise ValueError("--music-db must be between -40 and 0")
    end = total + tail
    fo = max(end - fade, 0)
    return (f"[1:a]aloop=loop=-1:size=2e9,atrim=0:{end:.3f},volume={music_db}dB,afade=t=in:d={fade},"
            f"afade=t=out:st={fo:.3f}:d={fade}[m];"
            f"[0:a]apad=pad_dur={tail},asplit=2[vo][sc];"
            f"[m][sc]sidechaincompress=threshold={threshold}:ratio={ratio}:attack=20:release=400[d];"
            f"[vo][d]amix=inputs=2:duration=first:normalize=0,alimiter=limit=0.95[out]")


def mix(narr, music, out, video=None, **kw):
    total = duration(narr)
    fc = build_filter(total, **kw)
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-i", str(narr), "-i", str(music)]
    if video:
        cmd += ["-i", str(video), "-filter_complex", fc, "-map", "2:v", "-map", "[out]", "-c:v", "copy", "-c:a", "aac", "-shortest"]
    else:
        cmd += ["-filter_complex", fc, "-map", "[out]"]
        if str(out).endswith(".mp3"):
            cmd += ["-c:a", "libmp3lame", "-q:a", "2"]
    cmd.append(str(out))
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode:
        raise SystemExit("ffmpeg failed: " + r.stderr[-400:])
    return cmd


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    src = ap.add_mutually_exclusive_group(required=True)
    src.add_argument("--narration", help="existing voiceover audio file")
    src.add_argument("--text", help="text to voice with Miragea (needs MIRAGEA_API_KEY + actor_id)")
    ap.add_argument("--music", required=True, help="background music file (use music you have rights to)")
    ap.add_argument("--video", help="optional video to put the mix on")
    ap.add_argument("--voice", help="Miragea actor_id (or env MIRAGEA_ACTOR_ID)")
    ap.add_argument("-o", "--out", default="mixed.mp4")
    ap.add_argument("--music-db", type=float, default=-18.0)
    ap.add_argument("--dry-run", action="store_true", help="print the plan, no network, no render")
    a = ap.parse_args(argv)
    if not Path(a.music).exists():
        print(f"music file not found: {a.music}", file=sys.stderr); return 2
    if a.dry_run:
        print(json.dumps({"music": a.music, "music_db": a.music_db, "text": bool(a.text), "out": a.out,
                          "filter": build_filter(10.0, a.music_db)}, indent=1)); return 0
    narr = a.narration
    if a.text:
        from miragea_client import Client, MirageaError
        narr = Path(tempfile.mkdtemp()) / "voice.wav"
        try:
            Client().speak(a.text, narr, actor_id=a.voice)
        except MirageaError as e:
            print(e, file=sys.stderr); return 2
    mix(narr, a.music, a.out, a.video, music_db=a.music_db)
    print(json.dumps({"out": a.out, "seconds": round(duration(a.out), 1)}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
