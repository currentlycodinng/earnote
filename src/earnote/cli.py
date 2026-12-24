import argparse
import os
import shutil
import sys
import tempfile
import urllib.error
from pathlib import Path

from . import asr, fetch, llm, note, speakers


def require(binary, hint):
    if shutil.which(binary) is None:
        sys.exit(f"earnote needs `{binary}` on your PATH. {hint}")


def parse(argv):
    parser = argparse.ArgumentParser(
        prog="earnote",
        description="Turn a video, podcast episode or audio file into a Markdown note with a timestamped transcript, transcribed on your own machine.",
    )
    parser.add_argument("source", help="a URL yt-dlp understands (YouTube, Apple Podcasts, direct audio links...) or a local audio/video file")
    parser.add_argument("-o", "--out-dir", default=os.environ.get("EARNOTE_DIR", "."), help="where to write the note (default: $EARNOTE_DIR or the current folder)")
    parser.add_argument("-l", "--language", help="spoken language code such as en, ja or nl (default: detect)")
    parser.add_argument("--engine", default="auto", choices=["auto", "cohere", "cohere-nano", "whisper"], help="speech recognition engine (default: Cohere Transcribe on Apple Silicon for the 14 languages it knows, whisper.cpp otherwise)")
    parser.add_argument("--whisper-model", default="large-v3-turbo", help="whisper.cpp model name or path to a ggml .bin file (default: large-v3-turbo)")
    parser.add_argument("--verbatim", action="store_true", help="keep fillers and repetitions (Cohere engines only)")
    parser.add_argument("--no-speakers", action="store_true", help="skip speaker labels")
    parser.add_argument("--summary", action="store_true", help="add a summary and key points written by an LLM")
    parser.add_argument("--translate", action="store_true", help="add an LLM translation under every paragraph")
    parser.add_argument("--to", default="English", help="language for --summary and --translate (default: English)")
    parser.add_argument("--llm-url", default=os.environ.get("EARNOTE_LLM_URL", "http://localhost:11434/v1"), help="OpenAI-compatible endpoint (default: $EARNOTE_LLM_URL or local Ollama)")
    parser.add_argument("--llm-model", default=os.environ.get("EARNOTE_LLM_MODEL", "qwen2.5:7b"), help="model name at that endpoint (default: $EARNOTE_LLM_MODEL or qwen2.5:7b)")
    return parser.parse_args(argv)


def run(args):
    require("ffmpeg", "Install it with `brew install ffmpeg` or your package manager.")
    out_dir = Path(args.out_dir).expanduser()
    out_dir.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(prefix="earnote-") as tmp:
        workdir = Path(tmp)
        print("Fetching audio", file=sys.stderr)
        media, meta = fetch.fetch(args.source, workdir)
        wav = fetch.to_wav(media, workdir)
        seconds = fetch.duration(wav)
        meta["duration"] = note.format_time(seconds)

        language = args.language
        if not language:
            require("whisper-cli", "Install whisper.cpp with `brew install whisper-cpp`, or pass the language with -l.")
            language = asr.detect_language(wav, asr.whisper_model(args.whisper_model), seconds)
            print(f"Detected language: {language}", file=sys.stderr)

        engine = asr.pick_engine(args.engine, language)
        if engine == "whisper":
            require("whisper-cli", "Install whisper.cpp with `brew install whisper-cpp` or build it from github.com/ggml-org/whisper.cpp.")
            engine_label = f"whisper.cpp {Path(args.whisper_model).stem.removeprefix('ggml-')}"
        else:
            engine_label = asr.COHERE_MODELS[engine].split("/")[-1]
        print(f"Transcribing with {engine_label}", file=sys.stderr)
        sentences = asr.transcribe(engine, wav, language, seconds, args.whisper_model, args.verbatim)

        if not args.no_speakers:
            try:
                turns = speakers.diarize(wav)
            except ImportError:
                turns = []
            count = len({t[2] for t in turns})
            if count > 1:
                sentences = speakers.label(sentences, turns)
                meta["speakers"] = count

    groups = note.paragraphs(sentences)
    summary = translations = None
    if args.summary or args.translate:
        model = llm.LLM(args.llm_url, args.llm_model)
        try:
            if args.summary:
                print(f"Summarizing with {args.llm_model}", file=sys.stderr)
                summary = llm.summarize(model, groups, language, args.to)
            if args.translate:
                print(f"Translating with {args.llm_model}", file=sys.stderr)
                translations = llm.translate(model, groups, language, args.to)
        except (urllib.error.URLError, OSError) as error:
            print(f"LLM step skipped, {args.llm_url} did not answer: {error}", file=sys.stderr)

    path = note.note_path(out_dir, meta["title"])
    path.write_text(note.render(meta, groups, language, engine_label, summary, translations), encoding="utf-8")
    print(path)


def main(argv=None):
    args = parse(argv)
    try:
        run(args)
    except (fetch.FetchError, asr.TranscriptionError) as error:
        sys.exit(str(error))


if __name__ == "__main__":
    main()
