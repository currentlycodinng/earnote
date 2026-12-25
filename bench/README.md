# Benchmark

How earnote's defaults were chosen. Run on an Apple M5 Pro (64 GB), 24 December 2026.

## Speech recognition

Six podcast clips, the first 10 minutes of each, with subtitles written by people (listed in `clips.tsv`). Japanese is scored by character error rate, English and Dutch by word error rate, after lowercasing and removing punctuation. Lower is better.

| Engine | ja1 | ja2 | en1 | en2 | nl1 | nl2 | Mean | Seconds per 10 min |
|---|---|---|---|---|---|---|---|---|
| Cohere Transcribe 2.0 (MLX) | 12.9 | 5.4 | 5.2 | 10.5 | 11.2 | 1.3 | **7.7** | 7 |
| Qwen3-ASR 1.7B 8-bit (MLX) | 13.5 | 7.3 | **3.9** | **6.7** | 12.3 | 3.2 | 7.8 | 37 |
| Cohere Transcribe 2.0 Nano (MLX) | 13.5 | 5.8 | 5.5 | 10.5 | 12.4 | 1.3 | 8.2 | **4** |
| whisper.cpp large-v3-turbo | 14.5 | 5.4 | 6.1 | 10.6 | 10.7 | 2.3 | 8.3 | 16 |
| mlx-whisper large-v3-turbo | 21.6 | 5.4 | 7.6 | 7.6 | 9.8 | 2.4 | 9.1 | 10 |
| kotoba-whisper v2.0 (whisper.cpp) | 38.3 | 31.5 | | | | | | 46 |

All Cohere numbers above use its verbatim mode. Its clean mode, which earnote uses by default, scored lower against these subtitles (people tend to leave fillers out): ja1 12.6, en2 9.3, nl1 8.9.

What this means:

- With two clips per language, the differences between Cohere, Qwen3-ASR and whisper.cpp are within a point or two and should not be read as a ranking. The clear differences are speed and output: Cohere is about twice as fast as whisper.cpp, punctuates reliably and gives word timestamps. Qwen3-ASR was best on English but five times slower and, through mlx-audio, returns no timestamps without a separate aligner.
- kotoba-whisper v2.0 dropped whole passages on long audio through whisper.cpp, so it is not an option.
- whisper.cpp large-v3-turbo sometimes drops punctuation and capitals for a whole file. A punctuated `--prompt` fixes it for English and Dutch (en2 10.6 to 8.8, nl1 10.7 to 10.2) but made Japanese worse (14.5 to 17.1), so earnote only adds the prompt for languages written with spaces.
- In one of about 30 runs, whisper.cpp took 10 minutes instead of 15 seconds on the same clip and produced the same text. earnote gives whisper.cpp a time limit and retries once.
- Cohere Transcribe covers 14 languages (ar, de, el, en, es, fr, it, ja, ko, nl, pl, pt, vi, zh). Everything else goes to whisper.cpp.

Not tested: Parakeet TDT v3 and Haas-ja (the downloads did not finish on a slow connection), Voxtral, VibeVoice-ASR.

## Speaker labels

A synthetic 5 minute file made of 16 turns from three known speakers (two Japanese women, one Dutch man) gives an exact reference; the four real multi-speaker clips were checked by hand for the speaker count.

| Tool | Diarization error (synthetic) | Speakers found (ja1, en1, en2, nl1; true 2, 2, 3, 2) | Seconds per 10 min |
|---|---|---|---|
| senko 0.2 (Core ML) | **1.2%** | **2, 2, 3, 2** | **0.4** |
| sherpa-onnx, pyannote segmentation 3.0 + 3D-Speaker ERes2Net, threshold 0.5 | 34.7% | 22, 14, 23, 16 | 80 |
| same, threshold 0.7 | 12.0% | 7, 6, not run | 80 |

Senko needs no Hugging Face token. Where a speaker change falls inside a sentence the cut can be off by a word or two, because the diarizer's turn edges are about half a second late or early.

## Local LLM for --summary and --translate

Only models already on the test machine could be tried (the connection was too slow for new downloads). On a 10 minute Japanese episode, qwen2.5:7b summarized and translated correctly apart from one merged number; llama3.1:8b turned 190,000 yen into "¥19 million" and 80,000 into 8,000, so it is not recommended. On a 10 minute English interview, qwen2.5:7b's summary got one claim wrong (it said AI would be the next platform after phones; the speaker said glasses). Treat local summaries as a rough guide and check against the transcript.

A later retest with newer models, on the same English, Japanese and Dutch clips plus speaker-labelled transcripts, picked gemma4:26b as the default: it credited every point to the right speaker and gave the most detail. gemma4:12b was also accurate with less detail. qwen3:30b-a3b-instruct-2507 was accurate but garbled a name; qwen3.6:35b-a3b and qwen3.5:9b each misattributed or misread a detail. These models think before answering by default, which took 2 to 7 minutes per summary or timed out; with Ollama's `reasoning_effort: "none"` all of them took 13 to 39 seconds per 10 minute summary on an M-series Mac.

## Reproduce

```
./fetch_clips.sh
python run_engine.py mlxa CohereLabs/cohere-transcribe-2.0 audio/ja1.wav ja results/cohere/ja1.json   # engines: wcpp (whisper.cpp), mlxw (mlx-whisper), mlxa (mlx-audio)
python score.py refs results/*/*.json
```
