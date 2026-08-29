"""Evidence-grounded validation, FIXED: pick each requirement's BEST evidence
(most-relevant system frame among its sources) AND its narration, then judge
support by SCREEN or NARRATION (spoken business rules count). Writes requirements_validated."""
import base64, json, os, re, requests, time
from pymongo import MongoClient
db=MongoClient("mongodb://localhost:27017").winin_requirements
VL="http://localhost:8001/v1/chat/completions"
FR={"2026-06-16-1217":"data/frames","2026-07-04-1256":"data/videos/2026-07-04-1256/frames"}
def jj(t):
    t=t.replace('```json','').replace('```','')
    m=re.search(r'\{.*\}',t,re.S)
    if not m: return None
    try: return json.loads(m.group(0))
    except Exception:
        for f in ['verdict','corrected','note']:
            pass
        mm=re.search(r'"verdict"\s*:\s*"(screen|narration|misstated|unsupported)"',t)
        return {"verdict":mm.group(1)} if mm else None

reqs=list(db.requirements_clean.find())
db.requirements_validated.drop()
t0=time.time(); c={"screen":0,"narration":0,"unsupported":0,"misstated":0,"error":0}
for i,r in enumerate(reqs):
    best=None; quotes=[]
    for s in r["sources"]:
        st=db.frame_states.find_one({"video_id":s["video_id"],"t_start":s["t_start"]})
        if s.get("evidence_quote"): quotes.append(s["evidence_quote"])
        if not st: continue
        vl=st.get("vl") or {}
        score=(2 if vl.get("relevant") else 0)+st.get("char_len",0)/500.0
        if best is None or score>best[0]: best=(score,st,s)
    if not best: c["error"]+=1; continue
    _,st,s=best; vid=s["video_id"]
    # narration = union of quotes + transcript window at best frame
    win=" ".join(x["text"] for x in db.transcript_segments.find(
        {"video_id":vid,"start":{"$lt":st["t_end"]+4},"end":{"$gt":st["t_start"]-4}}).sort("start",1))
    narration=(" | ".join(dict.fromkeys(quotes))+" || "+win)[:800]
    p=os.path.join(FR[vid],st["rep_frame"])
    img=base64.b64encode(open(p,"rb").read()).decode() if os.path.exists(p) else None
    prompt=(f'Requirement extracted from a Winin/IWCS deposit walkthrough:\n"{r["statement"]}"\n\n'
        f'NARRATION (what the operator says): "{narration}"\n\n'
        'The requirement is VALID if it is supported by EITHER the screenshot OR the narration '
        '(a spoken business rule counts even if the screen is a webcam/desktop). Judge:\n'
        '- "screen": clearly shown on the screenshot\n- "narration": stated/implied by the operator\n'
        '- "misstated": partly true but wrong/imprecise (give corrected)\n- "unsupported": neither shows it (hallucination)\n'
        'Return STRICT JSON: {"verdict":"screen|narration|misstated|unsupported","corrected":"<if misstated>","note":"<=8 words"}. Keep corrected under 20 words, note under 8 words.')
    content=[{"type":"text","text":prompt}]
    if img: content.insert(0,{"type":"image_url","image_url":{"url":f"data:image/jpeg;base64,{img}"}})
    try:
        rr=requests.post(VL,json={"model":"qwen2.5-vl-7b","max_tokens":512,"temperature":0,
          "messages":[{"role":"user","content":content}]},timeout=120)
        o=jj(rr.json()["choices"][0]["message"]["content"]) or {}
        v=o.get("verdict","error"); c[v if v in c else "error"]+=1
        db.requirements_validated.insert_one({"_id":r["_id"],"statement":r["statement"],"type":r["type"],
          "n_sources":r.get("n_sources",1),"verdict":v,"corrected":o.get("corrected",""),
          "note":o.get("note",""),"evidence":"screen" if v=="screen" else ("narration" if v=="narration" else v),
          "src":{"video_id":vid,"t":st["t_start"],"frame":st["rep_frame"],"vl_relevant":(st.get("vl") or {}).get("relevant")}})
    except Exception: c["error"]+=1
    if i%25==0: print(f"  {i+1}/{len(reqs)} {c}",flush=True)
valid=c["screen"]+c["narration"]
print(f"DONE {len(reqs)} in {time.time()-t0:.0f}s -> {c}  | VALID(screen+narration)={valid}",flush=True)
