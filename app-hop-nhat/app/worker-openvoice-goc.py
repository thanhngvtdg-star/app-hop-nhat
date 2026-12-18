# -*- coding: utf-8 -*-
"""
Worker doi giong nen cho OBS (OpenVoice V2, zero-shot, khong can train).

Ban OpenVoice cua worker Seed-VC: cung thu muc, cung ten file, cung
luong chay (state, resume, doi cao do, TIEN_DO) — chi thay dong co
convert tu Seed-VC (khuech tan 25 buoc) sang OpenVoice ToneColorConverter
(model feed-forward ~33M, khong khuếch tán, khong TTS).

Chay RIENG ngoai OBS, song song luc video vong 1 dang phat.
Nhiem vu duy nhat: lay file goc giong-goc.wav, doi sang tung giong dich
trong thu muc mau-giong, xuat ra da-doi/giong-v01.wav, giong-v02.wav...

Cau truc thu muc (mac dinh, sua o CONFIG ben duoi) — GIONG HET ban Seed-VC:
    C:\\OBS-AntiReplay\\audio-doi-giong\\
        giong-goc.wav            <- audio goc tach tu video (30 phut)
        mau-giong\\              <- 1 file .wav mau (10-30 giay) cho moi giong dich
        da-doi\\                 <- worker tu ghi ra day, OBS script doc tu day
            giong-v01.wav
            giong-v02.wav
        worker.log               <- nhat ky chay (chung voi ban Seed-VC)

Dong co OpenVoice nam o:
    C:\\openvoice\\               <- repo myshell-ai/OpenVoice (clone)
        checkpoints_v2\\converter\\ <- config.json + checkpoint.pth (V2)
            (tai tu Hugging Face myshell-ai/OpenVoiceV2 — link S3 goc
             trong docs OpenVoice da chet: bucket khong ton tai nua.)

Chi dung giong cua nguoi trong team, co dong y. Khong clone giong nguoi
noi tieng hay nguoi khac.

Tai sao nhanh hon Seed-VC:
  - Seed-VC chay khuếch tán 25 buoc cho moi cua so 30 giay (+ Whisper
    ma hoa lai nguon moi ban). OpenVoice chi chay 1 lan truyen thang
    (feed-forward) cho ca doan audio — khong buoc lap, khong TTS.
  - Model nap 1 lan, source_se (dac trung giong goc) trich 1 lan,
    target_se (dac trung mau giong) trich 1 lan moi giong — khong nap
    lai, khong trich lai moi ban.
  - Tu v1.1.0 tro ve truoc, worker tuong OpenVoice giu nguyen thoi
    luong nen KHONG can khop sau moi ban — SAI: noi crossfade 50ms
    moi moi noi lam file ngan dan (0,45 giay voi file 19,5 phut),
    ban doi lech dan ve cuoi video. Tu v1.1.1 worker TU CAN KHOP
    khau hinh sau moi ban (giong Seed-VC tu v2.6): do lech diem bat
    dau + ti le dai/ngan so voi giong-goc.wav roi keo gian bang
    atempo (gioi han +-3%); can that bai chi canh bao, giu nguyen
    ban. Tat bang --khong-can-khop. Tu v1.1.2 cat doan CHONG 50ms
    nen goc lech da het tu buoc noi; tu can khop chi con la luoi
    an toan phong lech du. Tu v1.1.3 cho kiem tra mau (--kiem-tra)
    dem ca .wav/.mp3/.mp4/.m4a/.aac/.ogg (truoc chi dem .wav nen
    bao loi du da them mau .m4a — worker van tu doi sang .wav
    bang ffmpeg khi chay that). Tu v1.2.0 worker TU GHEP MUX sau
    moi ban xong: giong-vXX.wav + video-cam.mp4 -> da-mux/
    video-cam-vXX.mp4 (video copy nguyen -c:v copy, chi encode
    tieng AAC 128k) de OBS chay 1 nguon duy nhat, het lech do 2
    nguon khoi dong rieng nhau. Ghep loi chi canh bao, khong lam
    hong ban wav. Tu v1.2.3 worker chi ghep
    TRUOC toi da 3 ban vao da-mux/ (--mux-truoc N); ban sau OBS se
    ghep dan trong luc live va xoa file da phat — vi ghep het 106
    ban x 1,4 GB ~ 150 GB lam day o C: giua chung (gap 02/12/2026).
    Tu ban sua ngay 07/12/2026 worker MAC DINH KHONG ghep mux nua:
    file wav chi lam MAU de script OBS tron just-in-time (chi ban
    tron moi duoc phat, ban thuan khong bao gio len song). Muon ghep
    san thi chay voi --mux (toi da --mux-truoc N, mac dinh 3).
    --khong-mux giu de tuong thich cu.
    Tu v1.2.5 mau giong xep theo so tu nhien (1, 2, ... 10 thay vi
    1, 10, 11, 2...); file mau dich cao do trong _tam duoc kiem tra
    han voi mau goc (thay mau cung ten thi dich lai); file .tam.wav
    do dang khong tinh la mau. Tu v1.2.6 BO muc cao do +2, -2 (giong
    hut hoi): chi con (0, +1, -1) — 1 mau = 3 cap, 20 mau = 61 ban.
    Tu v1.3.0 gom het loi worker con lai (S1/S2/S3/S4, M1-M10,
    N2/N5/N6/M8): dich cao do loi thi bo so, state atomic, tu tao v01,
    kiem tra o truoc convert/mux, lockfile, dong bang cap.

Luu y:
  - OpenVoice V2 ra am thanh 22050 Hz. Worker tu doi ve 24000 Hz mono
    o buoc cuoi de moi file trong da-doi/ dong nhat voi ban Seed-VC.
  - Watermark mac dinh cua OpenVoice (chuoi "@MyShell" an trong audio)
    DUOC TAT: worker gat watermark_model = None sau khi khoi tao
    (khong truyen enable_watermark — constructor cua upstream
    khong nhan kwarg nay, truyen vao la loi TypeError).
  - Khong dung se_extractor.get_se cua OpenVoice (no chay Whisper VAD
    medium tren toan bo file goc — cham va thua). Worker goi thang
    converter.extract_se([file_wav]) tren mau sach 10-30 giay.
  - File goc dai: worker tu chia 2 phut/doan, convert tung doan roi
    noi lai bang crossfade 50ms (khong de tieng "tac" o moi noi).
    Tu v1.1.2 cac doan cat CHONG nhau 50ms o moi moi noi (nua truoc
    + nua sau ranh gioi) nen crossfade tron CUNG mot doan audio va
    tong do dai ra dung bang file goc — khong con ngan dan nhu cat
    ranh gioi chinh xac o v1.1.1 tro ve truoc.
  - Chat luong giong OpenVoice do duoc THAP HON Seed-VC (SECS 0.755
    so voi 0.868, WER 15.5% so voi 12.0% trong bang danh gia cua
    chinh Seed-VC) — ban nay doi toc do lay chat luong. Nghe thu
    v02 truoc khi chay ca batch.

Yeu cau truoc khi chay:
  1. Cai OpenVoice bang bang dieu khien OpenVoice (nut "Cai dat ngay"):
     Python 3.10, torch CUDA (dung chung moi truong Seed-VC),
     goi openvoice cai --no-deps + cac goi nho (librosa, soundfile,
     eng_to_ipa, inflect, unidecode, pypinyin, cn2an, jieba),
     checkpoint V2 tai tu Hugging Face. Giay phep: MIT.
  2. ffmpeg co san trong PATH.
  3. Thu file NGAN truoc (--test-30s), dung chay ngay file 30 phut.
"""

import argparse
import hashlib
import json
import math
import os
import re
import shutil
import subprocess
import sys
import threading
import time
import traceback
import wave

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

# ---------------------------------------------------------------- CONFIG
# Sua cac duong dan nay theo may cua ban. Chi sua o day, khong sua code duoi.
OPENVOICE_DIR = r"C:\openvoice"  # thu muc repo myshell-ai/OpenVoice
CHECKPOINT_DIR = r"C:\openvoice\checkpoints_v2\converter"  # config.json + checkpoint.pth (V2)
SOURCE_WAV = r"C:\OBS-AntiReplay\audio-doi-giong\giong-goc.wav"
TARGET_DIR = r"C:\OBS-AntiReplay\audio-doi-giong\mau-giong"
OUT_DIR = r"C:\OBS-AntiReplay\audio-doi-giong\da-doi"
VIDEO_GOC = r"C:\OBS-AntiReplay\audio-doi-giong\video-cam.mp4"  # video cam (v1.2.0: ghep mux)
MUX_DIR = r"C:\OBS-AntiReplay\audio-doi-giong\da-mux"  # video-cam-vXX.mp4 (v1.2.0)
MUX_TRUOC_MAC_DINH = 3  # v1.2.3: worker chi ghep truoc toi da N ban vao da-mux/
STATE_FILE = r"C:\OBS-AntiReplay\audio-doi-giong\trang-thai.json"
LOCK_FILE = r"C:\OBS-AntiReplay\audio-doi-giong\worker.lock"  # v1.3.0 (N2): khoa chong chay 2 worker
LOG_FILE = r"C:\OBS-AntiReplay\audio-doi-giong\worker.log"

TAU = 0.3                  # do manh doi giong (0.1 nhe - 0.7 manh); mac dinh 0.3
DOAN_GIAY = 120            # chia file goc thanh doan 120 giay roi convert tung doan
CROSSFADE_MS = 50          # crossfade khi noi cac doan (ms)
CHONG_LAP_GIAY = CROSSFADE_MS / 1000.0  # doan chong nhau 50ms o moi moi noi (v1.1.2)
OV_SR = 22050              # tan so lay mau ra cua OpenVoice V2 (doc tu config)
OUT_SR = 24000             # tan so lay mau file dich cuoi (dong nhat ban Seed-VC)

WORKER_VERSION = "1.3.18"   # bang dieu khien kiem tra so nay de bao worker cu
# Dich cao do mau giong (don vi: nua cung): moi vong lap lai 1 mau giong
# thi dich cao do 1 nac — formant dich theo nen am sac THAT SU khac
# (giong nhu nguoi khac nhung tuong tu), khong chi khac tieng on ngau
# nhien. Vong 1 dung giong goc (0), vong 2 +1, vong 3 -1, roi lap lai.
# Tu v1.2.6 (07/12/2026): BO vong +2, -2 (giong hut hoi khi tang cung)
# — 1 mau chi con 3 cap (0, +1, -1): 20 mau = 61 ban (v01 + 60),
# muon ~100 ban can 33 mau. KHONG them muc le 0,1 nac: ten file cache
# dung %+d nen 0,1...0,9 deu thanh dich+0.wav, de nhau, trung van tay.
# Tat bang --khong-doi-cao-do.
DICH_CAO_DO = [0, 1, -1]
CHIA_NHO_PHUT = 0          # 0 = convert nguyen file (worker tu chia 120 giay/doan);
                           # dat so phut > 0 de chia doan dai hon
NGHI_GIUA_CAC_BAN_GIAY = 5

# Trang thai dong co (nap 1 lan trong ca dot chay).
_CONVERTER = None
_SRC_SE = None
_SRC_SE_SIG = ""
_TARGET_SE = {}  # khoa file mau -> tensor target_se

# Co he thong (v1.3.0):
_HET_DIA = False  # S1: True khi phat hien het dia — vong lap chinh dung lai.
_DUNG = False     # M9: True khi user Ctrl+C — backfill trong finally se bo qua.

# ---------------------------------------------------------------- LOG
def log(msg):
    dong = "[%s] %s" % (time.strftime("%H:%M:%S"), msg)
    print(dong, flush=True)
    try:
        if os.path.exists(LOG_FILE) and os.path.getsize(LOG_FILE) > 5 * 1024 * 1024:
            # Xoay vong log: log cu -> worker.log.1 (khong de file lon mai).
            try:
                if os.path.exists(LOG_FILE + ".1"):
                    os.remove(LOG_FILE + ".1")
                os.replace(LOG_FILE, LOG_FILE + ".1")
            except Exception:
                pass
        with open(LOG_FILE, "a", encoding="utf-8") as f:
            f.write(dong + "\n")
    except Exception:
        try:
            os.makedirs(os.path.dirname(LOG_FILE), exist_ok=True)
            with open(LOG_FILE, "a", encoding="utf-8") as f:
                f.write(dong + "\n")
        except Exception:
            pass

# ---------------------------------------------------------------- FILE / KHOA (v1.3.0)
def _sha1_file(path, gioi_han=None):
    """SHA1 cua file (hoac `gioi_han` byte dau) — dung lam khoa cache
    (M2) va phat hien mau giong bi thay ma giu nguyen kich thuoc/mtime.
    Tra ve "" khi khong doc duoc."""
    try:
        h = hashlib.sha1()
        with open(path, "rb") as f:
            if gioi_han is None:
                while True:
                    b = f.read(1024 * 1024)
                    if not b:
                        break
                    h.update(b)
            else:
                h.update(f.read(gioi_han))
        return h.hexdigest()
    except Exception:
        return ""

def thu_lai(fn, lan=3, cho=1.0):
    """Thu lai 1 thao tac file (os.replace/os.remove) toi da `lan` lan,
    cach nhau `cho` giay (M7) — WinError 32 (file dang mo trong OBS)
    thi lan sau co the xong. Tra ve True neu xong, False neu het lan.
    FileNotFoundError coi nhu xong (xoa file khong co = xong)."""
    loi_cuoi = None
    for i in range(max(1, lan)):
        try:
            fn()
            return True
        except FileNotFoundError:
            return True
        except PermissionError as e:
            loi_cuoi = e
            if i < max(1, lan) - 1:
                log("File co the dang mo trong OBS (%s) — thu lai sau %.1f giay (%d/%d)."
                    % (e, cho, i + 1, lan))
        except Exception as e:
            loi_cuoi = e
            break  # loi vinh vien (duong dan sai, o loi...) — khong thu lai
        if i < max(1, lan) - 1:
            time.sleep(cho)
    if loi_cuoi is not None:
        log("CANH BAO: thao tac file that bai sau %d lan thu: %s" % (lan, loi_cuoi))
    return False

def xoa_thu_lai(path, lan=3, cho=1.0):
    """Xoa 1 file, thu lai theo M7. Tra ve True neu file da het
    (xoa duoc hoac von khong co)."""
    return thu_lai(lambda: os.remove(path), lan=lan, cho=cho)

def doi_ten_thu_lai(src, dst, lan=3, cho=1.0):
    """Doi ten file (os.replace), thu lai theo M7. Tra ve True neu xong."""
    return thu_lai(lambda: os.replace(src, dst), lan=lan, cho=cho)

def _la_file_ban(ten_file):
    """File co phai 1 ban giong THAT trong da-doi/ khong (S4): ten
    giong-v*.wav, LOAI file tam .tam. / .pcm. (can dong bo / dich cao
    do de sot) — file tam truoc day bi tinh la 1 ban roi mux thanh
    ten rac video-cam-vXX.wav.tam.mp4."""
    t = ten_file.lower()
    return (t.startswith("giong-v") and t.endswith(".wav")
            and ".tam." not in t and ".pcm." not in t)

