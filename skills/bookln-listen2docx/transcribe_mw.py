# -*- coding: utf-8 -*-
"""分段音频批量转写 + M/W 说话人分离 -> transcripts_mw/{nn}.json
说话人判定：每条子语句提取中位基频(F0)，文件内 1-D 2-means 聚类，
低频簇=M(man) 高频簇=W(woman)；单说话人文件用绝对阈值(165Hz)兜底。
可重复运行：已存在 transcripts_mw/{nn}.json 的跳过。
"""
import json, os, re, sys, time
import numpy as np

WORK = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(WORK)
AUDIO = os.path.join(ROOT, "audio")
OUT = os.path.join(ROOT, "transcripts_mw")
os.makedirs(OUT, exist_ok=True)
sys.path.insert(0, "<work-drive>:/AI/files/whisper-libs")

SR = 16000
FMIN, FMAX = 65.0, 300.0
SPLIT_GAP = 0.5        # 词间停顿>0.5s 视为潜在换人点
ABS_M_BORDER = 165.0   # 单说话人时的绝对男女分界
MIN_SEP_RATIO = 1.18   # 两簇中位F0比值低于此=同一人

def decode_resampled(path, sr=SR):
    import av
    container = av.open(path)
    resampler = av.AudioResampler(format="s16", layout="mono", rate=sr)
    chunks = []
    for frame in container.decode(audio=0):
        for rf in resampler.resample(frame):
            a = rf.to_ndarray().astype(np.float32).ravel()
            chunks.append(a)
    container.close()
    if not chunks:
        return np.zeros(0, dtype=np.float32)
    pcm = np.concatenate(chunks) / 32768.0
    return pcm

def median_f0(pcm, sr=SR):
    if len(pcm) < int(sr * 0.25):
        return None
    import librosa
    try:
        f0 = librosa.yin(y=pcm.astype(np.float64), fmin=FMIN, fmax=FMAX, sr=sr,
                         frame_length=1024, hop_length=256)
        f0 = f0[np.isfinite(f0) & (f0 >= FMIN) & (f0 <= FMAX)]
        if len(f0) < 3:
            return None
        return float(np.median(f0))
    except Exception:
        return None

def cluster2(vals):
    """返回 1-D 2-means 的两个簇心（升序）与各值归属"""
    v = np.asarray(vals, dtype=np.float64)
    if len(v) < 2:
        return v.tolist(), np.zeros(len(v), dtype=int)
    lo, hi = np.percentile(v, 25), np.percentile(v, 75)
    c1, c2 = lo, hi
    for _ in range(30):
        d1, d2 = np.abs(v - c1), np.abs(v - c2)
        assign = (d2 < d1).astype(int)
        if assign.sum() in (0, len(v)):
            break
        n1, n2 = c1, c2
        if (assign == 0).any(): n1 = v[assign == 0].mean()
        if (assign == 1).any(): n2 = v[assign == 1].mean()
        if abs(n1 - c1) < 1e-6 and abs(n2 - c2) < 1e-6:
            c1, c2 = n1, n2
            break
        c1, c2 = n1, n2
    c = sorted([c1, c2])
    d1, d2 = np.abs(v - c[0]), np.abs(v - c[1])
    assign = (d2 < d1).astype(int)
    return c, assign

def main():
    from faster_whisper import WhisperModel
    files = sorted(f for f in os.listdir(AUDIO) if f.endswith(".mp3") and "_Text" in f)
    by_nn = {}
    for f in files:
        nn = f[:2]
        by_nn.setdefault(nn, []).append(f)
    todo = {nn: fs for nn, fs in by_nn.items()
            if not os.path.exists(os.path.join(OUT, nn + ".json"))}
    print(f"trainings={len(by_nn)} todo={len(todo)}", flush=True)
    if not todo:
        print("DONE nothing", flush=True)
        return
    t0 = time.time()
    model = WhisperModel("small", download_root="<work-drive>:/AI/files/whisper-models",
                         device="cuda", compute_type="float16")
    print(f"model loaded {time.time()-t0:.1f}s", flush=True)
    for nn in sorted(todo.keys(), key=int):
        t1 = time.time()
        texts_out = []
        for f in sorted(todo[nn]):
            m = re.search(r"_Text(\d+)\.mp3$", f)
            if not m:
                continue
            text_no = int(m.group(1))
            path = os.path.join(AUDIO, f)
            try:
                segments_iter, info = model.transcribe(
                    path, language="en", beam_size=1, word_timestamps=True,
                    vad_filter=True, vad_parameters={"min_silence_duration_ms": 300},
                )
                # 展开词并按 gap 切子语句
                subs = []  # (start, end, text)
                cur_words = []
                last_end = None
                for seg in segments_iter:
                    for w in (seg.words or []):
                        if last_end is not None and (w.start - last_end) > SPLIT_GAP and cur_words:
                            subs.append((cur_words[0].start, cur_words[-1].end,
                                         " ".join(x.word.strip() for x in cur_words)))
                            cur_words = []
                        cur_words.append(w)
                        last_end = w.end
                if cur_words:
                    subs.append((cur_words[0].start, cur_words[-1].end,
                                 " ".join(x.word.strip() for x in cur_words)))
                # 每条子语句 F0
                pcm = decode_resampled(path)
                f0s = []
                for (a, b, txt) in subs:
                    seg_pcm = pcm[int(a * SR):int(b * SR)]
                    f0s.append(median_f0(seg_pcm))
                valid = [x for x in f0s if x is not None]
                # 判定 M/W
                labels = []
                if len(valid) >= 2:
                    centers, assign = cluster2(valid)
                    sep_ok = (centers[1] / max(centers[0], 1e-6)) >= MIN_SEP_RATIO and \
                             0.1 <= assign.mean() <= 0.9
                    if sep_ok:
                        # 低频簇=M
                        for x in f0s:
                            if x is None:
                                labels.append(None)
                            else:
                                k = 0 if abs(x - centers[0]) <= abs(x - centers[1]) else 1
                                labels.append("M" if k == 0 else "W")
                    else:
                        sep_ok = False
                if not labels or all(l is None for l in labels) or (len(valid) >= 2 and not sep_ok and len(set(l for l in labels if l)) <= 1):
                    med = float(np.median(valid)) if valid else None
                    single = "M" if (med is not None and med < ABS_M_BORDER) else "W"
                    labels = [single for _ in subs]
                # None 兜底为相邻有值标签
                fixed = []
                prev = None
                for l in labels:
                    if l is None:
                        l = prev or "M"
                    fixed.append(l)
                    prev = l
                # 合并连续同人
                lines = []
                for (a, b, txt), spk in zip(subs, fixed):
                    txt = txt.strip()
                    if not txt:
                        continue
                    if lines and lines[-1]["spk"] == spk:
                        lines[-1]["text"] = (lines[-1]["text"] + " " + txt).strip()
                    else:
                        lines.append({"spk": spk, "text": txt})
                texts_out.append({"text_no": text_no, "lines": lines})
            except Exception as e:
                texts_out.append({"text_no": text_no, "error": str(e)[:200]})
        with open(os.path.join(OUT, nn + ".json"), "w", encoding="utf-8") as fp:
            json.dump({"training": nn, "texts": texts_out}, fp, ensure_ascii=False, indent=1)
        nl = sum(len(t.get("lines", [])) for t in texts_out)
        print(f"[{nn}] texts={len(texts_out)} lines={nl} in {time.time()-t1:.0f}s", flush=True)
    print("DONE all", flush=True)

if __name__ == "__main__":
    main()
