"""Reconstruct the ordered WININ operator process steps from the screen+narration
timeline (grounded in frame VL reads + transcript). Writes steps.csv + Mongo `steps`."""
import json, re, csv, requests
from pymongo import MongoClient
db=MongoClient("mongodb://localhost:27017").winin_requirements
VL="http://localhost:8001/v1/chat/completions"

def timeline(vid):
    states=[s for s in db.frame_states.find({"video_id":vid,"vl.relevant":True}).sort("t_start",1)]
    rows=[]; cur=None
    for s in states:
        vl=s.get("vl") or {}
        key=((vl.get("system") or "")+"|"+(vl.get("page") or "")).strip()
        if cur and key==cur["key"]:
            cur["t_end"]=s["t_end"]
        else:
            if cur: rows.append(cur)
            cur={"key":key,"t_start":s["t_start"],"t_end":s["t_end"],
                 "system":vl.get("system"),"page":vl.get("page"),
                 "buttons":vl.get("buttons"),"fields":vl.get("fields")}
    if cur: rows.append(cur)
    for r in rows:
        segs=db.transcript_segments.find({"video_id":vid,"start":{"$lt":r["t_end"]+2},"end":{"$gt":r["t_start"]-2}}).sort("start",1)
        r["narration"]=" ".join(x["text"] for x in segs)
    return rows

def steps_from(vid,rows):
    out=[]
    for k in range(0,len(rows),6):
        ch=rows[k:k+6]
        dig="\n".join(f'[{r["t_start"]:.0f}s] SCREEN={r.get("system")} / {r.get("page")}; '
              f'BUTTONS={r.get("buttons")}; NARRATION="{(r.get("narration") or "")[:280]}"' for r in ch)
        p=("You are documenting the WININ/IWCS deposit workflow as concrete OPERATOR STEPS for RPA. "
           "From the screen+narration timeline below, output the ordered steps (one discrete action each). "
           "Only steps evidenced by the screen or narration — do NOT invent, and SKIP pure chit-chat/"
           "phone-call/logistics.\n"+dig+
           '\n\nReturn STRICT JSON array: [{"phase":str,"system":str,"screen":str,"action":str,'
           '"ui_target":str,"input_data":str,"business_rule":str,"t":number,"evidence_quote":str}]')
        try:
            r=requests.post(VL,json={"model":"qwen2.5-vl-7b","max_tokens":1600,"temperature":0,
              "messages":[{"role":"user","content":p}]},timeout=200)
            t=r.json()["choices"][0]["message"]["content"]; m=re.search(r'\[.*\]',t,re.S)
            for s in (json.loads(m.group(0)) if m else []):
                s["video_id"]=vid; out.append(s)
        except Exception as e:
            print("  chunk err:",str(e)[:80])
        print(f"  {vid}: {min(k+6,len(rows))}/{len(rows)} rows, {len(out)} steps",flush=True)
    return out

allsteps=[]
for vid in ["2026-06-16-1217","2026-07-04-1256"]:
    rows=timeline(vid); print(f"{vid}: {len(rows)} screen-segments",flush=True)
    allsteps+=steps_from(vid,rows)

# order + write
allsteps.sort(key=lambda s:(s["video_id"],s.get("t",0)))
for i,s in enumerate(allsteps): s["step"]=i+1
db.steps.drop(); 
if allsteps: db.steps.insert_many([dict(s) for s in allsteps])
cols=["step","video_id","t","phase","system","screen","action","ui_target","input_data","business_rule","evidence_quote"]
with open("steps.csv","w",newline="") as f:
    w=csv.DictWriter(f,fieldnames=cols,extrasaction="ignore"); w.writeheader()
    for s in allsteps: w.writerow(s)
print(f"\nDONE {len(allsteps)} steps -> steps.csv")