def _kiem_tra_o_trong(thu_muc, can_byte, mo_ta):
    """Kiem tra o trong con du `can_byte` o o chua `thu_muc` khong (S1).
    Tra ve True neu du; thieu thi log LOI ro so GB con/can va tra False.
    Khong kiem tra duoc (vd thu muc chua co) thi cho chay tiep."""
    try:
        o_trong = shutil.disk_usage(thu_muc).free
    except Exception as e:
        log("CANH BAO: khong kiem tra duoc o trong (%s): %s — chay tiep." % (mo_ta, e))
        return True
    if o_trong < can_byte:
        log("LOI: het dia — o chi con %.2f GB, %s can toi thieu %.2f GB. "
            "Don file mux cu / xoa du lieu video cu roi chay lai worker."
            % (o_trong / (1024 ** 3), mo_ta, can_byte / (1024 ** 3)))
        return False
    return True

def _pid_con_song(pid):
    """Pid co con song khong (N2) — dung de biet lock cu la cua worker
    dang chay hay lock sot lai sau crash/taskkill."""
    try:
        os.kill(pid, 0)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        return True  # ton tai nhung khong co quyen hoi — coi nhu con song
    except Exception:
        return False

def _lay_lock():
    """Lay lock worker (N2): chi 1 worker chay 1 luc. File worker.lock
    ghi pid; lock cu ma pid da chet thi xoa roi lay. Tra ve True neu
    lay duoc lock. Khong tao duoc lock thi CANH BAO roi chay tiep
    (fail-open: tranh khoa chet ca batch vi loi quyen ghi)."""
    try:
        os.makedirs(os.path.dirname(LOCK_FILE), exist_ok=True)
    except Exception:
        pass
    try:
        if os.path.exists(LOCK_FILE):
            pid_cu = -1
            try:
                with open(LOCK_FILE, "r", encoding="utf-8") as f:
                    pid_cu = int(f.read().strip())
            except Exception:
                pid_cu = -1
            if pid_cu > 0 and _pid_con_song(pid_cu):
                log("LOI: da co worker dang chay (pid %d) — khong chay 2 worker "
                    "cung luc (de tranh dua state/file tam). Tat worker kia "
                    "roi chay lai." % pid_cu)
                return False
            log("Lock cu (pid %s) da chet — xoa lock cu roi chay tiep." % pid_cu)
            xoa_thu_lai(LOCK_FILE)
        with open(LOCK_FILE, "w", encoding="utf-8") as f:
            f.write(str(os.getpid()))
        return True
    except Exception as e:
        log("CANH BAO: khong tao duoc worker.lock: %s — chay tiep khong khoa." % e)
        return True

def _tha_lock():
    """Xoa worker.lock — chi xoa khi noi dung la pid cua chinh minh
    (khong xoa lock cua worker khac vo tinh lay sau)."""
    try:
        if os.path.exists(LOCK_FILE):
            with open(LOCK_FILE, "r", encoding="utf-8") as f:
                if f.read().strip() == str(os.getpid()):
                    xoa_thu_lai(LOCK_FILE)
    except Exception:
        pass

# ---------------------------------------------------------------- MAU GIONG
# File mau giong co the la .wav, .mp3, .mp4, .m4a (ghi am dien thoai thuong
# ra .mp4/.m4a/.mp3). Worker tu doi tat ca sang .wav bang ffmpeg truoc
# khi dua vao OpenVoice, nen ban cu bo file goc vao mau-giong la chay.
DINH_DANG_MAU_CHO_PHEP = (".wav", ".mp3", ".mp4", ".m4a", ".aac", ".ogg")

def _sap_xep_tu_nhien(chuoi):
    """Khoa sap xep tu nhien theo STEM (M1): bo duoi file truoc roi moi
    tach so — 'kb14.wav' dung truoc 'kb14(1).wav' (ky tu '(' < '.' nen
    sort ca duoi se dao nguoc). 'kb01' va 'kb1' ve cung khoa so (int
    bo so 0 thua), khoa phu la ten day du de thu tu on dinh, khong phu
    thuoc os.listdir. Tra ve (khoa_so, ten_day_du) de so sanh duoc."""
    goc = os.path.splitext(chuoi)[0]
    khoa = [int(p) if p.isdigit() else p.lower() for p in re.split(r"(\d+)", goc)]
    return (khoa, chuoi.lower())

def _danh_sach_mau_wav():
    """Danh sach duong dan .wav mau giong trong TARGET_DIR, sap xep tu
    nhien theo so — khong tinh file .tam.wav do dang (doi mau bi ngat
    giua chung de lai). Tra ve [] neu thu muc khong ton tai."""
    if not os.path.isdir(TARGET_DIR):
        return []
    return sorted(
        (os.path.join(TARGET_DIR, f) for f in os.listdir(TARGET_DIR)
         if f.lower().endswith(".wav") and ".tam." not in f.lower()),
        key=lambda p: _sap_xep_tu_nhien(os.path.basename(p)))

def doi_mau_sang_wav():
    """Doi moi file mau chua phai .wav trong TARGET_DIR sang .wav (ffmpeg)."""
    if not os.path.isdir(TARGET_DIR):
        return
    # v1.2.5: xoa file .tam.wav ton dong do lan doi truoc bi ngat giua
    # chung — khong thi no bi tinh la 1 mau giong (ten ket thuc .wav).
    try:
        ton = [f for f in os.listdir(TARGET_DIR)
               if f.lower().endswith(".tam.wav")]
        for f in ton:
            xoa_thu_lai(os.path.join(TARGET_DIR, f))
        if ton:
            log("Da xoa %d file .tam.wav ton dong trong mau-giong/." % len(ton))
    except Exception:
        pass
    for f in sorted(os.listdir(TARGET_DIR), key=_sap_xep_tu_nhien):
        goc = os.path.join(TARGET_DIR, f)
        ten, duoi = os.path.splitext(f)
        if not os.path.isfile(goc) or duoi.lower() == ".wav":
            continue
        if duoi.lower() not in DINH_DANG_MAU_CHO_PHEP:
            log("Bo qua file mau khong ho tro: %s" % f)
            continue
        dich = os.path.join(TARGET_DIR, ten + ".wav")
        if os.path.exists(dich):
            # Chi bo qua khi file .wav da co MOI HON file goc VA mo duoc —
            # ban doi do truoc day se de lai file .wav do (chi co ten ma
            # khong co du lieu) ma lan chay sau se tuong la xong.
            try:
                if os.path.getmtime(dich) >= os.path.getmtime(goc) and _wav_hop_le(dich):
                    continue
            except Exception:
                continue
        log("Doi mau %s -> wav..." % f)
        # Ghi ra file tam, chi doi ten thanh dich khi xong + mo duoc
        # (ffmpeg-skill W7): loi giua chung khong de lai file do.
        tam = dich + ".tam.wav"
        if chay_lenh(["ffmpeg", "-y", "-i", goc, "-vn", "-ac", "1",
                      "-ar", "24000", "-c:a", "pcm_s16le", tam],
                     "ffmpeg doi %s sang wav" % f, dich=tam) and _wav_hop_le(tam):
            if doi_ten_thu_lai(tam, dich):
                log("[OK] Da co %s" % os.path.basename(dich))
            else:
                log("LOI: khong ghi duoc %s (doi ten that bai)." % os.path.basename(dich))
                continue
        else:
            xoa_thu_lai(tam)
            log("LOI: khong doi duoc %s sang wav, bo qua mau nay." % f)

# ---------------------------------------------------------------- STATE
def doc_state():
    """Doc trang-thai.json, validate kieu (S2). File thieu/hong, hoac
    truong sai kieu, thi log CANH BAO ro truong nao roi dung mac dinh
    cho truong do — khong bao gio tra mac dinh lang le nhu truoc (lam
    worker bo qua mu toan bo ban cu). `next_voice_index` la truong chet
    (khong noi nao doc) nen khong dua vao mac dinh nua; state cu co
    thi doc len roi bo qua."""
    mac_dinh = {"next_number": 1, "da_dung": [], "cap_loi": [],
                "cap_danh_sach": None, "da_can": []}
    try:
        with open(STATE_FILE, "r", encoding="utf-8") as f:
            state = json.load(f)
    except FileNotFoundError:
        log("Chua co trang-thai.json — bat dau batch moi tu ban v01.")
        return dict(mac_dinh)
    except Exception as e:
        log("CANH BAO: trang-thai.json hong/khong doc duoc (%s) — bat dau lai "
            "tu ban v01, cac ban cu trong da-doi/ se duoc kiem tra truoc khi bo qua." % e)
        return dict(mac_dinh)
    if not isinstance(state, dict):
        log("CANH BAO: trang-thai.json khong phai dict (%s) — bat dau lai tu ban v01."
            % type(state).__name__)
        return dict(mac_dinh)
    for truong, kieu_mac_dinh in (("next_number", 1), ("da_dung", []),
                                  ("cap_loi", []), ("cap_danh_sach", None),
                                  ("da_can", [])):
        gia_tri = state.get(truong, kieu_mac_dinh)
        if truong == "next_number":
            if isinstance(gia_tri, bool) or not isinstance(gia_tri, int):
                log("CANH BAO: trang-thai.json: next_number sai kieu (%r) — dat lai 1."
                    % (gia_tri,))
                gia_tri = 1
        elif truong == "cap_danh_sach":
            if gia_tri is not None and not isinstance(gia_tri, list):
                log("CANH BAO: trang-thai.json: cap_danh_sach sai kieu — bo qua, se dong bang lai.")
                gia_tri = None
        else:
            if not isinstance(gia_tri, list):
                log("CANH BAO: trang-thai.json: %s sai kieu (%s) — dat lai rong."
                    % (truong, type(gia_tri).__name__))
                gia_tri = []
        mac_dinh[truong] = gia_tri
    if isinstance(state.get("source_sig"), str):
        mac_dinh["source_sig"] = state["source_sig"]
    return mac_dinh

def ghi_state(state):
    """Ghi trang-thai.json kieu atomic (S2): ghi file tam cung thu muc,
    flush + fsync, roi os.replace (co thu lai M7) — crash/mat dien giua
    luc ghi khong de lai file nua voi."""
    try:
        tam = STATE_FILE + ".tam"
        with open(tam, "w", encoding="utf-8") as f:
            json.dump(state, f, ensure_ascii=False, indent=2)
            f.flush()
            os.fsync(f.fileno())
        if not doi_ten_thu_lai(tam, STATE_FILE):
            log("CANH BAO: khong ghi duoc trang-thai.json (doi ten that bai).")
    except Exception as e:
        log("CANH BAO: khong ghi duoc trang-thai.json: %s" % e)

def _kw_khong_cua_so():
    """Windows: chay lenh con KHONG hien cua so cmd. Hai lop bao ve:
    CREATE_NO_WINDOW + STARTUPINFO wShowWindow=SW_HIDE (lop 2 phong
    truong hop lenh con tu mo cua so). getattr de chay duoc ca khi test
    tren Linux."""
    if os.name == "nt":
        kw = {"creationflags": getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)}
        si_cls = getattr(subprocess, "STARTUPINFO", None)
        if si_cls is not None:
            si = si_cls()
            si.dwFlags |= getattr(subprocess, "STARTF_USESHOWWINDOW", 0x00000001)
            si.wShowWindow = 0  # SW_HIDE
            kw["startupinfo"] = si
        return kw
    return {}

def lay_cac_cap(mau_giong):
    """Danh sach cac cap (mau giong, cao do) theo thu tu vong: het cac
    giong o cao do 0, roi vong +1, -1 (tu v1.2.6 bo +2, -2). Moi
    cap cho dung 1 ban — worker chi lam dung so cap nay, khong lap
    lai cap cu, nen moi ban co van tay khac nhau. Tat doi cao do
    (--khong-doi-cao-do) thi moi giong chi 1 cap (cao do 0)."""
    if "--khong-doi-cao-do" in sys.argv:
        return [(m, 0) for m in mau_giong]
    return [(m, d) for d in DICH_CAO_DO for m in mau_giong]


def chon_cap_tiep_theo(cap, da_dung, cap_loi=None):
    """Cap chua dung dau tien trong danh sach `cap` (thu tu vong).
    Bo qua ca cap da dung (da_dung) VA cap loi dich cao do (cap_loi —
    M3: cap loi da bi bo qua so, khong duoc dung lai o so sau).
    Tra ve None khi het cap."""
    cap_loi = cap_loi or set()
    for mau, cao_do in cap:
        khoa = (os.path.basename(mau), cao_do)
        if khoa not in da_dung and khoa not in cap_loi:
            return (mau, cao_do)
    return None


_MAU_LOG_CAP = re.compile(
    r"--- Ban \d+ / \d+: doi sang giong (.+?)"
    r"(?: \(cao do ([+-]?\d+) nua cung\))? ---")


def _cap_tu_log(can):
    """Doc worker.log (+ worker.log.1 neu co) lay `can` cap (ten mau,
    cao do) GAN NHAT da dung — de ban moi khong lap lai cap cu khi
    nguoi dung them mau giong giua chung. Log la nguon duy nhat biet
    cap cu dung gi (ten file giong-vXX.wav khong ghi cap)."""
    tat_ca = []
    for duong in (LOG_FILE + ".1", LOG_FILE):
        try:
            with open(duong, "r", encoding="utf-8", errors="replace") as f:
                for dong in f:
                    mm = _MAU_LOG_CAP.search(dong)
                    if mm:
                        tat_ca.append((mm.group(1), int(mm.group(2) or 0)))
        except Exception:
            pass
    return tat_ca[-can:] if can > 0 else []


def _cap_cu_theo_cach_cu(mau_giong, so_cuoi):
    """Tai hien cac cap da dung cho cac ban 2..`so_cuoi` theo cach cu
    (xoay giong theo chi so + dich cao do theo vong). Chi dung khi
    worker.log khong ghi du cac cap (log bi xoay vong) — dung khi so
    mau giong khong doi tu dau dot chay."""
    cap = []
    for so in range(2, so_cuoi + 1):
        if not mau_giong:
            break
        cap.append((os.path.basename(mau_giong[(so - 2) % len(mau_giong)]),
                    tinh_dich_cao_do(so, len(mau_giong))))
    return cap

# ---------------------------------------------------------------- FFMPEG
def _wav_hop_le(duong_dan, dai_toi_thieu=0.0):
    """Kiem tra file wav mo duoc bang wave + co du lieu (so frame > 0,
    do dai >= dai_toi_thieu giay). Dung de xac minh file ffmpeg vua ghi
    (ffmpeg-skill W6: file thieu/rong = that bai, du exit code 0)."""
    try:
        with wave.open(duong_dan, "rb") as w:
            n, sr = w.getnframes(), w.getframerate()
            return n > 0 and sr > 0 and (n / float(sr)) >= dai_toi_thieu
    except Exception:
        return False

