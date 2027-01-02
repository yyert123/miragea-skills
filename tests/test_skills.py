"""Offline tests for the skills' pure-Python parts (no API key needed)."""
import importlib.util
import json
import sys
import pytest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def load(skill, mod):
    path = ROOT / skill / "scripts" / f"{mod}.py"
    sys.path.insert(0, str(path.parent))
    spec = importlib.util.spec_from_file_location(f"{skill}_{mod}", path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


SAMPLE = json.loads((ROOT / "video-captions" / "examples" / "transcript.json").read_text())


def test_words_are_whole_even_when_segments_split_mid_word():
    cues = load("video-captions", "cues")
    ws = cues.words(SAMPLE)
    assert all(" " not in w["text"] for w in ws)
    assert [w["text"] for w in ws][:3] == SAMPLE["text"].split()[:3]
    assert all(b["start"] >= a["start"] for a, b in zip(ws, ws[1:]))


def test_standard_cues_respect_line_limits():
    cues = load("video-captions", "cues")
    out = cues.build_cues(cues.words(SAMPLE), "standard")
    for c in out:
        lines = c["text"].split("\n")
        assert len(lines) <= 2 and all(len(l) <= 42 for l in lines)
        assert c["end"] > c["start"]
    assert all(b["start"] >= a["end"] - 1e-6 for a, b in zip(out, out[1:]))


def test_shorts_cues_are_short_and_upper():
    cues = load("video-captions", "cues")
    out = cues.build_cues(cues.words(SAMPLE), "shorts", upper=True)
    assert all(len(c["text"].split()) <= 3 and c["text"] == c["text"].upper() for c in out)


def test_srt_and_vtt_format():
    cues = load("video-captions", "cues")
    c = [{"start": 1.5, "end": 3.25, "text": "Hello"}]
    assert "00:00:01,500 --> 00:00:03,250" in cues.to_srt(c)
    assert cues.to_vtt(c).startswith("WEBVTT") and "00:00:01.500" in cues.to_vtt(c)


def test_script_parsing_markdown_and_json(tmp_path):
    nar = load("remotion-narration", "narrate")
    md = tmp_path / "s.md"
    md.write_text("## Intro\nHello **world**.\nSecond line.\n\n## Intro\nAgain.\n")
    sc = nar.parse_script(md)
    assert [s["id"] for s in sc] == ["intro", "intro-2"]
    assert sc[0]["text"] == "Hello world. Second line."
    js = tmp_path / "s.json"
    js.write_text(json.dumps({"scenes": [{"id": "a", "text": "One."}, {"text": "Two."}]}))
    assert [s["id"] for s in nar.parse_script(js)] == ["a", "scene-02"]


def test_long_scene_is_chunked_under_api_limit():
    nar = load("remotion-narration", "narrate")
    text = " ".join(["This is a fairly ordinary sentence for testing."] * 120)
    parts = nar.chunks(text)
    assert len(parts) > 1 and all(len(p) <= 1900 for p in parts)
    assert " ".join(parts) == text


# --- screen-recording-voiceover -------------------------------------------------------------

def test_voiceover_script_parsing_and_errors():
    vo = load("screen-recording-voiceover", "voiceover")
    lines = vo.parse_script("# c\n[00:00] Hello there.\n00:04.5 - Click Save.\n[1:02:03] Late.\n[00:09] # step 3: 5s, ~11 words\n".replace("[00:09]", "[1:02:09]"))
    assert [l["t"] for l in lines] == [0.0, 4.5, 3723.0]
    assert lines[1]["text"] == "Click Save."
    import pytest
    with pytest.raises(vo.ScriptError, match="line 2"):
        vo.parse_script("[00:05] A.\n[00:03] B.\n")
    with pytest.raises(vo.ScriptError, match="no timestamp"):
        vo.parse_script("Hello without time\n")


def test_voiceover_plan_speeds_up_then_freezes_and_shifts_later_lines():
    vo = load("screen-recording-voiceover", "voiceover")
    lines = [{"t": 0.0, "text": "a"}, {"t": 4.0, "text": "b"}, {"t": 9.0, "text": "c"}]
    p = vo.plan(lines, 14.0, [3.0, 4.5, 2.0], max_speed=1.15)
    assert p[0]["speed"] == 1.0 and p[0]["freeze"] == 0
    assert p[1]["speed"] == 1.0 and p[1]["freeze"] == 0          # 4.5 fits in 5.0 - 0.25
    p = vo.plan(lines, 14.0, [5.5, 2.0, 2.0], max_speed=1.15)
    assert p[0]["speed"] == 1.15 and p[0]["freeze"] > 0
    assert abs(p[1]["start"] - (4.0 + p[0]["freeze"])) < 1e-3     # later lines shift, never overlap
    assert p[0]["start"] + p[0]["duration"] <= p[1]["start"] - 0.2


def test_voiceover_caption_words_cover_spoken_time():
    vo = load("screen-recording-voiceover", "voiceover")
    ws = vo.caption_words([{"text": "Click the big button", "start": 2.0, "duration": 2.0}])
    assert ws[0]["start"] == 2.0 and abs(ws[-1]["end"] - 4.0) < 1e-6
    assert all(b["start"] >= a["start"] for a, b in zip(ws, ws[1:]))


def test_scene_merge_starts_at_zero_and_respects_gap_and_cap():
    sc = load("screen-recording-voiceover", "scenes")
    assert sc.merge([0.5, 1.0, 5.0, 6.0, 12.0, 29.5], 30.0, 3.0, 40) == [0.0, 5.0, 12.0]
    many = sc.merge([float(i) for i in range(3, 300, 3)], 300.0, 3.0, 10)
    assert len(many) == 10 and many[0] == 0.0


# --- shorts-voiceover -----------------------------------------------------------------------

def test_shorts_script_parsing_with_media_and_comments():
    sh = load("shorts-voiceover", "short")
    sc = sh.parse_script("Hook line.\n\n@broll/a.mp4\nFirst tip,\nwrapped.\n\n# note only\n\nLast.")
    assert sc == [{"text": "Hook line.", "media": None}, {"text": "First tip, wrapped.", "media": "broll/a.mp4"},
                  {"text": "Last.", "media": None}]
    import pytest
    with pytest.raises(ValueError):
        sh.parse_script("   \n\n ")


def test_shorts_media_assignment_skips_named_files(tmp_path):
    sh = load("shorts-voiceover", "short")
    d = tmp_path / "m"
    d.mkdir()
    for n in ("01.png", "02.jpg", "03.mp4", "notes.txt"):
        (d / n).write_bytes(b"x")
    scenes = [{"text": "a", "media": None}, {"text": "b", "media": "02.jpg"}, {"text": "c", "media": None},
              {"text": "d", "media": None}]
    got = [p.name for p in sh.assign_media(scenes, tmp_path, d)]
    assert got == ["01.png", "02.jpg", "03.mp4", "01.png"]
    assert sh.assign_media([{"text": "a", "media": None}], tmp_path, None) == [None]


def test_article_to_video_parse_and_srt():
    m = load("article-to-video", "article2video")
    sc = m.parse((ROOT / "article-to-video" / "examples" / "post.md").read_text())
    assert [s["title"] for s in sc] == ["Why short videos win", "Cut the dead air", "Say it once"]
    assert all(len(l) <= 170 for s in sc for l in s["lines"])
    cues = m.caption_cues(["one two three four five six seven eight nine"], [4.0])
    assert len(cues) == 2 and abs(cues[-1][1] - 4.0) < 1e-6
    assert "00:00:00,000 -->" in m.to_srt(cues)


def test_article_to_video_renders_with_stub_voice(tmp_path, monkeypatch):
    import shutil, subprocess
    if not shutil.which("ffmpeg"):
        return
    m = load("article-to-video", "article2video")
    import miragea_client
    monkeypatch.setenv("MIRAGEA_API_KEY", "x")
    def fake(self, text, out, **kw):
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "sine=d=0.6", str(out)], check=True)
        return out
    monkeypatch.setattr(miragea_client.Client, "speak", fake)
    out = tmp_path / "a.mp4"
    assert m.main([str(ROOT / "article-to-video/examples/post.md"), "-o", str(out), "--voice", "A1"]) == 0
    assert out.stat().st_size > 1000 and out.with_suffix(".srt").exists()


