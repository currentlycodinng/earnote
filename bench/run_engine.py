import json, subprocess, sys, time, os, tempfile
from pathlib import Path

engine, model, audio, lang, out = sys.argv[1:6]
NAMES = {"ja": "Japanese", "en": "English", "nl": "Dutch"}
res = {"engine": engine, "model": model, "audio": audio, "lang": lang}

if engine == "wcpp":
    with tempfile.TemporaryDirectory() as tmp:
        t = time.time()
        subprocess.run(["whisper-cli", "-m", model, "-l", lang, "-f", audio, "-oj", "-of", f"{tmp}/o", "-np"],
                       check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        res["transcribe_s"] = time.time() - t
        d = json.load(open(f"{tmp}/o.json"))
    res["segments"] = [{"start": s["offsets"]["from"] / 1000, "text": s["text"]} for s in d["transcription"]]
elif engine == "mlxw":
    import mlx_whisper, mlx.core as mx
    t = time.time()
    r = mlx_whisper.transcribe(audio, path_or_hf_repo=model, language=lang)
    res["transcribe_s"] = time.time() - t
    res["segments"] = [{"start": s["start"], "text": s["text"]} for s in r["segments"]]
    res["mlx_peak_gb"] = mx.get_peak_memory() / 1e9
elif engine == "mlxa":
    from mlx_audio.stt import load
    import mlx.core as mx
    t = time.time(); m = load(model); res["load_s"] = time.time() - t
    kw = {}
    if "cohere" in model.lower():
        kw = {"language": lang}
    elif "qwen3" in model.lower():
        kw = {"language": NAMES[lang]}
    elif "parakeet" in model.lower():
        kw = {"chunk_duration": 120.0, "overlap_duration": 15.0}
    t = time.time()
    r = m.generate(audio, **kw)
    res["transcribe_s"] = time.time() - t
    segs = getattr(r, "segments", None) or []
    if not segs and getattr(r, "sentences", None):
        segs = [{"start": s.start, "text": s.text} for s in r.sentences]
    res["segments"] = [{"start": s["start"] if isinstance(s, dict) else s.start, "text": s["text"] if isinstance(s, dict) else s.text} for s in segs]
    res["text"] = r.text
    res["mlx_peak_gb"] = mx.get_peak_memory() / 1e9
if "text" not in res:
    res["text"] = " ".join(s["text"] for s in res["segments"])
Path(out).parent.mkdir(parents=True, exist_ok=True)
json.dump(res, open(out, "w"), ensure_ascii=False, indent=1)
print(f"{engine} {Path(model).name} {Path(audio).stem}: {res['transcribe_s']:.1f}s")