def chay_lenh(cmd, mo_ta, dich=None, timeout=1800):
    """Chay lenh ffmpeg (luon -nostdin + an banner + chi log loi, theo
    ffmpeg-skill) + kiem tra file dich ton tai va > 0 byte khi xong.
    timeout mac dinh 1800 giay (nhu skill): ffmpeg treo tren file hong
    se dung lai thay vi treo worker vinh vien. Tra ve True khi xong."""
    if cmd and cmd[0] == "ffmpeg":
        cmd = ["ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error"] + cmd[1:]
    try:
        kq = subprocess.run(cmd, capture_output=True, text=True,
                            encoding="utf-8", errors="replace",
                            timeout=timeout, **_kw_khong_cua_so())
    except subprocess.TimeoutExpired:
        log("LOI: %s qua %d giay khong xong (timeout) — bo qua." % (mo_ta, timeout))
        log("Lenh: %s" % " ".join(cmd)[:1000])
        return False
    except Exception as e:
        log("LOI: khong chay duoc %s: %s" % (mo_ta, e))
        log("Lenh: %s" % " ".join(cmd)[:1000])
        return False
    if kq.returncode != 0:
        loi = ((kq.stderr or "") + (kq.stdout or "")).strip()
        log("LOI: %s that bai (ma %d): %s" % (mo_ta, kq.returncode, loi[-500:]))
        log("Lenh: %s" % " ".join(cmd)[:1000])
        return False
    if dich is not None:
        if not os.path.exists(dich) or os.path.getsize(dich) <= 0:
            log("LOI: %s xong nhung khong co file ra: %s" % (mo_ta, dich))
            return False
    return True

def _do_dai_giay(duong_dan):
    """Do dai file wav theo giay (chi doc header, khong decode). 0 neu loi."""
    try:
        with wave.open(duong_dan, "rb") as w:
            return w.getnframes() / float(w.getframerate() or 1)
    except Exception:
        return 0

def _tan_so_lay_mau(duong_dan):
    try:
        with wave.open(duong_dan, "rb") as w:
            return w.getframerate() or 24000
    except Exception:
        return 24000

def _khoa_file(path):
    """Khoa dinh danh file (duong dan + kich thuoc + ngay sua + sha1
    1 MB dau) — dung lam khoa cache target_se (M2) va phat hien file
    goc doi. Them hash de thay file cung kich thuoc trong cung 1 giay
    khong dung nham tensor cu."""
    try:
        st = os.stat(path)
        return (os.path.abspath(path), st.st_size, int(st.st_mtime),
                _sha1_file(path, gioi_han=1024 * 1024))
    except Exception:
        return (os.path.abspath(path), -1, -1, "")

# ---------------------------------------------------------------- DOI CAO DO
def tinh_dich_cao_do(so_ban, so_giong):
    """Muc dich cao do (nua cung) cho ban so `so_ban` khi co `so_giong`
    mau giong xoay vong. Ban v01 la giong goc (khong convert); vong
    dau tien cua moi giong (v02-v04 voi 3 giong) dich 0, moi vong sau
    dich theo DICH_CAO_DO lap lai. Tra ve 0 khi tat doi cao do."""
    if "--khong-doi-cao-do" in sys.argv:
        return 0
    vong = max(0, so_ban - 2) // max(1, so_giong)
    return DICH_CAO_DO[vong % len(DICH_CAO_DO)]

def _sidecar_dich(dich):
    """Duong dan file sidecar JSON cua file dich cao do `dich` (M2):
    <ten>-dich+N.wav.json — ghi size + mtime + do dai + sha1 cua mau
    goc luc dich, de lan sau biet cache co con dung mau goc do khong."""
    return dich + ".json"

def _doc_sidecar_dich(dich):
    try:
        with open(_sidecar_dich(dich), "r", encoding="utf-8") as f:
            du_lieu = json.load(f)
        if isinstance(du_lieu, dict):
            return du_lieu
    except Exception:
        pass
    return None

def _ghi_sidecar_dich(dich, mau_wav):
    """Ghi sidecar cho file dich vua tao xong (M2)."""
    try:
        st = os.stat(mau_wav)
        du_lieu = {"mau": os.path.basename(mau_wav),
                   "size": st.st_size,
                   "mtime": int(st.st_mtime),
                   "dai": _do_dai_giay(mau_wav),
                   "sha1": _sha1_file(mau_wav)}
        with open(_sidecar_dich(dich), "w", encoding="utf-8") as f:
            json.dump(du_lieu, f, ensure_ascii=False)
    except Exception as e:
        log("CANH BAO: khong ghi duoc sidecar %s: %s" % (_sidecar_dich(dich), e))

def _cache_dich_con_han(dich, mau_wav):
    """File dich cao do cu co con dung duoc khong (M2): sidecar phai
    khop mau goc hien tai (size + mtime + do dai + sha1) VA do dai file
    dich phai ~ bang do dai mau goc (±0,05 giay) VA mo duoc. Cache cu
    tu v1.2.6 (khong co sidecar) coi nhu het han — dich lai 1 lan."""
    try:
        if not os.path.exists(dich) or os.path.getsize(dich) <= 0:
            return False
        if not _wav_hop_le(dich):
            return False
        du_lieu = _doc_sidecar_dich(dich)
        if du_lieu is None:
            return False
        st = os.stat(mau_wav)
        if (du_lieu.get("size") != st.st_size
                or du_lieu.get("mtime") != int(st.st_mtime)
                or du_lieu.get("sha1") != _sha1_file(mau_wav)):
            return False
        dai_mau = _do_dai_giay(mau_wav)
        dai_dich = _do_dai_giay(dich)
        if dai_mau > 0 and abs(dai_dich - dai_mau) > 0.05:
            return False
        return True
    except Exception:
        return False

def dich_cao_do_mau(mau_wav, nua_cung, thu_muc_tam):
    """Dich cao do file mau giong `nua_cung` nua cung (co the am) bang
    ffmpeg, giu nguyen do dai: asetrate doi cao do (formant dich theo)
    roi atempo bu lai toc do.
    Tra ve duong dan file dich, hoac file goc neu nua_cung = 0.
    Tra ve None khi dich THAT BAI (M3) — vong lap se retry 1 lan roi bo
    qua so do, KHONG dung mau goc pitch 0 thay the (lam trung van tay
    voi ban pitch-0 cua cung mau ma log khong bao ro)."""
    if not nua_cung:
        return mau_wav
    ti_le = 2.0 ** (nua_cung / 12.0)
    ten = "%s-dich%+d.wav" % (os.path.splitext(os.path.basename(mau_wav))[0], nua_cung)
    dich = os.path.join(thu_muc_tam, ten)
    if os.path.exists(dich):
        # M2: chi dung lai file dich cu khi sidecar khop mau goc hien
        # tai (size + mtime + do dai + sha1) — thay mau cung ten ma giu
        # nguyen mtime (khoi phuc tu backup, chep tu dien thoai) thi
        # cache cu khong thang nua; cache tu v1.2.6 khong co sidecar
        # nen dich lai 1 lan.
        if _cache_dich_con_han(dich, mau_wav):
            return dich
        xoa_thu_lai(dich)
        xoa_thu_lai(_sidecar_dich(dich))
    sr = _tan_so_lay_mau(mau_wav)
    # Ghi ra file tam, chi doi ten khi xong + mo duoc + giu dung do dai
    # (ffmpeg-skill W6/W7 — nhu doi_mau_sang_wav). File tam duoc don
    # trong finally (S4) tren MOI duong thoat, ke ca loi.
    tam = dich + ".tam.wav"
    try:
        ok = chay_lenh(
            ["ffmpeg", "-y", "-i", mau_wav, "-af",
             "asetrate=%d*%.6f,aresample=%d,atempo=%.6f" % (sr, ti_le, sr, 1.0 / ti_le),
             tam],
            "dich cao do mau %s %+d nua cung" % (os.path.basename(mau_wav), nua_cung),
            dich=tam)
        if not ok or not _wav_hop_le(tam):
            log("CANH BAO: dich cao do that bai (cap %s %+d) — bo qua ban nay, "
                "khong dung mau goc thay the."
                % (os.path.basename(mau_wav), nua_cung))
            return None
        dai_goc = _do_dai_giay(mau_wav)
        dai_moi = _do_dai_giay(tam)
        if dai_goc > 0 and abs(dai_moi - dai_goc) > 0.05:
            log("CANH BAO: dich cao do lech do dai (%.2f giay so voi %.2f) — cap %s %+d "
                "that bai, bo qua ban nay, khong dung mau goc thay the."
                % (dai_moi, dai_goc, os.path.basename(mau_wav), nua_cung))
            return None
        if not doi_ten_thu_lai(tam, dich):
            log("CANH BAO: dich cao do that bai (khong doi ten duoc %s) — cap %s %+d, "
                "bo qua ban nay."
                % (os.path.basename(tam), os.path.basename(mau_wav), nua_cung))
            return None
        _ghi_sidecar_dich(dich, mau_wav)
        return dich
    finally:
        # S4: don file tam tren moi duong loi (ffmpeg loi, lech do dai,
        # doi ten loi) — truoc day duong os.replace loi de sot .tam.wav.
        if os.path.exists(tam):
            xoa_thu_lai(tam)

# ---------------------------------------------------------------- CHIA / NOI
def chia_file_doan(source, thu_muc_tam, giay):
    """Chia source thanh cac doan `giay` giay CHONG nhau 50ms o moi moi
    noi (doan i lay them 25ms truoc ranh + 25ms sau ranh), tra ve danh
    sach file doan. V1.1.2: cat kieu cu (ranh gioi chinh xac) + noi
    crossfade 50ms lam file ngan dan 50ms/moi noi (0,45 giay voi file
    19,5 phut); cat chong thi crossfade tron CUNG mot doan audio
    (duoc convert 2 lan, 1 lan moi doan) nen tong do dai ra dung bang
    file goc. -ss dat TRUOC -i: chinh xac voi file WAV (khong co
    keyframe, seek theo byte) va nhanh hon -ss sau -i rat nhieu."""
    # Xoa doan cu truoc khi chia — neu khong, file moi ngan hon file cu
    # se keo theo doan thua cua lan chia truoc, file noi se chua audio
    # cua VIDEO CU o cuoi (loi vua gap 21/11 o ban Seed-VC).
    for f in os.listdir(thu_muc_tam):
        if f.startswith("doan-ov-") and f.endswith(".wav"):
            xoa_thu_lai(os.path.join(thu_muc_tam, f))
    try:
        with wave.open(source, "rb") as w:
            dai_goc = w.getnframes() / float(w.getframerate())
    except Exception:
        dai_goc = 0.0
    if dai_goc <= 0:
        # Khong doc duoc do dai: roi ve cach cu (segment muxer, ranh
        # gioi chinh xac) — file noi se ngan dan 50ms/moi noi nhung
        # tu can khop v1.1.1 se bu lai sau khi xong ban.
        log("Khong doc duoc do dai file goc — chia bang segment muxer (khong chong).")
        mau = os.path.join(thu_muc_tam, "doan-ov-%03d.wav")
        ok = chay_lenh(
            ["ffmpeg", "-y", "-i", source, "-f", "segment",
             "-segment_time", str(giay), "-c:a", "pcm_s16le", mau],
            "chia file %s giay/doan" % giay,
        )
        if not ok:
            return []
        return sorted(
            os.path.join(thu_muc_tam, f)
            for f in os.listdir(thu_muc_tam)
            if f.startswith("doan-ov-") and f.endswith(".wav")
        )
    n_doan = int(math.ceil(dai_goc / giay))
    nua_chong = CHONG_LAP_GIAY / 2.0
    ds = []
    for i in range(n_doan):
        bat_dau = 0.0 if i == 0 else max(0.0, i * giay - nua_chong)
        ket_thuc = dai_goc if i == n_doan - 1 else min(dai_goc, (i + 1) * giay + nua_chong)
        doan = os.path.join(thu_muc_tam, "doan-ov-%03d.wav" % i)
        ok = chay_lenh(
            ["ffmpeg", "-y", "-ss", "%.3f" % bat_dau, "-i", source,
             "-t", "%.3f" % (ket_thuc - bat_dau), "-c:a", "pcm_s16le", doan],
            "cat doan %d (%.1f-%.1f giay)" % (i, bat_dau, ket_thuc),
        )
        if not ok:
            return []
        ds.append(doan)
    # Xac minh (ffmpeg-skill W6): tong do dai cac doan phai ~ bang file
    # goc CONG phan chong (50ms moi moi noi). Neu thieu doan, file noi
    # se ngan hon ma khong ai biet.
    try:
        tong = 0.0
        for d in ds:
            with wave.open(d, "rb") as w:
                tong += w.getnframes() / float(w.getframerate())
        du_kien = dai_goc + CHONG_LAP_GIAY * (len(ds) - 1)
        if ds and abs(tong - du_kien) > 1.0:
            log("CANH BAO: tong do dai cac doan (%.1f giay) lech du kien (%.1f giay) — "
                "file noi co the thieu audio." % (tong, du_kien))
    except Exception:
        pass
    return ds

def noi_cac_doan(danh_sach_file, dich):
    """Noi cac file wav thanh 1 file bang ffmpeg concat demuxer
    (du phong khi khong co numpy/soundfile de crossfade)."""
    thu_muc_tam = os.path.join(os.path.dirname(dich), "_tam")
    os.makedirs(thu_muc_tam, exist_ok=True)
    danh_sach_txt = os.path.join(thu_muc_tam, "noi-ov.txt")
    with open(danh_sach_txt, "w", encoding="utf-8") as f:
        for p in danh_sach_file:
            # Duong dan ghi theo dau / (KHONG dung \ cua Windows):
            # concat demuxer doc C:\... thanh protocol "C:" va bao loi
            # "Protocol not found" (da chung minh bang test 21/11).
            f.write("file '%s'\n" % p.replace("\\", "/").replace("'", "'\\''"))
    # Giu -c:a pcm_s16le (khong dung -c copy du skill uu tien lossless):
    # cac doan co the khac tan so lay mau nhau, -c copy noi file tan
    # so tron lan se hong; pcm -> pcm nen noi dung khong doi.
    return chay_lenh(
        ["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", danh_sach_txt,
         "-c:a", "pcm_s16le", dich],
        "noi %d doan thanh file hoan chinh" % len(danh_sach_file),
        dich=dich,
    )

def noi_cac_doan_crossfade(danh_sach_file, dich, crossfade_ms=CROSSFADE_MS):
    """Noi cac doan wav (22050 Hz) thanh 1 file voi crossfade o moi noi,
    tranh tieng "tac" khi cat giua cau. Tu v1.1.2 cac doan cat CHONG
    nhau 50ms nen vung crossfade la CUNG mot doan audio (convert 2
    lan) — tong do dai ra dung bang file goc, khong ngan dan. Neu
    thieu numpy/soundfile thi roi xuong noi thang bang ffmpeg
    (noi_cac_doan). Tra ve True/False."""
    try:
        import numpy as np
        import soundfile as sf
    except Exception as e:
        log("Khong co numpy/soundfile (%s) — noi thang bang ffmpeg, khong crossfade." % e)
        return noi_cac_doan(danh_sach_file, dich)
    try:
        du_lieu = []
        sr = None
        for p in danh_sach_file:
            x, sr_doc = sf.read(p, dtype="float32", always_2d=False)
            if sr is None:
                sr = sr_doc
            if sr_doc != sr:
                log("CANH BAO: doan %s tan so %d khac %d — bo qua doan nay."
                    % (os.path.basename(p), sr_doc, sr))
                continue
            if x.ndim > 1:
                x = x.mean(axis=1)
            du_lieu.append(np.asarray(x, dtype=np.float64))
        if not du_lieu:
            return False
        if len(du_lieu) == 1:
            sf.write(dich, du_lieu[0].astype(np.float32), sr, subtype="PCM_16")
            return _wav_hop_le(dich)
        chong = max(1, int(sr * crossfade_ms / 1000.0))
        ket = du_lieu[0]
        for tiep in du_lieu[1:]:
            n = min(chong, len(ket), len(tiep))
            if n > 1:
                len_xuong = np.linspace(1.0, 0.0, n)
                len_len = np.linspace(0.0, 1.0, n)
                ket[-n:] = ket[-n:] * len_xuong + tiep[:n] * len_len
                ket = np.concatenate([ket, tiep[n:]])
            else:
                ket = np.concatenate([ket, tiep])
        sf.write(dich, ket.astype(np.float32), sr, subtype="PCM_16")
        return _wav_hop_le(dich)
    except Exception as e:
        log("LOI noi crossfade: %s — thu noi thang bang ffmpeg." % e)
        return noi_cac_doan(danh_sach_file, dich)