def test_voice_patch_plan_and_cmd():
    m = load("voice-patch", "voicepatch")
    ws = [{"text": "Our", "start": 0.0, "end": 0.3}, {"text": "price", "start": 0.35, "end": 0.7},
          {"text": "ten", "start": 0.8, "end": 1.0}, {"text": "dollars.", "start": 1.05, "end": 1.5},
          {"text": "Thanks", "start": 1.52, "end": 2.0}]
    p = m.plan(ws, "Ten dollars", total=2.0)
    assert 0.7 <= p["start"] <= 0.8 and 1.5 <= p["end"] <= 1.52
    import pytest
    with pytest.raises(ValueError):
        m.plan(ws, "twenty")
    assert "concat=n=3" in " ".join(m.splice_cmd("a.mp4", "p.wav", 0.8, 1.5, "o.mp4", True))


def test_client_rejects_ref_url_with_clear_hint(tmp_path, monkeypatch):
    import importlib.util, pathlib
    p = pathlib.Path(__file__).resolve().parents[1] / "voice-patch/scripts/miragea_client.py"
    spec = importlib.util.spec_from_file_location("mc", p); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    monkeypatch.delenv("MIRAGEA_ACTOR_ID", raising=False)
    c = m.Client(api_key="x")
    import pytest
    with pytest.raises(m.MirageaError) as e:
        c.speak("hi", tmp_path / "a.wav", reference_audio_url="https://x/y.wav")
    assert "actor_id" in str(e.value) and "/v1/actors" in str(e.value)


def test_slides_to_video_notes_and_order(tmp_path):
    m = load("slides-to-video", "slides2video")
    notes = m.parse_notes((ROOT / "slides-to-video/examples/notes.md").read_text())
    assert len(notes) == 3 and notes[2].startswith("Thanks")
    for n in ("slide-10.png", "slide-2.png", "slide-1.jpg"):
        (tmp_path / n).write_bytes(b"x")
    assert [p.name for p in m.find_slides(tmp_path)] == ["slide-1.jpg", "slide-2.png", "slide-10.png"]
    assert m.main([str(tmp_path), "--notes", str(ROOT / "slides-to-video/examples/notes.md"), "--dry-run"]) == 0


def test_dub_batch_langs_and_status(tmp_path):
    m = load("dub-batch", "dub_batch")
    assert m.parse_langs("es, pt,es") == ["es", "pt"]
    with pytest.raises(SystemExit):
        m.parse_langs("xx")
    v = tmp_path / "a.mp4"
    (tmp_path / "a.es.dub.json").write_text('{"lines":[{"text":"hola"},{"text":""}]}')
    assert m.status(v, ["es", "pt"]) == [("es", "needs translation", 1, 2), ("pt", "missing", 0, 0)]


