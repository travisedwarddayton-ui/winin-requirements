"""Parallel OCR over all extracted frames → JSONL {frame, t, text}.
Tesseract (grayscale+2x upscale) — captures short-lived on-screen detail that
sparse keyframes would miss. Resumable: skips frames already in the output."""
import glob, json, os, sys
from concurrent.futures import ProcessPoolExecutor, as_completed
import pytesseract
from PIL import Image

FRAMES_DIR, OUT, FPS = sys.argv[1], sys.argv[2], float(sys.argv[3]) if len(sys.argv)>3 else 2.0

def ocr_one(path):
    idx = int(os.path.basename(path).split("_")[1].split(".")[0])
    t = round((idx-1)/FPS, 2)
    try:
        im = Image.open(path).convert("L")
        im = im.resize((im.width*2, im.height*2), Image.LANCZOS)
        txt = pytesseract.image_to_string(im)
        txt = " ".join(txt.split())
    except Exception as e:
        txt = ""
    return {"frame": os.path.basename(path), "idx": idx, "t": t, "text": txt}

def main():
    done=set()
    if os.path.exists(OUT):
        for l in open(OUT):
            try: done.add(json.loads(l)["frame"])
            except: pass
    frames=[p for p in sorted(glob.glob(FRAMES_DIR+"/*.jpg")) if os.path.basename(p) not in done]
    print(f"{len(frames)} frames to OCR ({len(done)} already done)", flush=True)
    n=0
    with open(OUT,"a") as fh, ProcessPoolExecutor(max_workers=10) as ex:
        for r in as_completed([ex.submit(ocr_one,p) for p in frames]):
            fh.write(json.dumps(r.result())+"\n"); fh.flush(); n+=1
            if n%200==0: print(f"  {n}/{len(frames)} OCR'd", flush=True)
    print(f"DONE {n} frames -> {OUT}", flush=True)

if __name__=="__main__": main()