# ---------------------------------------------------------------- OPENVOICE
def khoi_dong_openvoice():
    """Nap model OpenVoice V2 1 lan cho ca dot chay. Tra ve converter
    hoac None khi loi (da log ly do). Watermark TAT (gat
    watermark_model = None sau khi khoi tao) — audio ra khong bi gan
    chuoi "@MyShell" an."""
    global _CONVERTER
    if _CONVERTER is not None:
        return _CONVERTER
    if not os.path.isdir(OPENVOICE_DIR):
        log("LOI: khong thay thu muc OpenVoice: %s" % OPENVOICE_DIR)
        log("Chay bang dieu khien OpenVoice, buoc 1 'Cai dat ngay' truoc.")
        return None
    cfg = os.path.join(CHECKPOINT_DIR, "config.json")
    ckpt = os.path.join(CHECKPOINT_DIR, "checkpoint.pth")
    for p, ten in [(cfg, "config.json"), (ckpt, "checkpoint.pth")]:
        if not os.path.exists(p):
            log("LOI: khong thay %s: %s" % (ten, p))
            log("Chay bang dieu khien OpenVoice, buoc 1 'Cai dat ngay' de tai checkpoint V2.")
            return None
    if OPENVOICE_DIR not in sys.path:
        sys.path.insert(0, OPENVOICE_DIR)
    try:
        import torch
    except Exception as e:
        log("LOI: khong import duoc torch: %s" % e)
        log("OpenVoice dung chung Python 3.10 + torch cua Seed-VC — cai lai torch hoac chay bang dieu khien.")
        return None
    try:
        from openvoice.api import ToneColorConverter
    except Exception as e:
        log("LOI: khong import duoc openvoice.api: %s" % e)
        log("Kiem tra thu muc %s co dung repo myshell-ai/OpenVoice khong, va cac goi nho da cai chua." % OPENVOICE_DIR)
        return None
    thiet_bi = "cuda:0" if torch.cuda.is_available() else "cpu"
    if thiet_bi == "cpu":
        log("[CANH BAO] Khong thay GPU CUDA — OpenVoice se chay CPU (rat cham). Kiem tra driver NVIDIA + torch CUDA.")
    try:
        # Tat watermark: KHONG truyen enable_watermark vao constructor.
        # ToneColorConverter.__init__ chuyen het **kwargs len lop cha
        # OpenVoiceBaseClass, lop cha khong nhan kwarg nay nen loi
        # TypeError (gap tren may that 27/11 — kiem tra truoc do cua
        # toi chi doc dong kwargs.get ma bo sot dong super().__init__).
        # Mat khac, de mac dinh thi constructor se `import wavmark` +
        # tai model watermark tu Hugging Face — phi, vi ta khong dung
        # no. Chan bang module gia (chi can load_model().to()), khoi
        # tao xong gat watermark_model = None — convert() tra am thanh
        # nguyen ven khi watermark_model is None (add_watermark).
        import types as _types
        if "wavmark" not in sys.modules:
            _wm = _types.ModuleType("wavmark")
            class _MoHinhGia:
                def to(self, _thiet_bi):
                    return self
            _wm.load_model = lambda *a, **k: _MoHinhGia()
            sys.modules["wavmark"] = _wm
        conv = ToneColorConverter(cfg, device=thiet_bi)
        conv.watermark_model = None
        conv.load_ckpt(ckpt)
    except Exception as e:
        log("LOI: khong nap duoc model OpenVoice V2: %s" % e)
        return None
    try:
        ten_gpu = torch.cuda.get_device_name(0) if torch.cuda.is_available() else ""
    except Exception:
        ten_gpu = ""
    log("OpenVoice V2 da nap xong (device %s%s, watermark TAT, tau %.2f)."
        % (thiet_bi, (" — " + ten_gpu) if ten_gpu else "", TAU))
    _CONVERTER = conv
    return conv

def lay_source_se(conv, source=SOURCE_WAV):
    """Trich dac trung giong GOC (source_se) 1 lan cho ca dot chay, tu
    30 giay dau cua file goc. Khong dung get_se cua OpenVoice (no chay
    Whisper VAD medium tren toan bo file — cham va thua): goi thang
    converter.extract_se tren doan 30 giay da cat san."""
    global _SRC_SE, _SRC_SE_SIG
    try:
        st = os.stat(source)
        sig = "%d-%d" % (st.st_size, int(st.st_mtime))
    except Exception:
        sig = ""
    if _SRC_SE is not None and sig and sig == _SRC_SE_SIG:
        return _SRC_SE
    thu_muc_tam = os.path.join(OUT_DIR, "_tam")
    os.makedirs(thu_muc_tam, exist_ok=True)
    mau_30s = os.path.join(thu_muc_tam, "nguon-30s.wav")
    if not chay_lenh(["ffmpeg", "-y", "-i", source, "-t", "30",
                      "-ac", "1", "-c:a", "pcm_s16le", mau_30s],
                     "cat 30 giay dau file goc de trich source_se", dich=mau_30s):
        return None
    try:
        se = conv.extract_se([mau_30s])
    except Exception as e:
        log("LOI: khong trich duoc source_se: %s" % e)
        return None
    _SRC_SE = se
    _SRC_SE_SIG = sig
    log("Da trich source_se tu 30 giay dau file goc (dung chung cho moi ban).")
    return se

def lay_target_se(conv, mau_wav):
    """Trich dac trung mau giong (target_se) — 1 lan moi file mau
    (file dich cao do co ten rieng nen moi cap giong x cao do co
    target_se rieng — an toan van tay). Khong dung get_se cua
    OpenVoice (Whisper VAD thua): mau 10-30 giay da sach san."""
    khoa = _khoa_file(mau_wav)
    if khoa in _TARGET_SE:
        return _TARGET_SE[khoa]
    try:
        se = conv.extract_se([mau_wav])
    except Exception as e:
        log("LOI: khong trich duoc target_se tu %s: %s" % (os.path.basename(mau_wav), e))
        return None
    _TARGET_SE[khoa] = se
    return se

def _convert_co_timeout(conv, source, tgt_se, dich):
    """Chay conv.convert() trong thread + timeout theo do dai doan (N6):
    doan 120 giay -> timeout 600 giay (5x do dai). GPU treo thi worker
    khong treo vinh vien nua. Thread treo khong giet duoc (daemon, chet
    theo tien trinh) — log ro doan nao treo de biet. Tra ve True neu
    convert xong (khong bao gom kiem tra file ra — convert_mot_file
    kiem tra rieng)."""
    dai_doan = _do_dai_giay(source)
    timeout = max(600.0, dai_doan * 5.0)
    ket = {}

    def _chay():
        try:
            conv.convert(source, _SRC_SE, tgt_se, output_path=dich, tau=TAU, message="")
            ket["ok"] = True
        except Exception:
            ket["loi"] = traceback.format_exc()

    luong = threading.Thread(target=_chay, daemon=True)
    luong.start()
    luong.join(timeout)
    if luong.is_alive():
        log("LOI convert %s: qua %d giay khong xong (timeout) — bo qua ban nay. "
            "Tien trinh convert co the van chay ngam (GPU treo)."
            % (os.path.basename(source), int(timeout)))
        return False
    if "loi" in ket:
        log("LOI convert %s:\n%s" % (os.path.basename(source), ket["loi"][-1500:]))
        return False
    return ket.get("ok", False)

def convert_mot_file(source, target, out_dir, tien_do=None):
    """Convert 1 file (thuong la 1 doan 120 giay) sang 1 giong dich.
    Tra ve duong dan file wav ra (22050 Hz) hoac None khi loi.
    source_se trich 1 lan o main(); target_se trich 1 lan moi mau."""
    global _SRC_SE
    conv = _CONVERTER if _CONVERTER is not None else khoi_dong_openvoice()
    if conv is None:
        return None
    if _SRC_SE is None:
        # Du phong: goi truc tiep (test 30s) thi source_se lay tu chinh
        # file source truyen vao (la doan 30 giay).
        _SRC_SE = lay_source_se(conv, source)
        if _SRC_SE is None:
            return None
    tgt_se = lay_target_se(conv, target)
    if tgt_se is None:
        return None
    os.makedirs(out_dir, exist_ok=True)
    dich = os.path.join(out_dir, "ov-out.wav")
    if not _convert_co_timeout(conv, source, tgt_se, dich):
        return None
    if not _wav_hop_le(dich):
        log("LOI convert %s: khong co file ra hop le." % os.path.basename(source))
        return None
    if tien_do:
        try:
            tien_do(100)
        except Exception:
            pass
    return dich

# ---------------------------------------------------------------- CONVERT 1 BAN
def convert_ban(source, target, dich_cuoi, thu_muc_tam, tien_do=None):
    """Convert 1 ban day du: chia file goc thanh doan 120 giay CHONG
    50ms, convert tung doan bang OpenVoice, noi lai crossfade 50ms
    — tong do dai ra dung bang file goc (tu v1.1.2). OpenVoice giu
    nguyen thoi luong TUNG DOAN (sample-exact); tu can khop khau
    hinh sau moi ban (v1.1.1) van chay de phong lech du.
    tien_do(pct_0_100): tien do cua ca ban (chia deu cho cac doan)."""
    doan_giay = DOAN_GIAY
    if CHIA_NHO_PHUT > 0:
        doan_giay = CHIA_NHO_PHUT * 60
    doan = chia_file_doan(source, thu_muc_tam, doan_giay)
    if not doan:
        return False
    da_doi_doan = []
    noi_22050 = os.path.join(thu_muc_tam, "ov-noi-22050.wav")
    try:
        n_doan = len(doan)
        for i, d in enumerate(doan):
            tmp_out = os.path.join(thu_muc_tam, "ov-out-%03d" % i)
            os.makedirs(tmp_out, exist_ok=True)

            def _tien_do_doan(pct, _i=i, _n=n_doan):
                if tien_do:
                    tien_do(int((_i + pct / 100.0) / _n * 100))

            ket_qua = convert_mot_file(d, target, tmp_out, tien_do=_tien_do_doan)
            if ket_qua is None:
                return False
            da_doi_doan.append(ket_qua)
        if not noi_cac_doan_crossfade(da_doi_doan, noi_22050):
            return False
        # Doi ve 24000 Hz mono de dong nhat voi ban Seed-VC trong da-doi/.
        ok = chay_lenh(["ffmpeg", "-y", "-i", noi_22050, "-ar", str(OUT_SR),
                        "-ac", "1", "-c:a", "pcm_s16le", dich_cuoi],
                       "doi ban ve %d Hz" % OUT_SR, dich=dich_cuoi)
        if not ok:
            return False
        # Xac minh do dai ~ bang file goc (OpenVoice khong doi do dai).
        try:
            dai_goc = _do_dai_giay(source)
            dai_moi = _do_dai_giay(dich_cuoi)
            if dai_goc > 0 and abs(dai_moi - dai_goc) > 2.0:
                log("CANH BAO %s: do dai %.1f giay (goc %.1f) — lech %.1f giay."
                    % (os.path.basename(dich_cuoi), dai_moi, dai_goc, dai_moi - dai_goc))
        except Exception:
            pass
        log("Xong noi ban — tong do dai dung bang goc (cat chong 50ms); tu can khop van chay sau khi xong ban.")
        return True
    finally:
        # S4: don file tam tren MOI duong thoat (ke ca loi giua chung) —
        # truoc day chi don o nhanh thanh cong, nhanh loi de lai doan
        # ov-out-* / ov-noi-22050.wav trong _tam.
        for p in list(doan) + list(da_doi_doan):
            if os.path.exists(p):
                xoa_thu_lai(p)
        if os.path.exists(noi_22050):
            xoa_thu_lai(noi_22050)
        for i in range(len(doan)):
            shutil.rmtree(os.path.join(thu_muc_tam, "ov-out-%03d" % i), ignore_errors=True)

# ---------------------------------------------------------------- CAN DONG BO
# Che do --dong-bo: can cac ban da doi san tu ban worker cu (v1.1.0 tro
# ve truoc, hoac ban Seed-VC) — khong convert lai. Tu v1.1.1 main() goi
# ham nay sau MOI ban moi xong, nen ban moi ra da khop san.
def doc_envelope_wav(duong_dan, cua_so_ms=10):
    """Doc file wav -> (envelope RMS moi cua_so_ms, sample_rate).
    Envelope chi giu NHIP DO (to/nho theo thoi gian) nen 2 ban cung loi
    noi nhung khac giong van so duoc voi nhau. Tra ve (None, 0) neu loi."""
    try:
        import numpy as np
    except Exception as e:
        log("Khong co numpy, bo qua can dong bo: %s" % e)
        return None, 0
    try:
        with wave.open(duong_dan, "rb") as w:
            n = w.getnframes()
            sr = w.getframerate()
            ch = w.getnchannels()
            sw = w.getsampwidth()
            raw = w.readframes(n)
    except Exception as e:
        log("Khong doc duoc %s: %s" % (duong_dan, e))
        return None, 0
    if sw == 2:
        x = np.frombuffer(raw, dtype=np.int16).astype(np.float64)
    elif sw == 4:
        x = np.frombuffer(raw, dtype=np.int32).astype(np.float64) / 2147483648.0
    else:
        return None, 0
    if ch > 1:
        x = x.reshape(-1, ch).mean(axis=1)
    hop = max(1, int(sr * cua_so_ms / 1000))
    m = len(x) // hop
    if m < 200:  # audio ngan hon ~2 giay: khong du du lieu de do
        return None, 0
    x = x[:m * hop].reshape(m, hop)
    env = np.sqrt((x ** 2).mean(axis=1))
    return env, sr

def tim_do_lech(env_goc, env_doi, cua_so_ms=10, gioi_han_giay=2.0):
    """Tim do lech thoi gian giua 2 envelope. Tra ve so giay:
    > 0 nghia la ban DOI CHAM hon ban goc (noi muon hon),
    < 0 nghia la ban DOI NHANH hon ban goc. Chi tim trong +-2 giay."""
    import numpy as np
    a = env_goc - env_goc.mean()
    b = env_doi - env_doi.mean()
    if float(np.dot(a, a)) == 0 or float(np.dot(b, b)) == 0:
        return 0.0
    gioi_han = int(gioi_han_giay * 1000 / cua_so_ms)
    tot_nhat, lech_tot = -1e18, 0
    for lag in range(-gioi_han, gioi_han + 1):
        if lag >= 0:
            aa, bb = a[:len(a) - lag] if lag else a, b[lag:]
        else:
            aa, bb = a[-lag:], b[:len(b) + lag]
        n = min(len(aa), len(bb))
        if n < 100:
            continue
        # Chia cho n (tuong quan chuan hoa theo do dai cua so) — neu khong,
        # cua so cang dai cang co tich lon, uoc luong lech bi keo ve 0.
        c = float(np.dot(aa[:n], bb[:n])) / n
        if c > tot_nhat:
            tot_nhat, lech_tot = c, lag
    return lech_tot * cua_so_ms / 1000.0