def test_animated_captions_ass_events_and_colours(tmp_path):
    m = load("animated-captions", "animated_captions")
    assert m.ass_colour("FFE000") == "&H0000E0FF&"
    with pytest.raises(ValueError):
        m.ass_colour("yellow")
    cues = load("video-captions", "cues")
    ws = cues.words(SAMPLE)
    ass = m.build_ass(ws, "hormozi", 1080, 1920)
    events = [l for l in ass.splitlines() if l.startswith("Dialogue:")]
    assert len(events) == len(ws) and "PlayResX: 1080" in ass
    spans = []
    for l in events:
        f = l.split(",", 9)
        spans.append((f[1], f[2]))
    assert all(a <= b for a, b in spans)
    # every chunk fits the width budget (max_chars) and breaks after sentence ends
    for ch in m.chunk(ws, 3, 14):
        assert 1 <= len(ch) <= 3
        assert sum(len(w["text"]) for w in ch) + len(ch) - 1 <= 14 or len(ch) == 1
    for name in ("karaoke", "highlighter", "minimal"):
        assert "Dialogue:" in m.build_ass(ws, name, 1920, 1080)


def test_animated_captions_cli_offline(tmp_path):
    m = load("animated-captions", "animated_captions")
    src = tmp_path / "a.wav"
    src.write_bytes(b"x")
    tr = ROOT / "video-captions" / "examples" / "transcript.json"
    assert m.main([str(src), "--transcript", str(tr), "--preset", "karaoke", "--size", "1080x1920"]) == 0
    assert (tmp_path / "a.ass").exists() and (tmp_path / "a.words.json").exists()
    with pytest.raises(SystemExit):
        m.main([str(src), "--transcript", str(tr), "--active", "nope", "--size", "1080x1920"])


def test_manim_narration_spoken_math_and_parse():
    m = load("manim-narration", "manim_narrate")
    assert m.spoken("The derivative of x^2 is 2x.") == "The derivative of x squared is 2x."
    assert m.spoken("f(x) = x^2 + 3/4") == "f(x) equals x squared plus 3 over 4"
    assert "square root of 2 times pi" in m.spoken("√2 · π")
    sc = m.parse_script("## Intro Part\nHello x^2.\n\n## Intro Part\nAgain.\n")
    assert [s["key"] for s in sc] == ["intro-part", "intro-part-2"] and sc[0]["say"] == "Hello x squared."


def test_manim_narration_word_time_and_beat(tmp_path):
    h = load("manim-narration", "narration_manim")
    ws = [{"text": "The", "start": 0.0, "end": 0.2}, {"text": "derivative,", "start": 0.3, "end": 1.0},
          {"text": "the", "start": 1.2, "end": 1.3}]
    assert h.word_time(ws, "Derivative") == 0.3 and h.word_time(ws, "the", 2) == 1.2
    with pytest.raises(KeyError):
        h.word_time(ws, "nope")

    class Fake:
        narration_dir = str(tmp_path)
        narration_gap = 0.0
        time = 0.0
        sounds, waits = [], []

        def add_sound(self, p):
            self.sounds.append(p)

        def play(self, rt):
            self.time += rt

        def wait(self, t):
            self.waits.append(t)
            self.time += t

    class S(h.Narrated, Fake):
        narration_dir = str(tmp_path)

    (tmp_path / "narration.json").write_text(json.dumps({"scenes": [{"key": "a", "file": "a.mp3", "durationSec": 2.0, "words": ws}]}))
    s = S()
    with s.narrate("a") as n:
        rt = n.until("derivative")
        s.play(rt)
        assert abs(rt - 0.3) < 1e-9
    assert abs(s.time - 2.0) < 1e-6 and s.sounds and (tmp_path / "narration.timeline.json").exists()


def test_manim_narration_plan_dry_run_and_mux_cmd(tmp_path):
    m = load("manim-narration", "manim_narrate")
    out = tmp_path / "n"
    assert m.main(["plan", str(ROOT / "manim-narration" / "examples" / "script.md"), "--out", str(out), "--dry-run"]) == 0
    man = json.loads((out / "narration.json").read_text())
    assert [s["key"] for s in man["scenes"]] == ["intro", "secant", "result"]
    assert man["scenes"][1]["start"] > man["scenes"][0]["start"] and (out / "narration.srt").exists()
    cmd = m.mux_cmd(tmp_path / "v.mp4", [(out / "intro.mp3", 0.0), (out / "secant.mp3", 3.5)], tmp_path / "o.mp4")
    assert "adelay=3500:all=1" in " ".join(cmd) and "copy" in cmd


def test_subtitle_translator_build_and_lint(tmp_path):
    m = load("subtitle-translator", "subtitle_translate")
    src = ROOT / "subtitle-translator" / "examples" / "talk.translate.json"
    job = tmp_path / "talk.translate.json"
    data = json.loads(src.read_text())
    data["translations"]["ja"] = {"1": "印刷とは、可動活字で本を作る技術と考えられます。" * 2}
    job.write_text(json.dumps(data, ensure_ascii=False))
    assert m.main(["build", str(job)]) == 0
    assert (tmp_path / "talk.es.srt").read_text().startswith("1\n00:00:00,320")
    assert (tmp_path / "talk.ja.vtt").exists()
    assert m.wrap("a" * 40 + " " + "b" * 40, 42) == "a" * 40 + "\n" + "b" * 40
    assert any("missing" in w or "too" in w or "cps" in w for w in m.lint([{"id": 1, "start": 0, "end": 1, "text": "x" * 60}], "es"))


