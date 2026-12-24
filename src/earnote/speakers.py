import re

MIN_RUN_SECONDS = 1.0


def diarize(wav):
    import senko

    result = senko.Diarizer(device="auto", warmup=False, quiet=True).diarize(str(wav))
    if not result:
        return []
    return [(s["start"], s["end"], s["speaker"]) for s in result["merged_segments"]]


def speaker_at(start, end, turns):
    overlap = {}
    for a, b, speaker in turns:
        shared = min(b, end) - max(a, start)
        if shared > 0:
            overlap[speaker] = overlap.get(speaker, 0) + shared
    if overlap:
        return max(overlap, key=overlap.get)
    middle = (start + end) / 2
    return min(turns, key=lambda t: min(abs(middle - t[0]), abs(middle - t[1])))[2]


def runs(words, turns):
    out = []
    for word in words:
        speaker = speaker_at(word["start"], word["end"], turns)
        if out and out[-1][0] == speaker:
            out[-1][1].append(word)
        else:
            out.append([speaker, [word]])
    merged = []
    for speaker, ws in out:
        short = ws[-1]["end"] - ws[0]["start"] < MIN_RUN_SECONDS
        if merged and (short or merged[-1][0] == speaker):
            merged[-1][1] += ws
        else:
            merged.append([speaker, ws])
    if len(merged) > 1 and merged[0][1][-1]["end"] - merged[0][1][0]["start"] < MIN_RUN_SECONDS:
        merged[1][1] = merged[0][1] + merged[1][1]
        merged.pop(0)
    return merged


def cut(text, count):
    seen = 0
    for i, char in enumerate(text):
        if re.match(r"\w", char) and char != "_":
            seen += 1
            if seen == count:
                rest = text[i + 1:]
                tail = len(rest) - len(rest.lstrip("、。，,.!?！？…」』) "))
                return text[: i + 1 + tail].strip(), rest[tail:].strip()
    return text, ""


def split_by_speaker(sentence, turns):
    pieces = runs(sentence["words"], turns)
    out, text = [], sentence["text"]
    for i, (speaker, ws) in enumerate(pieces):
        if i < len(pieces) - 1:
            part, text = cut(text, sum(len(re.sub(r"[\W_]+", "", w["word"])) for w in ws))
        else:
            part = text
        out.append({"start": ws[0]["start"], "end": ws[-1]["end"], "text": part, "speaker": speaker})
    return out


def label(sentences, turns):
    if not turns:
        return sentences
    out = []
    for sentence in sentences:
        if sentence.get("words"):
            out += split_by_speaker(sentence, turns)
        else:
            out.append({**sentence, "speaker": speaker_at(sentence["start"], sentence["end"], turns)})
    names = {}
    for sentence in out:
        sentence["speaker"] = names.setdefault(sentence["speaker"], f"Speaker {len(names) + 1}")
    return out