def _quyet_dinh_can_khop(lech, he_so, dai_goc):
    """Quyet dinh co can chinh lip-sync khong (M4): lech CUOI FILE =
    |lech dau| + |he_so - 1| x do dai goc. < 0,05 giay thi bo qua
    (khong can chinh). He so gian/nen chi cho phep ±1% — vuot thi bao
    loi (khong cat/dem bu) vi atempo khong sua duoc lech lon, cat/dem
    chi lam mat audio o cuoi. Tra ve (hanh_dong, lech_cuoi) voi
    hanh_dong la "bo_qua" / "can" / "loi"."""
    lech_cuoi = abs(lech) + abs(he_so - 1.0) * dai_goc
    if lech_cuoi < 0.05:
        return "bo_qua", lech_cuoi
    if not (0.99 <= he_so <= 1.01):
        return "loi", lech_cuoi
    return "can", lech_cuoi

def can_dong_bo_audio(goc, dich):
    """Can ban audio da doi (dich) cho khop ban goc (goc):
    do do lech diem bat dau (tuong quan envelope) + ti le dai, roi dung
    ffmpeg cat/delay dau file va gian/nen thoi gian (atempo) ve dung do
    dai goc, chen them/chinh xac tung mau. Chi can khi lech CUOI FILE
    >= 0,05 giay (M4); he so gian/nen vuot ±1% thi bao loi thay vi
    cat/dem bu. File tam .pcm.wav/.tam.wav duoc don trong finally (S4)
    tren moi duong thoat. Tra ve True khi xong."""
    ten = os.path.basename(dich)
    tam_pcm = None
    tam = None
    try:
        # File wav dang float (format 3) — module wave cua Python chi doc
        # duoc PCM (format 1) nen can dong bo doc khong duoc ("unknown
        # format: 3") va bo qua ca buoc. Doi sang pcm_s16le truoc khi do.
        try:
            with wave.open(dich, "rb") as _w:
                pass
        except Exception:
            tam_pcm = dich + ".pcm.wav"
            if chay_lenh(["ffmpeg", "-y", "-i", dich, "-c:a", "pcm_s16le", tam_pcm],
                         "doi %s sang PCM16 de can khop khau hinh" % ten, dich=tam_pcm):
                if not doi_ten_thu_lai(tam_pcm, dich):
                    log("Bo qua can dong bo %s: khong ghi duoc file PCM." % ten)
                    return False
            else:
                return False
        env_goc, _ = doc_envelope_wav(goc)
        env_doi, _ = doc_envelope_wav(dich)
        if env_goc is None or env_doi is None:
            log("Bo qua can dong bo %s (khong do duoc envelope)." % ten)
            return False
        try:
            with wave.open(goc, "rb") as w:
                n_goc, sr_goc = w.getnframes(), w.getframerate()
            with wave.open(dich, "rb") as w:
                n_doi, sr_doi = w.getnframes(), w.getframerate()
        except Exception as e:
            log("Bo qua can dong bo %s: %s" % (ten, e))
            return False
        dai_goc = n_goc / float(sr_goc)
        # Dung tan so lay mau RIENG cua file dich — truoc day lay sr_goc cho
        # ca hai, neu file dich ra 22050 Hz ma goc la 24000 Hz thi tinh sai
        # do dai ~8% va he so gian/nen sai theo.
        dai_doi = n_doi / float(sr_doi)
        lech = tim_do_lech(env_goc, env_doi)
        # M4: 2 nhanh if/else cu giong het nhau — gop lai 1 dong
        # (lech am: tru so am = cong them do tre dau file).
        con_lai = dai_doi - lech
        he_so = dai_goc / con_lai if con_lai > 0 else 1.0
        hanh_dong, lech_cuoi = _quyet_dinh_can_khop(lech, he_so, dai_goc)
        if hanh_dong == "bo_qua":
            log("[OK] %s da khop khau hinh (lech dau %+.3f giay, dai lech %+.2f%%, "
                "lech cuoi file %.3f giay) — khong can chinh."
                % (ten, lech, (he_so - 1.0) * 100, lech_cuoi))
            return True
        if hanh_dong == "loi":
            log("LOI: %s lech khau hinh qua lon (lech dau %+.3f giay, he so %.4f, "
                "lech cuoi file %.2f giay) — vuot ±1%% nen KHONG cat/dem bu; "
                "giu nguyen file, can xem lai ban nay." % (ten, lech, he_so, lech_cuoi))
            return False
        if lech >= 0:
            loc = "atrim=start=%.3f,atempo=%.6f,atrim=start=0:end=%.3f,apad=whole_dur=%.3f" % (
                lech, he_so, dai_goc, dai_goc)
        else:
            loc = "adelay=%.0f:all=1,atempo=%.6f,atrim=start=0:end=%.3f,apad=whole_dur=%.3f" % (
                -lech * 1000, he_so, dai_goc, dai_goc)
        tam = dich + ".tam.wav"
        ok = chay_lenh(["ffmpeg", "-y", "-i", dich, "-af", loc,
                        "-ar", str(sr_goc), "-c:a", "pcm_s16le", tam],
                       "can dong bo %s (lech %+.3f giay, he so %.4f)" % (ten, lech, he_so),
                       dich=tam)
        if not ok or not os.path.exists(tam):
            log("LOI: khong can dong bo duoc %s — giu nguyen file cu." % ten)
            return False
        if not doi_ten_thu_lai(tam, dich):
            log("LOI: khong ghi de %s." % ten)
            return False
        # Xac minh file sau khi thay (ffmpeg-skill W6): do dai phai ~ bang
        # goc — neu ffmpeg ghi sai, ban nay se lech moi ma khong ai biet.
        try:
            with wave.open(dich, "rb") as w:
                dai_moi = w.getnframes() / float(w.getframerate())
            if abs(dai_moi - dai_goc) > 0.1:
                log("CANH BAO %s: sau khi can, do dai %.2f giay (goc %.2f) — lech %.2f giay."
                    % (ten, dai_moi, dai_goc, dai_moi - dai_goc))
        except Exception:
            pass
        log("[OK] %s: lech dau %+.3f giay, dai lech %+.2f%% — da can lai khop goc (%.2f giay)."
            % (ten, lech, (he_so - 1.0) * 100, dai_goc))
        return True
    finally:
        # S4: don file tam .pcm.wav/.tam.wav tren moi duong thoat (ke ca
        # loi giua chung) — truoc day duong return False de sot file tam
        # trong da-doi/ roi bi tinh la 1 ban.
        for p in (tam_pcm, tam):
            if p and os.path.exists(p):
                xoa_thu_lai(p)

# ---------------------------------------------------------------- MUX (v1.2.0)
FILE_DAU_VIDEO_GOC = os.path.join(MUX_DIR, ".video-goc.txt")  # dau video goc (size|mtime) — v1.2.4

def _dau_video_goc():
    """Dau cua video goc (video-cam.mp4): 'kich-thuoc|mtime'. Tra ve ""
    neu khong co video goc."""
    try:
        st = os.stat(VIDEO_GOC)
        return "%d|%d" % (st.st_size, int(st.st_mtime))
    except Exception:
        return ""

def mux_con_han(dich_mux, duong_wav):
    """File mux con han khong: ton tai VA moi hon (hoac bang) ca file wav
    goc VA video goc. Dung >= de file vua ghep xong khong bi ghep lai.
    Tra ve False neu thieu 1 trong 2 file goc (khong xac dinh duoc)."""
    try:
        if not os.path.exists(dich_mux):
            return False
        m_mux = os.path.getmtime(dich_mux)
        if not os.path.exists(duong_wav):
            return False
        if m_mux < os.path.getmtime(duong_wav):
            return False
        if os.path.exists(VIDEO_GOC) and m_mux < os.path.getmtime(VIDEO_GOC):
            return False
        return True
    except Exception:
        return False

def kiem_tra_video_goc_doi():
    """Phat hien video goc (video-cam.mp4) da thay so voi lan chay truoc
    (v1.2.4): so dau size|mtime voi file da-mux/.video-goc.txt. Neu video
    da thay -> xoa HET file mux video-cam-v*.mp4 cu trong da-mux (khong
    dong vao .tam/.wav) roi ghi dau moi. Neu chua co file dau (lan chay
    dau / nang cap) -> xoa file mux CU HON video goc (chac chan la cua
    video truoc) roi ghi dau — v1.2.4 cu chi ghi dau, khong xoa gi nen
    mux cu song sot. Xoa that bai thi log RO ten file (thuong do OBS
    dang mo giu). Chay ca khi --khong-mux, vi file mux cu la sai voi
    video moi du the nao."""
    try:
        if not os.path.exists(VIDEO_GOC):
            return
        os.makedirs(MUX_DIR, exist_ok=True)
        dau_moi = _dau_video_goc()
        if not dau_moi:
            return
        dau_cu = ""
        try:
            with open(FILE_DAU_VIDEO_GOC, "r", encoding="utf-8") as f:
                dau_cu = f.read().strip()
        except Exception:
            dau_cu = ""
        if not dau_cu:
            # v1.2.6 (07/12): khong co dau (lan chay dau / nang cap /
            # file dau bi xoa tay) — khong the biet video co doi khong,
            # nhung file mux CU HON video goc chac chan la cua video
            # truoc: xoa luon, ke ca file .tam.mp4 do dang.
            dem = 0
            try:
                m_video = os.path.getmtime(VIDEO_GOC)
                for fn in os.listdir(MUX_DIR):
                    t = fn.lower()
                    if (t.startswith("video-cam-v") and t.endswith(".mp4")) \
                            or t.endswith(".tam.mp4"):
                        duong = os.path.join(MUX_DIR, fn)
                        try:
                            if os.path.getmtime(duong) < m_video and xoa_thu_lai(duong):
                                dem += 1
                        except Exception:
                            pass
            except Exception:
                pass
            if dem:
                log("Khong co dau video goc — da xoa %d file mux cu hon video hien tai." % dem)
            try:
                with open(FILE_DAU_VIDEO_GOC, "w", encoding="utf-8") as f:
                    f.write(dau_moi)
            except Exception:
                pass
            return
        if dau_cu == dau_moi:
            return
        # Video goc da thay — xoa het file mux cu.
        dem = 0
        loi = []
        try:
            for fn in os.listdir(MUX_DIR):
                t = fn.lower()
                if (t.startswith("video-cam-v") and t.endswith(".mp4")
                        and ".tam." not in t) or t.endswith(".tam.mp4"):
                    if xoa_thu_lai(os.path.join(MUX_DIR, fn)):
                        dem += 1
                    else:
                        loi.append(fn)
        except Exception:
            pass
        log("Video goc da thay — da xoa %d file mux cu trong da-mux/." % dem)
        if loi:
            # v1.2.6 (07/12): xoa that bai (thuong do OBS dang mo giu
            # file) phai bao RO ten file — log cu nuot lang nen video
            # cu van song, mo OBS lai phat nham video cu.
            log("CANH BAO: khong xoa duoc %d file mux cu (OBS dang mo giu?): %s — "
                "tat OBS roi chay lai worker de don."
                % (len(loi), ", ".join(loi[:3])))
        try:
            with open(FILE_DAU_VIDEO_GOC, "w", encoding="utf-8") as f:
                f.write(dau_moi)
        except Exception:
            pass
    except Exception as e:
        log("CANH BAO: khong kiem tra duoc video goc co doi khong: %s" % e)

def ghep_mux(duong_wav):
    """Ghep 1 ban wav voi video goc thanh file mux 1 nguon.

    video-cam.mp4 (CAM) + giong-vXX.wav -> da-mux/video-cam-vXX.mp4
    (video copy nguyen -c:v copy, chi encode tieng AAC 128k, ~1-2
    phut/ban). OBS chay 1 file nay thi hinh + tieng dong bo theo
    timestamp, het lech do 2 nguon khoi dong rieng nhau.
    Chi chay khi co video goc; loi chi canh bao, KHONG lam hong
    ban wav (file wav giu nguyen, cach cu van dung duoc).
    Tra ve True neu xong hoac da co san, False neu bo qua / loi."""
    global _HET_DIA
    try:
        if not os.path.exists(VIDEO_GOC):
            return False
        ten = os.path.basename(duong_wav)
        if not (ten.lower().startswith("giong-v") and ten.lower().endswith(".wav")):
            return False
        os.makedirs(MUX_DIR, exist_ok=True)
        dich_mux = os.path.join(MUX_DIR, "video-cam-%s.mp4" % ten[len("giong-"):-len(".wav")])
        if os.path.exists(dich_mux):
            if mux_con_han(dich_mux, duong_wav):
                return True
            # File mux cu (video goc hoac wav da doi) — xoa de ghep lai.
            xoa_thu_lai(dich_mux)
            log("Mux %s cu (video goc hoac wav da doi) — ghep lai."
                % os.path.basename(dich_mux))
        tam = dich_mux + ".tam.mp4"
        if os.path.exists(tam):
            xoa_thu_lai(tam)
        # v1.3.0 (S1): kiem tra o trong TRUOC khi ghep — file mux ~ bang
        # file video goc (copy video nguyen + tieng AAC) nen can video
        # + 2 GB. Thieu thi log LOI, danh dau het dia (_HET_DIA) de
        # vong lap chinh DUNG worker thay vi chay het batch voi 0 file
        # mux (gap 02/12/2026 va 07/12/2026).
        if not _kiem_tra_o_trong(MUX_DIR,
                                 os.path.getsize(VIDEO_GOC) + 2 * 1024 * 1024 * 1024,
                                 "ghep mux %s" % ten):
            _HET_DIA = True
            return False
        t0 = time.time()
        ok = chay_lenh(["ffmpeg", "-y", "-i", VIDEO_GOC, "-i", duong_wav,
                        "-map", "0:v:0", "-map", "1:a:0",
                        "-c:v", "copy", "-c:a", "aac", "-b:a", "128k",
                        "-movflags", "+faststart", tam],
                       "ghep mux %s" % ten, dich=tam)
        if not ok:
            if os.path.exists(tam):
                xoa_thu_lai(tam)
            log("CANH BAO: ghep mux %s loi — giu nguyen file wav, chay "
                "mux-giong-vao-video.py --mot-lan de ghep lai." % ten)
            return False
        if not doi_ten_thu_lai(tam, dich_mux):
            log("CANH BAO: khong doi ten file mux %s." % tam)
            return False
        mb = os.path.getsize(dich_mux) / (1024 * 1024)
        log("MUX: %s -> %s (%.0f MB, %.0f giay)" % (
            ten, os.path.basename(dich_mux), mb, time.time() - t0))
        return True
    except Exception as e:
        log("CANH BAO: ghep mux loi: %s — giu nguyen file wav." % e)
        return False

