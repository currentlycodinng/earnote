# earnote

Turn a YouTube video, a podcast episode or an audio file into a Markdown note: a timestamped transcript with speaker labels, and optionally a summary and a translation. Speech recognition and speaker labels run on your own machine, so you don't depend on auto captions, paid transcripts or an API key, and the audio never leaves your computer.

```
$ earnote "https://www.youtube.com/watch?v=PMNHOIfAAjQ" -o ~/notes
Fetching audio
Detected language: ja
Transcribing with cohere-transcribe-2.0
/Users/you/notes/Japanese Podcast - Conversation with Haru san (日本語の会話） Japanese and English subtitles.md
```

```markdown
---
title: "Japanese Podcast - Conversation with Haru san (日本語の会話）|Japanese and English subtitles"
source: "https://www.youtube.com/watch?v=PMNHOIfAAjQ"
channel: "One JPN"
duration: "16:46"
language: "ja"
speakers: 2
transcribed: "2026-12-24, cohere-transcribe-2.0"
---

# Japanese Podcast - Conversation with Haru san (日本語の会話）|Japanese and English subtitles

## Transcript

**[0:00](https://www.youtube.com/watch?v=PMNHOIfAAjQ&t=0s) Speaker 1:** はいみなさんこんにちは。いつも輝いてるキラキラの星子だよ。...

**[0:21](https://www.youtube.com/watch?v=PMNHOIfAAjQ&t=21s) Speaker 2:** はいみなさんこんにちは。星子さんもこんにちは。
```

On YouTube sources each timestamp opens the video at that moment. The note is plain Markdown, so it works in Obsidian or any editor, and you can hand it to any LLM or coding agent to ask questions about.

## How it picks the engine

earnote detects the spoken language with whisper.cpp, then:

- on Apple Silicon, for the 14 languages Cohere Transcribe 2.0 supports (ar, de, el, en, es, fr, it, ja, ko, nl, pl, pt, vi, zh), it uses Cohere Transcribe through MLX: about 7 seconds per 10 minutes of audio, with punctuation and word timestamps;
- for every other language, and on Linux or Windows, it uses whisper.cpp large-v3-turbo (99 languages).

Speaker labels come from [senko](https://github.com/narcotic-sh/senko), which takes under a second for 10 minutes on Apple Silicon and needs no Hugging Face token. The numbers behind these choices are in [bench/](bench/README.md), with scripts to reproduce them.

## Install

You need ffmpeg and whisper.cpp:

```
brew install ffmpeg whisper-cpp        # macOS
```

On Linux, install ffmpeg from your package manager and build whisper.cpp; earnote needs the `whisper-cli` binary on your PATH.

Then install earnote with [uv](https://docs.astral.sh/uv/). On Apple Silicon, add the `mac` extra for Cohere Transcribe and speaker labels:

```
uv tool install "earnote[mac] @ git+https://github.com/currentlycodinng/earnote"   # Apple Silicon
uv tool install "git+https://github.com/currentlycodinng/earnote"                  # anything else
```

Models download on first use: whisper large-v3-turbo (about 1.6 GB) to `~/.cache/earnote/models`, Cohere Transcribe 2.0 (about 4 GB) to the Hugging Face cache.

## Usage

```
earnote SOURCE [-o OUT_DIR] [-l LANGUAGE] [--engine auto|cohere|cohere-nano|whisper]
               [--no-speakers] [--verbatim] [--summary] [--translate] [--to LANGUAGE]
```

- `SOURCE`: anything [yt-dlp](https://github.com/yt-dlp/yt-dlp) can download, or a local audio or video file. For podcasts, an Apple Podcasts episode link works well and gives the note the episode title. A direct `.mp3` link works too, but the title will be the file name.
- `-o`: folder for the note. Defaults to `$EARNOTE_DIR`, or the current folder.
- `-l`: the spoken language, such as `en` or `ja`. Skips detection.
- `--engine`: `cohere-nano` is twice as fast as `cohere` and slightly less accurate; `whisper` forces whisper.cpp.
- `--verbatim`: keep fillers and repetitions (Cohere engines). The default is a clean transcript.
- `--no-speakers`: skip speaker labels.

### Summary and translation

`--summary` adds a summary and key points with timestamps, and `--translate` adds a translation under every paragraph, both in English unless you pass `--to`. They call any OpenAI-compatible chat endpoint, by default a local [Ollama](https://ollama.com) with `gemma4:26b` (about 17 GB, `ollama pull gemma4:26b`; on a Mac with less memory try `gemma4:12b`). With Ollama, earnote turns the model's thinking step off, which keeps a 10 minute episode at about 15 to 30 seconds:

```
earnote "https://www.youtube.com/watch?v=..." --summary --translate
earnote episode.mp3 --summary --llm-url https://api.example.com/v1 --llm-model some-model   # key in $EARNOTE_LLM_KEY
```

Long transcripts are summarized in parts, so a model with a small context window still sees the whole recording. Small local models get details wrong now and then; check anything important against the transcript.

Downloaded audio goes to a temporary folder and is deleted when the note is written; only the note stays.

## Limits

- Speaker turns can be cut a word or two early or late when the change happens mid-sentence.
- Speakers are numbered, not named.
- Feeds and playlists are refused; pass the link to a single episode.
- Spotify links don't work, because yt-dlp can't download from Spotify. Find the same episode on Apple Podcasts or the show's own site.

## License

MIT
