import glob, json, os, sys
from PIL import Image
import pytesseract
frames_dir, out, video_id, fps = sys.argv[1], sys.argv[2], sys.argv[3], float(sys.argv[4])
def dhash(im, n=8):
    im=im.convert("L").resize((n+1,n),Image.LANCZOS); px=list(im.getdata()); bits=0
    for r in range(n):
        row=px[r*(n+1):(r+1)*(n+1)]
        for c in range(n): bits=(bits<<1)|(1 if row[c]<row[c+1] else 0)
    return bits
ham=lambda a,b: bin(a^b).count("1")
def t_of(p):
    idx=int(os.path.basename(p).split("_")[1].split(".")[0]); return round((idx-1)/fps,2)
frames=sorted(glob.glob(frames_dir+"/*.jpg")); THRESH=5
states=[]; cur=None
for p in frames:
    h=dhash(Image.open(p)); t=t_of(p)
    if cur and ham(cur["_h"],h)<=THRESH:
        cur["t_end"]=t; cur["n_frames"]+=1
    else:
        if cur: states.append(cur)
        cur={"t_start":t,"t_end":t,"n_frames":1,"rep_frame":os.path.basename(p),"_h":h,"_path":p}
if cur: states.append(cur)
print(f"{len(frames)} frames -> {len(states)} distinct states; OCR-ing representatives...", flush=True)
with open(out,"w") as fh:
    for i,s in enumerate(states):
        im=Image.open(s["_path"]).convert("L"); im=im.resize((im.width*2,im.height*2),Image.LANCZOS)
        txt=" ".join(pytesseract.image_to_string(im).split())
        fh.write(json.dumps({"video_id":video_id,"state_id":f"{video_id}_s{i:04d}",
          "t_start":s["t_start"],"t_end":s["t_end"],"dur":round(s["t_end"]-s["t_start"]+1/fps,2),
          "n_frames":s["n_frames"],"rep_frame":s["rep_frame"],"text":txt,"char_len":len(txt)})+"\n")
        fh.flush()
        if i%50==0: print(f"  {i}/{len(states)}",flush=True)
print(f"DONE {len(states)} states -> {out}",flush=True)
