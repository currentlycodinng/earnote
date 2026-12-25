from earnote.asr import split_sentences
from earnote.llm import LLM, chunks, summarize
from earnote.note import format_time, link_timestamps, note_path, paragraphs, render, timestamp
from earnote.speakers import label

YOUTUBE = {"title": "t", "source": "https://www.youtube.com/watch?v=abc", "youtube": True}


def s(start, text, speaker=None, end=None):
    sentence = {"start": start, "end": end if end is not None else start + 2, "text": text}
    if speaker:
        sentence["speaker"] = speaker
    return sentence


def test_paragraphs_break_every_minute_and_on_speaker_change():
    sentences = [s(0, "a"), s(5, "b"), s(61, "c"), s(62, "d", "Speaker 2"), s(63, "e", "Speaker 2")]
    assert [len(g) for g in paragraphs(sentences)] == [2, 1, 2]


def test_format_time_adds_hours_only_when_needed():
    assert format_time(65) == "1:05"
    assert format_time(3725) == "1:02:05"


def test_youtube_timestamps_link_into_the_video():
    assert timestamp(118.7, YOUTUBE) == "[1:58](https://www.youtube.com/watch?v=abc&t=118s)"
    assert timestamp(118.7, {"source": "/tmp/a.mp3"}) == "[1:58]"


def test_llm_timestamps_become_links_once():
    text = "- [1:58] rent is high\n- [1:02:05] the end"
    linked = link_timestamps(text, YOUTUBE)
    assert "[1:58](https://www.youtube.com/watch?v=abc&t=118s)" in linked
    assert "t=3725s" in linked
    assert link_timestamps(linked, YOUTUBE) == linked


def test_render_joins_japanese_without_spaces_and_shows_speakers():
    groups = paragraphs([s(0, "こんにちは。", "Speaker 1"), s(2, "ひなです。", "Speaker 1")])
    note = render({"title": "t", "source": "x"}, groups, "ja", "engine")
    assert "**[0:00] Speaker 1:** こんにちは。ひなです。" in note


def test_render_adds_summary_and_translations():
    groups = paragraphs([s(0, "Hallo."), s(70, "Doei.")])
    note = render({"title": "t", "source": "x"}, groups, "nl", "e", "## Summary\nHi", ["Hello.", "Bye."])
    assert note.index("## Summary") < note.index("## Transcript")
    assert "**[0:00]** Hallo.\n\n> Hello." in note


def test_frontmatter_skips_missing_fields_and_quotes_titles():
    note = render({"title": 'He said: "hi"', "source": "s"}, [], "en", "e")
    assert 'title: "He said: \\"hi\\""' in note
    assert "channel:" not in note


def test_note_path_cleans_the_title_and_never_overwrites(tmp_path):
    first = note_path(tmp_path, "What? A/B test")
    assert first.name == "What A B test.md"
    first.write_text("x")
    assert note_path(tmp_path, "What? A/B test").name == "What A B test (2).md"


def test_split_sentences_takes_times_from_words():
    words = [
        {"word": "Hello", "start": 0.0, "end": 0.4},
        {"word": "there.", "start": 0.5, "end": 0.9},
        {"word": "It's", "start": 1.5, "end": 1.7},
        {"word": "1.2", "start": 1.8, "end": 2.2},
        {"word": "times.", "start": 2.3, "end": 2.8},
    ]
    out = split_sentences("Hello there. It's 1.2 times.", words, 0.0, 3.0)
    assert [(x["text"], x["start"], x["end"]) for x in out] == [("Hello there.", 0.0, 0.9), ("It's 1.2 times.", 1.5, 2.8)]


def test_split_sentences_handles_japanese_and_missing_words():
    words = [{"word": w, "start": i, "end": i + 0.5} for i, w in enumerate(["今日", "は", "晴れ", "です", "はい"])]
    out = split_sentences("今日は晴れです。はい。", words, 0.0, 5.0)
    assert [(x["text"], x["start"]) for x in out] == [("今日は晴れです。", 0), ("はい。", 4)]
    fallback = split_sentences("今日は晴れです。はい。", [], 0.0, 9.0)
    assert fallback[1]["start"] == 7.0


def test_label_uses_the_speaker_with_most_overlap():
    sentences = [s(0, "a", end=4), s(4, "b", end=9), s(20, "c", end=21)]
    turns = [(0, 5, "X"), (5, 10, "Y"), (30, 40, "X")]
    assert [x["speaker"] for x in label(sentences, turns)] == ["Speaker 1", "Speaker 2", "Speaker 1"]


def test_chunks_split_long_transcripts_and_keep_timestamps():
    groups = [[s(i * 60, "x" * 1000)] for i in range(10)]
    parts = list(chunks(groups, "ja"))
    assert len(parts) == 5
    assert parts[1].startswith("[2:00]")


def test_chunks_name_the_speaker_of_each_paragraph():
    groups = [[s(0, "Hi.", "Speaker 1")], [s(5, "Hello.", "Speaker 2")], [s(9, "Solo.")]]
    assert next(chunks(groups, "en")) == "[0:00] Speaker 1: Hi.\n[0:05] Speaker 2: Hello.\n[0:09] Solo."


def test_label_splits_a_sentence_where_the_speaker_changes():
    words = [{"word": w, "start": i, "end": i + 0.9} for i, w in enumerate(["いや", "大丈夫", "です", "はい", "嬉しい", "です"])]
    sentence = {"start": 0, "end": 5.9, "text": "いや大丈夫ですはい嬉しいです。", "words": words}
    out = label([sentence], [(0, 2.95, "A"), (3.0, 6, "B")])
    assert [(x["speaker"], x["text"], x["start"]) for x in out] == [("Speaker 1", "いや大丈夫です", 0), ("Speaker 2", "はい嬉しいです。", 3)]


def test_label_ignores_very_short_speaker_flips():
    words = [{"word": w, "start": i * 0.3, "end": i * 0.3 + 0.25} for i, w in enumerate(["a", "b", "c", "d", "e", "f", "g", "h"])]
    sentence = {"start": 0, "end": 2.4, "text": "a b c d e f g h.", "words": words}
    out = label([sentence], [(0, 1.0, "A"), (1.0, 1.3, "B"), (1.3, 3, "A")])
    assert len(out) == 1 and out[0]["text"] == "a b c d e f g h."


def test_loose_llm_timestamps_are_linked_too():
    linked = link_timestamps("- point (0:02)\n- other ([6:51])\n- costs 1:2 ratio", YOUTUBE)
    assert "[0:02](https://www.youtube.com/watch?v=abc&t=2s)" in linked
    assert "[6:51](https://www.youtube.com/watch?v=abc&t=411s)" in linked
    assert "1:2 ratio" in linked


def test_reasoning_is_switched_off_only_for_ollama():
    assert LLM("http://localhost:11434/v1", "m").ollama
    assert not LLM("https://api.example.com/v1", "m").ollama


class Recorder:
    def __init__(self):
        self.prompts = []

    def ask(self, prompt):
        self.prompts.append(prompt)
        return "- [0:00] point"


def test_summary_without_labels_does_not_invent_speakers():
    llm = Recorder()
    summarize(llm, [[s(0, "Hi.")], [s(5, "More.")]], "en", "English")
    assert all("the second speaker" in p and "Say who said" not in p for p in llm.prompts)


def test_summary_with_labels_attributes_points():
    llm = Recorder()
    summarize(llm, [[s(0, "Hi.", "Speaker 1")], [s(5, "Hello.", "Speaker 2")]], "en", "English")
    assert all("Say who said" in p for p in llm.prompts)
