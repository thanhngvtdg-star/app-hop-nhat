# -*- coding: utf-8 -*-
"""Buoc 1: chep loi file mau (audio/video) thanh cac doan co moc thoi gian.

Dung faster-whisper (mac dinh model "small", tieng Viet, lay moc tung tu),
roi chia thanh cac cum 1,5-5,5 giay de buoc 2 (doc-omnivoice.py) doc tung
cum voi duration ep dung do dai cum goc -> khop khau hinh o muc cum/cau.

Ket qua:
  doan.json  - may doc (moc thoi gian + text)
  doan.txt   - nguoi doc/sua: MOI DONG 1 doan, sua text o day roi luu lai;
               buoc 2 se uu tien text trong doan.txt neu file nay ton tai.
               (ASR tieng Viet con sai vai cho, dac biet ten san pham va
               so tien - BAT BUOC doc lai va sua truoc khi doc.)

Cach dung:
  python chep-loi.py video-goc.mp4
  python chep-loi.py audio-goc.wav --model small
  python chep-loi.py audio-goc.wav --model large-v3   (chinh xac hon, cham hon)
"""
import argparse
import json
import os
import subprocess
import sys
import tempfile
import wave

import numpy as np

MAX_DOAN = 5.5      # giay: cum dai hon thi cat o khoang lang lon nhat ben trong
MIN_DOAN = 1.5      # giay: cum ngan hon thi gop voi cum ke neu du cho
GOP_TOI_DA = 6.5    # giay: gioi han khi gop cum ngan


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
        except wave.Error:
            pass
    tmp = tempfile.mktemp(suffix=".wav")
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", duong,
                    "-vn", "-ar", "16000", "-ac", "1", tmp], check=True)
    with wave.open(tmp) as w:
        n = w.getnframes()
        audio = np.frombuffer(w.readframes(n), dtype=np.int16) \
            .astype(np.float32) / 32768.0
    try:
        os.unlink(tmp)
    except OSError:
        pass
    return audio


def chep_loi(audio, model_ten):
    from faster_whisper import WhisperModel

    def _chay(thiet_bi):
        model = WhisperModel(
            model_ten, device=thiet_bi,
            compute_type="float16" if thiet_bi == "cuda" else "int8")
        segments, info = model.transcribe(
            audio, language="vi", word_timestamps=True, vad_filter=True)
        out = []
        for s in segments:
            words = [{"w": x.word, "start": round(x.start, 3),
                      "end": round(x.end, 3)} for x in (s.words or [])]
            out.append({"start": round(s.start, 3), "end": round(s.end, 3),
                        "text": s.text.strip(), "words": words})
        return out, info

    co_gpu = False
    try:
        import torch
        co_gpu = torch.cuda.is_available()
    except Exception:
        pass
    if co_gpu:
        try:
            print("Chep loi bang GPU CUDA...")
            return _chay("cuda")
        except Exception as e:
            print(f"GPU chep loi loi ({e}), chuyen ve CPU...")
    print("Chep loi bang CPU...")
    return _chay("cpu")


def _cat_doan_dai(doan):
    """Cat 1 doan ASR dai > MAX_DOAN o khoang lang giua 2 tu lon nhat."""
    ket_qua = [doan]
    i = 0
    while i < len(ket_qua):
        d = ket_qua[i]
        if d["end"] - d["start"] <= MAX_DOAN or len(d["words"]) < 4:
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
    """Chia cac doan ASR thanh cum 1,5-5,5 giay cho TTS doc tung cum."""
    cum = []
    for d in doan_asr:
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
    return [{"start": round(d["start"], 3), "end": round(d["end"], 3),
             "text": d["text"]} for d in cum if d["text"]]


def main():
    ap = argparse.ArgumentParser(description="Chep loi + chia cum co moc thoi gian")
    ap.add_argument("file", help="file audio/video mau (wav/mp3/mp4...)")
    ap.add_argument("--model", default="small",
                    help="model faster-whisper (small / medium / large-v3)")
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
