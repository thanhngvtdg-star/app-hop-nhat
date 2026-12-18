# -*- coding: utf-8 -*-
"""Buoc 3: ghep cac doan TTS vao dung timeline goc -> audio khop khau hinh.

Dat tung file doan-tts/doan-NNN.wav vao dung moc bat dau cua cum goc tren
nen im lang dai dung tong thoi luong file mau. Doan nao lech do dai > 0,12s
thi keo lai bang ffmpeg rubberband (giu cao do). Mo/fade 20ms o 2 dau moi
doan de khong nghe tieng "tach".

Tuy chon --giu-nen file-goc.wav: lay audio goc o cac khoang KHONG co loi
(nhac nen, hieu ung chen) tron vao, de khong mat nhac/hieu ung cua video.
Mac dinh tat (nen im lang).

Ket qua: audio-khop.wav (24kHz mono) + bao cao lech tung doan.

Cach dung:
  python ghep-khop.py
  python ghep-khop.py --giu-nen audio-goc.wav
"""
import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
import wave

import numpy as np

SR = 24000


def _kw_khong_cua_so():
    if os.name == "nt" and hasattr(subprocess, "CREATE_NO_WINDOW"):
        return {"creationflags": subprocess.CREATE_NO_WINDOW}
    return {}
LECH_TOI_DA = 0.12   # giay: lech hon thi keo lai bang rubberband
FADE = 0.02          # giay fade 2 dau doan


def doc_wav_24k(duong):
    """Doc wav bat ky -> numpy float32 mono 24kHz (qua ffmpeg neu can)."""
    try:
        with wave.open(duong) as w:
            if w.getframerate() == SR and w.getnchannels() == 1 \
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
                              "-vn", "-ar", str(SR), "-ac", "1", tmp],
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


def ghi_wav(duong, audio):
    pcm = np.clip(audio, -1.0, 1.0)
    pcm = (pcm * 32767).astype(np.int16)
    with wave.open(duong, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())


def keo_do_dai(audio, muc_tieu_giay):
    """Keo audio ve dung muc_tieu_giay bang rubberband (giu cao do)."""
    hien_tai = len(audio) / SR
    if hien_tai <= 0 or muc_tieu_giay <= 0:
        return np.zeros(0, dtype=np.float32)
    ti_le = muc_tieu_giay / hien_tai   # rubberband tempo = 1/ti_le
    tempo = max(0.05, min(20.0, 1.0 / ti_le))
    fd, tmp_in = tempfile.mkstemp(suffix=".wav"); os.close(fd)
    fd, tmp_out = tempfile.mkstemp(suffix=".wav"); os.close(fd)
    try:
        ghi_wav(tmp_in, audio)
        ket = subprocess.run(
            ["ffmpeg", "-y", "-v", "error", "-i", tmp_in,
             "-filter:a", f"rubberband=tempo={tempo:.6f}",
             "-ar", str(SR), "-ac", "1", tmp_out],
            capture_output=True, text=True, timeout=300,
            **_kw_khong_cua_so())
        if ket.returncode != 0:
            raise RuntimeError("ffmpeg rubberband loi: "
                               + re.sub(r"\[[^\]]*@[^\]]*\]\s*", "",
                         (ket.stderr or "").strip())[-300:])
        return doc_wav_24k(tmp_out)
    finally:
        for tam in (tmp_in, tmp_out):
            try:
                os.unlink(tam)
            except OSError:
                pass


