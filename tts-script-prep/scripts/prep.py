#!/usr/bin/env python3
"""tts-script-prep: make a script read correctly by an AI voice (numbers, money, dates, acronyms, brand names).

Rewrites written-form text into spoken-form text, applies your own pronunciation lexicon, and can voice the
result with Miragea (actor_id). Pure Python, no dependencies for the text step.
"""
import argparse, json, re, sys
from pathlib import Path

ONES = "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split()
TENS = "_ _ twenty thirty forty fifty sixty seventy eighty ninety".split()
SCALES = [(10**9, "billion"), (10**6, "million"), (1000, "thousand")]
ORD = {"one": "first", "two": "second", "three": "third", "five": "fifth", "eight": "eighth", "nine": "ninth", "twelve": "twelfth"}
MONTHS = "January February March April May June July August September October November December".split()
ABBR = {"Dr.": "Doctor", "Mr.": "Mister", "Mrs.": "Missus", "St.": "Saint", "vs.": "versus", "etc.": "et cetera",
        "e.g.": "for example", "i.e.": "that is", "approx.": "approximately", "min.": "minutes"}
UNITS = {"kg": "kilograms", "km": "kilometers", "mph": "miles per hour", "GB": "gigabytes", "MB": "megabytes",
         "ms": "milliseconds", "kb": "kilobytes", "TB": "terabytes", "%": "percent"}
# letters read one by one
SPELL = {"AI", "API", "URL", "CPU", "GPU", "SEO", "CEO", "USA", "UK", "UI", "UX", "HTML", "CSS", "SQL", "FAQ", "PDF", "TV", "USB", "VPN", "SDK", "AM", "PM", "CLI", "MP4", "SRT"}
SAY_AS_WORD = {"NASA": "NASA", "SaaS": "sass"}


