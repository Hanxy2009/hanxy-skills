# -*- coding: utf-8 -*-
"""批量转写完整听力音频 -> transcripts/{nn}.json
用法: python transcribe_all.py   (可重复运行, 已有转写结果的自动跳过)
"""
import json, os, sys, time

WORK = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(WORK)
AUDIO = os.path.join(ROOT, "audio")
OUT = os.path.join(ROOT, "transcripts")
os.makedirs(OUT, exist_ok=True)
sys.path.insert(0, "<work-drive>:/AI/files/whisper-libs")

MODEL_ROOT = "<work-drive>:/AI/files/whisper-models"

def main():
    from faster_whisper import WhisperModel
    files = sorted(f for f in os.listdir(AUDIO) if f.endswith("_full.mp3"))
    todo = [f for f in files if not os.path.exists(os.path.join(OUT, f[:2] + ".json"))]
    print(f"total={len(files)} todo={len(todo)}", flush=True)
    if not todo:
        print("DONE nothing-to-do", flush=True)
        return
    t0 = time.time()
    model = WhisperModel("small", download_root=MODEL_ROOT, device="cuda", compute_type="float16")
    print(f"model loaded in {time.time()-t0:.1f}s", flush=True)
    for f in todo:
        nn = f[:2]
        path = os.path.join(AUDIO, f)
        t1 = time.time()
        try:
            segments_iter, info = model.transcribe(
                path, language="en", beam_size=1,
                vad_filter=True, vad_parameters={"min_silence_duration_ms": 500},
            )
            segs = [{"start": round(s.start, 2), "end": round(s.end, 2), "text": s.text.strip()} for s in segments_iter]
            with open(os.path.join(OUT, nn + ".json"), "w", encoding="utf-8") as fp:
                json.dump({"file": f, "title": None, "duration": round(info.duration, 1),
                           "language": info.language, "segments": segs}, fp, ensure_ascii=False, indent=1)
            dt = time.time() - t1
            print(f"[{nn}] {len(segs)} segs, {info.duration:.0f}s audio in {dt:.0f}s ({info.duration/max(dt,0.1):.1f}x)", flush=True)
        except Exception as e:
            print(f"[{nn}] FAIL {e}", flush=True)
    print("DONE all", flush=True)

if __name__ == "__main__":
    main()
