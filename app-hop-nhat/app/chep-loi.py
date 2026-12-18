# -*- coding: utf-8 -*-
"""Buoc 1: chep loi file mau (audio/video) thanh cac doan co moc thoi gian.

Dung faster-whisper (mac dinh model "large-v3" — lau nhat nhung chinh
xac nhat, tieng Viet, lay moc tung tu),
roi chia thanh cac cum 1,5-5,5 giay de buoc 2 (doc-omnivoice.py) doc tung
cum voi duration ep dung do dai cum goc -> khop khau hinh o muc cum/cau.

Ket qua:
  doan.json  - may doc (moc thoi gian + text)
  doan.txt   - nguoi doc/sua: MOI DONG 1 doan, sua text o day roi luu lai;
               buoc 2 se uu tien text trong doan.txt neu file nay ton tai.
               (ASR tieng Viet con sai vai cho, dac biet ten san pham va
               so tien - BAT BUOC doc lai va sua truoc khi doc.)

Cach dung:
  python chep-loi.py video-goc.mp4            (mac dinh large-v3)
  python chep-loi.py audio-goc.wav --model small   (nhanh hon, kem chinh xac)
"""
import argparse
import gc
import json
import math
import os
import re
import subprocess
import sys
import tempfile
import threading
import wave

import numpy as np

MAX_DOAN = 5.5      # giay: cum dai hon thi cat o khoang lang lon nhat ben trong


def _kw_khong_cua_so():
    if os.name == "nt" and hasattr(subprocess, "CREATE_NO_WINDOW"):
        return {"creationflags": subprocess.CREATE_NO_WINDOW}
    return {}
MIN_DOAN = 1.5      # giay: cum ngan hon thi gop voi cum ke neu du cho
GOP_TOI_DA = 6.5    # giay: gioi han khi gop cum ngan

# Cache Whisper trong tien trinh (v1.5.4): truoc day moi lan chep loi /
# cham diem lai nap model tu dau (large-v3 nap rat lau). Nay giu dung
# 1 model trong cache theo ten: cung ten thi dung lai ngay, doi ten
# thi giai phong model cu truoc khi nap model moi de khong giu 2 model
# lon cung luc tren GPU 6GB (RTX 2060).
_KHOA_WHISPER = threading.Lock()
_CACHE_WHISPER = {"ten": None, "model": None, "thiet_bi": None}


def giai_phong_whisper():
    """Bo model Whisper dang cache, tra VRAM/RAM. Goi khi doi model
    hoac khi OmniVoice het VRAM can cho trong."""
    with _KHOA_WHISPER:
        co = _CACHE_WHISPER["model"] is not None
        _CACHE_WHISPER.update({"ten": None, "model": None,
                               "thiet_bi": None})
    if co:
        gc.collect()
        try:
            import torch
            if torch.cuda.is_available():
                torch.cuda.empty_cache()
        except Exception:
            pass
    return co


def nap_whisper(model_ten, ghi_log=print):
    """Nap Whisper theo ten, cache 1 lan trong tien trinh.

    Cung ten model thi tra ngay ban da nap (ghi log ro khong nap lai).
    GPU loi thi roi ve CPU van model do, khong ha model (nhu cu).
    Ca hai deu loi thi nem RuntimeError ro rang, cache de trong de
    lan sau thu lai."""
    from faster_whisper import WhisperModel
    with _KHOA_WHISPER:
        if _CACHE_WHISPER["model"] is not None \
                and _CACHE_WHISPER["ten"] == model_ten:
            ghi_log(f"Whisper {model_ten} da nap san "
                    f"({_CACHE_WHISPER['thiet_bi']}) - khong nap lai.")
            return _CACHE_WHISPER["model"]
        if _CACHE_WHISPER["model"] is not None:
            ghi_log(f"Doi model Whisper {_CACHE_WHISPER['ten']} -> "
                    f"{model_ten}: giai phong model cu truoc.")
            _CACHE_WHISPER.update({"ten": None, "model": None,
                                   "thiet_bi": None})
            gc.collect()
            try:
                import torch
                if torch.cuda.is_available():
                    torch.cuda.empty_cache()
            except Exception:
                pass
        co_gpu = False
        try:
            import torch
            co_gpu = torch.cuda.is_available()
        except Exception:
            pass
        loi_gpu = None
        if co_gpu:
            for kieu_tinh in ("float16", "int8_float16", "int8",
                              "int8_float32"):
                try:
                    ghi_log(f"Dang nap Whisper {model_ten} bang GPU CUDA "
                            f"({kieu_tinh}, chi nap 1 lan)...")
                    model = WhisperModel(model_ten, device="cuda",
                                         compute_type=kieu_tinh)
                    _CACHE_WHISPER.update({"ten": model_ten, "model": model,
                                           "thiet_bi": f"GPU CUDA ({kieu_tinh})"})
                    ghi_log(f"Whisper {model_ten} da san sang "
                            f"(GPU CUDA {kieu_tinh}).")
                    return model
                except Exception as e:
                    loi_gpu = e
                    ghi_log(f"GPU CUDA ({kieu_tinh}) loi ({e}), thu muc tiep...")
            ghi_log(f"GPU nap Whisper loi ({loi_gpu}), chuyen ve CPU "
                    f"(van model {model_ten}, khong ha model)...")
        try:
            ghi_log(f"Dang nap Whisper {model_ten} bang CPU "
                    "(chi nap 1 lan, cac lan sau dung lai)...")
            model = WhisperModel(model_ten, device="cpu",
                                 compute_type="int8")
        except Exception as e:
            raise RuntimeError(
                f"Khong tai/chay duoc model Whisper {model_ten} ({e}). "
                "Lan dau dung model nay can mang de tai ve (large-v3 "
                "khoang 3GB). App khong tu ha xuong model nho hon — "
                "kiem tra mang/o dia roi thu lai, hoac tu chon model "
                "nho hon neu muon nhanh.") from e
        _CACHE_WHISPER.update({"ten": model_ten, "model": model,
                               "thiet_bi": "CPU"})
        ghi_log(f"Whisper {model_ten} da san sang (CPU).")
        return model


