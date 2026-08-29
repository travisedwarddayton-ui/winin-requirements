"""Evidence-grounded validation (keyword output, robust). Best system frame +
narration per requirement; verdict = one of SCREEN/NARRATION/MISSTATED/UNSUPPORTED."""
import base64, os, re, requests, time, sys
from pymongo import MongoClient
db=MongoClient("mongodb://localhost:27017").winin_requirements
VL="http://localhost:8001/v1/chat/completions"
FR={"2026-06-16-1217":"data/frames","2026-07-04-1256":"data/videos/2026-07-04-1256/frames"}
LIMIT=int(sys.argv[1]) if len(sys.argv)>1 else 0
KW=re.compile(r'\b(SCREEN|NARRATION|MISSTATED|UNSUPPORTED)\b')

def best_evidence(r):
    best=None; quotes=[]
    for s in r["sources"]:
        st=db.frame_states.find_one({"video_id":s["video_id"],"t_start":s["t_start"]})
        if s.get("evidence_quote"): quotes.append(s["evidence_quote"])
        if not st: continue
        vl=st.get("vl") or {}; score=(2 if vl.get("relevant") else 0)+st.get("char_len",0)/500.0
        if best is None or score>best[0]: best=(score,st,s)
    return best,quotes

def run(r):
    best,quotes=best_evidence(r)
    if not best: return None
    _,st,s=best; vid=s["video_id"]
    win=" ".join(x["text"] for x in db.transcript_segments.find({"video_id":vid,"start":{"$lt":st["t_end"]+4},"end":{"$gt":st["t_start"]-4}}).sort("start",1))
    narration=(" | ".join(dict.fromkeys(quotes))+" || "+win)[:800]
    p=os.path.join(FR[vid],st["rep_frame"]); img=base64.b64encode(open(p,"rb").read()).decode() if os.path.exists(p) else None
    prompt=(f'REQUIREMENT (extracted from a Winin/IWCS deposit walkthrough):\n"{r["statement"]}"\n\n'
        f'OPERATOR NARRATION at this moment:\n"{narration}"\n\n'
        'Is this requirement genuinely supported by the screenshot OR the narration? '
        '(A spoken business rule counts as valid even if the screen is a webcam/desktop.)\n'
        'Reply with EXACTLY ONE WORD from: SCREEN (shown on screen), NARRATION (stated by operator), '
        'MISSTATED (partly true but wrong/imprecise), UNSUPPORTED (neither — a hallucination). '
        'Then " - " and a <=8 word reason.')
    content=[{"type":"text","text":prompt}]
    if img: content.insert(0,{"type":"image_url","image_url":{"url":f"data:image/jpeg;base64,{img}"}})
    rr=requests.post(VL,json={"model":"qwen2.5-vl-7b","max_tokens":60,"temperature":0,
      "messages":[{"role":"user","content":content}]},timeout=120)
    t=rr.json()["choices"][0]["message"]["content"]; m=KW.search(t.upper())
    return (m.group(1).lower() if m else "error"), t.strip()[:120], st

reqs=list(db.requirements_clean.find())
if LIMIT: reqs=reqs[:LIMIT]
db.requirements_validated.drop(); t0=time.time()
from collections import Counter
c=Counter()
for i,r in enumerate(reqs):
    try:
        res=run(r)
        if not res: c["error"]+=1; continue
        v,raw,st=res; c[v]+=1
        db.requirements_validated.insert_one({"_id":r["_id"],"statement":r["statement"],"type":r["type"],
          "n_sources":r.get("n_sources",1),"verdict":v,"raw":raw,
          "src":{"video_id":st["video_id"],"t":st["t_start"],"frame":st["rep_frame"],"vl_relevant":(st.get("vl") or {}).get("relevant")}})
    except Exception as e: c["error"]+=1
    if i%25==0: print(f"  {i+1}/{len(reqs)} {dict(c)}",flush=True)
print(f"DONE {len(reqs)} in {time.time()-t0:.0f}s -> {dict(c)}  VALID={c['screen']+c['narration']}",flush=True)
