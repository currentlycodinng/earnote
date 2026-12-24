import html, json, re, sys, unicodedata, glob
from pathlib import Path
import jiwer

LIMIT = 600

def ts(t):
    h, m, s = t.split(":") if t.count(":") == 2 else ("0", *t.split(":"))
    return int(h) * 3600 + int(m) * 60 + float(s)

def ref_text(vtt):
    out, keep = [], False
    for line in Path(vtt).read_text().splitlines():
        if "-->" in line:
            a, b = line.split("-->")
            keep = ts(b.split()[0]) <= LIMIT + 0.5
            continue
        if keep and line.strip() and not line.startswith(("WEBVTT", "Kind:", "Language:")):
            out.append(line)
    return "\n".join(out)

def norm(text, lang):
    text = html.unescape(text)
    text = re.sub(r"<[^>]+>", " ", text)
    text = re.sub(r"[\[\(（【][^\]\)）】]{0,30}[\]\)）】]", " ", text)
    text = unicodedata.normalize("NFKC", text).lower()
    text = "".join(c if not unicodedata.category(c).startswith(("P", "S")) else " " for c in text)
    if lang == "ja":
        return re.sub(r"\s+", "", text)
    return re.sub(r"\s+", " ", text).strip()

def score(hyp_json, refdir):
    h = json.load(open(hyp_json))
    clip = Path(h["audio"]).stem
    lang = h["lang"]
    ref = norm(ref_text(next(Path(refdir).glob(f"{clip}.*.vtt"))), lang)
    hyp = norm(h["text"], lang)
    err = jiwer.cer(ref, hyp) if lang == "ja" else jiwer.wer(ref, hyp)
    return clip, lang, err, h

if __name__ == "__main__":
    refdir, *files = sys.argv[1:]
    rows = []
    for f in files:
        clip, lang, err, h = score(f, refdir)
        rows.append((Path(f).parent.name, clip, err, h["transcribe_s"], h.get("mlx_peak_gb")))
    for r in sorted(rows):
        print(f"{r[0]:28s} {r[1]:4s} err={r[2]*100:6.2f}%  time={r[3]:6.1f}s  mlxpeak={r[4] or 0:5.1f}GB")
