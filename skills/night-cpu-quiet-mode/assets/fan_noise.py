#!/usr/bin/env python3
"""
fan_noise.py - USB microphone based fan-noise level estimator.

Why this design:
  * Fan noise is stationary broadband noise. Speech/music/typing are
    non-stationary: high 1-second level variance, high spectral flux and
    strong 2-8 Hz envelope modulation. We gate on those.
  * AC hum / room rumble is mostly below 120 Hz, so a 120 Hz high-pass
    removes the 50/100 Hz mains components before measuring.
  * The fan band is 200-2000 Hz. We use the median level over stationary
    windows, not a single peak, so a door slam or a voice does not move it.
  * Six fan levels are learned from a load ramp: stationary plateaus are
    clustered in 1-D (k=6), thresholds are the midpoints.

Modes:
  list
  record   --seconds 15 [--device N] [--out file.wav]
  level    [--seconds 20] [--device N]
  monitor  [--duration 0] [--interval 10] [--device N]
  calibrate [--idle-before 60] [--load-minutes 8] [--idle-after 180] [--device N]
  fit      --csv path [--levels 6]

The tool never changes Windows volume unless --set-volume is passed.
"""
import argparse
import csv
import json
import os
import sys
import time
from collections import deque
from datetime import datetime

import numpy as np
from scipy.signal import butter, sosfiltfilt, welch, stft
from scipy.stats import kurtosis
from scipy.cluster.vq import kmeans2
from scipy.io import wavfile
import sounddevice as sd

BASE = os.path.dirname(os.path.abspath(__file__))
STATE_DIR = os.path.join(BASE, "state")
MIC_DIR = os.path.join(BASE, "mic")
os.makedirs(STATE_DIR, exist_ok=True)
os.makedirs(MIC_DIR, exist_ok=True)

FS = 48000
HP_HZ = 120.0
SOS_HP = butter(4, HP_HZ, btype="highpass", fs=FS, output="sos")
SOS_LP30 = butter(4, 30.0, btype="lowpass", fs=FS, output="sos")
MIC_NAME = "USB PnP Sound Device"
CAL_FILE = os.path.join(STATE_DIR, "fan_calibration.json")
LEVEL_FILE = os.path.join(STATE_DIR, "fan_level.json")


def ts():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def db(x):
    return 20.0 * np.log10(np.sqrt(np.mean(np.asarray(x, dtype=np.float64) ** 2)) + 1e-12)


def band_db(f, p, a, b):
    m = (f >= a) & (f < b)
    return float(10.0 * np.log10(np.sum(p[m]) + 1e-20))


def find_device(name=MIC_NAME, verbose=False):
    cands = []
    for i, d in enumerate(sd.query_devices()):
        if d["max_input_channels"] <= 0:
            continue
        if name.lower() in d["name"].lower():
            api = sd.query_hostapis(d["hostapi"])["name"]
            cands.append((0 if api == "Windows WASAPI" else 1, i, d["name"], api))
    if not cands:
        return None
    cands.sort()
    if verbose:
        for c in cands:
            print("candidate", c)
    return cands[0][1]


def set_mic_volume(scalar=1.0):
    try:
        from pycaw.pycaw import AudioUtilities
        for d in AudioUtilities.GetAllDevices():
            try:
                if MIC_NAME.lower() in d.FriendlyName.lower():
                    v = d.EndpointVolume
                    v.SetMute(0, None)
                    v.SetMasterVolumeLevelScalar(float(scalar), None)
                    print(f"mic volume set to {scalar:.2f} (mute=0)")
                    return True
            except Exception:
                pass
    except Exception as e:
        print("pycaw unavailable:", e)
    return False


