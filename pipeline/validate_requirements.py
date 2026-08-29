"""Evidence-grounded validation: for each clean requirement, load its ACTUAL
source frame + narration and have the VL model judge SUPPORTED / MISSTATED /
UNSUPPORTED against that evidence. Catches hallucinations + misstatements.
Writes requirements_validated."""
import base64, json, os, re, requests, time
from pymongo import MongoClient
db=MongoClient("mongodb://localhost:27017").winin_requirements
VL="http://localhost:8001/v1/chat/completions"
FR={"2026-06-16-1217":"data/frames","2026-07-04-1256":"data/videos/2026-07-04-1256/frames"}

def narr(vid,a,b):
    return " ".join(s["text"] for s in db.transcript_segments.find(
      {"video_id":vid,"start":{"$lt":b+3},"end":{"$gt":a-3}}).sort("start",1))

def jj(t):
    m=re.search(r'\{.*\}',t,re.S); 
    try: return json.loads(m.group(0)) if m else None
    except: return None

reqs=list(db.requirements_clean.find())
db.requirements_validated.drop()
t0=time.time(); counts={"supported":0,"misstated":0,"unsupported":0,"error":0}
for i,r in enumerate(reqs):
    src=r["sources"][0]; vid=src["video_id"]; t=src["t_start"]
    st=db.frame_states.find_one({"video_id":vid,"t_start":t})
    rep=st["rep_frame"] if st else None
    p=os.path.join(FR[vid],rep) if rep else None
    if not p or not os.path.exists(p):
        counts["error"]+=1; continue
    img=base64.b64encode(open(p,"rb").read()).decode()
    prompt=(f'Requirement extracted from a Winin/IWCS deposit walkthrough:\n"{r["statement"]}"\n\n'
        f'NARRATION at this moment: "{narr(vid,t,st["t_end"])[:600]}"\n\n'
        'Look at THIS screenshot and the narration. Is the requirement genuinely supported by this '
        'evidence? Judge strictly.\n'
        'Return STRICT JSON: {"verdict":"supported|misstated|unsupported",'
        '"screen_is_system":true|false,"corrected":"<grounded restatement if misstated, else \'\'>",'
        '"note":"<why, <=15 words>"}')
    try:
        rr=requests.post(VL,json={"model":"qwen2.5-vl-7b","max_tokens":400,"temperature":0,
          "messages":[{"role":"user","content":[
            {"type":"image_url","image_url":{"url":f"data:image/jpeg;base64,{img}"}},
            {"type":"text","text":prompt}]}]},timeout=120)
        o=jj(rr.json()["choices"][0]["message"]["content"]) or {}
        v=o.get("verdict","error"); counts[v if v in counts else "error"]+=1
        db.requirements_validated.insert_one({"_id":r["_id"],"statement":r["statement"],
          "type":r["type"],"n_sources":r.get("n_sources",1),"verdict":v,
          "screen_is_system":o.get("screen_is_system"),"corrected":o.get("corrected",""),
          "note":o.get("note",""),"src":{"video_id":vid,"t":t,"frame":rep}})
    except Exception as e:
        counts["error"]+=1
    if i%20==0: print(f"  {i+1}/{len(reqs)}  {counts}  {(time.time()-t0)/(i+1):.1f}s/req",flush=True)
print(f"DONE {len(reqs)} in {time.time()-t0:.0f}s -> {counts}",flush=True)
