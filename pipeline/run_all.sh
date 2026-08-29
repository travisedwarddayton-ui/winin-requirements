#!/bin/bash
set -e; cd "/mnt/projects/dev/winin-requirements"
VID2=2026-07-04-1256; VID1=2026-06-16-1217
mkdir -p data/videos/$VID2/frames

echo "[$(date +%T)] video-2 transcription on GPU (bg)"
/mnt/projects/dev/whisper-env/bin/python pipeline/transcribe_segments.py "/home/deathstar/Downloads/WhatsApp Video 2026-07-04 at 12.56.29.mp4" data/videos/$VID2/segments.jsonl > data/videos/$VID2/transcribe.log 2>&1 &
TPID=$!

echo "[$(date +%T)] extract video-2 frames @2fps"
ffmpeg -v error -i "/home/deathstar/Downloads/WhatsApp Video 2026-07-04 at 12.56.29.mp4" -vf fps=2 -q:v 4 "data/videos/$VID2/frames/f_%05d.jpg" -y
echo "  video-2 frames: $(ls data/videos/$VID2/frames/*.jpg | wc -l)"

echo "[$(date +%T)] video-1 dedup+OCR states"
/tmp/claude-1000/-home-deathstar/2dc5a91c-2198-420f-a23d-32274a1c835e/scratchpad/winin-venv/bin/python pipeline/frames_to_states.py data/frames data/states_$VID1.jsonl $VID1 2
echo "[$(date +%T)] load video-1"
/tmp/claude-1000/-home-deathstar/2dc5a91c-2198-420f-a23d-32274a1c835e/scratchpad/winin-venv/bin/python pipeline/load_video.py data/states_$VID1.jsonl data/transcript/segments.jsonl $VID1

echo "[$(date +%T)] video-2 dedup+OCR states"
/tmp/claude-1000/-home-deathstar/2dc5a91c-2198-420f-a23d-32274a1c835e/scratchpad/winin-venv/bin/python pipeline/frames_to_states.py data/videos/$VID2/frames data/videos/$VID2/states.jsonl $VID2 2

echo "[$(date +%T)] wait for video-2 transcription"; wait $TPID
echo "[$(date +%T)] load video-2"
/tmp/claude-1000/-home-deathstar/2dc5a91c-2198-420f-a23d-32274a1c835e/scratchpad/winin-venv/bin/python pipeline/load_video.py data/videos/$VID2/states.jsonl data/videos/$VID2/segments.jsonl $VID2
echo "[$(date +%T)] ALL DONE"