def compute_features(x, fs=FS):
    """Features for one ~1 second mono window."""
    x = np.asarray(x, dtype=np.float64)
    x = x - np.mean(x)
    peak = float(np.max(np.abs(x))) if len(x) else 0.0
    rms_db = float(20 * np.log10(np.sqrt(np.mean(x * x)) + 1e-12))
    if peak < 1e-8:
        return None
    clip = float(np.mean(np.abs(x) >= 0.99)) if len(x) else 0.0
    y = sosfiltfilt(SOS_HP, x)
    nper = min(8192, len(y))
    f, p = welch(y, fs=fs, nperseg=nper, noverlap=nper // 2)
    low = band_db(f, p, 120, 300)
    mid = band_db(f, p, 300, 800)
    high = band_db(f, p, 800, 2000)
    band = band_db(f, p, 200, 2000)
    m = (f >= 200) & (f < 2000)
    pp = p[m] + 1e-20
    flatness = float(np.exp(np.mean(np.log(pp))) / np.mean(pp))
    # blade-pass / tonal peak in 80-600 Hz and spectral centroid
    mb = (f >= 80) & (f <= 600)
    fb, pb = f[mb], p[mb]
    peak_freq = 0.0
    peak_prom = 0.0
    if len(pb):
        j = int(np.argmax(pb))
        peak_freq = float(fb[j])
        peak_prom = float(pb[j] / (np.median(pb) + 1e-20))
        if 0 < j < len(pb) - 1:
            a = np.log(pb[j - 1] + 1e-20)
            b = np.log(pb[j] + 1e-20)
            c = np.log(pb[j + 1] + 1e-20)
            den = a - 2 * b + c
            if abs(den) > 1e-12:
                peak_freq += (0.5 * (a - c) / den) * (fb[1] - fb[0])
    mc = (f >= 100) & (f <= 2000)
    centroid = float(np.sum(f[mc] * p[mc]) / (np.sum(p[mc]) + 1e-20))
    mh = (f >= 300) & (f <= 2000)
    centroid_hi = float(np.sum(f[mh] * p[mh]) / (np.sum(p[mh]) + 1e-20))
    # spectral flux from 50 ms frames
    try:
        _, _, z = stft(y, fs=fs, nperseg=2048, noverlap=1536, boundary=None)
        logmag = np.log(np.abs(z) + 1e-10)
        flux = float(np.mean(np.abs(np.diff(logmag, axis=1)))) if logmag.shape[1] > 1 else 0.0
    except Exception:
        flux = 0.0
    # 2-8 Hz envelope modulation (speech/music has strong syllable/beat energy)
    try:
        env = sosfiltfilt(SOS_LP30, np.abs(y))
        env = env[:: max(1, fs // 200)]
        fe, pe = welch(env, fs=200, nperseg=min(128, len(env)))
        lo = (fe >= 0.5) & (fe < 15)
        hi = (fe >= 2) & (fe < 8)
        mod = float(np.sum(pe[hi]) / (np.sum(pe[lo]) + 1e-20))
    except Exception:
        mod = 0.0
    return {
        "rms_db": round(rms_db, 1),
        "band_db": round(band, 1),
        "low_db": round(low, 1),
        "mid_db": round(mid, 1),
        "high_db": round(high, 1),
        "flatness": round(flatness, 4),
        "peak_freq": round(peak_freq, 1),
        "peak_prom": round(peak_prom, 2),
        "centroid": round(centroid, 1),
        "centroid_hi": round(centroid_hi, 1),
        "flux": round(flux, 3),
        "mod": round(mod, 3),
        "kurt": round(float(kurtosis(y, fisher=False)), 2),
        "clip": round(clip, 4),
        "peak_db": round(float(20 * np.log10(peak + 1e-12)), 1),
    }


def stationarity(hist, std_max=1.2, flux_max=1.5, mod_max=0.8):
    """hist: deque of feature dicts (last ~10 s)."""
    if len(hist) < 5:
        return None, None, None, False
    bands = np.array([h["band_db"] for h in hist], dtype=float)
    std = float(np.std(bands))
    flux = float(np.mean([h["flux"] for h in hist]))
    mod = float(np.mean([h["mod"] for h in hist]))
    ok = (std <= std_max) and (flux <= flux_max) and (mod <= mod_max) and (np.median(bands) > -80)
    return std, flux, mod, ok


def read_windows(device, seconds, on_window=None, block_seconds=1.0):
    """Read ~1 s blocks from the mic, call on_window(x, index, total)."""
    info = sd.query_devices(device)
    fs = int(info["default_samplerate"])
    ch = max(1, min(2, int(info["max_input_channels"])))
    block = max(1, int(fs * block_seconds))
    total = max(1, int(round(seconds / block_seconds)))
    with sd.InputStream(device=device, channels=ch, samplerate=fs,
                        dtype="float32", blocksize=block) as stream:
        for i in range(total):
            data, overflowed = stream.read(block)
            x = data.mean(axis=1) if data.ndim > 1 else data
            x = x.astype(np.float64)
            if on_window is not None:
                if on_window(x, i, total) is False:
                    break
    return fs


# ---------------- modes ----------------
def cmd_list(args):
    for i, d in enumerate(sd.query_devices()):
        if d["max_input_channels"] > 0:
            api = sd.query_hostapis(d["hostapi"])["name"]
            print(f"{i:3d}  {d['name']:<45s} in={d['max_input_channels']} sr={int(d['default_samplerate'])} api={api}")
    dev = find_device()
    print("default fan mic:", dev, sd.query_devices(dev)["name"] if dev is not None else "NOT FOUND")


def cmd_record(args):
    dev = args.device if args.device is not None else find_device()
    if dev is None:
        print("mic not found")
        return 2
    if args.set_volume:
        set_mic_volume(args.volume)
    info = sd.query_devices(dev)
    fs = int(info["default_samplerate"])
    chunks = []

    def cb(x, i, total):
        chunks.append(x)
        if i % 5 == 0:
            print(f"{i+1}/{total}s rms={db(x):.1f} dBFS")

    read_windows(dev, args.seconds, cb)
    x = np.concatenate(chunks) if chunks else np.zeros(1)
    out = args.out or os.path.join(MIC_DIR, f"rec_{datetime.now():%Y%m%d_%H%M%S}.wav")
    wavfile.write(out, fs, (np.clip(x, -1, 1) * 32767).astype(np.int16))
    f = compute_features(x[:fs])
    print("saved", out)
    print("features", json.dumps(f, ensure_ascii=False))
    return 0


def load_cal():
    if not os.path.exists(CAL_FILE):
        return None
    with open(CAL_FILE, "r", encoding="utf-8") as fh:
        return json.load(fh)


def classify(feat_list, cal):
    if not cal:
        return None, 0.0, "no_calibration"
    centers = np.array(cal["centers"], dtype=float)
    thresholds = np.array(cal["thresholds"], dtype=float)
    feature = cal.get("feature", "band_db")
    vals = [h.get(feature) for h in feat_list if h.get(feature) is not None]
    if not vals:
        return None, 0.0, "missing_feature"
    value = float(np.median(vals))
    std, flux, mod, ok = stationarity(deque(feat_list[-10:]))
    if not ok:
        return None, 0.0, "nonstationary(std=%s,flux=%s,mod=%s)" % (std, flux, mod)
    level = int(np.searchsorted(thresholds, value) + 1)
    level = min(max(level, 1), len(centers))
    d = abs(value - centers[level - 1])
    others = [abs(value - centers[j]) for j in range(len(centers)) if j != level - 1]
    nearest_other = min(others) if others else max(d, 1.0)
    conf = max(0.0, min(1.0, 1.0 - d / (nearest_other + 1e-9)))
    return level, round(conf, 2), "ok"


def cmd_level(args):
    dev = args.device if args.device is not None else find_device()
    if dev is None:
        print("mic not found")
        return 2
    cal = load_cal()
    feats = []

    def cb(x, i, total):
        f = compute_features(x)
        if f:
            feats.append(f)
        if i % 5 == 0:
            print(f"  {i+1}/{total}s band={f['band_db'] if f else 'n/a'} dB")

    read_windows(dev, args.seconds, cb)
    if not feats:
        print("no signal")
        return 2
    level, conf, reason = classify(feats[-15:], cal)
    std, flux, mod, ok = stationarity(deque(feats[-10:]))
    feature = (cal or {}).get("feature", "band_db")
    out = {
        "ts": datetime.now().isoformat(timespec="seconds"),
        "level": level,
        "confidence": conf,
        "reason": reason,
        "feature": feature,
        "value": round(float(np.median([h.get(feature) for h in feats[-10:] if h.get(feature) is not None])), 1) if any(h.get(feature) is not None for h in feats[-10:]) else None,
        "band_db": round(float(np.median([h["band_db"] for h in feats[-10:]])), 1),
        "centroid_hi": round(float(np.median([h["centroid_hi"] for h in feats[-10:]])), 1),
        "std_db": None if std is None else round(std, 2),
        "flux": None if flux is None else round(flux, 2),
        "mod": None if mod is None else round(mod, 2),
        "stationary": bool(ok),
    }
    print(json.dumps(out, ensure_ascii=False))
    return 0


def cmd_monitor(args):
    dev = args.device if args.device is not None else find_device()
    if dev is None:
        print("mic not found")
        return 2
    if args.set_volume:
        set_mic_volume(args.volume)
    cal = load_cal()
    hist = deque(maxlen=15)
    log_path = os.path.join(MIC_DIR, f"fan_monitor_{datetime.now():%Y%m%d}.jsonl")
    t0 = time.time()
    last_print = 0.0

    def cb(x, i, total):
        nonlocal last_print
        f = compute_features(x)
        if not f:
            return True
        hist.append(f)
        std, flux, mod, ok = stationarity(deque(list(hist)[-10:]))
        level, conf, reason = classify(list(hist)[-15:], cal) if cal else (None, 0.0, "no_calibration")
        rec = {
            "ts": datetime.now().isoformat(timespec="seconds"),
            **f,
            "std_db": None if std is None else round(std, 2),
            "stationary": bool(ok),
            "level": level,
            "confidence": conf,
            "reason": reason,
        }
        with open(log_path, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
        now = time.time()
        if now - last_print >= args.interval:
            last_print = now
            print(f"{ts()}  band={f['band_db']:.1f}dB  cent_hi={f['centroid_hi']:.0f}Hz  level={level}  conf={conf}  "
                  f"std={rec['std_db']}  flux={f['flux']:.2f}  mod={f['mod']:.2f}  {reason}")
        with open(LEVEL_FILE, "w", encoding="utf-8") as fh:
            json.dump(rec, fh, ensure_ascii=False, indent=2)
        if args.duration and now - t0 >= args.duration:
            return False
        return True

    print(f"monitor device={dev} duration={args.duration or 'infinite'} log={log_path}")
    read_windows(dev, args.duration or 10**9, cb)
    print("monitor stopped")
    return 0


def burn(stop_event):
    x = 0
    while not stop_event.is_set():
        for i in range(200000):
            x = (x + i) % 1000003


def cmd_calibrate(args):
    if os.path.exists(os.path.join(STATE_DIR, "power_original.json")):
        print("ERROR: night controller is active. Run night_cpu_ctl.ps1 -Action stop first.")
        return 2
    dev = args.device if args.device is not None else find_device()
    if dev is None:
        print("mic not found")
        return 2
    if args.set_volume:
        set_mic_volume(args.volume)
    cal_csv = os.path.join(MIC_DIR, f"fan_calibration_{datetime.now():%Y%m%d_%H%M%S}.csv")
    fields = ["ts", "phase", "rms_db", "band_db", "low_db", "mid_db", "high_db",
              "flatness", "peak_freq", "peak_prom", "centroid", "centroid_hi",
              "flux", "mod", "kurt", "clip", "peak_db", "std_db", "stationary"]
    fh = open(cal_csv, "w", encoding="utf-8", newline="")
    writer = csv.DictWriter(fh, fieldnames=fields)
    writer.writeheader()
    hist = deque(maxlen=15)
    t_start = time.time()
    phase = "idle_before"
    stop_event = None
    workers = []

    def set_phase(p):
        nonlocal phase, stop_event, workers
        phase = p
        print(f"\n=== phase: {p} ===", flush=True)

    def cb(x, i, total):
        f = compute_features(x)
        if not f:
            return True
        hist.append(f)
        std, flux, mod, ok = stationarity(deque(list(hist)[-10:]))
        row = {
            "ts": datetime.now().isoformat(timespec="seconds"),
            "phase": phase,
            **f,
            "std_db": None if std is None else round(std, 2),
            "stationary": int(bool(ok)),
        }
        writer.writerow(row)
        fh.flush()
        elapsed = time.time() - t_start
        if int(elapsed) % 5 == 0:
            print(f"{ts()} {phase:<11s} band={f['band_db']:.1f}dB rms={f['rms_db']:.1f} "
                  f"std={row['std_db']} flux={f['flux']:.2f} mod={f['mod']:.2f} ok={int(bool(ok))}",
                  flush=True)
        return True

    import multiprocessing as mp
    try:
        print(f"calibration device={dev} csv={cal_csv}", flush=True)
        print(f"idle {args.idle_before}s -> load {args.load_minutes}min -> cool {args.idle_after}s", flush=True)
        # We drive phases from the audio callback count via a side thread is awkward;
        # instead start a reader thread and manage phases here.
        import threading
        stop_reader = threading.Event()
        info = sd.query_devices(dev)
        fs = int(info["default_samplerate"])
        ch = max(1, min(2, int(info["max_input_channels"])))
        block = int(fs)
        stream = sd.InputStream(device=dev, channels=ch, samplerate=fs, dtype="float32", blocksize=block)
        stream.start()
        start = time.time()
        idle_end = start + args.idle_before
        load_end = idle_end + args.load_minutes * 60

        while True:
            data, overflowed = stream.read(block)
            x = data.mean(axis=1) if data.ndim > 1 else data
            x = x.astype(np.float64)
            now = time.time()
            if phase == "idle_before" and now >= idle_end:
                set_phase("load")
                stop_event = mp.Event()
                workers = [mp.Process(target=burn, args=(stop_event,), daemon=True) for _ in range(args.workers)]
                for w in workers:
                    w.start()
            elif phase == "load" and now >= load_end:
                set_phase("idle_after")
                if stop_event is not None:
                    stop_event.set()
                for w in workers:
                    w.join(timeout=2)
            elif phase == "idle_after" and now >= load_end + args.idle_after:
                break
            f = compute_features(x)
            if f:
                hist.append(f)
                std, flux, mod, ok = stationarity(deque(list(hist)[-10:]))
                row = {
                    "ts": datetime.now().isoformat(timespec="seconds"),
                    "phase": phase,
                    **f,
                    "std_db": None if std is None else round(std, 2),
                    "stationary": int(bool(ok)),
                }
                writer.writerow(row)
                fh.flush()
                if int(now - start) % 5 == 0:
                    print(f"{ts()} {phase:<11s} band={f['band_db']:.1f}dB rms={f['rms_db']:.1f} "
                          f"std={row['std_db']} flux={f['flux']:.2f} mod={f['mod']:.2f} ok={int(bool(ok))}",
                          flush=True)
        stream.stop()
        stream.close()
    except KeyboardInterrupt:
        print("interrupted")
    finally:
        if stop_event is not None:
            stop_event.set()
        for w in workers:
            try:
                w.join(timeout=2)
            except Exception:
                pass
        fh.close()
    print("calibration data:", cal_csv)
    return cmd_fit(argparse.Namespace(csv=cal_csv, levels=args.levels, feature=getattr(args, "feature", "centroid_hi")))


def cmd_fit(args):
    feature = getattr(args, "feature", "centroid_hi")
    rows = []
    with open(args.csv, "r", encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            try:
                r[feature] = float(r[feature])
                r["stationary"] = int(float(r.get("stationary") or 0))
            except Exception:
                continue
            rows.append(r)
    if not rows:
        print("no rows")
        return 2
    stable = [r[feature] for r in rows if r["stationary"] == 1 and r.get("band_db") and float(r["band_db"]) > -80]
    if len(stable) < max(20, args.levels * 3):
        print(f"not enough stationary windows ({len(stable)}), use all usable windows")
        stable = [r[feature] for r in rows if r.get("band_db") and float(r["band_db"]) > -80]
    data = np.array(stable, dtype=float)
    if len(data) < args.levels:
        print("not enough data")
        return 2
    init = np.percentile(data, np.linspace(5, 95, args.levels))
    if len(np.unique(init)) < args.levels:
        init = np.linspace(data.min(), data.max(), args.levels)
    centers, labels = kmeans2(data, init, minit="matrix", iter=100, seed=0)
    order = np.argsort(centers)
    centers = centers[order]
    counts = [int(np.sum(labels == old)) for old in order]
    thresholds = (centers[:-1] + centers[1:]) / 2.0
    gaps = np.diff(centers)
    cal = {
        "created_at": datetime.now().isoformat(timespec="seconds"),
        "source_csv": os.path.abspath(args.csv),
        "feature": feature,
        "levels": int(args.levels),
        "centers": [round(float(c), 2) for c in centers],
        "thresholds": [round(float(t), 2) for t in thresholds],
        "counts": counts,
        "min_gap": round(float(gaps.min()), 2) if len(gaps) else None,
        "mic": MIC_NAME,
    }
    with open(CAL_FILE, "w", encoding="utf-8") as fh:
        json.dump(cal, fh, ensure_ascii=False, indent=2)
    print(f"feature={feature}")
    print("level  center  count")
    for i, (c, n) in enumerate(zip(centers, counts), 1):
        print(f"{i:5d}  {c:9.1f}  {n:5d}")
    print("thresholds", [round(float(t), 1) for t in thresholds])
    print("min_gap", cal["min_gap"])
    print("saved", CAL_FILE)
    if cal["min_gap"] is not None:
        limit = 0.8 if feature == "band_db" else 10.0
        if cal["min_gap"] < limit:
            print(f"WARN: min_gap {cal['min_gap']} < {limit}; adjacent levels may not be separable")
    return 0


def main():
    ap = argparse.ArgumentParser(description="USB mic fan-noise level estimator")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("list")
    p.set_defaults(func=cmd_list)

    p = sub.add_parser("record")
    p.add_argument("--seconds", type=float, default=15)
    p.add_argument("--device", type=int)
    p.add_argument("--out")
    p.add_argument("--set-volume", action="store_true")
    p.add_argument("--volume", type=float, default=1.0)
    p.set_defaults(func=cmd_record)

    p = sub.add_parser("level")
    p.add_argument("--seconds", type=float, default=20)
    p.add_argument("--device", type=int)
    p.set_defaults(func=cmd_level)

    p = sub.add_parser("monitor")
    p.add_argument("--duration", type=float, default=0)
    p.add_argument("--interval", type=float, default=10)
    p.add_argument("--device", type=int)
    p.add_argument("--set-volume", action="store_true")
    p.add_argument("--volume", type=float, default=1.0)
    p.set_defaults(func=cmd_monitor)

    p = sub.add_parser("calibrate")
    p.add_argument("--idle-before", type=float, default=60)
    p.add_argument("--load-minutes", type=float, default=8)
    p.add_argument("--idle-after", type=float, default=180)
    p.add_argument("--workers", type=int, default=4)
    p.add_argument("--levels", type=int, default=6)
    p.add_argument("--feature", default="centroid_hi", choices=["band_db", "centroid", "centroid_hi"])
    p.add_argument("--device", type=int)
    p.add_argument("--set-volume", action="store_true")
    p.add_argument("--volume", type=float, default=1.0)
    p.set_defaults(func=cmd_calibrate)

    p = sub.add_parser("fit")
    p.add_argument("--csv", required=True)
    p.add_argument("--levels", type=int, default=6)
    p.add_argument("--feature", default="centroid_hi", choices=["band_db", "centroid", "centroid_hi"])
    p.set_defaults(func=cmd_fit)

    args = ap.parse_args()
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main() or 0)
