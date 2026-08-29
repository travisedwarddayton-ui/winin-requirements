"""Map each clean requirement to the CURRENT winin LangGraph implementation:
covered | partial | missing, with the capability it maps to. Grounded in a
verified capability inventory (from code). Writes `coverage` collection."""
import json, re, requests
from pymongo import MongoClient
db=MongoClient("mongodb://localhost:27017").winin_requirements
VL="http://localhost:8001/v1/chat/completions"

INVENTORY="""CURRENT WININ IMPLEMENTATION (LangGraphs + IWCS subgraph), verified from code:
C1 email->deposit ingest (deposit-ingest-graph.ts): detect deposit emails, parse amount/customer, idempotency by Gmail messageId, verify customer, submit proposal.
C2 deposit execution graph (deposit-graph.ts): run_gate safety, acquire per-customer lock, citrix_connect, verify_customer (name/phone match), check_already_done (skip if already done manually), execute_deposit, balance_drift_check, audit pending->write->verify->complete.
C3 IWCS UI subgraph (deposit_subgraph.py): navigate Wallet->Adjust Balance, read balance, verify form, set transaction class/type, type amount/reason/external_ref, submit 'Adjust account', read confirmation + ledger ref, strict_zero_check. OCR/RPA read backend.
C4 idempotency/dedup (idempotency.ts): key by (source, transaction_ref)/messageId; audit unique index. NOTE: dedups by email/transaction id, NOT by amount+person+day.
C5 ledger/audit store (audit_store.ts): strict-zero contract, audit rows = non-repudiation ledger.
C6 reconciliation graph (reconcile-graph.ts): pull IWCS state vs local pending, match, write reconciliations.
C7 customer AML/status CAPTURE (iwcs-driver.ts): reads excludedAreas, suspension, failedClawbacks, account status. NOTE: captured, enforcement-gating unclear.
C8 role check (/role-check): verify operator role/nickname.
C9 voucher: /voucher route + notify voucherApplied (FTDM) only. NO dedicated voucher IWCS entry subgraph.
C10 notifications (notify.ts): customer email reply confirming deposit + voucher.
C11 reads: /customer-balance-history, /list-recent-deposits, /iwcs-customer-lookup.
NONE = not implemented anywhere."""

def classify(batch):
    lst="\n".join(f"{i}. [{b['type']}] {b['statement']}" for i,b in enumerate(batch))
    p=(INVENTORY+"\n\nFor each requirement below, decide coverage by the CURRENT implementation: "
       "\"covered\" (clearly implemented), \"partial\" (related capability exists but this specific "
       "requirement isn't fully met), or \"missing\" (no implementation). Map to the capability id "
       "(C1..C11 or NONE).\n"+lst+
       "\n\nReturn STRICT JSON array: [{\"i\":int,\"coverage\":\"covered|partial|missing\",\"cap\":\"C#|NONE\",\"note\":str}] for EVERY item.")
    r=requests.post(VL,json={"model":"qwen2.5-vl-7b","max_tokens":1800,"temperature":0,
      "messages":[{"role":"user","content":p}]},timeout=200)
    t=r.json()["choices"][0]["message"]["content"]; m=re.search(r'\[.*\]',t,re.S)
    return {d["i"]:d for d in json.loads(m.group(0))} if m else {}

reqs=list(db.requirements_clean.find())
db.coverage.drop(); out=[]
for k in range(0,len(reqs),15):
    batch=reqs[k:k+15]; v=classify(batch)
    for i,b in enumerate(batch):
        d=v.get(i,{"coverage":"partial","cap":"NONE","note":""})
        out.append({"_id":b["_id"],"statement":b["statement"],"type":b["type"],
          "coverage":d.get("coverage"),"cap":d.get("cap"),"note":d.get("note",""),
          "n_sources":b.get("n_sources",1)})
    print(f"  {min(k+15,len(reqs))}/{len(reqs)}",flush=True)
if out: db.coverage.insert_many(out)
from collections import Counter
cov=Counter(o["coverage"] for o in out)
print(json.dumps({"total":len(out),"coverage":dict(cov),
  "by_cap":dict(Counter(o["cap"] for o in out))},indent=2))
