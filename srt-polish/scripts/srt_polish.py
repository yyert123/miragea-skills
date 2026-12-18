#!/usr/bin/env python3
"""srt-polish: lint and auto-fix subtitle files (SRT) to broadcast/YouTube readability rules.
Original code. Rules follow common Netflix/BBC-style guidance: <=42 chars/line, 2 lines, ~17 cps, 0.83-7 s cues."""
import argparse, json, re, sys

MAX_CHARS, MAX_LINES, MAX_CPS, MIN_DUR, MAX_DUR, GAP = 42, 2, 17.0, 0.83, 7.0, 0.08
TC = re.compile(r"(\d+):(\d\d):(\d\d)[,.](\d{3})\s*-->\s*(\d+):(\d\d):(\d\d)[,.](\d{3})")


def _t(h, m, s, ms):
    return int(h) * 3600 + int(m) * 60 + int(s) + int(ms) / 1000


def fmt(t):
    t = max(0, round(t * 1000)); h, r = divmod(t, 3600000); m, r = divmod(r, 60000); s, ms = divmod(r, 1000)
    return f"{h:02}:{m:02}:{s:02},{ms:03}"


def parse(text):
    cues = []
    for blk in re.split(r"\n\s*\n", text.replace("\r\n", "\n").strip()):
        lines = blk.split("\n")
        for i, ln in enumerate(lines):
            m = TC.search(ln)
            if m:
                g = m.groups()
                cues.append({"start": _t(*g[:4]), "end": _t(*g[4:]), "text": " ".join(x.strip() for x in lines[i + 1:] if x.strip())})
                break
    return cues


def cps(c):
    return len(c["text"]) / max(c["end"] - c["start"], 0.001)


def wrap(text, width=MAX_CHARS, lines=MAX_LINES):
    """Balanced greedy wrap, prefers breaking after punctuation."""
    if len(text) <= width:
        return [text]
    words, best = text.split(), None
    for i in range(1, len(words)):
        a, b = " ".join(words[:i]), " ".join(words[i:])
        if len(a) > width or len(b) > width:
            continue
        score = abs(len(a) - len(b)) - (8 if a[-1] in ",.;:!?" else 0)
        if best is None or score < best[0]:
            best = (score, [a, b])
    if best:
        return best[1]
    out, cur = [], ""
    for w in words:
        if cur and len(cur) + 1 + len(w) > width:
            out.append(cur); cur = w
        else:
            cur = (cur + " " + w).strip()
    return out + [cur]


def lint(cues):
    issues = []
    for i, c in enumerate(cues, 1):
        d = c["end"] - c["start"]
        if d <= 0: issues.append((i, "end before start"))
        if d < MIN_DUR: issues.append((i, f"too short ({d:.2f}s)"))
        if d > MAX_DUR: issues.append((i, f"too long ({d:.1f}s)"))
        if cps(c) > MAX_CPS + 0.05: issues.append((i, f"reading speed {cps(c):.1f} cps > {MAX_CPS:g}"))
        ls = wrap(c["text"])
        if len(ls) > MAX_LINES or any(len(x) > MAX_CHARS for x in ls): issues.append((i, "cannot fit 2 lines of 42 chars"))
        if i < len(cues) and cues[i]["start"] < c["end"]: issues.append((i, "overlaps next cue"))
        if re.search(r"\s{2,}|\s[,.!?]", c["text"]): issues.append((i, "spacing/punctuation"))
    return issues


def split_long(c):
    """Split cue that cannot fit 2 lines at the best punctuation/space, time proportional to characters."""
    ws = c["text"].split()
    if len(c["text"]) <= MAX_CHARS * MAX_LINES or len(ws) < 2:
        return [c]
    half = len(c["text"]) / 2; pos = 0; best = (1e9, 1)
    for i, w in enumerate(ws[:-1], 1):
        pos += len(w) + 1
        sc = abs(pos - half) - (10 if w[-1] in ",.;:!?" else 0)
        if sc < best[0]: best = (sc, i)
    a, b = " ".join(ws[:best[1]]), " ".join(ws[best[1]:])
    mid = c["start"] + (c["end"] - c["start"]) * len(a) / (len(a) + len(b))
    return split_long({"start": c["start"], "end": mid, "text": a}) + split_long({"start": mid, "end": c["end"], "text": b})


def fix(cues):
    """Per source cue: tidy text, extend its span into following silence if reading speed needs it, then split by length."""
    out = []
    for i, c in enumerate(cues):
        t = re.sub(r"\s+([,.!?;:])", r"\1", re.sub(r"\s{2,}", " ", c["text"])).strip()
        st, en = c["start"], c["end"]
        if en <= st: en = st + MIN_DUR
        nxt = cues[i + 1]["start"] - GAP if i + 1 < len(cues) else None
        want = st + min(max(MIN_DUR, len(t) / MAX_CPS), MAX_DUR * max(1, len(t) // (MAX_CHARS * MAX_LINES) + 1))
        en = max(en, want if nxt is None else min(want, nxt))
        if nxt is not None and en > nxt and nxt > st: en = nxt
        out += split_long({"start": st, "end": en, "text": t})
    return out


def render(cues):
    return "\n".join(f"{i}\n{fmt(c['start'])} --> {fmt(c['end'])}\n" + "\n".join(wrap(c["text"])) + "\n" for i, c in enumerate(cues, 1))


def main(argv=None):
    ap = argparse.ArgumentParser(description="Lint and auto-fix SRT subtitles.")
    ap.add_argument("srt"); ap.add_argument("-o"); ap.add_argument("--check", action="store_true", help="lint only, exit 1 on issues")
    a = ap.parse_args(argv)
    cues = parse(open(a.srt, encoding="utf-8").read())
    before = lint(cues)
    if a.check:
        print(json.dumps({"cues": len(cues), "issues": [{"cue": i, "problem": p} for i, p in before]}, indent=1))
        return 1 if before else 0
    fixed = fix(cues); after = lint(fixed)
    out = a.o or re.sub(r"(\.srt)?$", ".polished.srt", a.srt, count=1)
    open(out, "w", encoding="utf-8").write(render(fixed))
    print(json.dumps({"out": out, "cues_before": len(cues), "cues_after": len(fixed), "issues_before": len(before),
                      "issues_after": len(after), "remaining": [{"cue": i, "problem": p} for i, p in after]}, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
