import json, sys
from pymongo import MongoClient, ASCENDING, TEXT
states_p, seg_p, vid = sys.argv[1], sys.argv[2], sys.argv[3]
db=MongoClient("mongodb://localhost:27017").winin_requirements
states=[json.loads(l) for l in open(states_p)]
segs=[json.loads(l) for l in open(seg_p)]
for s in states: s["_id"]=s["state_id"]
for i,g in enumerate(segs): g["video_id"]=vid; g["_id"]=f"{vid}_seg{i:04d}"
db.frame_states.delete_many({"video_id":vid}); db.transcript_segments.delete_many({"video_id":vid})
if states: db.frame_states.insert_many(states)
if segs: db.transcript_segments.insert_many(segs)
db.frame_states.create_index([("video_id",ASCENDING),("t_start",ASCENDING)])
db.transcript_segments.create_index([("video_id",ASCENDING),("start",ASCENDING)])
print(json.dumps({"video_id":vid,"states":len(states),"segments":len(segs),
  "all_videos":db.frame_states.distinct("video_id"),
  "total_states":db.frame_states.count_documents({}),
  "total_segments":db.transcript_segments.count_documents({})}))
