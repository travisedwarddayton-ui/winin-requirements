"""Local-GPU requirement extraction. For each distinct frame-state:
  - Qwen2.5-VL-7B (:8001) reads the screen (system/page/fields/buttons) from the
    real frame, and fuses it with the overlapping transcript window (what the
    narrator says) to extract grounded requirements.
Grounding rule: extract ONLY what the screen or narration evidences; cite verbatim
evidence + timestamp; empty list if nothing requirement-relevant. Resumable."""
import base64, json, os, sys, re, time, requests
from pymongo import MongoClient
sys.path.insert(0,'pipeline')
from prompt import SCHEMA
db=MongoClient("mongodb://localhost:27017").winin_requirements
VL="http://localhost:8001/v1/chat/completions"
FRAMES={"2026-06-16-1217":"data/frames","2026-07-04-1256":"data/videos/2026-07-04-1256/frames"}
LIMIT=int(sys.argv[1]) if len(sys.argv)>1 else 0


def transcript_window(vid,a,b):
    segs=db.transcript_segments.find({"video_id":vid,"start":{"$lt":b+3},"end":{"$gt":a-3}}).sort("start",1)
    return " ".join(s["text"] for s in segs)

def extract_json(t):
    m=re.search(r'\{.*\}',t,re.S); 
    return json.loads(m.group(0)) if m else None

def run_state(st):
    vid=st["video_id"]; p=os.path.join(FRAMES[vid],st["rep_frame"])
    if not os.path.exists(p): return None,"no frame"
    img=base64.b64encode(open(p,"rb").read()).decode()
    narr=transcript_window(vid,st["t_start"],st["t_end"])
    txt=(f"Screen-recording frame of a sports-betting back-office (IWCS/Citrix).\n"
         f"NARRATION during this screen (verbatim): \"{narr[:1200]}\"\n\n{SCHEMA}")
    r=requests.post(VL,json={"model":"qwen2.5-vl-7b","max_tokens":1100,"temperature":0,
      "messages":[{"role":"user","content":[
        {"type":"image_url","image_url":{"url":f"data:image/jpeg;base64,{img}"}},
        {"type":"text","text":txt}]}]},timeout=180)
    return extract_json(r.json()["choices"][0]["message"]["content"]),None

def main():
    q={"processed":{"$ne":True}}
    states=list(db.frame_states.find(q).sort([("video_id",1),("t_start",1)]))
    if LIMIT: states=states[:LIMIT]
    print(f"processing {len(states)} states (limit={LIMIT})",flush=True)
    nreq=0; t0=time.time()
    for i,st in enumerate(states):
        try:
            out,err=run_state(st)
            if err: print(f"  skip {st['_id']}: {err}",flush=True); continue
            reqs=(out.get("requirements",[]) if (out and out.get("screen",{}).get("relevant")) else [])
            db.frame_states.update_one({"_id":st["_id"]},
              {"$set":{"vl":out.get("screen") if out else None,"processed":True,"n_req":len(reqs)}})
            for j,rq in enumerate(reqs):
                rq.update({"_id":f"{st['_id']}_r{j}","video_id":st["video_id"],"state_id":st["_id"],
                  "source":{"video_id":st["video_id"],"t_start":st["t_start"],"t_end":st["t_end"]}})
                db.requirements.replace_one({"_id":rq["_id"]},rq,upsert=True); nreq+=1
            if i%15==0:
                print(f"  {i+1}/{len(states)} states, {nreq} reqs, {(time.time()-t0)/(i+1):.1f}s/state",flush=True)
        except Exception as e:
            print(f"  ERR {st['_id']}: {str(e)[:100]}",flush=True)
    print(f"DONE {len(states)} states -> {nreq} requirements in {time.time()-t0:.0f}s",flush=True)

if __name__=="__main__": main()
