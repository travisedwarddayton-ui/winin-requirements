"""Clean raw steps -> tight ordered CSV: dedup consecutive same-action, normalise
phase to a canonical taxonomy, drop logistics, add coverage (implemented node / GAP)."""
import csv, re, difflib
from pymongo import MongoClient
db=MongoClient("mongodb://localhost:27017").winin_requirements
raw=list(db.steps.find().sort([("video_id",1),("t",1)]))

def norm(s): return re.sub(r'[^a-z0-9 ]','',(s or '').lower()).strip()

LOGISTICS=re.compile(r'share screen|call you back|on a call|bakery|kids|victoria|log out|disconnect from current|home button|zoom|set as default|antiquity|acknowledge system|monitor bot|track processing',re.I)
def canon_phase(s):
    blob=norm(f"{s.get('phase')} {s.get('screen')} {s.get('action')} {s.get('ui_target')}")
    for pat,ph in [
      (r'vpn|forticlient|gateway|credential',"1-CONNECT_VPN"),
      (r'citrix|storefront|workspace|ica|tile|dispatch',"2-CITRIX"),
      (r'iwcs.*login|integrated wallet.*login|sign in|username|password',"3-IWCS_LOGIN"),
      (r'search|phone|email|customer.*(search|lookup)',"4-CUSTOMER_LOOKUP"),
      (r'verify|customer details|identity|profile|aml|exclu|suspen',"5-VERIFY"),
      (r'wallet|adjust balance|adjust account|amount|reason|transaction|top.?up|deposit',"6-DEPOSIT"),
      (r'voucher|ftdm|add new|manage voucher|bonus',"7-VOUCHER"),
      (r'confirm|ledger|journal|receipt|balance after|posted',"8-CONFIRM"),
      (r'reply|notify|email.*customer|whatsapp',"9-NOTIFY"),
      (r'reconcil|match',"10-RECONCILE"),
    ]:
        if re.search(pat,blob): return ph
    return "0-OTHER"

def coverage(ph,s):
    blob=norm(f"{s.get('action')} {s.get('ui_target')} {s.get('business_rule')}")
    if ph=="7-VOUCHER": return "GAP: no voucher-entry RPA subgraph"
    if re.search(r'twice|same day|duplicate|already|gaming platform|time difference|roll ?back|double post|deposit frequency|no deposit|made a deposit|check if the person',blob): return "GAP: dup-deposit pre-check"
    if ph=="5-VERIFY" and re.search(r'aml|exclu|suspen',blob): return "GAP: AML enforcement gate"
    return {"1-CONNECT_VPN":"covered: citrix_connect / VPN gateway",
      "2-CITRIX":"covered: iwcs-full-login / storefront_login",
      "3-IWCS_LOGIN":"covered: iwcs-full-login (vision->OCR)",
      "4-CUSTOMER_LOOKUP":"covered: verify_customer / iwcs-customer-lookup",
      "5-VERIFY":"covered: verify_customer",
      "6-DEPOSIT":"covered: deposit_subgraph (adjust-balance)",
      "8-CONFIRM":"covered: read_confirmation + strict_zero_check",
      "9-NOTIFY":"covered: notify.ts",
      "10-RECONCILE":"covered: reconcile-graph",
    }.get(ph,"review")

clean=[]; cur=None
for s in raw:
    if LOGISTICS.search(f"{s.get('action','')} {s.get('evidence_quote','')}"): continue
    a=norm(s.get("action")); ph=canon_phase(s)
    if cur and cur["video_id"]==s["video_id"] and (
        difflib.SequenceMatcher(None,cur["_a"],a).ratio()>=0.8 or
        (norm(cur.get("ui_target"))==norm(s.get("ui_target")) and norm(s.get("ui_target")))):
        cur["t_end"]=s.get("t"); 
        continue
    if cur: clean.append(cur)
    cur={"video_id":s["video_id"],"t_start":s.get("t"),"t_end":s.get("t"),"phase":ph,
         "system":s.get("system"),"screen":s.get("screen"),"action":s.get("action"),
         "ui_target":s.get("ui_target"),"input_data":s.get("input_data"),
         "business_rule":s.get("business_rule"),"evidence_quote":s.get("evidence_quote"),"_a":a}
if cur: clean.append(cur)
clean.sort(key=lambda s:(s["video_id"],s["t_start"]))
for i,s in enumerate(clean):
    s["step"]=i+1; s["coverage"]=coverage(s["phase"],s); s.pop("_a",None)

db.steps_clean.drop(); db.steps_clean.insert_many([dict(s) for s in clean])
cols=["step","video_id","t_start","t_end","phase","system","action","ui_target","input_data","business_rule","coverage","evidence_quote"]
with open("steps.csv","w",newline="") as f:
    w=csv.DictWriter(f,fieldnames=cols,extrasaction="ignore"); w.writeheader()
    for s in clean: w.writerow(s)
print(f"cleaned: {len(raw)} raw -> {len(clean)} steps")
from collections import Counter
for ph,n in sorted(Counter(s["phase"] for s in clean).items()): print(f"  {ph}: {n}")
print("GAP steps:", sum(1 for s in clean if s["coverage"].startswith("GAP")))