def test_thumbnail_title_ab_lint_and_cmd():
    m = load("thumbnail-title-ab", "thumb_ab")
    assert m.lint({"title": "x" * 61, "thumb_text": "a b c d e"}) and not m.lint({"title": "Short", "thumb_text": "Go now"})
    assert m.frame_times(100, 4) == [20.0, 40.0, 60.0, 80.0]
    cmd = m.render_cmd("f.jpg", "it's 50%", "o.jpg")
    assert "1280:720" in cmd[cmd.index("-vf") + 1] and "IT\u2019S 50\\%" in cmd[cmd.index("-vf") + 1]


def test_listicle_parse_lint_dry(tmp_path):
    m = load("listicle-reels", "listicle")
    t, h, items = m.parse((ROOT / "listicle-reels/examples/tips.md").read_text())
    assert t.startswith("3 habits") and h.startswith("Three") and len(items) == 3 and items[0][0] == "Cut the first second"
    assert m.lint(t, h, items) == []
    assert any("no spoken" in w for w in m.lint("T", "", [("A", "")]))
    assert m.main([str(ROOT / "listicle-reels/examples/tips.md"), "--dry-run"]) == 0


def test_quote_reels_parse_lint_dry():
    m = load("quote-reels", "quotes")
    t, q = m.parse((ROOT / "quote-reels/examples/quotes.md").read_text())
    assert t and len(q) == 3 and q[2][1] == "Seneca"
    assert m.lint("x", [("a b", "")])
    assert m.main([str(ROOT / "quote-reels/examples/quotes.md"), "--dry-run"]) == 0


def test_changelog_video_parse_lint_dry():
    m = load("changelog-video", "changelog")
    t, it = m.parse((ROOT / "changelog-video/examples/release.md").read_text())
    assert t == "Acme Editor 2.4" and len(it) == 3 and it[2][0] == "Fixed"
    assert m.lint(t, it) == [] and m.lint("x", [("", "fixed #123 bug")])
    assert len(m.cards(t, it)) == 4
    assert m.main([str(ROOT / "changelog-video/examples/release.md"), "--dry-run"]) == 0


def test_faq_reels_parse_lint_dry():
    m = load("faq-reels", "faq")
    t, q = m.parse((ROOT / "faq-reels/examples/faq.md").read_text())
    assert t and len(q) == 3 and q[0][0].endswith("?") and q[0][1]
    assert m.lint("x", [("no q mark", "")])
    assert m.main([str(ROOT / "faq-reels/examples/faq.md"), "--dry-run"]) == 0


def test_myth_busting_reels_parse_lint_dry():
    m = load("myth-busting-reels", "myth")
    t, q = m.parse((ROOT / "myth-busting-reels/examples/myths.md").read_text())
    assert t and len(q) == 3 and not q[0][0].lower().startswith("myth") and q[0][1]
    assert m.lint("x", [("m", "")])
    assert m.main([str(ROOT / "myth-busting-reels/examples/myths.md"), "--dry-run"]) == 0


def test_howto_steps_reels_parse_lint_dry():
    m = load("howto-steps-reels", "steps")
    t, q = m.parse((ROOT / "howto-steps-reels/examples/steps.md").read_text())
    assert t and len(q) == 3 and q[0][0].startswith("Save") and q[0][1]
    assert m.lint(t, q) == []
    assert m.main([str(ROOT / "howto-steps-reels/examples/steps.md"), "--dry-run"]) == 0


def test_mistakes_reels_parse_lint_dry():
    m = load("mistakes-reels", "mistakes")
    t, q = m.parse((ROOT / "mistakes-reels/examples/mistakes.md").read_text())
    assert t and len(q) == 3 and q[0][0].startswith("Reading") and q[0][1]
    assert m.lint(t, q) == []
    assert m.main([str(ROOT / "mistakes-reels/examples/mistakes.md"), "--dry-run"]) == 0


def test_youtube_seo_pack_lint_and_build(tmp_path):
    m = load("youtube-seo-pack", "seo_pack")
    pack = json.loads((ROOT / "youtube-seo-pack/examples/pack.json").read_text())
    assert m.lint(pack, 95) == []
    assert m.ts(65) == "1:05" and m.ts(3700) == "1:01:40" and m.parse_ts("1:05") == 65
    bad = dict(pack, title="x" * 80, chapters=[{"at": "0:05", "title": "a"}, {"at": "0:08", "title": "b"}], hashtags=["#a", "#b", "#c", "#d"])
    w = " ".join(m.lint(bad, 95))
    assert "70" in w and "0:00" in w and "at least 3" in w and "closer" in w and "3 hashtags" in w
    tr = json.loads((ROOT / "video-captions/examples/transcript.json").read_text())
    assert m.lines(tr) and m.lines(tr)[0]["start"] >= 0
    p = tmp_path / "pack.json"; p.write_text(json.dumps(pack))
    assert m.main(["build", str(p), "--strict"]) == 0
    d = (tmp_path / "description.txt").read_text()
    assert "1:05 Captions and B-roll" in d and d.strip().endswith("#aivoiceover")


