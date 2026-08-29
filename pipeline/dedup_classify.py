"""Clean the raw requirements: (1) dedup near-identical statements, aggregating
provenance; (2) LLM-judge each unique requirement SYSTEM vs LOGISTICS (grounded,
not keyword rules). Writes requirements_clean (kept) + requirements_rejected
(logistics/noise, retained for audit). Non-destructive: raw `requirements` kept."""
import json, re, difflib, requests
from pymongo import MongoClient
db=MongoClient("mongodb://localhost:27017").winin_requirements
VL="http://localhost:8001/v1/chat/completions"
def norm(s): return re.sub(r'[^a-z0-9 ]','',(s or '').lower()).strip()

raw=list(db.requirements.find())
# ---- 1) dedup: bucket by normalized statement, merge ratio>=0.9 ----
uniq=[]   # each: {statement,type,actor,rationale,acceptance_criteria,sources[]}
for r in raw:
    n=norm(r["statement"]); hit=None
    for u in uniq:
        if difflib.SequenceMatcher(None,u["_n"],n).ratio()>=0.9:
            hit=u; break
    src={"video_id":r["source"]["video_id"],"t_start":r["source"]["t_start"],
         "evidence_quote":r.get("evidence_quote","")}
    if hit:
        hit["sources"].append(src)
        if len(r["statement"])>len(hit["statement"]): hit["statement"]=r["statement"]
    else:
        uniq.append({"_n":n,"statement":r["statement"],"type":r["type"],"actor":r.get("actor"),
          "rationale":r.get("rationale"),"acceptance_criteria":r.get("acceptance_criteria"),
          "evidence_screen":r.get("evidence_screen"),"sources":[src]})
print(f"{len(raw)} raw -> {len(uniq)} unique after dedup", flush=True)

# ---- 2) LLM relevance judge (batched) ----
def judge(batch):
    lst="\n".join(f"{i}. {b['statement']}" for i,b in enumerate(batch))
    p=("Classify each item as requirement of the WININ/IWCS betting back-office SOFTWARE "
       "(screens, fields, wallet, deposits, vouchers, balances, operators, AML, terminals) = SYSTEM, "
       "OR about the demo/call/meeting/screen-sharing/login logistics/greetings = LOGISTICS.\n"
       f"{lst}\n\nReturn STRICT JSON array of {{\"i\":int,\"c\":\"SYSTEM|LOGISTICS\"}} for every item.")
    r=requests.post(VL,json={"model":"qwen2.5-vl-7b","max_tokens":1500,"temperature":0,
      "messages":[{"role":"user","content":p}]},timeout=180)
    t=r.json()["choices"][0]["message"]["content"]; m=re.search(r'\[.*\]',t,re.S)
    return {d["i"]:d["c"] for d in json.loads(m.group(0))} if m else {}

kept=[]; rej=[]
for k in range(0,len(uniq),25):
    batch=uniq[k:k+25]; verdict=judge(batch)
    for i,b in enumerate(batch):
        b.pop("_n",None)
        (kept if verdict.get(i,"SYSTEM")=="SYSTEM" else rej).append(b)
    print(f"  judged {min(k+25,len(uniq))}/{len(uniq)}  kept={len(kept)} rej={len(rej)}",flush=True)

db.requirements_clean.drop(); db.requirements_rejected.drop()
for i,b in enumerate(kept): b["_id"]=f"req_{i:04d}"; b["n_sources"]=len(b["sources"])
for i,b in enumerate(rej): b["_id"]=f"rej_{i:04d}"
if kept: db.requirements_clean.insert_many(kept)
if rej: db.requirements_rejected.insert_many(rej)
print(json.dumps({"raw":len(raw),"unique":len(uniq),"clean":len(kept),"rejected":len(rej),
  "clean_by_type":{t:db.requirements_clean.count_documents({"type":t}) for t in db.requirements_clean.distinct("type")}},indent=2))