# ---------------------------------------------------------------- MUX DAN (v1.2.3)
# Worker 1.2.2 ghep mux NGAY moi ban doi xong va khong xoa gi — 106 ban
# x 1,4 GB ~ 150 GB, o C: day giua chung (gap 02/12/2026: mux loi tu
# v11, doi giong loi tu v31, worker tu dung 3 lan). Tu 1.2.3 worker chi
# ghep TRUOC toi da MUX_TRUOC ban vao da-mux/; cac ban sau OBS se ghep
# dan trong luc live (script mux khi dang phat) va xoa file da phat.
# File wav luon giu nguyen — mux thieu ghep lai duoc bat cu luc nao.
def dem_file_mux():
    """Dem file mux CON HAN trong da-mux/ (video-cam-v*.mp4), khong tinh
    file .tam.* dang ghep do (ten video-cam-vXX.mp4.tam.mp4) va khong
    tinh file mux HET HAN (ghep tu video/wav cu — neu tinh chung vao
    muc ghep truoc thi worker tuong da du 3 ban ma that ra toan file
    cu, lan chay dau sau khi doi video se khong ghep lai ban moi)."""
    try:
        if not os.path.isdir(MUX_DIR):
            return 0
        dem = 0
        for f in os.listdir(MUX_DIR):
            if not (f.lower().startswith("video-cam-v")
                    and f.lower().endswith(".mp4")
                    and ".tam." not in f.lower()):
                continue
            dich_mux = os.path.join(MUX_DIR, f)
            duong_wav = os.path.join(OUT_DIR, "giong-%s.wav" % f[len("video-cam-"):-len(".mp4")])
            if mux_con_han(dich_mux, duong_wav):
                dem += 1
        return dem
    except Exception:
        return 0

def ghep_mux_neu_can(duong_wav, mux_truoc, so_mux=None):
    """Ghep mux 1 ban neu da-mux/ con duoi muc truoc; neu da du thi bo
    qua va ghi 1 dong — OBS se ghep dan ban nay trong luc live.
    Ban da co san file mux CON HAN thi tra True luon, khong tinh vao
    muc (file cu thi ghep lai qua ghep_mux).
    `so_mux`: so file mux con han da dem san (M9 — truyen vao de khoi
    dem lai; None thi tu dem). Tra ve True neu da ghep (hoac da co
    san), False neu hoan lai."""
    ten = os.path.basename(duong_wav)
    if ten.lower().startswith("giong-v") and ten.lower().endswith(".wav"):
        dich_mux = os.path.join(MUX_DIR, "video-cam-%s.mp4" % ten[len("giong-"):-len(".wav")])
        if os.path.exists(dich_mux) and mux_con_han(dich_mux, duong_wav):
            return True
    if so_mux is None:
        so_mux = dem_file_mux()
    if so_mux >= mux_truoc:
        log("Mux hoan: da du %d file mux trong da-mux/ — ban %s de OBS "
            "ghep dan khi live (file wav van giu nguyen)."
            % (mux_truoc, ten))
        return False
    return ghep_mux(duong_wav)

def _don_mux_het_han():
    """Don file mux HET HAN trong da-mux/ (M9): file mux cu hon wav
    hoac video goc thi xoa — ke ca khi --mux-truoc 0 (truoc day muc 0
    chan ngay dau ham nen mux thiu khong bao gio duoc don, OBS co the
    phat nham mux cu). Tra ve so file da xoa."""
    dem = 0
    try:
        if not os.path.isdir(MUX_DIR):
            return 0
        for f in os.listdir(MUX_DIR):
            t = f.lower()
            if not (t.startswith("video-cam-v") and t.endswith(".mp4")
                    and ".tam." not in t):
                continue
            dich_mux = os.path.join(MUX_DIR, f)
            duong_wav = os.path.join(OUT_DIR, "giong-%s.wav" % f[len("video-cam-"):-len(".mp4")])
            if not mux_con_han(dich_mux, duong_wav):
                if xoa_thu_lai(dich_mux):
                    dem += 1
    except Exception:
        pass
    return dem

def _chay_backfill_mux(args):
    """Ghep bu mux sau vong lap chinh (M9, v1.2.6): quet cac file wav da
    co theo thu tu so va ghep truoc toi muc MUX_TRUOC. Chi chay khi bat
    --mux (mac dinh TAT tu 07/12/2026). Chay trong
    finally cua main() nen chay ca khi 3 loi lien tiep hoac return som
    (tru khi user Ctrl+C — co _DUNG). Kiem tra wav hop le (>= 1 giay)
    truoc khi mux; --mux-truoc 0 thi chi don mux het han; dem file mux
    1 lan/vong thay vi dem lai moi file."""
    if not getattr(args, "mux_bat", False) or not os.path.exists(VIDEO_GOC):
        return
    try:
        ds_wav = sorted(
            (f for f in os.listdir(OUT_DIR) if _la_file_ban(f)),
            key=_sap_xep_tu_nhien)
        # M9: loai file wav hong/cut truoc khi mux (truoc day backfill
        # mux thang ca file .tam.wav sot).
        ds_wav = [f for f in ds_wav
                  if _wav_hop_le(os.path.join(OUT_DIR, f), dai_toi_thieu=1.0)]
        if args.mux_truoc <= 0:
            dem = _don_mux_het_han()
            if dem:
                log("Don %d file mux het han (mux-truoc 0: khong ghep moi)." % dem)
            return
        so_mux = dem_file_mux()
        if so_mux < args.mux_truoc:
            log("Ghep bu mux: da co %d ban wav, da-mux/ moi co %d file — ghep truoc toi %d."
                % (len(ds_wav), so_mux, args.mux_truoc))
        for f in ds_wav:
            if _HET_DIA:
                log("Dung ghep bu mux do het dia.")
                return
            if so_mux >= args.mux_truoc:
                break
            dich_mux = os.path.join(MUX_DIR, "video-cam-%s.mp4" % f[len("giong-"):-len(".wav")])
            duong_wav = os.path.join(OUT_DIR, f)
            if os.path.exists(dich_mux) and mux_con_han(dich_mux, duong_wav):
                continue  # da co mux con han — khong tinh vao muc, khong dem lai
            try:
                if ghep_mux_neu_can(duong_wav, args.mux_truoc, so_mux=so_mux):
                    so_mux += 1
            except Exception as e:
                log("CANH BAO: ghep bu mux %s loi: %s — giu nguyen file wav." % (f, e))
    except Exception as e:
        log("CANH BAO: ghep bu mux loi: %s." % e)

# ---------------------------------------------------------------- KIEM TRA
def kiem_tra_cuda():
    """Kiem tra CUDA ngay trong Python dang chay worker (khong goi
    subprocess): phien ban torch, CUDA co san khong, so GPU, ten GPU.
    Tra ve ten GPU ("" neu khong co / khong kiem tra duoc)."""
    try:
        import torch
    except Exception as e:
        log("[CANH BAO] Khong import duoc torch: %s" % e)
        return ""
    try:
        co_cuda = torch.cuda.is_available()
        so_gpu = torch.cuda.device_count() if co_cuda else 0
        ten_gpu = torch.cuda.get_device_name(0) if so_gpu > 0 else ""
    except Exception as e:
        log("[CANH BAO] Khong kiem tra duoc CUDA: %s" % e)
        return ""
    log("Kiem tra CUDA: torch %s; CUDA co san: %s; so GPU: %d; GPU: %s"
        % (torch.__version__, co_cuda, so_gpu, ten_gpu or "khong co"))
    return ten_gpu

def che_do_kiem_tra():
    """Kiem tra nhanh moi truoc khi chay that: python, torch, CUDA,
    openvoice, checkpoint V2, ffmpeg, thu muc audio. In tung muc
    [OK]/[LOI] + dong tong ket 'Kiem tra OpenVoice: X/Y muc dat'."""
    log("=== Kiem tra OpenVoice (khong convert) ===")
    log("Worker phien ban %s" % WORKER_VERSION)
    dat = 0
    tong = 0

    def _muc(ok, ten, chi_tiet=""):
        nonlocal dat, tong
        tong += 1
        if ok:
            dat += 1
            log("[OK] %s%s" % (ten, (" — " + chi_tiet) if chi_tiet else ""))
        else:
            log("[LOI] %s%s" % (ten, (" — " + chi_tiet) if chi_tiet else ""))

    _muc(sys.version_info[:2] >= (3, 9), "Python %d.%d" % sys.version_info[:2],
         "can Python >= 3.9")
    try:
        import torch
        _muc(True, "torch %s" % torch.__version__)
        _muc(torch.cuda.is_available(), "CUDA",
             torch.cuda.get_device_name(0) if torch.cuda.is_available() and torch.cuda.device_count() > 0 else "khong thay GPU CUDA")
    except Exception as e:
        _muc(False, "torch", "khong import duoc: %s" % e)
        _muc(False, "CUDA", "can torch truoc")
    try:
        if OPENVOICE_DIR not in sys.path:
            sys.path.insert(0, OPENVOICE_DIR)
        from openvoice.api import ToneColorConverter  # noqa: F401
        _muc(True, "openvoice.api", OPENVOICE_DIR)
    except Exception as e:
        _muc(False, "openvoice.api", "khong import duoc: %s" % e)
    cfg = os.path.join(CHECKPOINT_DIR, "config.json")
    ckpt = os.path.join(CHECKPOINT_DIR, "checkpoint.pth")
    _muc(os.path.exists(cfg) and os.path.getsize(cfg) > 0, "checkpoint V2 config.json", cfg)
    try:
        mb = os.path.getsize(ckpt) / 1024.0 / 1024.0 if os.path.exists(ckpt) else 0
    except Exception:
        mb = 0
    _muc(mb > 100, "checkpoint V2 checkpoint.pth", "%.0f MB (can ~125 MB)" % mb)
    _muc(shutil.which("ffmpeg") is not None, "ffmpeg trong PATH")
    _muc(os.path.exists(SOURCE_WAV), "file goc", SOURCE_WAV)
    # v1.2.5: dem theo goc ten rieng biet (21 .m4a + 21 .wav doi ra chi
    # la 21 mau, khong phai 42), loai file .tam.wav do dang. Khong dem
    # chi .wav nhu danh sach worker (kiem tra chay truoc khi doi nen
    # .m4a chua doi van phai tinh la mau — dem theo goc ten dung ca 2).
    mau = set()
    if os.path.isdir(TARGET_DIR):
        mau = {os.path.splitext(f)[0] for f in os.listdir(TARGET_DIR)
               if f.lower().endswith(DINH_DANG_MAU_CHO_PHEP)
               and ".tam." not in f.lower()}
    _muc(len(mau) > 0, "mau giong", "%d mau giong trong %s" % (len(mau), TARGET_DIR))
    log("Kiem tra OpenVoice: %d/%d muc dat." % (dat, tong))
    if dat < tong:
        log("Sua cac muc [LOI] o tren roi chay lai --kiem-tra (hoac buoc 1 'Cai dat ngay' o bang dieu khien).")
    else:
        log("Moi thu san sang — chay 'Test OpenVoice 30 giay' roi chay batch.")
    log("=== Het kiem tra ===")

def che_do_test_30s():
    """Test nhanh OpenVoice tren 30 giay dau (python worker-doi-giong-openvoice.py --test-30s).
    Cat 30 giay dau cua file goc, doi sang giong dich dau tien, ghi log:
    kiem tra CUDA, gio bat dau/ket thuc, so giay da chay, RTF, co file wav
    ra hay khong. Chi test roi dung, khong chay tiep ban day du."""
    global TAU
    log("=== Test OpenVoice 30 giay ===")
    log("Worker phien ban %s" % WORKER_VERSION)
    conv = khoi_dong_openvoice()
    if conv is None:
        return
    kiem_tra_cuda()
    doi_mau_sang_wav()
    mau_giong = _danh_sach_mau_wav()  # xep tu nhien theo so, khong tinh .tam.wav (v1.2.5)
    if not mau_giong:
        log("LOI: thu muc mau-giong trong, chua co file .wav mau nao: %s" % TARGET_DIR)
        log("Bo 1 file mau 10-30 giay cho moi giong dich vao do roi chay lai.")
        return
    _canh_bao_mau_trung(mau_giong)  # M1: canh bao 2 mau trung noi dung (trung van tay)
    thu_muc_tam = os.path.join(OUT_DIR, "_tam")
    os.makedirs(thu_muc_tam, exist_ok=True)
    nguon = SOURCE_WAV
    if not os.path.exists(nguon):
        doan = sorted(
            os.path.join(thu_muc_tam, f)
            for f in os.listdir(thu_muc_tam)
            if f.startswith("doan-ov-") and f.endswith(".wav")
        )
        if not doan:
            log("LOI: khong thay file goc (%s) va cung khong co doan doan-ov-*.wav nao trong %s"
                % (SOURCE_WAV, thu_muc_tam))
            return
        nguon = doan[0]
        log("Khong thay file goc, dung doan da chia san: %s" % os.path.basename(nguon))
    test_src = os.path.join(thu_muc_tam, "test-30s-src.wav")
    if not chay_lenh(["ffmpeg", "-y", "-i", nguon, "-t", "30", "-c:a", "pcm_s16le", test_src],
                     "cat 30 giay dau de test OpenVoice", dich=test_src):
        return
    log("File test: %s (%.1f giay) — mau giong: %s"
        % (test_src, _do_dai_giay(test_src), os.path.basename(mau_giong[0])))
    dich = os.path.join(OUT_DIR, "test-30s-openvoice.wav")
    t0 = time.time()
    log("Bat dau test luc %s." % time.strftime("%H:%M:%S"))

    def _tien_do_test(pct):
        log("TIEN_DO: %d Test OpenVoice 30 giay — %d%%" % (pct, pct))

    ok = convert_ban(test_src, mau_giong[0], dich, thu_muc_tam, tien_do=_tien_do_test)
    da_chay = time.time() - t0
    dai_nguon = _do_dai_giay(test_src) or 30.0
    rtf = da_chay / dai_nguon if dai_nguon > 0 else 0.0
    log("Ket thuc test luc %s — da chay %.1f giay (RTF %.2f)." % (time.strftime("%H:%M:%S"), da_chay, rtf))
    if ok and os.path.exists(dich) and _wav_hop_le(dich):
        log("[OK] Test 30 giay XONG sau %.1f giay (RTF %.2f) — co file ra: %s (%.1f giay)."
            % (da_chay, rtf, dich, _do_dai_giay(dich)))
        log("Test 30 giay OpenVoice: THANH CONG (RTF %.2f)." % rtf)
        log("TIEN_DO: 100 Test OpenVoice 30 giay xong — OpenVoice chay duoc, bam 'Chay Worker doi giong' de doi ban day du.")
    else:
        log("[LOI] Test 30 giay THAT BAI sau %.1f giay — khong co file wav ra." % da_chay)
        log("Test 30 giay OpenVoice: THAT BAI.")
        log("TIEN_DO: 0 Test OpenVoice 30 giay that bai — xem dong loi o tren, bam 'Sao chep nhat ky' gui toi.")
    log("=== Het test 30 giay (%.1f giay) — khong chay tiep ban day du. ===" % da_chay)