def ap_fade(audio, giay=FADE):
    n = min(int(giay * SR), len(audio) // 2)
    if n <= 0:
        return audio
    audio = audio.copy()
    ramp = np.linspace(0.0, 1.0, n, dtype=np.float32)
    audio[:n] *= ramp
    audio[-n:] *= ramp[::-1]
    return audio


def ghep(cum, tong_thoi_luong, thu_muc_tts, nen_goc=None):
    """Tra ve (audio_ghep, bao_cao list dict). Doan rac (moc am,
    end<=start) ghi loi vao bao cao va bo qua, khong sap ffmpeg.
    Doan chong lan thi cong don + chong clip, bao cao danh dau."""
    try:
        tong_thoi_luong = float(tong_thoi_luong)
    except (TypeError, ValueError):
        tong_thoi_luong = 0.0
    tong_mau = max(0, int(round(tong_thoi_luong * SR)))
    ra = np.zeros(tong_mau, dtype=np.float32)
    bao_cao = []
    for i, d in enumerate(cum or [], 1):
        try:
            bat_dau_s, ket_thuc_s = float(d["start"]), float(d["end"])
        except (TypeError, ValueError, KeyError, AttributeError):
            bao_cao.append({"doan": i, "loi": "moc thoi gian khong hop le"})
            continue
        if bat_dau_s < 0 or ket_thuc_s <= bat_dau_s:
            bao_cao.append({"doan": i,
                            "loi": "moc ket thuc phai lon hon moc bat dau >= 0"})
            continue
        muc_tieu = ket_thuc_s - bat_dau_s
        duong = os.path.join(thu_muc_tts, f"doan-{i:03d}.wav")
        if not os.path.exists(duong):
            bao_cao.append({"doan": i, "loi": "thieu file " + duong})
            continue
        audio = doc_wav_24k(duong)
        if len(audio) == 0:
            bao_cao.append({"doan": i, "loi": "file doan rong " + duong})
            continue
        truoc = len(audio) / SR
        da_keo = False
        if abs(truoc - muc_tieu) > LECH_TOI_DA:
            audio = keo_do_dai(audio, muc_tieu)
            da_keo = True
        audio = ap_fade(audio)
        bat_dau = int(round(bat_dau_s * SR))
        ket_thuc = min(bat_dau + len(audio), tong_mau)
        if ket_thuc > bat_dau:
            ra[bat_dau:ket_thuc] += audio[:ket_thuc - bat_dau]
        bao_cao.append({
            "doan": i, "bat_dau": bat_dau_s, "muc_tieu": round(muc_tieu, 3),
            "tts_ra": round(truoc, 3), "lech": round(truoc - muc_tieu, 3),
            "da_keo": da_keo})
    if nen_goc is not None:
        # tron audio goc o khoang khong co loi (nhac/hieu ung), fade 50ms
        nen = doc_wav_24k(nen_goc)
        if len(nen) < tong_mau:
            nen = np.pad(nen, (0, tong_mau - len(nen)))
        nen = nen[:tong_mau].copy()
        mask = np.ones(tong_mau, dtype=np.float32)
        fade_n = int(0.05 * SR)
        for d in cum or []:
            try:
                d_start, d_end = float(d["start"]), float(d["end"])
            except (TypeError, ValueError, KeyError, AttributeError):
                continue
            if d_start < 0 or d_end <= d_start:
                continue
            a = max(0, int(round(d_start * SR)) - fade_n)
            b = min(tong_mau, int(round(d_end * SR)) + fade_n)
            mask[a:b] = 0.0
            # lam muot mep mask
            if a > 0:
                mask[max(0, a - fade_n):a] *= np.linspace(1, 0, a - max(0, a - fade_n))
            if b < tong_mau:
                mask[b:min(tong_mau, b + fade_n)] *= np.linspace(
                    0, 1, min(tong_mau, b + fade_n) - b)
        ra = ra + nen * mask
    # chong clip
    dinh = float(np.max(np.abs(ra))) if len(ra) else 0.0
    if dinh > 0.99:
        ra = ra * (0.99 / dinh)
    return ra, bao_cao


def main():
    ap = argparse.ArgumentParser(description="Ghep doan TTS khop timeline goc")
    ap.add_argument("--thumuc", default=".", help="thu muc chua doan.json + doan-tts/")
    ap.add_argument("--giu-nen", help="file audio goc de lay nhac/hieu ung o khoang lang")
    ap.add_argument("--ra", default="audio-khop.wav", help="file ket qua")
    args = ap.parse_args()

    with open(os.path.join(args.thumuc, "doan.json"), encoding="utf-8") as f:
        du_lieu = json.load(f)
    cum, tong = du_lieu["cum"], du_lieu["tong_thoi_luong"]
    audio, bao_cao = ghep(cum, tong, os.path.join(args.thumuc, "doan-tts"),
                          nen_goc=args.giu_nen)
    duong_ra = os.path.join(args.thumuc, args.ra)
    ghi_wav(duong_ra, audio)
    print(f"Da ghep {len(cum)} doan -> {duong_ra} "
          f"({len(audio) / SR:.2f}s, goc {tong:.2f}s)")
    lech_lon = 0.0
    for b in bao_cao:
        if "loi" in b:
            print(f"  doan {b['doan']:3d}: LOI {b['loi']}")
        else:
            lech_lon = max(lech_lon, abs(b["lech"]))
            print(f"  doan {b['doan']:3d}: moc {b['bat_dau']:7.2f}s, "
                  f"muc tieu {b['muc_tieu']:.2f}s, TTS ra {b['tts_ra']:.2f}s, "
                  f"lech {b['lech']:+.2f}s" + (" (da keo lai)" if b["da_keo"] else ""))
    print(f"Lech lon nhat truoc khi keo: {lech_lon:.2f}s. "
          "Mux audio-khop.wav vao video goc de xem khop khau hinh chua.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