def num_words(n):
    if n < 0:
        return "minus " + num_words(-n)
    if n < 20:
        return ONES[n]
    if n < 100:
        return TENS[n // 10] + ("-" + ONES[n % 10] if n % 10 else "")
    if n < 1000:
        return ONES[n // 100] + " hundred" + (" and " + num_words(n % 100) if n % 100 else "")
    for v, name in SCALES:
        if n >= v:
            r = n % v
            return num_words(n // v) + " " + name + (" " + num_words(r) if r else "")


def year_words(y):
    if 2000 <= y <= 2009:
        return num_words(y)
    a, b = divmod(y, 100)
    return num_words(a) + " " + ("oh " + ONES[b] if 0 < b < 10 else num_words(b) if b else "hundred")


def ordinal(n):
    w = num_words(n)
    head, sep, last = w.rpartition("-") if "-" in w else w.rpartition(" ")
    if last in ORD:
        last = ORD[last]
    elif last.endswith("y"):
        last = last[:-1] + "ieth"
    else:
        last += "th"
    return head + sep + last


def decimal(s):
    i, f = s.split(".")
    return num_words(int(i.replace(",", ""))) + " point " + " ".join(ONES[int(c)] for c in f)


def money(m):
    sym, amt, scale = m.group(1), m.group(2).replace(",", ""), m.group(3)
    unit = {"$": "dollars", "€": "euros", "£": "pounds"}[sym]
    sc = {"k": "thousand", "K": "thousand", "M": "million", "B": "billion"}.get(scale or "", "")
    if "." in amt and not sc:
        d, c = amt.split(".")
        c = (c + "0")[:2]
        out = f"{num_words(int(d))} {unit}" + (f" and {num_words(int(c))} cents" if int(c) else "")
        return out
    base = decimal(amt) if "." in amt else num_words(int(amt))
    return base + (" " + sc if sc else "") + " " + unit


def prep(text, lexicon=None):
    t = text
    for k, v in (lexicon or {}).items():          # user lexicon first, whole words, case-sensitive
        t = re.sub(r"(?<![\w])" + re.escape(k) + r"(?![\w])", v, t)
    for k, v in ABBR.items():
        t = t.replace(k, v)
    t = re.sub(r"([$€£])(\d[\d,]*(?:\.\d+)?)([kKMB])?\b", money, t)
    t = re.sub(r"\b(\d{1,3}(?:,\d{3})*|\d+)(?:\.(\d+))?\s?(%|kg|km|mph|GB|MB|ms|kb|TB)(?!\w)",
               lambda m: (decimal(m.group(1) + "." + m.group(2)) if m.group(2) else num_words(int(m.group(1).replace(",", "")))) + " " + UNITS[m.group(3)], t)
    t = re.sub(r"\b(" + "|".join(MONTHS) + r") (\d{1,2})(?:st|nd|rd|th)?, (\d{4})\b",
               lambda m: f"{m.group(1)} {ordinal(int(m.group(2)))}, {year_words(int(m.group(3)))}", t)
    t = re.sub(r"\b(\d{1,3})(?:st|nd|rd|th)\b", lambda m: ordinal(int(m.group(1))), t)
    t = re.sub(r"\b(\d{1,2}):(\d{2}) ?(am|pm|AM|PM)\b",
               lambda m: num_words(int(m.group(1))) + ("" if m.group(2) == "00" else (" oh " + ONES[int(m.group(2))] if m.group(2)[0] == "0" else " " + num_words(int(m.group(2))))) + " " + " ".join(m.group(3).upper()), t)
    t = re.sub(r"\b(\d{1,2}) ?(am|pm|AM|PM)\b", lambda m: num_words(int(m.group(1))) + " " + " ".join(m.group(2).upper()), t)
    t = re.sub(r"\b(1[5-9]\d\d|20[1-9]\d)\b", lambda m: year_words(int(m.group(1))), t)
    t = re.sub(r"\b\d{1,3}(?:,\d{3})+(?:\.\d+)?\b|\b\d+\.\d+\b",
               lambda m: decimal(m.group(0)) if "." in m.group(0) else num_words(int(m.group(0).replace(",", ""))), t)
    t = re.sub(r"\b(\d+)x\b", lambda m: num_words(int(m.group(1))) + " times", t)
    t = re.sub(r"\b\d+\b", lambda m: num_words(int(m.group(0))) if int(m.group(0)) < 10**12 else m.group(0), t)
    t = t.replace("&", " and ").replace("@", " at ").replace("+", " plus ")
    t = re.sub(r"\b[A-Z][A-Za-z]*\b", lambda m: " ".join(m.group(0)) if m.group(0) in SPELL and m.group(0) not in SAY_AS_WORD else SAY_AS_WORD.get(m.group(0), m.group(0)), t)
    t = re.sub(r"https?://", "", t)
    return re.sub(r"[ \t]{2,}", " ", t).strip()


def lint(spoken):
    """Things TTS still stumbles on after prep."""
    out = []
    if re.search(r"\d", spoken):
        out.append("digits remain (very large or unusual number): spell it out or add it to the lexicon")
    for m in re.finditer(r"\b[A-Z]{2,}\b", spoken):
        out.append(f"unknown acronym '{m.group(0)}': add 'ACRONYM = spoken form' to the lexicon")
    for s in re.split(r"(?<=[.!?])\s+", spoken):
        if len(s.split()) > 40:
            out.append("sentence over 40 words, split it: " + s[:50] + "...")
    return out


def load_lexicon(path):
    lex = {}
    for ln in Path(path).read_text().splitlines():
        if "=" in ln and not ln.lstrip().startswith("#"):
            k, v = ln.split("=", 1)
            lex[k.strip()] = v.strip()
    return lex


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("script", help="text file (or - for stdin)")
    ap.add_argument("--lexicon", help="file of 'Written = spoken' lines")
    ap.add_argument("-o", "--out", help="write spoken text here (default: stdout)")
    ap.add_argument("--speak", metavar="AUDIO", help="also voice it with Miragea into this audio file")
    ap.add_argument("--voice", help="Miragea actor_id (or env MIRAGEA_ACTOR_ID)")
    ap.add_argument("--check", action="store_true", help="exit 1 if lint finds problems")
    a = ap.parse_args(argv)
    src = sys.stdin.read() if a.script == "-" else Path(a.script).read_text()
    spoken = prep(src, load_lexicon(a.lexicon) if a.lexicon else None)
    issues = lint(spoken)
    if a.out:
        Path(a.out).write_text(spoken + "\n")
    else:
        print(spoken)
    for i in issues:
        print("warning:", i, file=sys.stderr)
    if a.speak:
        sys.path.insert(0, str(Path(__file__).parent))
        from miragea_client import Client, MirageaError
        try:
            Client().speak(spoken, a.speak, actor_id=a.voice)
        except MirageaError as e:
            print(e, file=sys.stderr); return 2
        print(json.dumps({"audio": a.speak, "chars": len(spoken)}), file=sys.stderr)
    return 1 if (a.check and issues) else 0


if __name__ == "__main__":
    sys.exit(main())