def test_video_to_blog_lint_and_build(tmp_path):
    m = load("video-to-blog", "blog_pack")
    ex = ROOT / "video-to-blog/examples"
    tr = json.loads((ex / "transcript.json").read_text())
    md = (ex / "post.md").read_text()
    fr = tmp_path / "frames"; fr.mkdir(); (fr / "t00004.jpg").write_bytes(b"x")
    assert m.lint(md, tr["text"], fr, 150) == []
    bad = md.replace("keyword: video to blog post", "keyword: zebra").replace("> Printing then", "> Invented words then").replace("t00004", "nope")
    w = " ".join(m.lint(bad, tr["text"], fr, 150))
    assert "keyword not in title" in w and "not found verbatim" in w and "image not found" in w
    assert len(m.faq(md.split("---", 2)[2])) == 2 and m.ts(65) == "1:05"
    (tmp_path / "job.json").write_text(json.dumps({"transcript": tr["text"]})); (tmp_path / "post.md").write_text(md)
    assert m.main(["build", str(tmp_path / "post.md"), "--min-words", "150", "--strict"]) == 0
    assert (tmp_path / "publish/images/t00004.jpg").exists() and "FAQPage" in (tmp_path / "publish/schema.jsonld").read_text()


def test_audio_polish_measure_and_render(tmp_path):
    import shutil, subprocess
    if not shutil.which("ffmpeg"):
        pytest.skip("no ffmpeg")
    p = load("audio-polish", "polish")
    assert p.PRESETS["podcast"][0] == -16.0
    assert "loudnorm=I=-14.0" in p.ln_filter(p.PRESETS["youtube"])
    src = tmp_path / "q.wav"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i",
                    "anoisesrc=d=4:c=pink:a=0.02", str(src)], check=True)
    out = tmp_path / "o.wav"
    r = p.polish(str(src), str(out), "podcast")
    assert abs(r["after_lufs"] - (-16.0)) < 1.5 and out.exists()
    assert p.polish(str(src), str(out), "youtube", dry=True)["target_lufs"] == -14.0


def test_srt_polish_fix(tmp_path):
    m = load("srt-polish", "srt_polish")
    src = ROOT / "srt-polish/examples/bad.srt"
    cues = m.parse(src.read_text())
    assert len(m.lint(cues)) >= 3
    out = tmp_path / "o.srt"
    assert m.main([str(src), "-o", str(out)]) == 0
    fx = m.parse(out.read_text())
    assert m.lint(fx) == [] and len(fx) > len(cues) and "Hello there, friends" in out.read_text()
    assert m.main([str(src), "--check"]) == 1 and m.main([str(out), "--check"]) == 0


def test_n8n_workflow_valid(tmp_path):
    m = load("n8n-voiceover-workflow", "n8n_workflow")
    for caps in (False, True):
        wf = m.build(caps, "ACTOR1")
        assert m.validate(wf) == []
        txt = json.dumps(wf)
        assert "Bearer" not in txt and "ACTOR1" in txt
        assert ("Recognize Speech" in txt) == caps
    out = tmp_path / "w.json"
    assert m.main(["-o", str(out), "--captions"]) == 0 and json.loads(out.read_text())["nodes"]


def test_dialogue_video_parse_lint_dry():
    m = load("dialogue-video", "dialogue")
    t, ls = m.parse((ROOT / "dialogue-video/examples/dialogue.md").read_text())
    assert t == "Why sleep beats caffeine" and len(ls) == 4 and ls[1][0] == "Expert"
    assert m.lint(t, ls) == [] and m.lint("x", [("A", "hi"), ("A", "again")])
    assert m.parse_voices("Host=1, Expert=2") == {"Host": "1", "Expert": "2"}
    assert m.main([str(ROOT / "dialogue-video/examples/dialogue.md"), "--dry-run"]) == 0


def test_music_bed_ducker_filter_and_dry():
    m = load("music-bed-ducker", "duck")
    f = m.build_filter(10.0, -20)
    assert "sidechaincompress" in f and "volume=-20" in f and "atrim=0:12.000" in f
    with pytest.raises(ValueError):
        m.build_filter(10.0, 5)
    assert m.main(["--text", "hi", "--music", str(ROOT / "music-bed-ducker/SKILL.md"), "--dry-run"]) == 0


def test_tts_script_prep_normalizes():
    m = load("tts-script-prep", "prep")
    assert m.num_words(12500) == "twelve thousand five hundred" and m.ordinal(21) == "twenty-first"
    s = m.prep("$1.2M, 40% in 250 ms on March 3rd, 2026. 3x with the API & Miragea at 5 PM.", {"Miragea": "Mi-ra-jee-ah"})
    for w in ("one point two million dollars", "forty percent", "two hundred and fifty milliseconds", "March third, twenty twenty-six",
              "three times", "A P I", "and Mi-ra-jee-ah", "five P M"):
        assert w in s, w
    assert m.lint(s) == [] and m.lint("Use the XYZ tool 42") 
    assert m.main([str(ROOT / "tts-script-prep/examples/script.txt"), "--lexicon", str(ROOT / "tts-script-prep/examples/lexicon.txt")]) == 0