def doc_audio_16k(duong):
    """Doc file audio/video bat ky -> numpy float32 mono 16kHz (qua ffmpeg)."""
    if duong.lower().endswith(".wav"):
        try:
            with wave.open(duong) as w:
                if w.getframerate() == 16000 and w.getnchannels() == 1 \
                        and w.getsampwidth() == 2:
                    n = w.getnframes()
                    return np.frombuffer(w.readframes(n), dtype=np.int16) \
                        .astype(np.float32) / 32768.0
        except Exception:
            # wave.Error / EOFError (file wav hong/cat cut) -> qua ffmpeg
            pass
    fd, tmp = tempfile.mkstemp(suffix=".wav")
    os.close(fd)
    try:
        ket = subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", duong,
                              "-vn", "-ar", "16000", "-ac", "1", tmp],
                             capture_output=True, text=True, timeout=900,
                             **_kw_khong_cua_so())
        if ket.returncode != 0:
            raise RuntimeError(
                "ffmpeg khong doc duoc tieng tu file (file hong hoac "
                "khong co luong tieng): "
                + re.sub(r"\[[^\]]*@[^\]]*\]\s*", "",
                         (ket.stderr or "").strip())[-300:])
        with wave.open(tmp) as w:
            n = w.getnframes()
            audio = np.frombuffer(w.readframes(n), dtype=np.int16) \
                .astype(np.float32) / 32768.0
        return audio
    finally:
        try:
            os.unlink(tmp)
        except OSError:
            pass


def chep_loi(audio, model_ten, ghi_log=print, tien_do=None):
    model = nap_whisper(model_ten, ghi_log=ghi_log)
    try:
        segments, info = model.transcribe(
            audio, language="vi", word_timestamps=True, vad_filter=True)
        out = []
        for s in segments:
            words = [{"w": x.word, "start": round(x.start, 3),
                      "end": round(x.end, 3)} for x in (s.words or [])]
            out.append({"start": round(s.start, 3), "end": round(s.end, 3),
                        "text": s.text.strip(), "words": words})
            if tien_do is not None:
                # Tien trinh that theo moc thoi gian doan vua chep xong
                # (giay audio da xu ly / tong thoi luong o phia goi).
                try:
                    tien_do(float(s.end))
                except Exception:
                    pass
        return out, info
    except Exception as e:
        # Nap duoc nhung chay loi (vd het VRAM khi Whisper + OmniVoice
        # cung tren GPU 6GB): giai phong cache de lan sau nap lai sach,
        # bao loi ro thay vi giu model hong trong cache.
        giai_phong_whisper()
        raise RuntimeError(
            f"Whisper {model_ten} nap duoc nhung chep loi loi ({e}). "
            "Da giai phong model khoi bo nho; thu lai, neu van loi "
            "thi gui goi test bug.") from e


