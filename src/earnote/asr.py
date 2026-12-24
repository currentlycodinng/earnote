import json
import os
import platform
import re
import subprocess
import sys
import urllib.request
from pathlib import Path

WHISPER_URL = "https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-{name}.bin"
COHERE_MODELS = {"cohere": "CohereLabs/cohere-transcribe-2.0", "cohere-nano": "CohereLabs/cohere-transcribe-2.0-nano"}
COHERE_LANGUAGES = {"ar", "de", "el", "en", "es", "fr", "it", "ja", "ko", "nl", "pl", "pt", "vi", "zh"}
DENSE_LANGUAGES = {"ja", "zh", "ko", "th"}
PUNCTUATION_PROMPT = "Hello, and welcome. Today we're talking about it."
SENTENCE_END = re.compile(r"(?<=[。！？!?])|(?<=[.…])(?=\s)")


class TranscriptionError(Exception):
    pass


def model_dir():
    return Path(os.environ.get("EARNOTE_MODELS", Path.home() / ".cache" / "earnote" / "models"))


def whisper_model(name):
    if Path(name).is_file():
        return Path(name)
    path = model_dir() / f"ggml-{name}.bin"
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        print(f"Downloading whisper model {name} (one time only)", file=sys.stderr)
        partial = path.with_suffix(".part")
        urllib.request.urlretrieve(WHISPER_URL.format(name=name), partial)
        partial.rename(path)
    return path


def mlx_available():
    if platform.system() != "Darwin" or platform.machine() != "arm64":
        return False
    try:
        import mlx_audio  # noqa: F401
    except ImportError:
        return False
    return True


def pick_engine(requested, language):
    if requested != "auto":
        return requested
    if language in COHERE_LANGUAGES and mlx_available():
        return "cohere"
    return "whisper"


def detect_language(wav, model, seconds):
    offset = int(min(seconds / 3, 120) * 1000)
    result = subprocess.run(
        ["whisper-cli", "-m", str(model), "-l", "auto", "-dl", "-ot", str(offset), "-f", str(wav)],
        capture_output=True, text=True, timeout=300,
    )
    found = re.search(r"auto-detected language: (\w+)", result.stdout + result.stderr)
    if not found:
        raise TranscriptionError("Could not detect the spoken language. Pass it with -l, for example -l en.")
    return found.group(1)


def transcribe(engine, wav, language, seconds, whisper_name, verbatim):
    if engine == "whisper":
        return whisper_cpp(wav, whisper_model(whisper_name), language, seconds)
    return cohere(wav, COHERE_MODELS[engine], language, verbatim)


def whisper_cpp(wav, model, language, seconds):
    out = Path(wav).with_name("whisper")
    command = ["whisper-cli", "-m", str(model), "-l", language, "-f", str(wav), "-ojf", "-of", str(out), "-np"]
    if language not in DENSE_LANGUAGES:
        command += ["--prompt", PUNCTUATION_PROMPT]
    for attempt in range(2):
        try:
            subprocess.run(command, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=120 + seconds)
            break
        except subprocess.TimeoutExpired:
            if attempt:
                raise TranscriptionError("whisper.cpp stopped making progress twice. Try again, or use a different --engine.")
            print("whisper.cpp stalled, retrying once", file=sys.stderr)
    data = json.loads(out.with_suffix(".json").read_text(encoding="utf-8"))
    words, text = [], []
    for segment in data["transcription"]:
        text.append(segment["text"].strip())
        for token in segment["tokens"]:
            piece = token["text"]
            if piece.startswith("[_") or not piece.strip():
                continue
            start, end = token["offsets"]["from"] / 1000, token["offsets"]["to"] / 1000
            if words and not piece.startswith(" ") and language not in DENSE_LANGUAGES:
                words[-1]["word"] += piece
                words[-1]["end"] = end
            else:
                words.append({"word": piece.strip(), "start": start, "end": end})
    joiner = "" if language in DENSE_LANGUAGES else " "
    return split_sentences(joiner.join(text), words, 0.0, seconds)


def cohere(wav, repo, language, verbatim):
    from mlx_audio.stt import load

    result = load(repo).generate(
        str(wav), language=language, transcript_mode="verbatim" if verbatim else "clean", word_timestamps=True
    )
    segments = result.segments
    if not segments:
        return []
    if not all(segment.get("words") for segment in segments):
        sentences = []
        for segment in segments:
            sentences += split_sentences(segment["text"], segment.get("words") or [], segment["start"], segment["end"])
        return sentences
    joiner = "" if language in DENSE_LANGUAGES else " "
    text = joiner.join(segment["text"].strip() for segment in segments)
    words = [word for segment in segments for word in segment["words"]]
    return split_sentences(text, words, segments[0]["start"], segments[-1]["end"])


def letters(text):
    return re.sub(r"[\W_]+", "", text)


def split_sentences(text, words, start, end):
    parts = [p.strip() for p in SENTENCE_END.split(text) if p.strip()]
    total = len(letters(text)) or 1
    word_ends = []
    position = 0
    for word in words:
        position += len(letters(word["word"]))
        word_ends.append((position, word))
    sentences, done = [], 0
    for part in parts:
        first = done
        done += len(letters(part))
        if word_ends and word_ends[-1][0] == total:
            inside = [w for pos, w in word_ends if first < pos <= done] or [w for pos, w in word_ends if pos > first][:1]
            if inside:
                sentences.append({"start": inside[0]["start"], "end": inside[-1]["end"], "text": part, "words": inside})
                continue
        span = end - start
        sentences.append({"start": start + span * first / total, "end": start + span * done / total, "text": part})
    return sentences