# ---------------------------------------------------------------- BATCH (v1.3.0)
def _cap_lam_viec(state, mau_giong):
    """Danh sach cap lam viec cua batch nay (M6): lay tu
    state["cap_danh_sach"] neu co (dong bang tu lan chay dau — them/bot/
    doi ten mau giua chung khong lam xec dich anh xa ban->cap); neu chua
    co thi dong bang tu mau hien tai roi luu vao state. Cap cua mau da
    bi xoa thi bo qua (log CANH BAO). Tra ve danh sach (duong dan, cao do)."""
    duong_theo_ten = {os.path.basename(m): m for m in mau_giong}
    dong_bang = state.get("cap_danh_sach")
    if isinstance(dong_bang, list) and dong_bang:
        ten_dong_bang = set()
        for muc in dong_bang:
            if isinstance(muc, (list, tuple)) and muc:
                ten_dong_bang.add(str(muc[0]))
        cap = []
        for muc in dong_bang:
            try:
                ten_mau, cao_do = str(muc[0]), int(muc[1])
            except Exception:
                continue
            if ten_mau in duong_theo_ten:
                cap.append((duong_theo_ten[ten_mau], cao_do))
            else:
                log("CANH BAO: mau %s trong cap_danh_sach khong con — bo qua cap cua no." % ten_mau)
        ten_moi = [os.path.basename(m) for m in mau_giong
                   if os.path.basename(m) not in ten_dong_bang]
        if ten_moi:
            log("CANH BAO: them mau giong giua chung (%s) — cap da dong bang tu lan chay dau, "
                "mau moi chi co hieu luc o batch moi (xoa trang-thai.json roi chay lai)." % ", ".join(ten_moi))
        return cap
    cap = lay_cac_cap(mau_giong)
    state["cap_danh_sach"] = [[os.path.basename(m), d] for m, d in cap]
    return cap

def _canh_bao_mau_trung(mau_giong):
    """Canh bao khi 2 mau giong co cung noi dung (M1): so hash toan file —
    2 mau trung nhau se cho 2 ban trung van tay du ten khac nhau (vd
    kb14.wav va kb14(1).wav). Chi canh bao, khong xoa."""
    thay = {}
    for m in mau_giong:
        h = _sha1_file(m)
        if not h:
            continue
        if h in thay:
            log("CANH BAO: 2 mau giong co cung noi dung: %s va %s — se cho 2 ban "
                "trung van tay; kiem tra roi xoa 1 file." % (os.path.basename(thay[h]), os.path.basename(m)))
        else:
            thay[h] = m

def _don_file_tam_out_dir():
    """Don file tam *.tam.wav / *.pcm.wav trong da-doi/ khi khoi dong
    batch (S4) — nhu doi_mau_sang_wav da lam voi mau-giong/. An toan vi
    lock (N2) dam bao khong co worker khac dang convert."""
    try:
        if not os.path.isdir(OUT_DIR):
            return
        dem = 0
        for f in os.listdir(OUT_DIR):
            t = f.lower()
            if t.endswith(".tam.wav") or t.endswith(".pcm.wav"):
                if xoa_thu_lai(os.path.join(OUT_DIR, f)):
                    dem += 1
        if dem:
            log("Da xoa %d file tam (.tam.wav/.pcm.wav) ton dong trong da-doi/." % dem)
    except Exception:
        pass

def _dam_bao_v01():
    """Dam bao giong-v01.wav ton tai va dung la giong goc (S3): chua co
    thi tao = ban sao SOURCE_WAV (log ro); da co thi kiem tra do dai
    ~ bang SOURCE_WAV (±2 giay). KHONG bao gio ghi de v01 da co — do dai
    lech thi log CANH BAO va giu nguyen (co the la ban convert cu /
    video cu; xoa tay neu muon tao lai). Tra ve True neu v01 san sang."""
    dich = os.path.join(OUT_DIR, "giong-v01.wav")
    try:
        if not os.path.exists(dich):
            shutil.copy2(SOURCE_WAV, dich)
            log("Da tao giong-v01.wav = ban sao giong goc (worker tu tao, khong doi panel).")
            return True
        dai_goc = _do_dai_giay(SOURCE_WAV)
        dai_v01 = _do_dai_giay(dich)
        if dai_goc > 0 and abs(dai_v01 - dai_goc) > 2.0:
            log("CANH BAO: giong-v01.wav do dai %.1f giay, khac giong goc %.1f giay — "
                "co the la ban convert cu / cua video cu. GIU NGUYEN, khong ghi de; "
                "muon tao lai thi xoa tay giong-v01.wav roi chay lai worker."
                % (dai_v01, dai_goc))
        return True
    except Exception as e:
        log("CANH BAO: khong tao/kiem tra duoc giong-v01.wav: %s" % e)
        return False

def _co_file_cu_khop_giong_goc():
    """Kiem tra cac ban cu trong da-doi/ co khop giong goc khong (S2):
    dung khi state mat source_sig (state hong/xoa) ma da-doi/ da co file.
    So do dai tung file wav voi giong-goc.wav (±2 giay). Tra ve
    (khop, [ten file lech]) — khop True thi duoc bo qua mu; co file lech
    thi KHONG duoc bo qua (co the la audio video cu)."""
    lech = []
    try:
        if not os.path.isdir(OUT_DIR):
            return True, lech
        dai_goc = _do_dai_giay(SOURCE_WAV)
        for f in sorted(os.listdir(OUT_DIR)):
            if not _la_file_ban(f):
                continue
            dai = _do_dai_giay(os.path.join(OUT_DIR, f))
            if dai_goc > 0 and abs(dai - dai_goc) > 2.0:
                lech.append(f)
    except Exception:
        pass
    return (not lech), lech

def _chay_batch(args):
    """Than batch chinh: kiem tra video doi, nap model, vong lap
    convert tung ban + mux dan, tong ket. Tach rieng khoi main()
    de main() boc try/finally: lay lock (N2) truoc, ghep bu mux
    (M9) sau du return som hay 3 loi lien tiep. Cac return trong
    ham nay chi thoat batch, finally cua main() van chay."""
    global _HET_DIA
    # v1.2.4: video goc doi -> xoa file mux cu truoc khi convert (chay ca
    # khi --khong-mux, vi file mux cu la sai voi video moi du the nao).
    kiem_tra_video_goc_doi()
    for p, ten in [(SOURCE_WAV, "file goc"), (OPENVOICE_DIR, "thu muc OpenVoice")]:
        if not os.path.exists(p):
            log("LOI: khong thay %s: %s" % (ten, p))
            return
    if khoi_dong_openvoice() is None:
        return
    kiem_tra_cuda()
    # Trich source_se 1 lan truoc khi vao vong lap (convert_mot_file
    # dung lai — khong trich lai moi ban).
    if lay_source_se(_CONVERTER, SOURCE_WAV) is None:
        log("LOI: khong trich duoc source_se — dung worker.")
        return
    doi_mau_sang_wav()
    mau_giong = _danh_sach_mau_wav()  # xep tu nhien theo so, khong tinh .tam.wav (v1.2.5)
    if not mau_giong:
        log("LOI: thu muc mau-giong trong, chua co file .wav mau nao: %s" % TARGET_DIR)
        log("Bo 1 file mau 10-30 giay cho moi giong dich vao do roi chay lai.")
        return
    _canh_bao_mau_trung(mau_giong)  # M1: canh bao 2 mau trung noi dung (trung van tay)
    os.makedirs(OUT_DIR, exist_ok=True)
    _don_file_tam_out_dir()  # S4: don file tam ton dong truoc khi bat dau batch
    state = doc_state()
    # DOI VIDEO MOI: neu file goc da doi (kich thuoc / ngay sua khac truoc),
    # xoa het ban cu va lam lai tu dau — neu khong OBS se phat audio cua
    # video cu de len video moi.
    try:
        st = os.stat(SOURCE_WAV)
        sig_moi = "%d-%d" % (st.st_size, int(st.st_mtime))
    except Exception:
        sig_moi = ""
    if sig_moi and state.get("source_sig") and state["source_sig"] != sig_moi:
        # v1.2.6 (07/12): file goc DA DOI (video moi) -> XOA HAN cac ban
        # cu thay vi chuyen vao backup (backup moi phien 1 thu muc la
        # nguyen nhan o day dan, gap 07/12). Mau giong KHONG dong vao
        # (nam o thu muc rieng); file dich cao do (<mau>-dich+N.wav)
        # trong _tam duoc giu — chi xoa doan audio nguon doan-ov-*.wav
        # va file .tam do dang cua video cu.
        da_xoa = 0
        da_giai_phong = 0
        cu = [f for f in os.listdir(OUT_DIR) if f.startswith("giong-v") and f.endswith(".wav")]
        for f in cu:
            duong = os.path.join(OUT_DIR, f)
            try:
                da_giai_phong += os.path.getsize(duong)
            except Exception:
                pass
            if xoa_thu_lai(duong):
                da_xoa += 1
        thu_muc_tam_cu = os.path.join(OUT_DIR, "_tam")
        try:
            for f in os.listdir(thu_muc_tam_cu):
                if (f.startswith("doan-ov-") or ".tam." in f.lower()) \
                        and f.lower().endswith(".wav"):
                    duong = os.path.join(thu_muc_tam_cu, f)
                    try:
                        da_giai_phong += os.path.getsize(duong)
                    except Exception:
                        pass
                    if xoa_thu_lai(duong):
                        da_xoa += 1
        except Exception:
            pass
        goc_audio = os.path.dirname(OUT_DIR)
        try:
            for d in os.listdir(goc_audio):
                if d.startswith("da-doi-cu-"):
                    duong = os.path.join(goc_audio, d)
                    if os.path.isdir(duong):
                        for goc, _ds, ds_file in os.walk(duong):
                            for f in ds_file:
                                try:
                                    da_giai_phong += os.path.getsize(os.path.join(goc, f))
                                except Exception:
                                    pass
                        try:
                            shutil.rmtree(duong)
                            da_xoa += 1
                        except Exception:
                            pass
        except Exception:
            pass
        log("Phat hien file goc DA DOI (video moi). Da xoa han %d muc cua video cu "
            "(giai phong %.1f GB), lam lai tu dau." % (da_xoa, da_giai_phong / (1024 ** 3)))
        state = {"next_number": 1, "da_dung": [], "cap_loi": [],
                 "cap_danh_sach": None, "da_can": []}
    if sig_moi and not state.get("source_sig"):
        # S2: state mat dau video (hong/xoa tay) ma da-doi/ da co file —
        # khong biet video co doi khong: so do dai wav voi giong goc,
        # lech thi DUNG (khong bo qua mu, khong xoa tu dong).
        _khop, _lech = _co_file_cu_khop_giong_goc()
        if not _khop:
            log("CANH BAO: trang-thai.json mat dau video goc nhung da-doi/ co ban lech do dai "
                "so voi giong goc (%s) — co the la audio cua VIDEO CU. DUNG worker de tranh "
                "phat nham audio cu de len video moi. Xoa cac file giong-v*.wav trong da-doi/ "
                "roi chay lai worker neu day dung la video moi." % ", ".join(_lech))
            return
    if sig_moi:
        state["source_sig"] = sig_moi
    state["dong_co"] = "openvoice"
    ghi_state(state)
    _dam_bao_v01()  # S3: worker tu tao v01 neu thieu (sau nhanh doi video — nhanh do xoa ca v01 cu)
    log("Co %d giong dich, se xoay vong. Bat dau tu ban so %d." % (len(mau_giong), state["next_number"]))
    thu_muc_tam = os.path.join(OUT_DIR, "_tam")
    os.makedirs(thu_muc_tam, exist_ok=True)
    cap = _cap_lam_viec(state, mau_giong)  # M6: dong bang danh sach cap tu lan chay dau
    ghi_state(state)  # luu cap_danh_sach vua dong bang (neu moi)
    gioi_han = 1 + len(cap)
    # Cap da dung: doc tu state (ban moi ghi moi lan xong 1 ban). State
    # cu chua co thi khoi tao tu worker.log (cac ban < next_number);
    # log thieu thi tai hien phan dau theo cach cu — de them mau giong
    # giua chung van khong lap lai cap cu.
    da_dung = set()
    if isinstance(state.get("da_dung"), list):
        for cap_cu in state["da_dung"]:
            try:
                da_dung.add((str(cap_cu[0]), int(cap_cu[1])))
            except Exception:
                pass
    else:
        can = max(0, state["next_number"] - 2)
        tu_log = _cap_tu_log(can)
        if len(tu_log) < can:
            log("CANH BAO: worker.log chi ghi duoc %d/%d cap da dung — "
                "phan con lai tai hien theo cach cu; neu da them mau "
                "giong thi ban moi co the lap cap cu." % (len(tu_log), can))
            da_dung = {(t, d) for t, d in
                       _cap_cu_theo_cach_cu(mau_giong, can - len(tu_log) + 1)}
            da_dung |= {(t, d) for t, d in tu_log}
        else:
            da_dung = {(t, d) for t, d in tu_log}
        state["da_dung"] = sorted([list(c) for c in da_dung])
        ghi_state(state)
    cap_loi = set()
    if isinstance(state.get("cap_loi"), list):
        for cap_cu in state["cap_loi"]:
            try:
                cap_loi.add((str(cap_cu[0]), int(cap_cu[1])))
            except Exception:
                pass
    so_muc = 1 if "--khong-doi-cao-do" in sys.argv else len(DICH_CAO_DO)
    log("Co %d giong dich x %d muc cao do = %d ban khac van tay "
        "(cong v01 giong goc = %d file)." % (len(mau_giong), so_muc, len(cap), gioi_han))
    dai_goc_giay = _do_dai_giay(SOURCE_WAV)
    loi_lien_tiep = 0
    while state["next_number"] <= gioi_han:
        if _HET_DIA:
            # S1: het dia luc ghep mux ban truoc — dung, khong convert them.
            log("Dung worker do het dia — don o roi chay lai worker.")
            break
        so = state["next_number"]
        cap_moi = chon_cap_tiep_theo(cap, da_dung, cap_loi)
        if cap_moi is None:
            log("Het cap (giong x cao do) chua dung — dung worker.")
            break
        giong, nua_cung = cap_moi
        dich = os.path.join(OUT_DIR, "giong-v%02d.wav" % so)
        if os.path.exists(dich):
            log("Bo qua ban %02d (da co san): %s" % (so, dich))
            log("TIEN_DO: %d Bản v%02d đã có sẵn (%d/%d)"
                % (int(so / gioi_han * 100), so, so, gioi_han))
            # M5: ban cu co the do worker cu tao (chua tu can khop) — can
            # lai 1 lan neu file cu hon worker hien tai, hoac --can-lai.
            # v01 la chinh giong goc nen khong can. Ghi nho vao state
            # (da_can) de lan sau khong can lai vo ich.
            if so != 1 and (args.can_lai or so not in state.get("da_can", [])):
                try:
                    cu_hon = os.path.getmtime(dich) < os.path.getmtime(__file__)
                except Exception:
                    cu_hon = False
                if args.can_lai or cu_hon:
                    try:
                        if can_dong_bo_audio(SOURCE_WAV, dich):
                            da_can = set(state.get("da_can", []))
                            da_can.add(so)
                            state["da_can"] = sorted(da_can)
                            ghi_state(state)
                        else:
                            log("CANH BAO: ban %02d can lai khau hinh khong xong — giu nguyen file." % so)
                    except Exception as e:
                        log("CANH BAO: ban %02d can lai khau hinh loi: %s — giu nguyen file." % (so, e))
            # Ban cu da co san: ghep bu file mux neu thieu (len v1.2.0
            # giua chung van du file mux cho cac ban cu) — nhung chi
            # toi muc truoc (v1.2.3), ban sau de OBS ghep dan khi live.
            # Chi chay khi bat --mux (mac dinh TAT tu 07/12/2026).
            if args.mux_bat:
                try:
                    ghep_mux_neu_can(dich, args.mux_truoc)
                except Exception as e:
                    log("CANH BAO: ban %02d ghep mux loi: %s — giu nguyen file wav." % (so, e))
            # Bo qua thi KHONG tinh 1 luot xoay giong — ban tiep theo van
            # dung dung mau giong ke tiep theo thu tu (loi T3 ban Seed-VC).
        else:
            t0 = time.time()
            giong_dich = None
            if nua_cung:
                # M3: dich cao do that bai -> retry 1 lan roi bo qua SO nay
                # (khong dung mau goc pitch 0 thay the — trung van tay);
                # cap vao cap_loi de lan sau khong dung lai mu.
                for lan_dich in (1, 2):
                    giong_dich = dich_cao_do_mau(giong, nua_cung, thu_muc_tam)
                    if giong_dich is not None:
                        break
                    if lan_dich == 1:
                        log("Ban %02d dich cao do that bai, thu lai 1 lan sau 5 giay..." % so)
                        time.sleep(5)
                if giong_dich is None:
                    cap_loi.add((os.path.basename(giong), nua_cung))
                    state["cap_loi"] = sorted([list(c) for c in cap_loi])
                    state["next_number"] = so + 1
                    ghi_state(state)
                    loi_lien_tiep += 1
                    log("Bo qua ban %02d: dich cao do that bai 2 lan (cap %s %+d) — "
                        "ghi vao cap_loi, khong dung lai." % (so, os.path.basename(giong), nua_cung))
                    log("TIEN_DO: %d Bỏ qua bản v%02d (%d/%d)"
                        % (int((so - 1) / gioi_han * 100), so, so, gioi_han))
                    if loi_lien_tiep >= 3:
                        log("Dung worker: 3 ban loi lien tiep — kiem tra log OpenVoice roi chay lai.")
                        return
                    time.sleep(NGHI_GIUA_CAC_BAN_GIAY)
                    continue
            else:
                giong_dich = giong
            log("--- Ban %02d / %d: doi sang giong %s%s ---" % (
                so, gioi_han, os.path.basename(giong),
                (" (cao do %+d nua cung)" % nua_cung) if nua_cung else ""))
            # S1: kiem tra o trong truoc moi ban convert (can >= 200 MB cho
            # file wav ra) — het dia thi DUNG worker, giu so de chay lai
            # sau khi don o (backfill trong finally se bo qua do het dia).
            if not _kiem_tra_o_trong(OUT_DIR, 200 * 1024 * 1024, "convert ban %02d" % so):
                _HET_DIA = True
                ghi_state(state)
                log("Dung worker do het dia — ban %02d giu so de chay lai sau khi don o." % so)
                return

            def _tien_do_ban(pct, _so=so):
                tong = int((_so - 1 + pct / 100.0) / gioi_han * 100)
                log("TIEN_DO: %d Đang đổi bản v%02d (%d/%d) — %d%%"
                    % (tong, _so, _so, gioi_han, pct))

            log("TIEN_DO: %d Đang đổi bản v%02d (%d/%d)…"
                % (int((so - 1) / gioi_han * 100), so, so, gioi_han))
            # Ban loi thi thu lai 1 lan, van loi thi BO QUA ban do va lam
            # tiep ban sau — khong dung ca dot chay vi 1 loi nhat thoi.
            # Chi dung han sau 3 ban loi lien tiep (loi he thong).
            thanh_cong = False
            for lan_thu in (1, 2):
                try:
                    if convert_ban(SOURCE_WAV, giong_dich, dich, thu_muc_tam, tien_do=_tien_do_ban):
                        thanh_cong = True
                        break
                except Exception as e:
                    log("Ban %02d loi ngoai le (lan %d/2): %s" % (so, lan_thu, e))
                if lan_thu == 1:
                    log("Ban %02d that bai, thu lai 1 lan sau 5 giay..." % so)
                    time.sleep(5)
            if not thanh_cong:
                # Xoa file dở dang (neu co) de lan chay sau khong tuong la xong.
                if os.path.exists(dich):
                    xoa_thu_lai(dich)
                # M10: ban loi KHONG an so — giu next_number de lan chay sau
                # thu lai dung cap nay; dung dot chay nay luon (neu khong,
                # vong sau se chon lai dung cap do va lap vo han). Cap
                # KHONG vao da_dung nen lan sau van chon dung cap nay.
                loi_lien_tiep += 1
                ghi_state(state)
                log("Ban %02d that bai 2 lan — GIU SO de lan chay sau thu lai (khong an so, "
                    "khong doi cap). Dung dot chay nay." % so)
                log("TIEN_DO: %d Bản v%02d lỗi, giữ số để chạy lại (%d/%d)"
                    % (int((so - 1) / gioi_han * 100), so, so, gioi_han))
                return
            else:
                loi_lien_tiep = 0
                # Tu can khop khau hinh ngay sau khi convert xong (giong
                # Seed-VC tu v2.6): noi crossfade lam audio ngan dan
                # ~50ms moi moi noi (0,45 giay voi file 19,5 phut) nen
                # ban doi lech dan ve cuoi video neu khong can. Can
                # that bai thi chi canh bao, giu nguyen ban (khong coi
                # la ban loi, khong lam lai).
                if not args.khong_can_khop:
                    try:
                        if not can_dong_bo_audio(SOURCE_WAV, dich):
                            log("CANH BAO: ban %02d can khop khau hinh khong xong — "
                                "giu nguyen file, dung nut 'Can khop khau hinh' de can lai." % so)
                    except Exception as e:
                        log("CANH BAO: ban %02d can khop khau hinh loi: %s — giu nguyen file." % (so, e))
                # Tu ghep mux ngay sau khi ban xong (v1.2.0) — tu v1.2.3
                # chi toi muc truoc, ban sau de OBS ghep dan khi live.
                # Loi chi canh bao, khong coi la ban loi, khong lam lai ban.
                # Chi chay khi bat --mux (mac dinh TAT tu 07/12/2026).
                if args.mux_bat:
                    try:
                        ghep_mux_neu_can(dich, args.mux_truoc)
                    except Exception as e:
                        log("CANH BAO: ban %02d ghep mux loi: %s — giu nguyen file wav." % (so, e))
                da_dung.add((os.path.basename(giong), nua_cung))
                state["da_dung"] = sorted([list(c) for c in da_dung])
                da_chay = time.time() - t0
                rtf = da_chay / dai_goc_giay if dai_goc_giay > 0 else 0.0
                log("Ban %02d xong sau %.1f phut (RTF %.2f): %s" % (so, da_chay / 60.0, rtf, dich))
                log("TIEN_DO: %d Bản v%02d xong (%d/%d)"
                    % (int(so / gioi_han * 100), so, so, gioi_han))
                log("Nghe thu ban nay truoc khi dua vao OBS: gia/tien san pham co bi doc sai khong?")
        state["next_number"] = so + 1
        ghi_state(state)
        time.sleep(NGHI_GIUA_CAC_BAN_GIAY)
    # v1.3.0 (M9): ghep bu mux da chuyen sang _chay_backfill_mux(), chay
    # trong finally cua main() — chay ca khi return som / 3 loi lien tiep.
    da_co = 0
    if os.path.isdir(OUT_DIR):
        # S4: dem file that, loai file tam .tam./.pcm. — dem cu tinh thua.
        da_co = len([f for f in os.listdir(OUT_DIR) if _la_file_ban(f)])
    log("=== Xong %d ban (moi ban 1 cap giong x cao do khac nhau). "
        "OBS script se xoay vong cac file trong %s ===" % (da_co, OUT_DIR))
    log("TIEN_DO: 100 Xong %d bản — mở OBS dùng được rồi" % da_co)
    log("Muon them ban nua: them mau giong moi vao mau-giong roi chay lai worker.")