def _cat_doan_dai(doan):
    """Cat 1 doan ASR dai > MAX_DOAN o khoang lang giua 2 tu lon nhat."""
    ket_qua = [doan]
    i = 0
    while i < len(ket_qua):
        d = ket_qua[i]
        if d["end"] - d["start"] <= MAX_DOAN or len(d.get("words") or []) < 4:
            i += 1
            continue
        words = d["words"]
        # diem cat: khoang lang lon nhat, nhung ca 2 phia phai >= 1,2 giay
        tot_nhat, gap_tot = None, -1
        for j in range(len(words) - 1):
            trai = words[j]["end"] - d["start"]
            phai = d["end"] - words[j + 1]["start"]
            gap = words[j + 1]["start"] - words[j]["end"]
            if trai >= 1.2 and phai >= 1.2 and gap > gap_tot:
                tot_nhat, gap_tot = j, gap
        if tot_nhat is None:
            i += 1
            continue
        j = tot_nhat
        trai = {"start": d["start"], "end": words[j]["end"],
                "text": "".join(x["w"] for x in words[:j + 1]).strip(),
                "words": words[:j + 1]}
        phai = {"start": words[j + 1]["start"], "end": d["end"],
                "text": "".join(x["w"] for x in words[j + 1:]).strip(),
                "words": words[j + 1:]}
        ket_qua[i:i + 1] = [trai, phai]
    return ket_qua


def chia_cum(doan_asr):
    """Chia cac doan ASR thanh cum 1,5-5,5 giay cho TTS doc tung cum.
    Doan rac (moc am/end<=start/text rong) bi bo, sap theo moc bat dau
    de cum khong chong lan nguoc thoi gian."""
    sach = []
    for d in doan_asr or []:
        try:
            bat_dau, ket_thuc = float(d["start"]), float(d["end"])
            text = str(d.get("text") or "").strip()
        except (TypeError, ValueError, KeyError, AttributeError):
            continue
        if (not math.isfinite(bat_dau) or not math.isfinite(ket_thuc)
                or bat_dau < 0 or ket_thuc <= bat_dau or not text):
            continue
        sach.append({"start": bat_dau, "end": ket_thuc, "text": text,
                     "words": d.get("words") or []})
    sach.sort(key=lambda d: (d["start"], d["end"]))
    cum = []
    for d in sach:
        cum.extend(_cat_doan_dai(d))
    # gop cum ngan voi cum ke neu khoang cach nho va tong khong qua dai
    i = 0
    while i < len(cum) - 1:
        d, ke = cum[i], cum[i + 1]
        if d["end"] - d["start"] < MIN_DOAN \
                and ke["start"] - d["end"] < 0.6 \
                and ke["end"] - d["start"] <= GOP_TOI_DA:
            cum[i:i + 2] = [{
                "start": d["start"], "end": ke["end"],
                "text": (d["text"] + " " + ke["text"]).strip(),
                "words": d["words"] + ke["words"]}]
        else:
            i += 1
    ket_qua = []
    for d in cum:
        s_r = round(d["start"], 3)
        e_r = round(d["end"], 3)
        if d["text"] and e_r > s_r:
            ket_qua.append({"start": s_r, "end": e_r, "text": d["text"]})
    return ket_qua


def main():
    ap = argparse.ArgumentParser(description="Chep loi + chia cum co moc thoi gian")
    ap.add_argument("file", help="file audio/video mau (wav/mp3/mp4...)")
    ap.add_argument("--model", default="large-v3",
                    help="model faster-whisper (mac dinh large-v3: lau "
                         "nhat, chinh xac nhat; small/medium nhanh hon)")
    ap.add_argument("--outdir", default=".",
                    help="thu muc ghi doan.json + doan.txt")
    args = ap.parse_args()

    audio = doc_audio_16k(args.file)
    tong = len(audio) / 16000.0
    print(f"File mau: {tong:.2f} giay. Dang chep loi (model {args.model})...")
    doan_asr, info = chep_loi(audio, args.model)
    cum = chia_cum(doan_asr)
    print(f"Ngon ngu: {info.language} ({info.language_probability:.2f}). "
          f"{len(doan_asr)} doan ASR -> {len(cum)} cum doc.")

    os.makedirs(args.outdir, exist_ok=True)
    du_lieu = {"file_goc": os.path.basename(args.file),
               "tong_thoi_luong": round(tong, 3), "cum": cum}
    with open(os.path.join(args.outdir, "doan.json"), "w",
              encoding="utf-8") as f:
        json.dump(du_lieu, f, ensure_ascii=False, indent=1)
    with open(os.path.join(args.outdir, "doan.txt"), "w",
              encoding="utf-8") as f:
        f.write("# Sua text o day neu ASR nghe sai (ten san pham, so tien...).\n")
        f.write("# Moi dong 1 doan, GIU NGUYEN moc [bat dau -> ket thuc] o dau dong.\n")
        for d in cum:
            f.write(f"[{d['start']:.2f} -> {d['end']:.2f}] {d['text']}\n")
    for d in cum:
        print(f"[{d['start']:7.2f} -> {d['end']:7.2f}] "
              f"({d['end'] - d['start']:.2f}s) {d['text']}")
    print("\nDa ghi doan.json + doan.txt. Doc lai doan.txt, sua cho sai, "
          "roi chay buoc 2: python doc-omnivoice.py")


if __name__ == "__main__":
    sys.exit(main())
