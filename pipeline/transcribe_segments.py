import json, sys, time
from faster_whisper import WhisperModel
src, out = sys.argv[1], sys.argv[2]
t0=time.time()
print("loading large-v3 int8_float16 on cuda...", flush=True)
model = WhisperModel("large-v3", device="cuda", compute_type="int8_float16")
segments, info = model.transcribe(src, language=None, vad_filter=True, beam_size=5,
                                  word_timestamps=False)
print(f"lang={info.language} dur={info.duration:.0f}s (load {time.time()-t0:.0f}s)", flush=True)
n=0
with open(out,"w") as fh:
    for s in segments:
        fh.write(json.dumps({"start":round(s.start,2),"end":round(s.end,2),
                             "text":s.text.strip(),"lang":info.language})+"\n")
        n+=1
        if n%25==0: print(f"  {n} segs, t={s.end:.0f}s", flush=True)
print(f"DONE {n} segments in {time.time()-t0:.0f}s -> {out}", flush=True)
