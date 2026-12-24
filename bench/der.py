import json, sys
from pyannote.core import Annotation, Segment
from pyannote.metrics.diarization import DiarizationErrorRate
ref = Annotation(); hyp = Annotation()
for a, b, s in json.load(open(sys.argv[1])): ref[Segment(a, b)] = s
for a, b, s in json.load(open(sys.argv[2]))["segments"]: hyp[Segment(a, b)] = s
m = DiarizationErrorRate(collar=0.5)
d = m(ref, hyp, detailed=True)
print(f"{sys.argv[2].split('/')[-1]}: DER={d['diarization error rate']*100:.1f}% confusion={d['confusion']/d['total']*100:.1f}% miss={d['missed detection']/d['total']*100:.1f}% fa={d['false alarm']/d['total']*100:.1f}%")