def test_audio_description_gaps_lint_and_vtt():
    m = load("audio-description", "ad")
    log = "silence_start: 4.0\nsilence_end: 10.0 | d\nsilence_start: 15.0"
    gaps = m.parse_silence(log, 20.0)
    assert gaps == [(4.0, 10.0), (15.0, 20.0)]
    d = m.parse_descriptions((ROOT / "audio-description/examples/descriptions.md").read_text())
    assert d[0][0] == 4.6 and m.lint(d, [(4.0, 10.0), (13.0, 18.0)]) == []
    assert m.lint([(11.0, "hi")], gaps) and m.lint([(4.5, "We see a dog " + "word " * 40)], gaps)
    assert "00:00:04.600 --> 00:00:06.000" in m.vtt([(4.6, 6.0, "x")])
    assert "adelay=@1@" in m.build_mix_filter(2) and "sidechaincompress" in m.build_mix_filter(1)
    with pytest.raises(ValueError):
        m.parse_descriptions("no timestamp")


def test_video_reframe_filters_and_safe_zone():
    m = load("video-reframe", "reframe")
    assert m.crop_window(1920, 1080, 1080, 1920, 0.5) == (607 // 2 * 2, 1080, 656, 0)
    assert m.crop_window(1920, 1080, 1080, 1920, 1.0)[2] == 1920 - 606
    g = m.build_filter(1920, 1080, "9:16", "blur", srt="a.srt")
    assert "boxblur" in g and "subtitles=" in g and g.endswith("[v]")
    assert "pad=1080:1920" in m.build_filter(1920, 1080, "9:16", "fit")
    assert "MarginV" in m.subtitle_style("9:16", 1920) and m.SAFE_BOTTOM["9:16"] > m.SAFE_BOTTOM["1:1"]
    with pytest.raises(ValueError):
        m.crop_window(1920, 1080, 1080, 1920, 1.5)
    with pytest.raises(ValueError):
        m.build_filter(1920, 1080, "3:2")


def test_voice_qa_compare_chunks_and_hints():
    m = load("voice-qa", "qa")
    assert m.norm("It's 3 AM, ok?") == ["it's", "three", "am", "ok"]
    r = m.compare("Use the Miragea tool today.", "use the mira jia tool today")
    assert r["issues"][0]["type"] == "mispronounced" and r["match"] < 1
    assert m.compare("one two three", "one two three")["word_error_rate"] == 0
    assert m.compare("one two three", "one three")["issues"][0]["type"] == "skipped"
    ch = m.split_script("A b. " * 300, 200)
    assert len(ch) > 5 and all(len(c) <= 205 for c in ch)
    assert m.lexicon_hints(r["issues"]) == [] or "heard" in m.lexicon_hints(r["issues"])[0]
    rep = {"match": 0.9, "words": 5, "pass": False, "chunks": [dict(index=1, match=0.9, issues=r["issues"])]}
    assert "FAIL" in m.render(rep, 0.95)


def test_audiobook_maker_parse_lint_metadata():
    m = load("audiobook-maker", "audiobook")
    b = m.parse_book((ROOT / "audiobook-maker" / "examples" / "book.md").read_text())
    assert b["title"] == "The Lighthouse Keeper" and b["author"] == "Sample Author" and len(b["chapters"]) == 2
    assert m.lint(b) == [] and m.lint({"chapters": []})
    meta = m.ffmetadata(b, [1500, 2500])
    assert "START=1500" in meta and "END=4000" in meta and "artist=Sample Author" in meta
    assert m.chapter_list(b, [65000, 1000]).splitlines()[1].startswith("00:01:05 ")
    assert all(len(c) <= 905 for c in m.split_text("Hello there. " * 200))


def test_youtube_intro_outro_parse_lint_dry():
    m = load("youtube-intro-outro", "introoutro")
    d = m.parse((ROOT / "youtube-intro-outro/examples/channel.md").read_text())
    assert d["name"] == "Acme Tech Reviews" and d["accent"] == "#ff4d4d" and d["outro"]
    assert m.lint(d) == []
    assert m.lint({**d, "accent": "red", "intro": "word " * 30})
    z = m.zones_json()
    assert len(z["elements"]) == 3 and z["elements"][0]["x"] + z["elements"][0]["w"] <= 1920
    assert m.main([str(ROOT / "youtube-intro-outro/examples/channel.md"), "--dry-run"]) == 0


def test_lower_thirds_parse_lint_ass():
    m = load("lower-thirds", "lowerthirds")
    d = m.parse((ROOT / "lower-thirds/examples/titles.md").read_text())
    assert len(d["items"]) == 3 and d["items"][2]["start"] == 31.5 and d["accent"] == "#ff4d4d"
    assert m.lint(d) == [] and m.lint(d, 20)
    bad = m.parse("- 00:05-00:06 | A\n- 00:05-00:09 | B\n- nonsense")
    assert len(m.lint(bad)) >= 3
    a = m.ass(d, 1080, 1920)
    assert "PlayResY: 1920" in a and a.count("Dialogue:") == 9 and "&H4D4DFF&" in a
    assert m.main([str(ROOT / "lower-thirds/examples/titles.md"), "--dry-run"]) == 0


def test_platform_export_plan_and_cli(tmp_path):
    m = load("platform-export", "platformexport")
    p = m.plan("shorts", 60, 1920, 1080, 30)
    assert (p["w"], p["h"]) == (1080, 1920) and p["fps"] == 30 and any("letterbox" in x for x in p["warnings"])
    assert m.plan("shorts", 400, 1080, 1920)["warnings"][0].startswith("shorts: video is 400s")
    long = m.plan("linkedin", 3000, 1920, 1080)
    assert long["vkbps"] < 8000 and long["vkbps"] * 3000 / 8 / 1024 < 200
    assert "-movflags" in m.command("a.mp4", "b.mp4", p)
    assert m.main(["nope.mp4"]) == 2 and m.main(["x.mp4", "--for", "bogus"]) == 2


def test_video_to_gif_commands_and_cli(tmp_path):
    m = load("video-to-gif", "videogif")
    assert m.parse_time("1:05.5") == 65.5 and m.parse_time("7") == 7
    with pytest.raises(ValueError):
        m.parse_time("a")
    c = m.command("a.mp4", "a.gif", "gif", 1, 3, 320, 10)
    assert "palettegen" in " ".join(c) and "scale=320:-2" in " ".join(c)
    assert "libwebp" in m.command("a.mp4", "a.webp", "webp") and "libx264" in m.command("a.mp4", "a.mp4", "mp4")
    with pytest.raises(ValueError):
        m.command("a", "b", "avi")
    assert m.main(["nope.mp4"]) == 2
    v = tmp_path / "v.mp4"; v.write_bytes(b"x")
    assert m.main([str(v), "--formats", "bogus", "--dry-run"]) == 2


def test_video_watermark_command_and_cli(tmp_path):
    m = load("video-watermark", "watermark")
    assert m.position("br", 10) == ("W-w-10", "H-h-10")
    with pytest.raises(ValueError):
        m.position("zz", 1)
    c = " ".join(m.command("a.mp4", "b.mp4", logo="l.png", opacity=0.5, start=1, end=3))
    assert "aa=0.5" in c and "between(t,1,3)" in c and "scale2ref" in c
    t = " ".join(m.command("a.mp4", "b.mp4", text="@me: x", corner="tr"))
    assert "drawtext" in t and "x=w-text_w-24" in t
    with pytest.raises(ValueError):
        m.command("a", "b")
    with pytest.raises(ValueError):
        m.command("a", "b", text="x", start=5, end=2)
    assert m.main(["nope.mp4", "--text", "x"]) == 2


def test_video_shot_breakdown(tmp_path):
    m = load("video-shot-breakdown", "shots")
    assert m.parse_cuts("pts_time:3.5 x pts_time:3.5 pts_time:9.0") == [3.5, 9.0]
    sh = m.shots_from_cuts([0.3, 4.0, 11.9], 12.0)
    assert [s["dur"] for s in sh] == [4.0, 8.0]
    m.attach_speech(sh, [{"start": 1, "end": 2, "text": " hi"}, {"start": 5, "end": 6, "text": "yo"}])
    assert sh[0]["said"] == "hi" and sh[1]["said"] == "yo"
    assert m.pacing(sh)["shots"] == 2
    assert m.lint({"dur": 1.0, "remake": "one two three four five", "said": ""})
    assert not m.lint({"dur": 4.0, "remake": "short line", "said": "x"}) and not m.lint({"dur": 1, "remake": "-"})
    assert m.lint({"dur": 4, "remake": "Same words", "said": "same words"})
    import json, shutil
    job = tmp_path / "shots.json"; shutil.copy(ROOT / "video-shot-breakdown" / "examples" / "shots.json", job)
    assert m.main(["build", str(job)]) == 0 and "| 1 |" in (tmp_path / "remake_script.md").read_text()
    assert m.main(["prep", "nope.mp4"]) == 2


def test_video_stitch(tmp_path):
    import shutil, subprocess
    m = load("video-stitch", "stitch")
    assert m.offsets([5, 4, 6], 1) == ([4, 7], 13)
    infos = [{"dur": 5, "audio": True}, {"dur": 4, "audio": False}]
    c = " ".join(m.command(["a.mp4", "b.mp4"], infos, "o.mp4", "vertical", 30, 0.5, "wipeleft"))
    assert "xfade=transition=wipeleft:duration=0.5:offset=4.5" in c and "1080:1920" in c and "anullsrc" in c
    with pytest.raises(ValueError):
        m.command(["a"], [{"dur": 0.8, "audio": True}] * 2, "o", xf=0.5)
    with pytest.raises(ValueError):
        m.command(["a"], infos, "o", trans="bogus")
    assert m.main(["nope.mp4"]) == 2
    if shutil.which("ffmpeg"):
        for n, extra in (("a", ["-f", "lavfi", "-i", "sine=f=440:d=2"]), ("b", [])):
            src = ["-f", "lavfi", "-i", f"color=c={'red' if n=='a' else 'blue'}:s={'640x360' if n=='a' else '320x320'}:d=2"]
            subprocess.run(["ffmpeg", "-y", "-v", "error"] + src + extra + ["-pix_fmt", "yuv420p", str(tmp_path / f"{n}.mp4")], check=True)
        out = tmp_path / "o.mp4"
        assert m.main([str(tmp_path / "a.mp4"), str(tmp_path / "b.mp4"), "-o", str(out), "--format", "square"]) == 0
        d = m.probe(out)
        assert 3.4 < d["dur"] < 3.7 and d["audio"]


def test_transcript_cut(tmp_path):
    import shutil
    m = load("transcript-cut", "tcut")
    ws = m.get_words(SAMPLE)
    t = ws[-1]["end"] + 1
    first = " ".join(w["text"] for w in ws[2:4])
    merged, keeps = m.plan(ws, [first, f"{ws[6]['text']} ... {ws[8]['text']}"], t)
    assert len(merged) == 2 and keeps[0][0] == 0 and keeps[-1][1] == t
    assert all(b[0] >= a[1] for a, b in zip(keeps, keeps[1:]))
    kept = m.remap(ws, merged, keeps)
    assert len(kept) == len(ws) - 2 - 3 and kept[0]["start"] == ws[0]["start"]
    assert all(b["start"] >= a["start"] for a, b in zip(kept, kept[1:]))
    with pytest.raises(ValueError):
        m.plan(ws, ["zzzz qqqq"], t)
    assert "concat=n=3:v=1:a=1" in " ".join(m.ffmpeg_cmd("a.mp4", [(0, 1), (2, 3), (4, 5)], "o.mp4", True))
    assert m.main(["nope.mp4", "--remove", "x"]) == 1


def test_punch_zoom(tmp_path):
    m = load("punch-zoom", "punch_zoom")
    cues = m.parse_srt("1\n00:00:01,000 --> 00:00:03,000\nthis is free stuff\n\n2\n00:00:04,000 --> 00:00:05,000\nnope\n")
    assert len(cues) == 2 and cues[0][0] == 1.0
    t = m.keyword_times(cues, ["free"])
    assert len(t) == 1 and 1.0 <= t[0] <= 3.0
    assert m.thin([1, 1.5, 4], 2) == [1, 4]
    assert "between(t,1,1.7)" in m.zoom_expr([1], 0.7, 1.15)
    with pytest.raises(ValueError):
        m.zoom_expr([], 0.7, 1.15)
    with pytest.raises(ValueError):
        m.zoom_expr([1], 0.7, 2)
    assert "crop=100:200" in " ".join(m.command("a.mp4", "b.mp4", 100, 200, [1]))
    assert m.main(["nope.mp4", "--at", "1"]) == 2


def test_repo_launch_video():
    m = load("repo-launch-video", "launch")
    d = m.parse((ROOT / "repo-launch-video/examples/README.md").read_text())
    assert d["name"] == "Acme Editor" and len(d["features"]) == 3 and d["install"] == "pip install acme-editor"
    assert not m.lint(d) and len(m.cards(d)) == 7
    assert m.lint({"name": "", "tagline": "", "features": [], "install": ""})
    assert m.main([str(ROOT / "repo-launch-video/examples/README.md"), "--dry-run"]) == 0
    assert m.main(["nope.md"]) == 2


def test_progress_bar(tmp_path):
    import shutil, subprocess
    m = load("progress-bar", "progress_bar")
    f = m.filt(10, 180, h=8, pos="top")
    assert "min(t/10,1)" in f and "-180+180" in f and "y=0" in f
    assert "y=main_h-8-0" in m.filt(5, 180)
    assert "0xffcc00" in " ".join(m.command("a", "b", "f", 5, 180, 8, "ffcc00"))
    for bad in (lambda: m.filt(0, 180), lambda: m.filt(5, 180, pos="x"), lambda: m.color("zz")):
        with pytest.raises(ValueError):
            bad()
    if shutil.which("ffmpeg"):
        src = tmp_path / "a.mp4"
        subprocess.run(["ffmpeg", "-y", "-f", "lavfi", "-i", "color=c=blue:s=180x320:d=2:r=10", "-f", "lavfi",
                        "-i", "sine=d=2", "-shortest", "-pix_fmt", "yuv420p", str(src)], capture_output=True, check=True)
        assert m.main([str(src)]) == 0 and (tmp_path / "a_bar.mp4").exists()
    assert m.main(["nope.mp4"]) == 2


def test_speed_ramp(tmp_path):
    import shutil, subprocess
    m = load("speed-ramp", "speed_ramp")
    assert m.ts("1:05.5") == 65.5 and m.ts("7") == 7
    r = m.parse_ranges(["1:00-1:10:8x", "10-20:4x"])
    assert r[0] == (10, 20, 4.0) and r[1][2] == 8.0
    for bad in (["x"], ["5-3:2x"], ["1-5:2x", "4-8:2x"]):
        with pytest.raises(ValueError):
            m.parse_ranges(bad)
    segs = m.plan(30, r[:1])
    assert segs == [(0, 10, 1.0), (10, 20, 4.0), (20, 30, 1.0)] and m.out_duration(segs) == 22.5
    assert m.atempo(8) == "atempo=2.0,atempo=2.0,atempo=2.0000"
    log = "silence_start: 2.0\nsilence_end: 5.5 | silence_duration: 3.5\nsilence_start: 7\nsilence_end: 7.4"
    assert m.silences(log, 1.0) == [(2.0, 5.5)]
    assert "volume=0" in m.filt(segs, True, True) and "a=0" in m.filt(segs, False)
    assert m.main(["nope.mp4", "--range", "1-2:2x"]) == 2
    if shutil.which("ffmpeg"):
        src = tmp_path / "a.mp4"
        subprocess.run(["ffmpeg", "-y", "-f", "lavfi", "-i", "color=c=blue:s=160x120:d=6:r=10", "-f", "lavfi",
                        "-i", "sine=d=6", "-shortest", "-pix_fmt", "yuv420p", str(src)], capture_output=True, check=True)
        assert m.main([str(src), "--range", "1-5:4x"]) == 0
        d, a = m.probe(str(tmp_path / "a_ramp.mp4"))
        assert a and 2.8 < d < 3.4
        assert m.main([str(src)]) == 2
