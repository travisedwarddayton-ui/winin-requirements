"""Wait for OCR to complete, dedup frames into time-ranged STATES (short-lived
states survive as their own row), and load transcript + states into MongoDB
`winin_requirements`. System of record for the requirements pipeline."""
import json, os, time, difflib, sys
from pymongo import MongoClient, ASCENDING, TEXT

OCR="data/frames_ocr.jsonl"; SEG="data/transcript/segments.jsonl"; EXPECT=2216

def norm(s): return " ".join((s or "").split()).lower()

# 1) wait until OCR jsonl is complete
while True:
    n=sum(1 for _ in open(OCR)) if os.path.exists(OCR) else 0
    if n>=EXPECT: break
    print(f"waiting for OCR… {n}/{EXPECT}", flush=True); time.sleep(10)

rows=[json.loads(l) for l in open(OCR)]; rows.sort(key=lambda r:r["idx"])
# 2) collapse consecutive near-identical OCR into states
states=[]; cur=None
for r in rows:
    t=norm(r["text"])
    if cur and difflib.SequenceMatcher(None, cur["_norm"], t).ratio()>=0.95:
        cur["t_end"]=r["t"]; cur["n_frames"]+=1
    else:
        if cur: states.append(cur)
        cur={"t_start":r["t"],"t_end":r["t"],"n_frames":1,"text":r["text"],
             "rep_frame":r["frame"],"_norm":t}
if cur: states.append(cur)
for i,s in enumerate(states):
    s["_id"]=f"state_{i:04d}"; s["dur"]=round(s["t_end"]-s["t_start"]+0.5,2)
    s["char_len"]=len(s["text"]); s.pop("_norm")

segs=[json.loads(l) for l in open(SEG)]
for i,s in enumerate(segs): s["_id"]=f"seg_{i:04d}"

# 3) load Mongo
db=MongoClient("mongodb://localhost:27017").winin_requirements
db.frame_states.drop(); db.transcript_segments.drop()
db.transcript_segments.insert_many(segs)
db.frame_states.insert_many(states)
db.frame_states.create_index([("t_start",ASCENDING)])
db.transcript_segments.create_index([("start",ASCENDING)])
db.frame_states.create_index([("text",TEXT)])

short=[s for s in states if s["n_frames"]<=2]
print(json.dumps({"frames":len(rows),"states":len(states),
  "short_lived_states(<=1s)":len(short),"segments":len(segs),
  "mongo_db":"winin_requirements",
  "collections":{"frame_states":db.frame_states.count_documents({}),
                 "transcript_segments":db.transcript_segments.count_documents({})}},indent=2))