# ---------------------------------------------------------------- MAIN
def main():
    global TAU, DOAN_GIAY
    parser = argparse.ArgumentParser(description="Worker doi giong OpenVoice V2 (zero-shot).")
    parser.add_argument("--test-30s", action="store_true", help="Chi test 30 giay dau roi dung.")
    parser.add_argument("--dong-bo", action="store_true", help="Chi can khop khau hinh cac ban da doi, khong convert lai.")
    parser.add_argument("--kiem-tra", action="store_true", help="Kiem tra python/torch/CUDA/openvoice/checkpoint/ffmpeg roi dung.")
    parser.add_argument("--khong-doi-cao-do", action="store_true", help="Tat dich cao do mau giong.")
    parser.add_argument("--tau", type=float, default=TAU, help="Do manh doi giong 0.1-0.7 (mac dinh 0.3).")
    parser.add_argument("--doan-giay", type=int, default=DOAN_GIAY, help="Do dai moi doan convert, giay (mac dinh 120).")
    parser.add_argument("--lien-tuc", action="store_true", help="Chap nhan de tuong thich cu (khong doi gioi han).")
    parser.add_argument("--che-do-nhanh", action="store_true", help="Chap nhan de tuong thich cu — OpenVoice khong co khuếch tán nen co nay khong tac dung.")
    parser.add_argument("--khong-can-khop", action="store_true", help="Tat tu can khop khau hinh sau moi ban (mac dinh BAT).")
    parser.add_argument("--mux", action="store_true", help="Bat tu ghep mux sau moi ban (mac dinh TAT tu 07/12/2026 — file wav chi lam mau de tron; chi bat khi muon nghe thu ban thuan).")
    parser.add_argument("--khong-mux", action="store_true", help="Tat tu ghep mux (mac dinh da TAT; giu de tuong thich cu — panel cu truyen co nay).")
    parser.add_argument("--mux-truoc", type=int, default=MUX_TRUOC_MAC_DINH, help="So file mux toi da worker ghep truoc vao da-mux/ khi bat --mux (mac dinh 3); ban sau OBS tron + ghep dan khi live. 0 = khong ghep truoc.")
    parser.add_argument("--can-lai", action="store_true", help="Can lai khau hinh tat ca ban da co khi resume (mac dinh chi can ban cu hon worker).")
    args = parser.parse_args()
    TAU = args.tau
    if not (0.0 <= TAU <= 0.5):
        # N5: kep tau 0.0-0.5 (tren 0.5 giong robot). Panel cho keo toi
        # 0.7 — worker se kep xuong 0.5 va bao ro o day.
        log("CANH BAO: --tau %.2f ngoai khoang 0.0-0.5 — kep ve %.2f." % (TAU, min(0.5, max(0.0, TAU))))
        TAU = min(0.5, max(0.0, TAU))
    DOAN_GIAY = args.doan_giay
    if DOAN_GIAY < 30 or DOAN_GIAY > 600:
        log("CANH BAO: --doan-giay %d ngoai khoang 30-600 — kep ve %d."
            % (DOAN_GIAY, min(600, max(30, DOAN_GIAY))))
        DOAN_GIAY = min(600, max(30, DOAN_GIAY))
    if args.mux_truoc < 0:
        log("CANH BAO: --mux-truoc %d am — kep ve 0 (khong ghep truoc)." % args.mux_truoc)
        args.mux_truoc = 0
    # 07/12/2026: mux mac dinh TAT — chi bat khi user truyen --mux ro
    # rang (--khong-mux thang neu ca 2 cung co, de tuong thich cu).
    args.mux_bat = bool(args.mux and not args.khong_mux)
    if args.mux and args.khong_mux:
        log("CANH BAO: co ca --mux va --khong-mux — uu tien --khong-mux (khong ghep mux).")
    if args.che_do_nhanh:
        log("Co --che-do-nhanh duoc bo qua: OpenVoice khong dung khuếch tán nen khong co che do nhanh/cham.")
    # Che do can dong bo rieng: python worker-doi-giong-openvoice.py --dong-bo
    # (khong convert lai, chi can cac ban da doi san trong da-doi cho
    # khop giong goc — dung cho cac ban lam tu ban worker cu).
    if args.dong_bo:
        log("=== Can dong bo cac ban da doi voi giong goc (khong convert lai) ===")
        if not os.path.exists(SOURCE_WAV):
            log("LOI: khong thay file goc: %s" % SOURCE_WAV)
            return
        if not os.path.isdir(OUT_DIR):
            log("LOI: khong thay thu muc da doi: %s" % OUT_DIR)
            return
        ds = sorted(f for f in os.listdir(OUT_DIR)
                    if _la_file_ban(f) and f != "giong-v01.wav")
        if not ds:
            if not any(_la_file_ban(f) for f in os.listdir(OUT_DIR)):
                log("Thu muc da-doi trong — chua co ban nao de can. "
                    "Chay worker doi giong truoc roi hay dong-bo.")
            else:
                log("Chi co ban goc v01 — khong co ban da doi nao de can.")
            return
        for i, f in enumerate(ds):
            log("TIEN_DO: %d Đang cân bản %s (%d/%d)"
                % (int(i / max(1, len(ds)) * 100), f, i + 1, len(ds)))
            try:
                can_dong_bo_audio(SOURCE_WAV, os.path.join(OUT_DIR, f))
            except Exception as e:
                log("Ban %s can loi: %s — bo qua, lam tiep ban sau." % (f, e))
        log("TIEN_DO: 100 Cân xong — mở OBS phát thử 1 vòng kiểm tra khẩu hình")
        log("=== Xong can dong bo — mo OBS phat thu 1 vong kiem tra khau hinh. ===")
        return
    if args.kiem_tra:
        che_do_kiem_tra()
        return
    # Che do test nhanh 30 giay: chi test OpenVoice roi dung,
    # khong chay tiep ban day du.
    if args.test_30s:
        che_do_test_30s()
        return
    log("=== Worker doi giong OpenVoice khoi dong ===")
    log("Worker phien ban %s (OpenVoice V2)" % WORKER_VERSION)
    log("Dong co: OpenVoice V2 ToneColorConverter — khong watermark, tau %.2f, doan %d giay, tu can khop %s."
        % (TAU, DOAN_GIAY, "TAT" if args.khong_can_khop else "BAT"))
    if args.mux_bat:
        log("Mux 1 nguon: BAT (--mux) — ghep truoc toi da %d ban vao da-mux/, "
            "ban sau OBS se tron + ghep dan khi live." % args.mux_truoc)
    elif args.khong_mux:
        log("Mux 1 nguon: TAT (--khong-mux) — chi xuat file wav (lam mau de tron).")
    elif not os.path.exists(VIDEO_GOC):
        log("Mux 1 nguon: TAT (mac dinh) — chua co video-cam.mp4, chi xuat file wav.")
    else:
        log("Mux 1 nguon: TAT (mac dinh tu 07/12/2026) — chi xuat file wav lam mau de tron; "
            "muon ghep san thi chay lai voi --mux.")
    # N2: lay lock truoc khi lam gi — 2 worker cung chay se dua state/file tam.
    if not _lay_lock():
        return
    global _DUNG
    try:
        _chay_batch(args)
    except KeyboardInterrupt:
        _DUNG = True
        log("Nhan Ctrl+C — dung worker, khong ghep bu mux.")
    finally:
        # M9: backfill chay ca khi 3 loi lien tiep / return som, nhung
        # ton trong Ctrl+C (co _DUNG).
        if not _DUNG:
            _chay_backfill_mux(args)
        _tha_lock()

if __name__ == "__main__":
    main()
