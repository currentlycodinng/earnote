import json, os, sys, time
from pathlib import Path
engine, wav, out = sys.argv[1:4]
t = time.time()
if engine == "senko":
    import senko
    d = senko.Diarizer(device="auto", warmup=True, quiet=True)
    t = time.time()
    r = d.diarize(wav)
    segs = [(s["start"], s["end"], str(s["speaker"])) for s in r["merged_segments"]]
elif engine.startswith("sherpa"):
    import sherpa_onnx, soundfile as sf
    M = os.environ.get("SHERPA_MODELS", "models")
    emb = {"sherpa": "3dspeaker_speech_eres2net_base_sv_zh-cn_3dspeaker_16k.onnx", "sherpa-wespeaker": "wespeaker_en_voxceleb_resnet34_LM.onnx"}[engine]
    cfg = sherpa_onnx.OfflineSpeakerDiarizationConfig(
        segmentation=sherpa_onnx.OfflineSpeakerSegmentationModelConfig(
            pyannote=sherpa_onnx.OfflineSpeakerSegmentationPyannoteModelConfig(model=f"{M}/sherpa-onnx-pyannote-segmentation-3-0/model.onnx")),
        embedding=sherpa_onnx.SpeakerEmbeddingExtractorConfig(model=f"{M}/{emb}"),
        clustering=sherpa_onnx.FastClusteringConfig(num_clusters=-1, threshold=float(sys.argv[4]) if len(sys.argv) > 4 else 0.5),
        min_duration_on=0.3, min_duration_off=0.5)
    sd = sherpa_onnx.OfflineSpeakerDiarization(cfg)
    audio, sr = sf.read(wav, dtype="float32")
    t = time.time()
    r = sd.process(audio).sort_by_start_time()
    segs = [(s.start, s.end, str(s.speaker)) for s in r]
json.dump({"segments": segs, "seconds": time.time() - t, "speakers": len({s[2] for s in segs})}, open(out, "w"))
print(engine, Path(wav).stem, f"{time.time()-t:.1f}s", len({s[2] for s in segs}), "speakers")
