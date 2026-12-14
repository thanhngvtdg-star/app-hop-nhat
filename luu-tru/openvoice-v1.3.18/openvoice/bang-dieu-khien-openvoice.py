# -*- coding: utf-8 -*-
"""
Thanh.ngvt — OpenVoice: Bang dieu khien DOI GIONG bang OpenVoice V2.
Chay bang chuot, khong can cmd. Mo bang file exe (dong goi bang
`flet pack`) hoac chay `flet run bang-dieu-khien-openvoice.py`.

Ban OpenVoice cua bang Thanh.ngvt chinh: cung thu muc audio, cung ten
file, cung luong chay (mau giong, worker, TIEN_DO, dung-1-lan) — chi
thay dong co convert tu Seed-VC (khuech tan 25 buoc) sang OpenVoice
ToneColorConverter (feed-forward ~33M, khong khuech tan, khong TTS),
nen doi 1 ban 30 phut chi mat vai phut thay vi ~25 phut.

Phien ban 1.2.4 (04/12/2026): tu don file mux cu khi doi video —
worker phat hien video-cam.mp4 da doi (kich thuoc + ngay sua, luu dau
o da-mux/.video-goc.txt) thi xoa het file mux cu truoc khi convert;
tung file mux cu cung bi kiem tra han (moi hon ca wav va video goc
moi giu) o worker, script OBS va muxer du phong — mo OBS khong con
hien video cu. Nut 'Khoi phuc scene Mux' khong bat buoc
video-cam-v01.mp4 nua (worker khong bao gio tao file nay vi v01 la
giong goc) ma dung ban mux thap nhat dang co trong da-mux.
Phien ban 1.2.6 (05/12/2026): chay lai worker khi 101 ban wav da du
(kieu chay --khong-mux truoc do) thi worker ghep bu mux cho 3 ban dau
(v01-v03) vao da-mux/ thay vi thoat ngay vi next_number (102) > gioi
han (101) — nut 'Khoi phuc scene Mux' dung duoc ma khong can chay
ffmpeg tay. Bo muc cao do +2, -2 (07/12/2026, xem them duoi) —
1 mau = 3 cap (0, +1, -1), 20 mau = 61 ban (v01 + 60).
Phien ban 1.3.0 (07/12/2026): gom het loi worker con lai tu ban phan
tich code — dich cao do loi thi bo so (khong dung mau goc thay the),
state ghi atomic + validate, worker tu tao v01, kiem tra o truoc moi
ban convert/mux, khoa chong chay 2 worker, dong bang danh sach cap.
Them 07/12/2026: tach video doi ten lai toi da 3 lan (cach 2 giay) va
kiem tra lai OBS ngay truoc khi doi ten — sua loi WinError 32 tren
GTX 1050 Ti ngay 06/12 (file dich bi giu nen doi ten .tam that bai).
Them 07/12/2026 (2): tach video that bai khong ro nguyen nhan + o
day vi da-mux khong tu don + ffmpeg treo — (a) kiem tra o trong
TRUOC khi copy (can it nhat 2 lan file nguon + 512 MB, thieu thi
dung som va bao ro so GB), ghi ro loi ffmpeg (ma + stderr) moi lan
that bai thay vi chi bao "that bai"; (b) tach video moi XOA HAN
du lieu phien cu (ban giong da doi, file mux trong da-mux, backup
cu) thay vi chuyen vao backup — mau giong giu nguyen; Video Cam
trong scene tu tro ve video-cam.mp4 moi, worker xong tu khoi phuc
scene sang mux moi nhat (khong mo OBS); (c) theo doi PID ffmpeg do
panel khoi chay + nut "Dung ffmpeg" (chi giet PID cua minh), ffmpeg
treo qua 30 phut tu dung. Bo muc cao do +2, -2: DICH_CAO_DO =
[0, +1, -1] — 1 mau = 3 cap (v01 + 3), 20 mau = 61 ban, muon ~100
ban can 33 mau. KHONG them muc le 0,1 nac (ten file cache dung %+d
nen 0,1...0,9 deu thanh dich+0.wav, de nhau, trung van tay).
Phien ban 1.2.5 (04/12/2026): sua 4 loi o doan nhan mau giong —
panel dem TRUNG mau (sau khi worker doi .m4a->.wav, thu muc co ca 2
dinh dang cua cung 1 giong nen 21 mau dem thanh 42, tong ban 211 thay
vi 106): gio dem theo goc ten rieng biet, uu tien ten .wav; xep mau
theo so tu nhien (1, 2, ... 10 thay vi 1, 10, 11, 2...) o ca panel
va worker; file mau dich cao do trong _tam duoc kiem tra han voi mau
goc (thay mau cung ten thi dich lai, khong dung giong cu); file
.tam.wav do dang khong con tinh la mau. Khong doi muc cao do
(0, +1, -1, +2, -2) — vu giong hut hoi se xu ly sau.
Phien ban 1.2.3 (02/12/2026): nut 'Cai ffmpeg' that o buoc 1 —
truoc day buoc cai dat KHONG cai ffmpeg ma dong loi tach video lai chi
toi nut 'Cai ffmpeg (neu thieu)' khong co that; nut moi cai bang winget
(chi dung nguon winget, tranh loi chung chi msstore 0x8a15005e gap tren
may moi ngay 02/12) va buoc 'Cai dat ngay' gio cung cai ffmpeg neu thieu.
Mux dan: worker chi ghep truoc 3 ban mux (--mux-truoc 3), script OBS tu
ghep dan ban tiep theo trong luc live roi xoa ban da phat (giu 2 ban
moi nhat) — ghep het 106 ban x 1,4 GB lam day o C: giua chung (gap
02/12). Nhat ky luu ra %APPDATA% thay vi thu muc cai dat (het loi
Permission denied khi khong chay quyen admin).
Phien ban 1.2.2 (29/11/2026): nut 'Cai Python cho OBS' o buoc 1 —
tai + cai Python 3.11 (ban OBS 30+ can, ban 3.10/3.14 khong dung
duoc) roi tu tro OBS toi no (global.ini [Python] Path64bit); o link
copy duoc link tai Python 3.11. Nhan dien moi: anh dai dien + ten
Nguyen Van Thanh • WinEcom o dau trang, icon app tu anh dai dien.
Phien ban 1.2.1 (29/11/2026): nut 'Khoi phuc scene Mux' o buoc 4 —
tu chuyen Scene Collection OBS sang ban mux 1 nguon (tat OBS, sua
tai cho: Video Cam -> da-mux/video-cam-v01.mp4, xoa Audio Giong,
bo filter Render Delay, Sync Offset ve 0); nut 'Tu kiem tra & sua
loi cai dat' o buoc 1 — chan doan DLL torch nhu chan-doan-torch.py
cua ban Seed-VC roi tu sua (xoa ~orch hong, nang torch 2.4.0 ->
2.4.1 vi wheel 2.4.0 thieu libomp140, cai lai VC++ Redist neu
thieu DLL he thong, ha numpy 2.x xuong 1.26.4). Buoc 1 cai luon
torch 2.4.1 thay vi 2.4.0.
Phien ban 1.2.0 (29/11/2026): worker tu ghep mux sau moi ban xong —
giong-vXX.wav + video-cam.mp4 -> da-mux/video-cam-vXX.mp4 de OBS chay
1 nguon duy nhat, het lech do 2 nguon khoi dong rieng nhau; kem theo
script OBS mux moi + chuong trinh muxer du phong trong bo cai.
Phien ban 1.1.3 (28/11/2026): sua loi dem mau giong — cac cho
kiem tra mau chi dem .wav nen bao 'thu muc trong' du da them .m4a;
gio dem ca .wav/.mp3/.mp4/.m4a/.aac/.ogg (worker tu doi sang .wav
bang ffmpeg khi chay).
Phien ban 1.1.2 (27/11/2026): cat doan chong 50ms roi crossfade —
tong do dai ra dung bang file goc, het lech tu goc (tu can khop
v1.1.1 chi con la luoi an toan).
Phien ban 1.1.1 (27/11/2026): tu can khop khau hinh sau moi ban.
  1. Cai dat 1 lan: git clone OpenVoice, pip install --no-deps -e
     (KHONG keo faster-whisper/av/gradio/MeloTTS — cac goi do hong
     hoac thua tren Python 3.10/Colab), tai checkpoint V2 tu Hugging
     Face (link S3 goc trong docs OpenVoice da chet), kiem tra 9/9 muc.
  2. Tach video that -> video cam + audio goc (khong can app chinh).
  3. Them mau giong -> Chay Worker doi giong (OpenVoice V2, tau 0.3)
  4. Nghe thu ban v02 / Mo OBS (scene collection chung voi ban Seed-VC)

Tu v1.1.1: worker tu can khop khau hinh sau moi ban xong (noi
crossfade 50ms moi moi noi lam file ngan dan ~0,45 giay voi file
19,5 phut) — ban moi ra da khop video; nut 'Can khop khau hinh'
chi dung cho ban cu lam tu v1.1.0 tro ve truoc.

So ban worker lam KHONG con co dinh 99 nua: bang so cap (mau giong x
cao do) chua dung — 10 mau = 50 ban, 21 mau = 105 ban, moi ban 1 van
tay khac nhau. Muon them ban: them mau giong roi chay lai worker.
Chi dung giong nguoi trong team, co dong y. Giong AI chi dung cho
video quay san, phai bat nhan AI-generated content khi dang.

Chat luong: OpenVoice do duoc THAP HON Seed-VC (SECS 0.755 so voi
0.868, WER 15.5% so voi 12.0% trong bang danh gia cua chinh Seed-VC)
— ban nay doi toc do lay chat luong. Nghe thu v02 truoc khi chay ca
batch.
"""
import asyncio
import copy
import ctypes
import json
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request

try:
    import winreg  # Windows-only; de PyInstaller/flet pack thay duoc khi dong goi
except ImportError:  # Linux/macOS: khong co winreg
    winreg = None

import flet as ft

# ---------------------------------------------------------------- duong dan
ROOT = r"C:\OBS-AntiReplay"
AUDIO_DIR = os.path.join(ROOT, "audio-doi-giong")
MAU_GIONG_DIR = os.path.join(AUDIO_DIR, "mau-giong")
DINH_DANG_MAU = (".wav", ".mp3", ".mp4", ".m4a", ".aac", ".ogg")  # dinh dang mau giong chap nhan (worker tu doi sang .wav khi chay)

def _sap_xep_tu_nhien(chuoi):
    """Khoa sap xep tu nhien: 'mau 2' dung truoc 'mau 10' (so sanh cac
    cum chu so theo gia tri so, khong theo thu tu chu cai)."""
    return [int(p) if p.isdigit() else p.lower() for p in re.split(r"(\d+)", chuoi)]

def _la_file_mau(ten):
    """File mau giong hop le: dung dinh dang chap nhan, khong phai file
    tam .tam.wav do dang (doi mau bi ngat giua chung de lai)."""
    t = ten.lower()
    return t.endswith(DINH_DANG_MAU) and ".tam." not in t

def _danh_sach_mau_giong():
    """Danh sach ten mau giong RIENG BIET theo goc ten — moi giong 1 ten.
    Sau khi worker doi .m4a->.wav, thu muc co ca 2 dinh dang cua cung 1
    giong nen dem theo file se dem trung (21 mau thanh 42, tong ban 211
    thay vi 106). Uu tien ten .wav neu co ca 2, khong thi ten goc. Sap
    xep tu nhien theo so. Tra ve [] neu thu muc khong ton tai."""
    if not os.path.isdir(MAU_GIONG_DIR):
        return []
    theo_goc = {}
    for f in os.listdir(MAU_GIONG_DIR):
        if not _la_file_mau(f):
            continue
        goc = os.path.splitext(f)[0]
        if goc not in theo_goc or f.lower().endswith(".wav"):
            theo_goc[goc] = f
    return sorted(theo_goc.values(), key=_sap_xep_tu_nhien)
DA_DOI_DIR = os.path.join(AUDIO_DIR, "da-doi")
WORKER_LOG = os.path.join(AUDIO_DIR, "worker.log")
GIONG_GOC = os.path.join(AUDIO_DIR, "giong-goc.wav")
VIDEO_CAM = os.path.join(AUDIO_DIR, "video-cam.mp4")
SO_MUC_CAO_DO = 3  # DICH_CAO_DO cua worker: 0, +1, -1 (tu v1.2.6 bo +2, -2)
OPENVOICE_DIR = r"C:\openvoice"
CHECKPOINT_DIR = os.path.join(OPENVOICE_DIR, "checkpoints_v2", "converter")
WORKER_TEN = "worker-doi-giong-openvoice.py"
MUX_SCRIPT_TEN = "obs-doi-video-mux-khi-het-video.py"  # script OBS ban mux 1 nguon (v1.2.0)
MUXER_TEN = "mux-giong-vao-video.py"  # chuong trinh muxer chay rieng, du phong (v1.2.0)
MUX_HUONG_DAN_TEN = "HUONG-DAN-mux.md"  # huong dan doi OBS sang 1 nguon (v1.2.0)
MUX_SCENE_TEN = "TikTok Chong Phat Lap + Doi Giong (Mux).json"  # bo scene OBS da chinh san cho ban mux 1 nguon (v1.2.1)
FILE_SCENE_TEN = ("chong-phat-lap.shader", "overlay.html", "grain.html",
                  "interstitial.html")  # file scene OBS tro toi (v1.3.2)
BANG_DIEU_KHIEN_HTML_TEN = "bang-dieu-khien.html"  # bang sua lop phu dong (v1.3.4):
# mo bang trong trinh duyet, chinh chu chay/dong tin/toc do, xem truoc
# truc tiep roi tai overlay.html moi ve chep de (khong can mo code).
SCENE_COLLECTION_TEN = "TikTok Chong Phat Lap + Doi Giong"  # ten Scene Collection trong OBS
DA_MUX_DIR = os.path.join(AUDIO_DIR, "da-mux")  # video-cam-vXX.mp4 da ghep mux (v1.2.0)
OBS_EXE = r"C:\Program Files\obs-studio\bin\64bit\obs64.exe"
OBS_LOCALE = r"C:\Program Files\obs-studio\data\obs-studio\locale\en-US.ini"

# Python cho OBS (v1.2.2): OBS 30+ tren Windows CHI nhan dung Python
# 3.11 (ban 3.10 cua OpenVoice va 3.14 tren may deu KHONG dung duoc —
# sai ban la script khong load, OBS khong bao loi). Link da kiem tra
# song ngay 29/11/2026 (HTTP 200).
OBS_PYTHON_URL = "https://www.python.org/ftp/python/3.11.9/python-3.11.9-amd64.exe"
OBS_PYTHON_TEN_FILE = "python-3.11.9-amd64.exe"
OBS_PYTHON_VERSION = "3.11"

# Link tai checkpoint V2 — Hugging Face (da kiem tra song 26/11/2026).
# Link S3 goc trong docs OpenVoice DA CHET (bucket khong ton tai nua),
# KHONG dung bat ky URL S3 nao.
HF_CONFIG_URL = "https://huggingface.co/myshell-ai/OpenVoiceV2/resolve/main/converter/config.json"
HF_CKPT_URL = "https://huggingface.co/myshell-ai/OpenVoiceV2/resolve/main/converter/checkpoint.pth"
OPENVOICE_GIT_URL = "https://github.com/myshell-ai/OpenVoice"

# Cac goi nho can thiet luc import openvoice.text — goi pure-python,
# khong keo theo faster-whisper/av/gradio/MeloTTS.
GOI_NHO_OPENVOICE = ["librosa", "soundfile", "eng_to_ipa", "inflect",
                     "unidecode", "pypinyin", "cn2an", "jieba"]


def _thu_muc_chuong_trinh():
    """Thu muc chua chuong trinh dang chay: thu muc exe khi dong goi
    (frozen), thu muc file .py khi chay tu source."""
    if getattr(sys, "frozen", False):
        return os.path.dirname(os.path.abspath(sys.executable))
    return os.path.dirname(os.path.abspath(__file__))


THU_MUC_GOC = _thu_muc_chuong_trinh()  # thu muc chua file nay / exe


def _tim_file_anh_dai_dien():
    """Ten asset anh dai dien neu co file: tim trong thu muc assets canh
    chuong trinh (flet run) hoac trong _MEIPASS (exe dong goi bang
    flet pack --add-data "assets:assets"). Tra ve ten tuong doi dung
    cho ft.Image (flet phuc vu asset theo ten) hoac None neu khong thay."""
    ten = os.path.join("assets", "anh-dai-dien-thanh.png")
    for goc in (getattr(sys, "_MEIPASS", None), THU_MUC_GOC):
        if goc and os.path.exists(os.path.join(goc, ten)):
            return "anh-dai-dien-thanh.png"
    return None

# ---------------------------------------------------------------- phien ban + nhan dien
PHIEN_BAN = "1.3.18"
NGAY_PHAT_HANH = "07/12/2026"
TEN_APP = "Thanh.ngvt — OpenVoice"
MAU_NEN = "#0B0B0E"       # Gold Noir: nen den
MAU_NEN_NHAT = "#141419"  # nen the
MAU_THE = "#1C1C24"
MAU_VIEN = "#2A2A33"
MAU_VANG = "#FFC107"      # vang thuong hieu
MAU_VANG_NHAT = "#FFD54A"
MAU_CHU = "#F2F2F2"
MAU_CHU_MO = "#9C9C9C"
MAU_OK = "#2ECC71"
MAU_LOI = "#FF6B5E"


def _kw_an_cua_so():
    """Windows: chay lenh con KHONG hien cua so cmd — 2 lop bao ve:
    CREATE_NO_WINDOW + STARTUPINFO wShowWindow=SW_HIDE (lop 2 phong
    truong hop lenh con tu mo cua so)."""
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


def _lenh_winget_cai(goi, *them):
    """Lenh winget install LUON chi dung nguon 'winget'.
    Mac dinh winget tim ca 2 nguon (winget + msstore); tren may moi,
    nguon msstore hay loi chung chi 0x8a15005e ('The server certificate
    did not match any of the expected values') lam CA LENH that bai
    du goi da co san trong nguon winget."""
    return ["winget", "install", "--source", "winget", goi,
            "--accept-source-agreements", "--accept-package-agreements", *them]


def chay_ngam(cmd, cwd=None, timeout=None):
    """Chay lenh khong hien cua so cmd (Windows) — tra ve CompletedProcess."""
    kw = {"capture_output": True, "text": True, "encoding": "utf-8",
          "errors": "replace", "cwd": cwd}
    if timeout is not None:
        kw["timeout"] = timeout
    kw.update(_kw_an_cua_so())
    return subprocess.run(cmd, **kw)


# Theo doi tien trinh ffmpeg do panel khoi chay (07/12/2026) — de nut
# "Dung ffmpeg" giet dung PID cua minh, KHONG giet ffmpeg cua CapCut
# hay app khac. Chi ffmpeg chay qua chay_ffmpeg_theo_doi moi co trong
# danh sach nay (tach video); ffmpeg cua worker/OBS khong thuoc panel.
_FFMPEG_DANG_CHAY = set()
_FFMPEG_KHOA = threading.Lock()


def chay_ffmpeg_theo_doi(cmd, timeout=1800):
    """Chay ffmpeg co theo doi PID + timeout (dung cho tach video).
    Tra ve CompletedProcess (them thuoc tinh timed_out). Qua timeout
    thi kill tien trinh roi tra ve returncode -1 thay vi nem
    TimeoutExpired ra ngoai (tach_video cu de no bay ra _chay_an_toan
    chi hien 1 dong 'LOI: timed out' khong noi ro buoc nao, file .tam
    thi khong duoc don)."""
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE,
                            stderr=subprocess.PIPE, text=True,
                            encoding="utf-8", errors="replace",
                            **_kw_an_cua_so())
    with _FFMPEG_KHOA:
        _FFMPEG_DANG_CHAY.add(proc)
    try:
        out, err = proc.communicate(timeout=timeout)
        kq = subprocess.CompletedProcess(cmd, proc.returncode, out, err)
        kq.timed_out = False
        return kq
    except subprocess.TimeoutExpired:
        try:
            proc.kill()
        except Exception:
            pass
        try:
            out, err = proc.communicate(timeout=10)
        except Exception:
            out, err = "", ""
        kq = subprocess.CompletedProcess(cmd, -1, out or "",
                                         (err or "") + "\n[TIMEOUT]")
        kq.timed_out = True
        return kq
    finally:
        with _FFMPEG_KHOA:
            _FFMPEG_DANG_CHAY.discard(proc)


def chay_gui(cmd, cwd=None):
    """Mo ung dung CO giao dien (Explorer, OBS) — KHONG an cua so."""
    return subprocess.Popen(cmd, cwd=cwd)


def _doc_dll_nhap(duong_dan):
    """Doc danh sach DLL ma 1 file PE (.dll/.exe) can (Import Table) —
    port tu chan-doan-torch.py cua ban Seed-VC (Python thuan, khong
    can dumpbin). Tra ve [] neu doc khong duoc."""
    try:
        with open(duong_dan, "rb") as f:
            data = f.read()
        if data[:2] != b"MZ":
            return []
        e_lfanew = struct.unpack_from("<I", data, 0x3C)[0]
        if data[e_lfanew:e_lfanew + 4] != b"PE\0\0":
            return []
        so_section = struct.unpack_from("<H", data, e_lfanew + 6)[0]
        kich_co_optional = struct.unpack_from("<H", data, e_lfanew + 20)[0]
        optional_bat_dau = e_lfanew + 24
        magic = struct.unpack_from("<H", data, optional_bat_dau)[0]
        # Data Directory: PE32+ bat dau o 112, PE32 o 96; Import Directory la muc 1
        dd_bat_dau = optional_bat_dau + (112 if magic == 0x20B else 96)
        import_rva, _ = struct.unpack_from("<II", data, dd_bat_dau + 8)
        if import_rva == 0:
            return []
        section_bat_dau = optional_bat_dau + kich_co_optional
        sections = []
        for i in range(so_section):
            off = section_bat_dau + i * 40
            va = struct.unpack_from("<I", data, off + 12)[0]
            kich_co = struct.unpack_from("<I", data, off + 16)[0]
            raw = struct.unpack_from("<I", data, off + 20)[0]
            sections.append((va, kich_co, raw))

        def rva_sang_offset(rva):
            for va, kich_co, raw in sections:
                if va <= rva < va + max(kich_co, 1):
                    return raw + (rva - va)
            return rva

        ten_dll = []
        off = rva_sang_offset(import_rva)
        while True:
            _, _, _, name_rva, _ = struct.unpack_from("<IIIII", data, off)
            if name_rva == 0:
                break
            noff = rva_sang_offset(name_rva)
            ket = data.index(b"\0", noff)
            ten_dll.append(data[noff:ket].decode("ascii", "replace"))
            off += 20
        return ten_dll
    except Exception:
        return []


def _tim_scene_file():
    """Tim file Scene Collection OBS dang co (tra ve duong dan hoac
    None neu chua co — luc do phai chep bo scene Mux kem theo app)."""
    appdata = os.environ.get("APPDATA", "")
    duong = os.path.join(appdata, "obs-studio", "basic", "scenes",
                         SCENE_COLLECTION_TEN + ".json")
    return duong if os.path.exists(duong) else None


def _doc_bo_scene_mau():
    """Doc dict bo scene Mux kem theo app (tra ve None neu khong doc
    duoc — luc do chi sua nguon nhu cu, khong khoi phuc scene)."""
    duong = os.path.join(THU_MUC_GOC, MUX_SCENE_TEN)
    try:
        with open(duong, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return None


def _khoi_phuc_scene_thieu(dl, mau):
    """Them lai scene + nguon bi thieu trong dict Scene Collection OBS
    (dl) tu bo scene mau kem theo app (mau) — v1.3.16 (10/12/2026):
    file scene tren may nguoi dung co the chi con scene 'Nghi Giai
    Lao' (2 scene Live + Video Cam + lop phu da mat khoi file), luc do
    nut 'Khoi phuc scene Mux' cu chi sua nguon trong file co san nen
    khong bao gio dua du scene tro lai. Ham nay them lai moi
    scene/nguon co trong mau ma dl thieu — chi them, khong bao gio ghi
    de scene/nguon da co (tuy chinh cua nguoi dung duoc giu nguyen;
    'Audio Giong' khong bao gio duoc them lai). Scene 'Video Cam'
    them lai duoc de trong local_file (khong tro ve
    video-cam-v01.mp4 — ban thuan, worker khong bao gio tao; script
    OBS se tu tro vao ban tron moi khi nap). Scene hien tai duoc dua
    ve scene live theo mau ('Live Chinh') de OBS mo len hien ngay
    scene live thay vi man hinh nghi. Tra ve danh sach ten da khoi
    phuc (rong neu da du)."""
    da_khoi_phuc = []
    if not isinstance(mau, dict):
        return da_khoi_phuc
    nguon_mau = mau.get("sources", [])
    if not isinstance(nguon_mau, list):
        return da_khoi_phuc
    nguon_hien = dl.get("sources", [])
    if not isinstance(nguon_hien, list):
        nguon_hien = []
    dl["sources"] = nguon_hien
    ten_co = set()
    for s in nguon_hien:
        if isinstance(s, dict) and s.get("name") is not None:
            ten_co.add(s.get("name"))
    for s in nguon_mau:
        if not isinstance(s, dict):
            continue
        ten = s.get("name")
        if ten is None or ten in ten_co or ten == "Audio Giong":
            continue
        ban_sao = copy.deepcopy(s)
        if ten == "Video Cam":
            # De trong de OBS khong phat nham ban thuan v01; script se
            # tu tro vao ban tron moi khi nap (giong nhanh chep file).
            ban_sao.setdefault("settings", {})["local_file"] = ""
        nguon_hien.append(ban_sao)
        ten_co.add(ten)
        da_khoi_phuc.append(ten)
    # Xep lai sources + scene_order theo thu tu mau (scene Live len
    # truoc); nguon/scene rieng cua nguoi dung giu nguyen thu tu o cuoi.
    thu_tu_nguon_mau = [s.get("name") for s in nguon_mau
                        if isinstance(s, dict) and s.get("name")]
    if thu_tu_nguon_mau:
        dl["sources"] = (
            [s for ten in thu_tu_nguon_mau for s in nguon_hien
             if isinstance(s, dict) and s.get("name") == ten]
            + [s for s in nguon_hien
               if not isinstance(s, dict) or s.get("name") not in thu_tu_nguon_mau])
    thu_tu_mau = [s.get("name") for s in nguon_mau
                  if isinstance(s, dict) and s.get("id") == "scene"
                  and s.get("name")]
    ten_order_cu = []
    order = dl.get("scene_order")
    if isinstance(order, list):
        for it in order:
            if isinstance(it, dict) and it.get("name"):
                ten_order_cu.append(it.get("name"))
    order_moi = [{"name": ten} for ten in thu_tu_mau]
    for ten in ten_order_cu:
        if ten not in thu_tu_mau:
            order_moi.append({"name": ten})
    dl["scene_order"] = order_moi
    # Scene hien tai ve scene live theo mau (mac dinh 'Live Chinh'):
    # OBS mo len se hien ngay scene live thay vi man hinh nghi.
    scene_live = mau.get("current_scene")
    if not scene_live and thu_tu_mau:
        scene_live = thu_tu_mau[0]
    if scene_live and scene_live in ten_co:
        if dl.get("current_scene") != scene_live:
            dl["current_scene"] = scene_live
            da_khoi_phuc.append("scene hiện tại → %s" % scene_live)
        if ("current_program_scene" in dl
                and dl.get("current_program_scene") != scene_live):
            dl["current_program_scene"] = scene_live
    return da_khoi_phuc


def _sua_scene_mux_1_nguon(dl, mux_file=None, mau_scene=None):
    """Sua dict Scene Collection OBS sang ban mux 1 nguon (ham thuan,
    test duoc rieng): xoa Audio Giong khoi sources + moi scene, bo
    filter Render Delay khoi Video Cam, Sync Offset cua Video Cam ve 0.
    Tu 07/12/2026 KHONG tro Video Cam sang file nao nua (mux_file=None):
    file worker chi lam mau, file tron cu khong chung minh duoc chua
    tung phat — de nguyen file hien tai cua Video Cam, script OBS se
    tu tro lai khi nap (chuan bi ban tron moi). Chi khi goi voi
    mux_file cu the (tuong thich cu) moi tro Video Cam sang file do.
    Tu v1.3.16 (10/12/2026): neu co mau_scene (dict bo scene Mux kem
    theo app) thi them lai scene + nguon bi thieu tu mau (xem
    _khoi_phuc_scene_thieu) va dua scene hien tai ve scene live —
    bam 'Khoi phuc' khi OBS loi se co du bo scene tro lai. Cac nguon
    khac giu nguyen. Tra ve (dl, danh sach ten da khoi phuc)."""
    def _la_render_delay(bo_loc):
        ten = str(bo_loc.get("name", "")).lower()
        ma = str(bo_loc.get("id", "")).lower()
        return "render delay" in ten or "render_delay" in ma

    da_khoi_phuc = []
    if mau_scene is not None:
        da_khoi_phuc = _khoi_phuc_scene_thieu(dl, mau_scene)
    nguon_moi = []
    for s in dl.get("sources", []):
        if s.get("name") == "Audio Giong":
            continue
        if s.get("name") == "Video Cam":
            if mux_file:
                s.setdefault("settings", {})["local_file"] = mux_file
            s["sync_offset"] = 0
            loc = s.get("filters")
            if isinstance(loc, list):
                s["filters"] = [f for f in loc if not _la_render_delay(f)]
        items = s.get("settings", {}).get("items")
        if isinstance(items, list):
            s["settings"]["items"] = [it for it in items if it.get("name") != "Audio Giong"]
        nguon_moi.append(s)
    dl["sources"] = nguon_moi
    return dl, da_khoi_phuc


def _ghi_python_obs_ini(noi_dung, duong_dan):
    """Sua/chen key Path64bit trong section [Python] cua global.ini OBS
    (ham thuan, test duoc rieng — sua theo dong nen giu NGUYEN moi dong
    khac, chi doi/them dung 1 dong Path64bit). Duong dan ghi theo kieu
    OBS tu ghi: gach cheo xuoi (C:/...). Tra ve (noi_dung_moi, da_doi)."""
    dong_moi = "Path64bit=" + duong_dan.replace("\\", "/")
    dong = noi_dung.splitlines()
    vi_tri_section = None
    vi_tri_key = None
    trong_section = False
    for i, d in enumerate(dong):
        cat = d.strip()
        if cat.startswith("[") and cat.endswith("]"):
            trong_section = cat[1:-1].strip().lower() == "python"
            if trong_section and vi_tri_section is None:
                vi_tri_section = i
            continue
        if trong_section and vi_tri_key is None and "=" in d:
            if d.split("=", 1)[0].strip().lower() == "path64bit":
                vi_tri_key = i
    if vi_tri_key is not None:
        dong[vi_tri_key] = dong_moi
        return "\n".join(dong) + "\n", True
    if vi_tri_section is not None:
        dong.insert(vi_tri_section + 1, dong_moi)
        return "\n".join(dong) + "\n", True
    if dong and dong[-1].strip() != "":
        dong.append("")
    dong.append("[Python]")
    dong.append(dong_moi)
    return "\n".join(dong) + "\n", True


def _doc_python_obs_ini(noi_dung):
    """Doc gia tri Path64bit trong section [Python] cua global.ini
    (ham thuan, dung de xac minh sau khi ghi). Tra ve duong dan hoac
    None neu khong co."""
    trong_section = False
    for d in noi_dung.splitlines():
        cat = d.strip()
        if cat.startswith("[") and cat.endswith("]"):
            trong_section = cat[1:-1].strip().lower() == "python"
            continue
        if trong_section and "=" in d:
            khoa, gia_tri = d.split("=", 1)
            if khoa.strip().lower() == "path64bit":
                return gia_tri.strip()
    return None


# ------------------------------------------------------------- tien do + ETA
def dinh_dang_thoi_gian(giay):
    """Giay -> '45 giây' / '3 phút 12 giây' / '1 giờ 05 phút'."""
    giay = max(0, int(round(giay)))
    if giay < 60:
        return "%d giây" % giay
    phut = giay // 60
    if phut < 60:
        return "%d phút %02d giây" % (phut, giay % 60)
    return "%d giờ %02d phút" % (phut // 60, phut % 60)


def tinh_eta(da_chay_giay, tien_do_0_1):
    """Thoi gian con lai uoc tinh = da chay * (1 - p) / p.
    Tra ve None khi chua du du lieu (p = 0)."""
    if tien_do_0_1 is None or tien_do_0_1 <= 0.001:
        return None
    if tien_do_0_1 >= 0.999:
        return 0.0
    return da_chay_giay * (1.0 - tien_do_0_1) / tien_do_0_1


class TienDo:
    """Component tien do dung chung cho moi tien trinh dai:
    thanh tien trinh + % + 'con khoang X' + 'da chay Y'.
    CHI goi cac ham nay tren luong UI (qua App.ui() khi o luong nen)."""

    def __init__(self):
        self._bat_dau = None
        self._vo_dinh = False
        self._pct = 0.0
        self.bar = ft.ProgressBar(value=0.0, color=MAU_VANG, bgcolor=MAU_THE,
                                  bar_height=12, border_radius=6)
        self.lbl_chu = ft.Text("Sẵn sàng", size=13, color=MAU_CHU_MO)
        self.lbl_phan_tram = ft.Text("0%", size=13, color=MAU_VANG,
                                     weight=ft.FontWeight.BOLD)
        self.khung = ft.Column([
            ft.Row([self.lbl_chu, self.lbl_phan_tram],
                   alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
            self.bar,
        ], spacing=4)

    def bat_dau(self, ten):
        self._bat_dau = time.time()
        self._vo_dinh = False
        self.bar.value = 0.0
        self.lbl_chu.value = "%s — bắt đầu..." % ten
        self.lbl_phan_tram.value = "0%"

    def dat(self, pct, text):
        """Cap nhat % that (pct: 0-100) + ETA tu thoi gian da chay."""
        pct = max(0.0, min(100.0, float(pct)))
        self._pct = pct
        self._vo_dinh = False
        self.bar.value = pct / 100.0
        self.lbl_phan_tram.value = "%d%%" % int(round(pct))
        if self._bat_dau is None:
            self._bat_dau = time.time()
        da_chay = time.time() - self._bat_dau
        eta = tinh_eta(da_chay, pct / 100.0)
        if eta is None:
            self.lbl_chu.value = "%s — đã chạy %s" % (text, dinh_dang_thoi_gian(da_chay))
        else:
            self.lbl_chu.value = "%s — còn khoảng %s (đã chạy %s)" % (
                text, dinh_dang_thoi_gian(eta), dinh_dang_thoi_gian(da_chay))

    def vo_dinh(self, text):
        """Thanh chay vo dinh (khong co % that — pip/git/winget): chi bao
        ten buoc + thoi gian da chay, KHONG bia % gia."""
        self._vo_dinh = True
        self.bar.value = None  # None = chay vo dinh trong Flet
        self.lbl_phan_tram.value = "…"
        if self._bat_dau is None:
            self._bat_dau = time.time()
        da_chay = time.time() - self._bat_dau
        self.lbl_chu.value = "%s — đã chạy %s" % (text, dinh_dang_thoi_gian(da_chay))

    def xong(self, text):
        self._vo_dinh = False
        self.bar.value = 1.0
        self.lbl_phan_tram.value = "100%"
        da_chay = (time.time() - self._bat_dau) if self._bat_dau else 0
        self.lbl_chu.value = "%s (xong trong %s)" % (text, dinh_dang_thoi_gian(da_chay))


def _tinh_ban_tron_tu_state(st):
    """Tinh so lieu ban tron tu state tron (tron-mux-state.json) de hien
    len muc 'So ban tron da dung' (v1.3.12). Tra ve dict hoac None neu
    state khong phai dict. Cac so deu tinh tu du lieu that trong state:
    - da_dung: so ban tron da dung cho video nay (len(hash_pattern)).
    - da_mux_xong: so ban da mux xong (tong cong, ke ca video truoc).
    - cap_dung / tong_cap: so cap doan rieng da dung / tong cap doan.
    - ty_le: cap_dung / tong_cap (0..1) — dung cho thanh tien do.
    - vong_con_ly_thuyet: so vong sach con lai (gioi han tren, chinh xac).
    - vong_con_thuc_te: uoc tinh thuc te (chon tham lam do duoc ~56%).
    - them_1_mau: so vong sach ly thuyet them duoc khi them 1 mau giong
      (moi mau render du 3 cao do -> them 6*k vong, k = file/nhom).
    - trang_thai: 'tot' (<70%), 'sap_het' (70-90%), 'het' (>=90%).
    - khuyen_nghi: chuoi huong dan hanh dong."""
    if not isinstance(st, dict):
        return None
    da_dung = len(st.get("hash_pattern") or [])
    da_mux_xong = st.get("da_tron_xong") or 0
    reset = st.get("so_lan_reset_pattern") or 0
    so_doan = st.get("so_doan") or 0
    anh_xa = st.get("anh_xa_cao_do") or {}
    nhom = {}
    for _f, c in anh_xa.items():
        nhom[c] = nhom.get(c, 0) + 1
    cap_dung = st.get("cap_da_dung") or []
    cap_rieng = set()
    for c in cap_dung:
        if isinstance(c, (list, tuple)) and len(c) == 3:
            cap_rieng.add((c[0], c[1], c[2]))
        elif isinstance(c, (list, tuple)) and len(c) == 2:
            for i in range(max(0, so_doan - 1)):
                cap_rieng.add((c[0], c[1], i))
    tong_cap = (sum((so_doan - 1) * k * (k - 1) for k in nhom.values())
                if nhom and so_doan > 1 else 0)
    kq = {"da_dung": da_dung, "da_mux_xong": da_mux_xong, "reset": reset,
          "so_doan": so_doan, "cap_dung": len(cap_rieng), "tong_cap": tong_cap,
          "ty_le": 0.0, "vong_con_ly_thuyet": None, "vong_con_thuc_te": None,
          "them_1_mau": None, "trang_thai": "chua_co_du_lieu",
          "khuyen_nghi": "Chưa có dữ liệu trộn cho video này."}
    if tong_cap <= 0 or so_doan <= 1:
        return kq
    ty_le = len(cap_rieng) / tong_cap
    cap_con = tong_cap - len(cap_rieng)
    vong_con_ly_thuyet = cap_con // (so_doan - 1)
    vong_con_thuc_te = int(vong_con_ly_thuyet * 0.56)
    k_tb = sum(nhom.values()) / len(nhom) if nhom else 0
    them_1_mau = int(6 * k_tb)
    if ty_le < 0.7:
        trang_thai = "tot"
        khuyen_nghi = ("TỐT — Còn nhiều, cứ chạy tiếp. Khi gần hết, thêm mẫu "
                       "giọng rồi chạy Worker mới để dùng lại video này, hoặc "
                       "đổi video khác (tự reset về 0).")
    elif ty_le < 0.9:
        trang_thai = "sap_het"
        khuyen_nghi = ("SẮP HẾT — Chuẩn bị: thêm mẫu giọng rồi chạy Worker mới "
                       "(thêm ~%d vòng sạch/mẫu) để dùng lại video này, hoặc "
                       "đổi video khác để reset về 0." % them_1_mau)
    else:
        trang_thai = "het"
        khuyen_nghi = ("NÊN ĐỔI NGAY — Cặp đoạn sắp hết, vòng sau sẽ lặp lại. "
                       "Thêm mẫu giọng + chạy Worker mới (thêm ~%d vòng "
                       "sạch/mẫu), hoặc đổi video để reset về 0." % them_1_mau)
    if reset > 0:
        khuyen_nghi += (" Đã hết pattern %d lần (phao cứu sinh đã reset) — "
                        "cặp đoạn đang được dùng lại." % reset)
    kq.update({"ty_le": ty_le, "vong_con_ly_thuyet": vong_con_ly_thuyet,
               "vong_con_thuc_te": vong_con_thuc_te, "them_1_mau": them_1_mau,
               "trang_thai": trang_thai, "khuyen_nghi": khuyen_nghi})
    return kq


class BangDieuKhienOpenVoice:
    def __init__(self, page: ft.Page):
        self.page = page
        self._worker_proc = None
        self._worker_dong_bo = False  # luot worker dang chay co phai --dong-bo khong
        self._dong_log = []  # cac dong log (de sao chep / luu file)
        self._tau = 0.3  # do manh doi giong (slider buoc 3)
        self._doan_giay = 120  # giay/doan khi convert; tu giam con 60 neu VRAM < 4 GB (GTX 1060 3GB)
        self._build_ui()
        self._ghi_dau_khoi_dong()
        self.kiem_tra_trang_thai()
        self.chay_nen(self.kiem_tra_tai_nguyen)
        threading.Thread(target=self._vong_poll, daemon=True).start()

    # ------------------------------------------------------------- luong UI
    def ui(self, fn):
        """Chay fn tren luong UI cua Flet (goi duoc tu bat ky luong nen nao).
        Flet 1.x: page.run_task() xep 1 coroutine chay tren vong lap UI."""
        async def _chay():
            try:
                fn()
            except Exception:
                pass
            try:
                self.page.update()
            except Exception:
                pass
        try:
            self.page.run_task(_chay)
        except Exception:
            pass

    def chay_nen(self, fn):
        threading.Thread(target=self._chay_an_toan, args=(fn,), daemon=True).start()

    def _chay_an_toan(self, fn):
        try:
            fn()
        except Exception as e:
            self.log("LOI: %s" % e)

    # ------------------------------------------------------------- log
    def log(self, msg):
        """Ghi 1 dong vao o nhat ky — qua luong UI (goi duoc tu luong nen)."""
        self._dong_log.append(msg)
        if len(self._dong_log) > 2000:
            self._dong_log = self._dong_log[-2000:]
        mau = MAU_CHU
        if msg.startswith("[LOI]"):
            mau = MAU_LOI
        elif msg.startswith("[OK]"):
            mau = MAU_OK
        elif msg.startswith("[CANH BAO]") or msg.startswith("CANH BAO"):
            mau = MAU_VANG
        dong = ft.Text(msg, size=12, color=mau)

        def _them():
            try:
                self.txt_log.controls.append(dong)
                if len(self.txt_log.controls) > 500:
                    self.txt_log.controls = self.txt_log.controls[-500:]
            except Exception:
                pass
        self.ui(_them)

    def sao_chep_nhat_ky(self, e=None):
        """Copy toan bo nhat ky vao clipboard (Windows: PowerShell
        Set-Clipboard doc tu file tam). Neu khong copy duoc thi luu ra
        file .txt trong %APPDATA%\\Thanh.ngvt OpenVoice va bao duong dan.
        Flet 1.1.2 khong co API clipboard tich hop."""
        noi_dung = "\n".join(self._dong_log)
        if os.name == "nt":
            try:
                tmp = os.path.join(tempfile.gettempdir(), "openvoice-nhat-ky.txt")
                with open(tmp, "w", encoding="utf-8") as f:
                    f.write(noi_dung)
                kq = chay_ngam(["powershell", "-NoProfile", "-Command",
                                "Get-Content -Raw -LiteralPath '%s' | Set-Clipboard" % tmp],
                               timeout=30)
                if kq.returncode == 0:
                    self.log("Đã sao chép nhật ký vào clipboard — dán (Ctrl+V) gửi tôi nếu cần.")
                    return
            except Exception as ex:
                self.log("Không sao chép được vào clipboard: %s" % ex)
        try:
            # v1.2.3: KHONG ghi vao THU_MUC_GOC — app cai trong
            # Program Files (x86) nen ghi o do bi Permission denied neu
            # khong chay quyen admin (gap 02/12/2026). Ghi vao %APPDATA%.
            thu_muc_log = os.path.join(os.environ.get("APPDATA") or
                                       os.path.expanduser("~"), "Thanh.ngvt OpenVoice")
            os.makedirs(thu_muc_log, exist_ok=True)
            duong = os.path.join(thu_muc_log, "nhat-ky-openvoice.txt")
            with open(duong, "w", encoding="utf-8") as f:
                f.write(noi_dung)
            self.log("Đã lưu nhật ký ra file: %s — mở file này, chọn hết (Ctrl+A) rồi copy." % duong)
        except Exception as ex:
            self.log("Không lưu được nhật ký: %s" % ex)

    # ------------------------------------------------------------- hop thoai
    def _hop_thoai(self, loai, tieu_de, noi_dung):
        """Hien hop thoai thong bao (goi duoc tu luong nen)."""
        mau = {"info": MAU_VANG, "warning": MAU_VANG, "error": MAU_LOI}.get(loai, MAU_VANG)
        icon = {"info": ft.Icons.INFO, "warning": ft.Icons.WARNING,
                "error": ft.Icons.ERROR}.get(loai, ft.Icons.INFO)

        def _hien():
            dlg = ft.AlertDialog(
                modal=True,
                title=ft.Row([ft.Icon(icon, color=mau, size=24),
                              ft.Text(tieu_de, size=16, weight=ft.FontWeight.BOLD)],
                             spacing=8),
                content=ft.Text(noi_dung, size=14),
                actions=[ft.FilledButton(content=ft.Text("Đã hiểu", color="#0B0B0E",
                                                         weight=ft.FontWeight.BOLD),
                                         bgcolor=MAU_VANG,
                                         on_click=lambda e: self.page.pop_dialog())],
                actions_alignment=ft.MainAxisAlignment.END,
            )
            self.page.show_dialog(dlg)
        self.ui(_hien)

    async def _hoi_async(self, tieu_de, noi_dung):
        """Hoi Co/Khong, tra ve True/False — dung trong handler async."""
        vong = asyncio.get_running_loop()
        tuong_lai = vong.create_future()

        def _dong(kq):
            if not tuong_lai.done():
                tuong_lai.set_result(kq)
            try:
                self.page.pop_dialog()
            except Exception:
                pass

        dlg = ft.AlertDialog(
            modal=True,
            title=ft.Row([ft.Icon(ft.Icons.HELP_OUTLINE, color=MAU_VANG, size=24),
                          ft.Text(tieu_de, size=16, weight=ft.FontWeight.BOLD)],
                         spacing=8),
            content=ft.Text(noi_dung, size=14),
            on_dismiss=lambda e: _dong(False),
            actions=[
                ft.Button(content=ft.Text("Không", size=14), on_click=lambda e: _dong(False)),
                ft.FilledButton(content=ft.Text("Có, tiếp tục", color="#0B0B0E",
                                                weight=ft.FontWeight.BOLD),
                                bgcolor=MAU_VANG, on_click=lambda e: _dong(True)),
            ],
            actions_alignment=ft.MainAxisAlignment.END,
        )
        self.page.show_dialog(dlg)
        return await tuong_lai

    def _hoi_xac_nhan(self, tieu_de, noi_dung):
        """Hoi Co/Khong, CHO ket qua. CHI goi tu luong nen (ham chay qua
        chay_nen) — goi tu luong UI se treo."""
        ket_qua = {}
        xong = threading.Event()

        async def _hien():
            try:
                ket_qua["ok"] = await self._hoi_async(tieu_de, noi_dung)
            except Exception:
                ket_qua["ok"] = False
            finally:
                xong.set()

        try:
            self.page.run_task(_hien)
        except Exception:
            return False
        xong.wait()
        return bool(ket_qua.get("ok", False))

    def _ghi_dau_khoi_dong(self):
        """Ghi file dau hieu 'bang da mo thanh cong' — nhu ban chinh."""
        try:
            with open(os.path.join(THU_MUC_GOC, "openvoice-khoi-dong-ok.txt"),
                      "w", encoding="utf-8") as f:
                f.write(time.strftime("%Y-%m-%d %H:%M:%S"))
        except Exception:
            pass

    # ------------------------------------------------------------- nut + khung
    def _nut_vang(self, text, on_click, icon=None):
        noi_dung = [ft.Text(text, size=14, weight=ft.FontWeight.BOLD, color="#0B0B0E")]
        if icon is not None:
            noi_dung.insert(0, ft.Icon(icon, size=18, color="#0B0B0E"))
        return ft.FilledButton(
            content=ft.Row(noi_dung, spacing=6, tight=True,
                           alignment=ft.MainAxisAlignment.CENTER),
            bgcolor=MAU_VANG, height=44, on_click=on_click)

    def _nut_thuong(self, text, on_click, icon=None):
        noi_dung = [ft.Text(text, size=14, color=MAU_CHU)]
        if icon is not None:
            noi_dung.insert(0, ft.Icon(icon, size=18, color=MAU_CHU))
        return ft.Button(
            content=ft.Row(noi_dung, spacing=6, tight=True,
                           alignment=ft.MainAxisAlignment.CENTER),
            bgcolor="#23232B", color=MAU_CHU, height=44, on_click=on_click)

    def _khung_muc(self, tieu_de, noi_dung):
        return ft.Container(
            content=ft.Column([
                ft.Text(tieu_de, size=15, weight=ft.FontWeight.BOLD, color=MAU_VANG),
                noi_dung,
            ], spacing=8),
            bgcolor=MAU_NEN_NHAT, border_radius=ft.BorderRadius.all(10),
            border=ft.Border.all(1, MAU_VIEN), padding=ft.Padding.all(12),
        )

    # ------------------------------------------------------------- giao dien
    def _build_ui(self):
        page = self.page
        page.title = "%s • WinEcom • v%s" % (TEN_APP, PHIEN_BAN)
        page.bgcolor = MAU_NEN
        page.scroll = ft.ScrollMode.AUTO
        page.padding = ft.Padding.all(12)
        try:
            page.window.width = 880
            page.window.height = 920
        except Exception:
            pass

        # ----- Dau trang: anh dai dien (neu co) + ten + phien ban
        anh_src = _tim_file_anh_dai_dien()
        if anh_src:
            anh = ft.Container(
                content=ft.Image(src=anh_src, width=64, height=64,
                                 fit=ft.BoxFit.COVER),
                width=64, height=64,
                border_radius=ft.BorderRadius.all(32),
                border=ft.Border.all(2, MAU_VANG),
                clip_behavior=ft.ClipBehavior.ANTI_ALIAS)
        else:  # khong co file anh (vd chay tu source chua copy assets): chu O vang nhu cu
            anh = ft.Container(
                content=ft.Text("O", size=30, weight=ft.FontWeight.BOLD, color="#0B0B0E"),
                width=64, height=64, bgcolor=MAU_VANG,
                border_radius=ft.BorderRadius.all(32),
                alignment=ft.Alignment.CENTER)
        dau_trang = ft.Column([
            ft.Row([
                anh,
                ft.Column([
                    ft.Text(TEN_APP, size=20, weight=ft.FontWeight.BOLD, color=MAU_VANG),
                    ft.Text("Nguyễn Văn Thành • WinEcom", size=13,
                            weight=ft.FontWeight.BOLD, color=MAU_VANG_NHAT),
                    ft.Text("Đổi giọng bằng OpenVoice V2 — nhanh hơn Seed-VC",
                            size=13, color=MAU_CHU_MO),
                ], spacing=2, expand=True),
                ft.Container(
                    content=ft.Text("  v%s  •  %s  " % (PHIEN_BAN, NGAY_PHAT_HANH),
                                    size=12, weight=ft.FontWeight.BOLD, color="#0B0B0E"),
                    bgcolor=MAU_VANG, border_radius=ft.BorderRadius.all(6),
                    padding=ft.Padding.symmetric(horizontal=6, vertical=6)),
            ], spacing=12, vertical_alignment=ft.CrossAxisAlignment.CENTER),
            ft.Container(height=2, bgcolor=MAU_VANG),
            ft.Text("Chỉ cần nhấn nút, không gõ lệnh. Làm theo thứ tự 1 → 2 → 3 → 4.",
                    size=13, color=MAU_CHU_MO),
        ], spacing=8)

        # ----- Trang thai
        self.lbl_trang_thai = ft.Text("...", size=13, color=MAU_CHU)
        khung_trang_thai = self._khung_muc("Trạng thái", ft.Column([
            self.lbl_trang_thai,
            ft.Row([self._nut_thuong("Kiểm tra lại trạng thái",
                                     lambda e: self.kiem_tra_trang_thai(),
                                     icon=ft.Icons.REFRESH)], wrap=True),
        ], spacing=8))

        # ----- Tai nguyen (5 hang)
        self.lbl_tai_nguyen = {}
        hang_tai_nguyen = []
        for khoa, ten, ghi_chu in [
            ("py310", "Python 3.10", "OpenVoice chạy bằng Python 3.10 (máy bạn đang có 3.14)"),
            ("torch", "Torch + CUDA", "dùng chung môi trường torch của Seed-VC"),
            ("ffmpeg", "FFmpeg", "đổi định dạng mẫu giọng / cắt nối audio"),
            ("repo", "Repo OpenVoice", r"C:\openvoice"),
            ("checkpoint", "Checkpoint V2 (2 file)", r"checkpoints_v2\converter — config.json + checkpoint.pth"),
        ]:
            lbl = ft.Text("...", size=13, color=MAU_CHU_MO)
            self.lbl_tai_nguyen[khoa] = lbl
            hang_tai_nguyen.append(ft.Row([
                ft.Text(ten, size=13, width=230),
                ft.Container(content=lbl, width=150),
                ft.Text(ghi_chu, size=12, color=MAU_CHU_MO, expand=True),
            ], spacing=6))
        khung_tai_nguyen = self._khung_muc(
            "Tài nguyên — cái nào thiếu thì bấm nút bên dưới để cài 1 lượt",
            ft.Column(hang_tai_nguyen + [
                ft.Row([
                    self._nut_vang("Cài tất cả còn thiếu",
                                   lambda e: self.chay_nen(self.cai_dat),
                                   icon=ft.Icons.DOWNLOAD),
                    self._nut_thuong("Kiểm tra lại tài nguyên",
                                     lambda e: self.chay_nen(self.kiem_tra_tai_nguyen),
                                     icon=ft.Icons.REFRESH),
                ], wrap=True, spacing=8),
            ], spacing=8))

        # ----- Tien do chung (component dung chung cho moi tien trinh dai)
        self.tien_do = TienDo()
        khung_tien_do = self._khung_muc("Tiến độ", self.tien_do.khung)

        # ----- Buoc 1: Cai dat OpenVoice
        khung_b1 = self._khung_muc("1. Cài đặt OpenVoice (chỉ làm 1 lần trên máy này)", ft.Column([
            ft.Row([
                self._nut_vang("Cài đặt ngay", lambda e: self.chay_nen(self.cai_dat),
                               icon=ft.Icons.INSTALL_DESKTOP),
                self._nut_thuong("Tự kiểm tra & sửa lỗi cài đặt",
                                 lambda e: self.chay_nen(self.tu_kiem_tra_va_sua_loi),
                                 icon=ft.Icons.BUILD),
            ], wrap=True, spacing=8),
            ft.Row([
                self._nut_vang("Cài Python cho OBS",
                               lambda e: self.chay_nen(self._cai_python_cho_obs),
                               icon=ft.Icons.DOWNLOAD),
                self._nut_vang("Cài ffmpeg",
                               lambda e: self.chay_nen(self._cai_ffmpeg),
                               icon=ft.Icons.DOWNLOAD),
            ], wrap=True, spacing=8),
            ft.Row([
                ft.TextField(value=OBS_PYTHON_URL, read_only=True, dense=True,
                             text_size=12, color=MAU_CHU, bgcolor=MAU_THE,
                             border_color=MAU_VIEN, expand=True),
                self._nut_thuong("Sao chép link",
                                 self._sao_chep_link_python_obs,
                                 icon=ft.Icons.CONTENT_COPY),
            ], spacing=8),
            ft.Text("Máy mới chưa có Python cho OBS: OBS 30+ chỉ nhận đúng Python 3.11 "
                    "(bản 3.10 của OpenVoice và 3.14 trên máy đều không dùng được — sai "
                    "bản là script không hiện lên, OBS cũng không báo lỗi). Bấm 'Cài "
                    "Python cho OBS' để app tải + cài Python 3.11 rồi tự trỏ OBS tới nó "
                    "(ghi global.ini). Link tải ở ô trên, bấm 'Sao chép link' để cài tay "
                    "nếu cần.",
                    size=12, color=MAU_CHU_MO),
            ft.Text("Tải repo OpenVoice từ GitHub, cài gói bằng Python 3.10 "
                    "(--no-deps, không kéo faster-whisper/av/gradio/MeloTTS), "
                    "tải checkpoint V2 từ Hugging Face, rồi tự kiểm tra 9/9 mục. "
                    "Cài xong mà báo 'không có CUDA' hoặc import torch lỗi: bấm "
                    "'Tự kiểm tra & sửa lỗi cài đặt' để app tự tìm DLL thiếu rồi sửa.",
                    size=12, color=MAU_CHU_MO),
        ], spacing=8))

        # ----- Buoc 2: Tach video that -> video cam + audio goc
        self.video_da_chon = None
        self.lbl_video = ft.Text("Chưa chọn video nào", size=13, color=MAU_CHU_MO)
        khung_b2 = self._khung_muc("2. Tách video thật → video cam + audio gốc", ft.Column([
            ft.Row([
                self._nut_thuong("Chọn video thật...",
                                 self._chon_video, icon=ft.Icons.VIDEO_FILE),
                self._nut_vang("Tách video",
                               lambda e: self.chay_nen(self.tach_video),
                               icon=ft.Icons.CONTENT_CUT),
                self._nut_thuong("Dừng ffmpeg", self._dung_ffmpeg,
                                 icon=ft.Icons.STOP),
            ], wrap=True, spacing=8),
            self.lbl_video,
            ft.Text("Tách 1 lần cho mỗi video mới — video cam (không tiếng) + audio gốc "
                    "(giong-goc.wav) vào cùng thư mục. Video mới sẽ XÓA HẲN dữ liệu phiên "
                    "trước (bản giọng đã đổi, file mux trong da-mux, backup cũ) để tránh "
                    "đầy ổ — mẫu giọng trong mau-giong được giữ nguyên. Tách video kiểm tra "
                    "ổ trống trước (cần ít nhất 2 lần file nguồn + 512 MB). Nút 'Dừng ffmpeg' "
                    "chỉ dừng ffmpeg do panel khởi chạy khi bị treo.",
                    size=12, color=MAU_CHU_MO),
        ], spacing=8))

        # ----- Buoc 3: Mau giong + Worker
        self.lbl_mau = ft.Text("Chưa có mẫu giọng nào", size=13, color=MAU_CHU_MO)
        self.lbl_tau = ft.Text("Độ mạnh đổi giọng (tau): 0,3 — 0,1 nhẹ, 0,7 mạnh",
                               size=13, color=MAU_CHU)
        self.thanh_tau = ft.Slider(min=0.1, max=0.7, divisions=6, value=0.3,
                                   active_color=MAU_VANG, inactive_color=MAU_THE,
                                   on_change=self._doi_tau)
        self.chk_khong_doi_cao_do = ft.Checkbox(
            label="Không đổi cao độ mẫu giọng (mặc định TẮT = có đổi cao độ mỗi vòng, mỗi bản nghe khác thật)",
            value=False)
        self.chk_dung_1_lan = ft.Checkbox(
            label="Dùng 1 lần (phát xong chuyển vào thư mục da-dung, không lặp lại)",
            value=os.path.exists(os.path.join(DA_DOI_DIR, "dung-1-lan.txt")),
            on_change=self._doi_dung_1_lan)
        self.chk_mux = ft.Checkbox(
            label="Ghép tiếng vào video thành 1 nguồn (mux sẵn) — mặc định TẮT: worker chỉ xuất file wav làm mẫu để trộn, script OBS tự trộn + mux từng vòng khi live. Chỉ tick khi muốn worker ghép sẵn tối đa 3 bản thuần để nghe thử",
            value=False)
        self.lbl_clone = ft.Text("Đã đổi giọng: —/— file", size=13, color=MAU_VANG)
        self.bar_clone = ft.ProgressBar(value=0.0, color=MAU_VANG, bgcolor=MAU_THE,
                                        bar_height=10, border_radius=5)
        self.lbl_ban_moi = ft.Text("", size=12, color=MAU_CHU_MO)
        self.lbl_dang_clone = ft.Text("", size=12, color=MAU_CHU_MO)
        self.lbl_pattern = ft.Text("Pattern: chưa có dữ liệu trộn", size=12, color=MAU_CHU_MO)
        self.lbl_ban_tron = ft.Text("Bản trộn đã dùng: chưa có dữ liệu trộn", size=13, color=MAU_VANG)
        self.bar_ban_tron = ft.ProgressBar(value=0.0, color=MAU_OK, bgcolor=MAU_THE,
                                           bar_height=10, border_radius=5)
        self.lbl_ban_tron_con = ft.Text("", size=12, color=MAU_CHU_MO)
        khung_b3 = self._khung_muc("3. Mẫu giọng + Worker đổi giọng (OpenVoice V2)", ft.Column([
            ft.Row([
                self._nut_thuong("Thêm mẫu giọng...",
                                 self._them_mau_giong, icon=ft.Icons.MIC),
                self._nut_vang("Chạy Worker đổi giọng",
                               lambda e: self.chay_nen(lambda: self.chay_worker()),
                               icon=ft.Icons.PLAY_ARROW),
                self._nut_thuong("Dừng Worker", self._dung_worker,
                                 icon=ft.Icons.STOP),
            ], wrap=True, spacing=8),
            ft.Row([
                self._nut_thuong("Kiểm tra OpenVoice",
                                 lambda e: self.chay_nen(lambda: self.chay_worker(["--kiem-tra"])),
                                 icon=ft.Icons.CHECK_CIRCLE),
                self._nut_thuong("Test OpenVoice 30 giây",
                                 lambda e: self.chay_nen(lambda: self.chay_worker(["--test-30s"])),
                                 icon=ft.Icons.TIMER),
                self._nut_thuong("Cân khớp khẩu hình (bản đã đổi)",
                                 lambda e: self.chay_nen(lambda: self.chay_worker(["--dong-bo"])),
                                 icon=ft.Icons.VOLUME_UP),
            ], wrap=True, spacing=8),
            self.lbl_mau,
            self.lbl_tau,
            self.thanh_tau,
            self.chk_khong_doi_cao_do,
            self.chk_dung_1_lan,
            self.chk_mux,
            self.lbl_clone,
            self.bar_clone,
            self.lbl_ban_moi,
            self.lbl_dang_clone,
            self.lbl_pattern,
            ft.Text("Số bản trộn đã dùng (mux tạo video)", size=13, weight=ft.FontWeight.BOLD, color=MAU_CHU),
            self.lbl_ban_tron,
            self.bar_ban_tron,
            self.lbl_ban_tron_con,
        ], spacing=8))

        # ----- Buoc 4: Nghe thu + Mo OBS
        khung_b4 = self._khung_muc("4. Nghe thử + Mở OBS", ft.Column([
            ft.Row([
                self._nut_vang("Nghe thử bản v02",
                               lambda e: self.chay_nen(self._nghe_thu_v02),
                               icon=ft.Icons.PLAY_ARROW),
                self._nut_vang("Mở OBS", self._mo_obs, icon=ft.Icons.OPEN_IN_NEW),
                self._nut_vang("Khôi phục scene Mux",
                               lambda e: self.chay_nen(self.khoi_phuc_scene_mux),
                               icon=ft.Icons.RESTORE),
            ], wrap=True, spacing=8),
            ft.Text("Worker làm đúng số bản khác vân tay: số mẫu giọng × 5 mức cao độ "
                    "(tắt đổi cao độ thì mỗi mẫu 1 bản). Muốn thêm bản: thêm mẫu giọng "
                    "rồi chạy lại worker.",
                    size=12, color=MAU_CHU_MO),
            ft.Text("Nghe thử v02 trước khi chạy cả batch: OpenVoice nhanh hơn Seed-VC "
                    "nhưng chất lượng đo được thấp hơn — kiểm tra giá/tiền có bị đọc sai không.",
                    size=12, color=MAU_CHU_MO),
            ft.Text("Từ 07/12/2026 worker mặc định KHÔNG ghép mux: file wav chỉ làm "
                    "mẫu để trộn — script OBS tự trộn 1 bản mới (60 giây/đoạn, cùng "
                    "1 nhóm cao độ, pattern chưa từng dùng) rồi mux với video để phát "
                    "vòng tiếp theo, file đã phát tự xóa nên ổ không đầy. File worker "
                    "không bao giờ phát thẳng (phát lại bản thuần là phát lặp). Tick ô "
                    "'Ghép tiếng vào video' ở bước 3 thì worker mới ghép sẵn tối đa "
                    "3 bản thuần (chỉ để nghe thử). Bấm 'Khôi phục scene Mux' ở trên "
                    "để app sửa cấu trúc scene (xóa Audio Giong, bỏ Render Delay, "
                    "Sync Offset về 0) — nút không trỏ Video Cam sang file nào nữa; "
                    "mở OBS rồi nạp lại script để script chuẩn bị bản trộn mới rồi "
                    "tự trỏ Video Cam vào đó. Còn 1 việc tay duy nhất: thêm script "
                    "obs-doi-video-mux-khi-het-video.py trong Tools → Scripts của OBS "
                    "(xem HUONG-DAN-mux.md).",
                    size=12, color=MAU_CHU_MO),
        ], spacing=8))

        # ----- Buoc 5: Sua lop phu dong (v1.3.4)
        khung_b5 = self._khung_muc("5. Sửa lớp phủ động (chữ chạy, dòng tin)", ft.Column([
            ft.Row([
                self._nut_vang("Mở bảng sửa lớp phủ",
                               self._mo_bang_lop_phu, icon=ft.Icons.EDIT),
            ], wrap=True, spacing=8),
            ft.Text("Chỉnh chữ chạy dưới màn hình, các dòng tin luân phiên, tốc độ "
                    "chạy/xoay — xem trước trực tiếp trong bảng rồi bấm nút Lưu đè "
                    "trong bảng là xong, không cần chép tay (chọn thư mục "
                    "C:\\OBS-AntiReplay 1 lần, bảng tự nhớ). Sau đó chuột phải "
                    "nguồn Lớp Phủ Động trong OBS → Làm mới. "
                    "Hạt nhiễu (grain.html) và màn hình nghỉ (interstitial.html) "
                    "vẫn sửa tay trong file.",
                    size=12, color=MAU_CHU_MO),
        ], spacing=8))

        # ----- Nhat ky
        self.txt_log = ft.ListView(controls=[], spacing=1, auto_scroll=True)
        khung_log = self._khung_muc("Nhật ký chạy (xem ở đây, không cần mở cmd)", ft.Column([
            ft.Row([self._nut_thuong("Sao chép nhật ký", self.sao_chep_nhat_ky,
                                    icon=ft.Icons.CONTENT_COPY)], wrap=True),
            ft.Container(content=self.txt_log, height=260,
                         border=ft.Border.all(1, MAU_VIEN),
                         border_radius=ft.BorderRadius.all(8),
                         padding=ft.Padding.all(6)),
        ], spacing=8))

        chan_trang = ft.Text("Design by Nguyễn Văn Thành  •  WinEcom  •  %s v%s"
                             % (TEN_APP, PHIEN_BAN),
                             size=11, color=MAU_CHU_MO,
                             text_align=ft.TextAlign.CENTER)

        # FilePicker phai dang ky vao page.services (Flet 1.x)
        self._file_picker = ft.FilePicker()
        page.services.append(self._file_picker)

        page.add(ft.Column([
            dau_trang, khung_trang_thai, khung_tai_nguyen, khung_tien_do,
            khung_b1, khung_b2, khung_b3, khung_b4, khung_b5, khung_log, chan_trang,
        ], spacing=12))

    def _doi_tau(self, e):
        """Slider tau doi: luu gia tri + cap nhat nhan (lam tron 1 chu so)."""
        try:
            self._tau = round(float(e.control.value), 1)
        except Exception:
            return

        def _ap_dung():
            try:
                self.lbl_tau.value = ("Độ mạnh đổi giọng (tau): %.1f — 0,1 nhẹ, 0,7 mạnh"
                                      % self._tau).replace(".", ",")
            except Exception:
                pass
        self.ui(_ap_dung)

    # ------------------------------------------------------------- tien do (luong nen)
    def _dat_tien_do(self, pct, text):
        """Cap nhat thanh tien do chung (goi duoc tu luong nen)."""
        self.ui(lambda: self.tien_do.dat(pct, text))

    def _tien_do_vo_dinh(self, text):
        """Thanh chay vo dinh (khong co % that) — goi duoc tu luong nen."""
        self.ui(lambda: self.tien_do.vo_dinh(text))

    def _bat_dau_tien_do(self, ten):
        self.ui(lambda: self.tien_do.bat_dau(ten))

    def _xong_tien_do(self, text):
        self.ui(lambda: self.tien_do.xong(text))

    def _chay_lenh_vo_dinh(self, cmd, ten_buoc, timeout=None):
        """Chay lenh dai (git clone / pip install / winget) ma KHONG co %
        that: thanh chay vo dinh + ten buoc + thoi gian da chay, cap nhat
        moi 0.5 giay. Tra ve ma ket thuc (0 = xong). Loi thi giu lai
        20 dong cuoi cua output de biet loi gi."""
        self._bat_dau_tien_do(ten_buoc)
        tmp = tempfile.NamedTemporaryFile(mode="w", suffix=".log", delete=False,
                                          encoding="utf-8", errors="replace")
        tmp.close()
        kw = {}
        kw.update(_kw_an_cua_so())
        bat_dau = time.time()
        try:
            with open(tmp.name, "w", encoding="utf-8", errors="replace") as f:
                proc = subprocess.Popen(cmd, stdout=f, stderr=subprocess.STDOUT, **kw)
                while proc.poll() is None:
                    self._tien_do_vo_dinh("%s (đã chạy %s)"
                                          % (ten_buoc, dinh_dang_thoi_gian(time.time() - bat_dau)))
                    threading.Event().wait(0.5)
        except FileNotFoundError as e:
            self.log("[LOI] Khong chay duoc lenh (%s)." % e)
            try:
                os.remove(tmp.name)
            except Exception:
                pass
            return 1
        self._xong_tien_do("%s xong" % ten_buoc)
        if proc.returncode != 0:
            try:
                with open(tmp.name, "r", encoding="utf-8", errors="replace") as rf:
                    noi_dung = rf.read()
                self.log("--- 20 dong cuoi cua loi (%s) ---" % ten_buoc)
                self.log(noi_dung[-1500:])
                self.log("--- het loi --- (bam 'Sao chep nhat ky' roi gui toi neu van loi)")
            except Exception:
                pass
        try:
            os.remove(tmp.name)
        except Exception:
            pass
        return proc.returncode

    def _tai_file(self, url, dich):
        """Tai 1 file bang urllib (doc tung khoi 1 MB, log moi ~10 MB).
        Tra ve True neu xong va file > 0 byte. File da co san (checkpoint
        .pth > 100 MB) thi bo qua, khong tai lai."""
        ten = os.path.basename(dich)
        try:
            if os.path.exists(dich):
                mb = os.path.getsize(dich) / 1024.0 / 1024.0
                if mb > 100:
                    self.log("[OK] %s da co san (%.0f MB) — khong tai lai." % (ten, mb))
                    return True
                if ten == "config.json" and mb > 0:
                    self.log("[OK] %s da co san — khong tai lai." % ten)
                    return True
        except Exception:
            pass
        self.log("Đang tải %s ..." % ten)
        try:
            yeu_cau = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(yeu_cau, timeout=120) as phan_hoi:
                tong = 0
                moc_log = 0
                with open(dich, "wb") as f:
                    while True:
                        khoi = phan_hoi.read(1024 * 1024)
                        if not khoi:
                            break
                        f.write(khoi)
                        tong += len(khoi)
                        if tong - moc_log >= 10 * 1024 * 1024:
                            moc_log = tong
                            self.log("  ... da tai %.0f MB" % (tong / 1024.0 / 1024.0))
        except Exception as e:
            self.log("[LOI] Khong tai duoc %s: %s" % (ten, e))
            try:
                if os.path.exists(dich):
                    os.remove(dich)
            except Exception:
                pass
            return False
        try:
            mb = os.path.getsize(dich) / 1024.0 / 1024.0
        except Exception:
            mb = 0
        if mb <= 0:
            self.log("[LOI] %s tai xong nhung file rong." % ten)
            return False
        self.log("[OK] Da tai %s (%.1f MB)." % (ten, mb))
        return True

    # ------------------------------------------------------------- tai nguyen
    def _trang_thai_hang(self, khoa, trang_thai, chi_tiet=""):
        def _ap_dung():
            mau = {"CÓ": MAU_OK, "THIẾU": MAU_LOI, "...": MAU_CHU_MO}.get(
                trang_thai, MAU_CHU_MO)
            ct = (" " + chi_tiet) if chi_tiet else ""
            if len(ct) > 24:
                ct = ct[:23] + "…"
            try:
                self.lbl_tai_nguyen[khoa].value = trang_thai + ct
                self.lbl_tai_nguyen[khoa].color = mau
            except Exception:
                pass
        self.ui(_ap_dung)

    def kiem_tra_tai_nguyen(self):
        """Kiem tra tung tai nguyen, cap nhat bang. Chay o luong nen vi
        kiem tra torch mat vai giay."""
        self._trang_thai_hang("ffmpeg", "CÓ" if shutil.which("ffmpeg") else "THIẾU")
        py310 = self.tim_python310()
        self._trang_thai_hang("py310", "CÓ" if py310 else "THIẾU")
        self._trang_thai_hang("repo", "CÓ" if os.path.exists(
            os.path.join(OPENVOICE_DIR, "openvoice", "api.py")) else "THIẾU")
        cfg = os.path.join(CHECKPOINT_DIR, "config.json")
        ckpt = os.path.join(CHECKPOINT_DIR, "checkpoint.pth")
        try:
            mb = os.path.getsize(ckpt) / 1024.0 / 1024.0 if os.path.exists(ckpt) else 0
        except Exception:
            mb = 0
        co_ckpt = os.path.exists(cfg) and os.path.getsize(cfg) > 0 and mb > 100
        self._trang_thai_hang("checkpoint", "CÓ" if co_ckpt else "THIẾU",
                              "(%.0f MB)" % mb if mb > 0 else "")
        if py310 is None:
            self._trang_thai_hang("torch", "THIẾU", "(cần Python 3.10)")
            return
        tt = self._kiem_tra_torch_cuda(py310)
        if tt is None:
            self._trang_thai_hang("torch", "THIẾU", "(không import được torch/numpy)")
        elif tt["cuda"]:
            self._trang_thai_hang("torch", "CÓ",
                                  "torch %s %s (%.1f GB VRAM)"
                                  % (tt["torch"], tt["gpu"], tt["vram_gb"]))
            # VRAM < 4 GB (GTX 1060 3GB): chia doan nho hon de khoi het VRAM.
            self._doan_giay = 60 if tt["vram_gb"] < 4 else 120
        else:
            self._trang_thai_hang("torch", "THIẾU", "(torch CPU — cần CUDA)")

    def _lam_moi_path(self):
        """Winget cai xong moi cap nhat PATH trong registry — tien trinh
        dang chay KHONG tu doc lai, nen lenh vua cai (git...) van bao
        'khong tim thay file' du da cai xong. Doc PATH moi tu registry
        ve de cac buoc sau tim duoc file vua cai."""
        if os.name != "nt" or winreg is None:
            return
        try:
            parts = []
            for root, sub in (
                    (winreg.HKEY_LOCAL_MACHINE,
                     r"SYSTEM\CurrentControlSet\Control\Session Manager\Environment"),
                    (winreg.HKEY_CURRENT_USER, r"Environment")):
                try:
                    with winreg.OpenKey(root, sub) as k:
                        v, _ = winreg.QueryValueEx(k, "Path")
                        if v:
                            parts.append(v)
                except Exception:
                    pass
            if parts:
                moi = ";".join(parts)
                cu = os.environ.get("PATH", "")
                tap_cu = {p.strip().lower() for p in cu.split(";") if p.strip()}
                tap_moi = [p for p in moi.split(";") if p.strip() and p.strip().lower() not in tap_cu]
                if tap_moi:
                    os.environ["PATH"] = ";".join(tap_moi) + (";" + cu if cu else "")
        except Exception:
            pass

    def _tim_git(self):
        """Tim lenh git: lam moi PATH truoc, roi which, roi duong dan cai
        mac dinh. Tra ve duong dan day du, None neu khong thay."""
        self._lam_moi_path()
        g = shutil.which("git")
        if g:
            return g
        for p in (r"C:\Program Files\Git\bin\git.exe",
                  r"C:\Program Files (x86)\Git\bin\git.exe",
                  os.path.expandvars(r"%LOCALAPPDATA%\Programs\Git\bin\git.exe")):
            if os.path.exists(p):
                return p
        return None

    def tim_python310(self):
        """Tim Python 3.10 (OpenVoice/Seed-VC yeu cau 3.10; Python 3.14
        tren may ban cai pip se bao ResolutionImpossible). Tra ve list
        lenh chay python (vd ["py", "-3.10"]) hoac None."""
        for args in (["py", "-3.10", "--version"], ["python3.10", "--version"]):
            try:
                kq = chay_ngam(args)
                if kq.returncode == 0:
                    return args[:-1]  # ["py", "-3.10"] hoac ["python3.10"]
            except Exception:
                pass
        for ten in ("python3.10.exe", "python310.exe"):
            p = shutil.which(ten)
            if p:
                return [p]
        for p in (os.path.expandvars(r"%LOCALAPPDATA%\Programs\Python\Python310\python.exe"),
                  r"C:\Python310\python.exe"):
            if os.path.exists(p):
                return [p]
        return None

    def _kiem_tra_torch_cuda(self, py310):
        """Kiem tra torch + CUDA + numpy bang Python 3.10. Tra ve dict
        {torch, cuda, gpu, vram_gb, numpy} hoac None neu khong chay duoc.
        Dung chung cho buoc cai dat (tu sua) va bang tai nguyen."""
        try:
            kq = chay_ngam(py310 + ["-c",
                                    "import torch, numpy; print(torch.__version__); "
                                    "print('CUDA' if torch.cuda.is_available() else 'CPU'); "
                                    "print(torch.cuda.get_device_name(0) if torch.cuda.is_available() "
                                    "and torch.cuda.device_count() > 0 else ''); "
                                    "print('%.1f' % (torch.cuda.get_device_properties(0).total_memory / 2**30) "
                                    "if torch.cuda.is_available() and torch.cuda.device_count() > 0 else '0'); "
                                    "print(numpy.__version__)"],
                           timeout=90)
            dong = (kq.stdout or "").strip().splitlines()
            if kq.returncode != 0 or len(dong) < 5:
                return None
            try:
                vram = float(dong[3].strip())
            except Exception:
                vram = 0.0
            return {"torch": dong[0].strip(), "cuda": dong[1].strip() == "CUDA",
                    "gpu": dong[2].strip(), "vram_gb": vram, "numpy": dong[4].strip()}
        except Exception:
            return None

    # ------------------------------------------------------------- trang thai
    def _tong_so_ban(self):
        """Tong so file da-doi khi chay het: v01 + so mau x so muc cao do.
        Tat doi cao do thi moi mau chi 1 ban (khong x3). 0 mau -> 1 (chi v01)."""
        mau = len(_danh_sach_mau_giong())  # dem theo goc ten rieng biet (v1.2.5): 21 mau .m4a + 21 .wav doi ra khong dem thanh 42
        muc = 1 if self.chk_khong_doi_cao_do.value else SO_MUC_CAO_DO
        return 1 + mau * muc

    def _chuoi_clone(self, da_co):
        """Chuoi 'Da doi giong: X/Y file' + % — Y tinh dong theo so mau
        (khong co dinh 99). Chua co mau nao thi hien —/—."""
        tong = self._tong_so_ban()
        if tong <= 1:
            return "Đã đổi giọng: %d/— file" % da_co, 0
        return ("Đã đổi giọng: %d/%d file" % (da_co, tong),
                da_co * 100 // tong)

    def _tinh_pattern_con_lai(self):
        """Doc tron-mux-state.json: so pattern da dung, so lan reset,
        uoc tinh so vong con lai (khong gian pattern - da dung).
        Tra ve chuoi hien thi, hoac None neu chua co state."""
        duong = os.path.join(AUDIO_DIR, "tron-mux-state.json")
        try:
            with open(duong, "r", encoding="utf-8") as f:
                st = json.load(f)
        except Exception:
            return None
        da_dung = len(st.get("hash_pattern") or [])
        reset = st.get("so_lan_reset_pattern") or 0
        so_doan = st.get("so_doan") or 0
        anh_xa = st.get("anh_xa_cao_do") or {}
        nhom = {}
        for _f, c in anh_xa.items():
            nhom[c] = nhom.get(c, 0) + 1
        # Cap doan (X, Y, i) da dung trong toan bo tien trinh (v1.3.9).
        # Tong cap doan kha dung = (so_doan-1) vi tri * k*(k-1) cap moi nhom.
        cap_dung = st.get("cap_da_dung") or []
        cap_rieng = set()
        for c in cap_dung:
            if isinstance(c, (list, tuple)) and len(c) == 3:
                cap_rieng.add((c[0], c[1], c[2]))
            elif isinstance(c, (list, tuple)) and len(c) == 2:
                for i in range(max(0, so_doan - 1)):
                    cap_rieng.add((c[0], c[1], i))
        tong_cap = (sum((so_doan - 1) * k * (k - 1) for k in nhom.values())
                    if nhom and so_doan > 1 else 0)
        cap_txt = (" — Cặp kề đã dùng: %d/%d" % (len(cap_rieng), tong_cap)
                   if tong_cap > 0 else "")
        if so_doan > 0 and nhom:
            kg = 0
            for k in nhom.values():
                kg += (k * (k - 1) ** (so_doan - 1)) if k >= 2 else 1
            con = kg - da_dung
            if con < 0:
                con = 0
            if con > 1000000:
                txt = ("Pattern đã dùng: %d (reset %d lần) — còn rất nhiều "
                       "(>1 triệu vòng)" % (da_dung, reset))
            else:
                txt = ("Pattern đã dùng: %d (reset %d lần) — còn tối đa ~%s vòng"
                       % (da_dung, reset, format(con, ",")))
            if con <= 5:
                txt += " — SẮP HẾT, thêm mẫu giọng!"
            return txt + cap_txt
        return ("Pattern đã dùng: %d (reset %d lần)" % (da_dung, reset)) + cap_txt

    def kiem_tra_trang_thai(self, e=None):
        """Cap nhat dong trang thai + so file + dong 'Da doi giong'."""
        def co_duong_dan(p):
            return "CÓ" if os.path.exists(p) else "THIẾU"
        mau = _danh_sach_mau_giong()  # dem theo goc ten rieng biet (v1.2.5), khong dem trung .m4a + .wav
        da_doi = []
        if os.path.isdir(DA_DOI_DIR):
            da_doi = [f for f in os.listdir(DA_DOI_DIR)
                      if f.lower().startswith("giong-v") and f.lower().endswith(".wav")]
        cfg = os.path.join(CHECKPOINT_DIR, "config.json")
        ckpt = os.path.join(CHECKPOINT_DIR, "checkpoint.pth")
        try:
            mb = os.path.getsize(ckpt) / 1024.0 / 1024.0 if os.path.exists(ckpt) else 0
        except Exception:
            mb = 0
        text = ("Repo OpenVoice: %s    |    Checkpoint V2: %s    |    ffmpeg: %s\n"
                "Audio gốc: %s    |    Mẫu giọng: %d file    |    Bản đã đổi (da-doi): %d file"
                % (co_duong_dan(os.path.join(OPENVOICE_DIR, "openvoice", "api.py")),
                   "CÓ (%.0f MB)" % mb if (os.path.exists(cfg) and mb > 100) else "THIẾU",
                   "CÓ" if shutil.which("ffmpeg") else "THIẾU",
                   co_duong_dan(GIONG_GOC), len(mau), len(da_doi)))
        clone_text, clone_pct = self._chuoi_clone(len(da_doi))

        def _ap_dung():
            try:
                self.lbl_trang_thai.value = text
                self.lbl_clone.value = clone_text
                self.bar_clone.value = clone_pct / 100.0
                pt = self._tinh_pattern_con_lai()
                if pt:
                    self.lbl_pattern.value = pt
            except Exception:
                pass
            self.cap_nhat_mau()
        self.ui(_ap_dung)
        self._cap_nhat_ban_tron()

    def cap_nhat_mau(self):
        mau = _danh_sach_mau_giong()  # moi giong 1 ten, xep tu nhien theo so (v1.2.5)
        self.lbl_mau.value = ", ".join(mau) if mau else "Chưa có mẫu giọng nào"

    def _vong_poll(self):
        """Tu lam moi dong 'Da doi giong X/Y file' moi 5 giay + doc duoi
        worker.log lay ban moi nhat (so phut + RTF) va dong TIEN_DO cuoi.
        Chay tren luong nen."""
        while True:
            try:
                da_co = 0
                if os.path.isdir(DA_DOI_DIR):
                    da_co = len([f for f in os.listdir(DA_DOI_DIR)
                                 if f.lower().startswith("giong-v") and f.lower().endswith(".wav")])
                ban_moi = ""
                trang_thai = ""
                try:
                    with open(WORKER_LOG, "rb") as f:
                        f.seek(0, 2)
                        n = min(f.tell(), 16384)
                        f.seek(-n, 2)
                        duoi = f.read().decode("utf-8", errors="replace")
                    mm = re.findall(r"Ban v?(\d+) xong sau ([\d.]+) phut \(RTF ([\d.]+)\)", duoi)
                    if mm:
                        so, phut, rtf = mm[-1]
                        ban_moi = "Bản mới nhất: v%s — xong sau %s phút (RTF %s)" % (so, phut, rtf)
                    mm2 = re.findall(r"TIEN_DO: \d+ (.+)", duoi)
                    if mm2:
                        trang_thai = mm2[-1].strip()
                except Exception:
                    pass
                clone_text, clone_pct = self._chuoi_clone(da_co)

                def _ap_dung(ct=clone_text, cp=clone_pct, bm=ban_moi, tt=trang_thai):
                    try:
                        self.lbl_clone.value = ct
                        self.bar_clone.value = cp / 100.0
                        if bm:
                            self.lbl_ban_moi.value = bm
                        if tt:
                            self.lbl_dang_clone.value = tt
                        pt = self._tinh_pattern_con_lai()
                        if pt:
                            self.lbl_pattern.value = pt
                    except Exception:
                        pass
                self.ui(_ap_dung)
                self._cap_nhat_ban_tron()
            except Exception:
                pass
            threading.Event().wait(5)

    def _cap_nhat_ban_tron(self):
        """Cap nhat muc 'So ban tron da dung' (v1.3.12): dem so ban, thanh
        tien do pool cap doan, so vong con lai + khuyen nghi doi video /
        them mau giong. An toan khi chua co state (giu text mac dinh)."""
        try:
            duong = os.path.join(AUDIO_DIR, "tron-mux-state.json")
            with open(duong, "r", encoding="utf-8") as f:
                st = json.load(f)
        except Exception:
            return
        kq = _tinh_ban_tron_tu_state(st)
        if kq is None:
            return

        def _ap_dung(k=kq):
            try:
                if k["tong_cap"] > 0:
                    self.lbl_ban_tron.value = (
                        "Bản trộn đã dùng: %d bản (video này) — Cặp đoạn đã dùng: %s/%s (%.0f%%)"
                        % (k["da_dung"], format(k["cap_dung"], ","),
                           format(k["tong_cap"], ","), k["ty_le"] * 100))
                    self.bar_ban_tron.value = k["ty_le"]
                    self.bar_ban_tron.color = (
                        MAU_OK if k["trang_thai"] == "tot"
                        else MAU_VANG if k["trang_thai"] == "sap_het"
                        else MAU_LOI)
                    self.lbl_ban_tron_con.value = (
                        "Còn lại khoảng %s vòng sạch (tối đa %s vòng) — %s"
                        % (format(k["vong_con_thuc_te"], ","),
                           format(k["vong_con_ly_thuyet"], ","),
                           k["khuyen_nghi"]))
                else:
                    self.lbl_ban_tron.value = (
                        "Bản trộn đã dùng: %d bản (video này)" % k["da_dung"])
                    self.bar_ban_tron.value = 0.0
                    self.lbl_ban_tron_con.value = k["khuyen_nghi"]
            except Exception:
                pass
        self.ui(_ap_dung)

    def _cap_nhat_clone(self, text=None):
        """Cap nhat dong 'Da doi giong X/Y file' + thanh rieng o buoc 3."""
        try:
            da_co = 0
            if os.path.isdir(DA_DOI_DIR):
                da_co = len([f for f in os.listdir(DA_DOI_DIR)
                             if f.lower().startswith("giong-v") and f.lower().endswith(".wav")])
            clone_text, clone_pct = self._chuoi_clone(da_co)

            def _ap_dung(ct=clone_text, cp=clone_pct, tx=text):
                try:
                    self.lbl_clone.value = ct
                    self.bar_clone.value = cp / 100.0
                    if tx:
                        self.lbl_dang_clone.value = tx
                except Exception:
                    pass
            self.ui(_ap_dung)
        except Exception:
            pass

    # ------------------------------------------------------------- buoc 1 — cai dat
    def _tai_ma_nguon_openvoice(self):
        """Tai repo OpenVoice ve OPENVOICE_DIR (git clone). Tra ve True
        neu xong (hoac da co san), False neu that bai."""
        if os.path.exists(os.path.join(OPENVOICE_DIR, "openvoice", "api.py")):
            self.log("Repo OpenVoice: đã có, bỏ qua.")
            return True
        git_cmd = self._tim_git()
        if not git_cmd:
            self.log("[LOI] Không tìm thấy git để tải OpenVoice.")
            return False
        # Neu thu muc dich da co san ma khong phai repo dung (clone do,
        # hoac chi co thu muc con checkpoints_v2 do ban cu tao truoc):
        # xoa sach roi moi clone — git clone tu choi thu muc khong rong.
        if os.path.isdir(OPENVOICE_DIR):
            try:
                shutil.rmtree(OPENVOICE_DIR)
                self.log("Đã dọn thư mục C:\\openvoice cũ (clone dở) để tải lại.")
            except Exception:
                ten_loi = OPENVOICE_DIR.rstrip("\\/") + "-loi-" + time.strftime("%Y%m%d-%H%M%S")
                try:
                    os.rename(OPENVOICE_DIR, ten_loi)
                    self.log("Đã đổi tên thư mục clone dở thành %s." % os.path.basename(ten_loi))
                except Exception:
                    pass
            if os.path.isdir(OPENVOICE_DIR):
                self.log("[LOI] Không dọn được thư mục C:\\openvoice (đang bị khóa?). "
                         "Đóng bảng điều khiển, xóa tay thư mục C:\\openvoice rồi bấm lại nút này.")
                return False
        try:
            rc = self._chay_lenh_vo_dinh(
                [git_cmd, "clone", "--depth", "1", "--progress",
                 OPENVOICE_GIT_URL, OPENVOICE_DIR],
                "Đang tải repo OpenVoice")
        except Exception as e:
            self.log("[LOI] Không chạy được git (%s). Đóng bảng điều khiển rồi mở lại, bấm lại nút này." % e)
            return False
        if rc == 0 and os.path.exists(os.path.join(OPENVOICE_DIR, "openvoice", "api.py")):
            self.log("[OK] Đã tải repo OpenVoice.")
            return True
        self.log("[LOI] Tải repo OpenVoice thất bại. Kiểm tra mạng rồi bấm lại nút này.")
        return False

    def cai_dat(self):
        """Cai dat 1 lan (idempotent — cai nao CO thi bo qua):
        tao thu muc, copy worker vao AUDIO_DIR, Python 3.10, git,
        clone OpenVoice, pip --no-deps -e, goi nho, tai checkpoint V2,
        roi chay worker --kiem-tra de xac minh 9/9 muc."""
        self.log("=== Cài đặt OpenVoice 1 lần ===")
        if self._worker_proc is not None and self._worker_proc.poll() is None:
            self.log("[LOI] Worker đang chạy — bấm 'Dừng Worker' trước rồi cài lại.")
            return
        # KHONG tao CHECKPOINT_DIR o day: no la thu muc con cua
        # OPENVOICE_DIR (C:\openvoice\checkpoints_v2\converter) — tao
        # truoc se lam C:\openvoice khong rong, git clone tu choi
        # (loi v1.0.0/v1.0.1). Tao no ngay truoc khi tai checkpoint.
        for d in [ROOT, AUDIO_DIR, MAU_GIONG_DIR, DA_DOI_DIR, OPENVOICE_DIR]:
            os.makedirs(d, exist_ok=True)
        self.log("[OK] Đã tạo thư mục.")
        # Copy worker vao AUDIO_DIR (backup ban cu neu co).
        nguon_worker = os.path.join(THU_MUC_GOC, WORKER_TEN)
        dich_worker = os.path.join(AUDIO_DIR, WORKER_TEN)
        if os.path.exists(nguon_worker):
            if os.path.exists(dich_worker):
                bak = dich_worker + ".bak-" + time.strftime("%Y%m%d-%H%M%S")
                try:
                    shutil.copy2(dich_worker, bak)
                    self.log("[OK] Đã lưu worker cũ: %s" % os.path.basename(bak))
                except Exception as e:
                    self.log("[CẢNH BÁO] Không lưu được worker cũ: %s" % e)
            try:
                shutil.copy2(nguon_worker, dich_worker)
                self.log("[OK] Đã copy worker vào %s" % AUDIO_DIR)
            except Exception as e:
                self.log("[LOI] Không copy được worker: %s" % e)
                return
        else:
            self.log("[CẢNH BÁO] Không thấy file worker gốc cạnh bảng (%s) — "
                     "worker trong máy vẫn dùng được nếu đã cài trước đó." % WORKER_TEN)
        # Copy file mux (v1.2.0) + bo scene Mux (v1.2.1) vao AUDIO_DIR:
        # script OBS ban mux + chuong trinh muxer du phong + huong dan
        # + bo scene OBS da chinh san cho ban mux (backup ban cu neu co).
        for ten_file in [MUX_SCRIPT_TEN, MUXER_TEN, MUX_HUONG_DAN_TEN, MUX_SCENE_TEN]:
            nguon_mux = os.path.join(THU_MUC_GOC, ten_file)
            dich_mux = os.path.join(AUDIO_DIR, ten_file)
            if os.path.exists(nguon_mux):
                if os.path.exists(dich_mux):
                    bak = dich_mux + ".bak-" + time.strftime("%Y%m%d-%H%M%S")
                    try:
                        shutil.copy2(dich_mux, bak)
                    except Exception:
                        pass
                try:
                    shutil.copy2(nguon_mux, dich_mux)
                    self.log("[OK] Đã copy %s vào %s" % (ten_file, AUDIO_DIR))
                except Exception as e:
                    self.log("[CẢNH BÁO] Không copy được %s: %s" % (ten_file, e))
            else:
                self.log("[CẢNH BÁO] Không thấy %s cạnh bảng — bỏ qua (worker vẫn chạy được, chỉ xuất file wav)." % ten_file)
        # Copy 4 file scene OBS tro toi (v1.3.2): shader chong phat lap
        # + 3 file html (lop phu dong, hat nhieu, man hinh nghi) ve ROOT
        # (C:\OBS-AntiReplay) — scene JSON tro tuyet doi ve day. Truoc
        # day bo cai khong kem + panel khong copy nen bam "Cai dat lai"
        # xong OBS bao thieu 4 file. Thieu file nguon thi chi canh bao,
        # khong dung cai dat (cac file con lai van copy).
        for ten_file in FILE_SCENE_TEN:
            nguon_scene = os.path.join(THU_MUC_GOC, ten_file)
            dich_scene = os.path.join(ROOT, ten_file)
            if os.path.exists(nguon_scene):
                try:
                    shutil.copy2(nguon_scene, dich_scene)
                    self.log("[OK] Đã copy %s về C:\\OBS-AntiReplay\\" % ten_file)
                except Exception as e:
                    self.log("[CẢNH BÁO] Không copy được %s: %s" % (ten_file, e))
            else:
                self.log("CANH BAO: thieu file %s trong bo cai — OBS se bao thieu" % ten_file)
        # Copy bang sua lop phu dong (v1.3.4): mo bang trong trinh duyet
        # de chinh chu chay/dong tin/toc do roi tai overlay.html moi.
        nguon_bang = os.path.join(THU_MUC_GOC, BANG_DIEU_KHIEN_HTML_TEN)
        dich_bang = os.path.join(ROOT, BANG_DIEU_KHIEN_HTML_TEN)
        if os.path.exists(nguon_bang):
            try:
                shutil.copy2(nguon_bang, dich_bang)
                self.log("[OK] Đã copy %s về C:\\OBS-AntiReplay\\" % BANG_DIEU_KHIEN_HTML_TEN)
            except Exception as e:
                self.log("[CẢNH BÁO] Không copy được %s: %s" % (BANG_DIEU_KHIEN_HTML_TEN, e))
        else:
            self.log("CANH BAO: thieu file %s trong bo cai — nut 'Mo bang sua lop phu' se khong mo duoc"
                     % BANG_DIEU_KHIEN_HTML_TEN)
        # Python 3.10
        py310 = self.tim_python310()
        if py310 is None:
            self.log("Chưa thấy Python 3.10. Đang cài Python 3.10 bằng winget (chờ 2-3 phút)...")
            kq = chay_ngam(_lenh_winget_cai("Python.Python.3.10"), timeout=300)
            self._lam_moi_path()
            py310 = self.tim_python310()
            if py310 is None:
                self.log("[LOI] Không cài được Python 3.10 tự động. Cài tay: python.org/downloads/ "
                         "-> chọn Python 3.10.11, tích 'Add python.exe to PATH' khi cài, "
                         "xong bấm lại nút 'Cài đặt ngay'.")
                self.log((kq.stdout or "")[-300:] + (kq.stderr or "")[-500:])
                return
            self.log("[OK] Đã cài Python 3.10.")
        # Torch + CUDA + numpy (2 bay da gap tren may 3050: torch ban CPU
        # va numpy 2.x; card GTX 1060/3050 can torch CUDA 12.1 moi chay).
        # LUON dung torch 2.4.1 (xem _cai_torch_cuda): wheel 2.4.0 thieu
        # libomp140.x86_64.dll -> WinError 126 khi import torch.
        tt = self._kiem_tra_torch_cuda(py310)
        if tt is None or not tt["cuda"]:
            self.log("Torch chưa có CUDA (hoặc chưa có torch). Đang cài torch 2.4.1 CUDA 12.1...")
            rc = self._cai_torch_cuda(py310)
            if rc != 0:
                self.log("[LOI] Cài torch CUDA thất bại — xem 20 dòng lỗi ở trên.")
                return
            tt = self._kiem_tra_torch_cuda(py310)
            if tt is None or not tt["cuda"]:
                self.log("[LOI] Vẫn không có CUDA sau khi cài torch — cập nhật driver NVIDIA "
                         "(GeForce Experience hoặc nvidia.com) rồi bấm lại nút này.")
                return
        self.log("[OK] Torch %s, CUDA có, card: %s (%.1f GB VRAM)."
                 % (tt["torch"], tt["gpu"] or "?", tt["vram_gb"]))
        if not self._ha_numpy_neu_can(py310, tt):
            return
        # VRAM < 4 GB (GTX 1060 3GB): chia doan nho hon de khoi het VRAM.
        self._doan_giay = 60 if tt["vram_gb"] < 4 else 120
        if "GTX 10" in tt["gpu"] or "GTX 16" in tt["gpu"]:
            self.log("[OK] Card GTX 10/16: OpenVoice chạy FP32 (không cần tensor cores), "
                     "không cần chỉnh gì thêm. Đoạn convert: %d giây." % self._doan_giay)
        elif tt["vram_gb"] < 4:
            self.log("[OK] VRAM %.1f GB — đoạn convert tự giảm còn 60 giây để tránh hết VRAM."
                     % tt["vram_gb"])
        # Git (can de clone repo)
        if not self._tim_git():
            self.log("Chưa thấy git. Đang cài git bằng winget (chờ 1-2 phút)...")
            kq = chay_ngam(_lenh_winget_cai("Git.Git"), timeout=300)
            if kq.returncode != 0 or not self._tim_git():
                self.log("[LOI] Cài git thất bại. Cài tay: git-scm.com/download/win, "
                         "cài xong đóng bảng điều khiển, mở lại, bấm nút này tiếp.")
                return
            self.log("[OK] Đã cài git.")
        # FFmpeg (v1.2.3): worker doi mau .m4a/.mp3 sang .wav, tach video
        # va mux deu can ffmpeg trong PATH — truoc day buoc cai dat KHONG
        # cai ffmpeg nen may moi nao cung bao THIẾU o bang tai nguyen.
        if not shutil.which("ffmpeg"):
            if not self._cai_ffmpeg():
                return
        # Clone repo OpenVoice
        if not self._tai_ma_nguon_openvoice():
            return
        # pip install --no-deps -e (QUAN TRONG: --no-deps de KHONG ha
        # numpy xuong 1.22, KHONG keo faster-whisper/av/gradio/MeloTTS).
        self.log("Đang cài gói openvoice (--no-deps) bằng Python 3.10...")
        rc = self._chay_lenh_vo_dinh(py310 + ["-m", "pip", "install", "--no-deps",
                                              "-e", OPENVOICE_DIR],
                                     "Đang cài gói openvoice (--no-deps)")
        if rc != 0:
            self.log("[LOI] pip install openvoice thất bại — xem 20 dòng lỗi ở trên, "
                     "bấm 'Sao chép nhật ký' gửi tôi nếu cần.")
            return
        self.log("[OK] Đã cài gói openvoice.")
        # Goi nho (pure-python, can luc import openvoice.text).
        self.log("Đang cài các gói nhỏ (librosa, soundfile, eng_to_ipa, ...) bằng Python 3.10...")
        rc = self._chay_lenh_vo_dinh(py310 + ["-m", "pip", "install"] + GOI_NHO_OPENVOICE,
                                     "Đang cài các gói nhỏ cho OpenVoice")
        if rc != 0:
            self.log("[LOI] Cài gói nhỏ thất bại — xem 20 dòng lỗi ở trên.")
            return
        self.log("[OK] Đã cài các gói nhỏ.")
        # Tai checkpoint V2 tu Hugging Face (link S3 goc da chet).
        # Tao thu muc checkpoint O DAY (sau khi clone xong) — tao
        # truoc buoc clone se lam git clone tu choi (xem ghi chu o dau buoc 1).
        os.makedirs(CHECKPOINT_DIR, exist_ok=True)
        self._bat_dau_tien_do("Đang tải checkpoint V2")
        ok_cfg = self._tai_file(HF_CONFIG_URL, os.path.join(CHECKPOINT_DIR, "config.json"))
        ok_ckpt = self._tai_file(HF_CKPT_URL, os.path.join(CHECKPOINT_DIR, "checkpoint.pth"))
        self._xong_tien_do("Tải checkpoint V2 xong")
        if not (ok_cfg and ok_ckpt):
            self.log("[LOI] Tải checkpoint V2 chưa xong — kiểm tra mạng rồi bấm lại nút này.")
            return
        try:
            mb = os.path.getsize(os.path.join(CHECKPOINT_DIR, "checkpoint.pth")) / 1024.0 / 1024.0
        except Exception:
            mb = 0
        if mb <= 100:
            self.log("[LOI] checkpoint.pth chỉ có %.1f MB (cần > 100 MB) — file tải dở, "
                     "xóa file rồi bấm lại nút này." % mb)
            return
        self.log("[OK] Checkpoint V2 đã đủ (%.0f MB)." % mb)
        # Xac minh: chay worker --kiem-tra (9 muc).
        self.log("Đang kiểm tra OpenVoice (worker --kiem-tra)...")
        self.chay_worker(["--kiem-tra"])
        self.kiem_tra_trang_thai()
        self.chay_nen(self.kiem_tra_tai_nguyen)

    # ------------------------------------------------------------- buoc 3 — mau giong
    async def _them_mau_giong(self, e):
        files = await self._file_picker.pick_files(
            dialog_title="Chọn file mẫu giọng (10-30 giây/giọng)",
            file_type=ft.FilePickerFileType.CUSTOM,
            allowed_extensions=["wav", "mp3", "mp4", "m4a", "aac", "ogg"],
            allow_multiple=True)
        if not files:
            return
        duong_dan = [f.path for f in files if f.path]
        self.chay_nen(lambda: self._xu_ly_mau_giong(duong_dan))

    def _xu_ly_mau_giong(self, files):
        """Copy file mau vao mau-giong/ NGUYEN DANG (worker tu doi
        mp3/mp4/m4a sang .wav bang ffmpeg) — khong doi dinh dang o day."""
        os.makedirs(MAU_GIONG_DIR, exist_ok=True)
        for f in files:
            ten = os.path.basename(f)
            dich = os.path.join(MAU_GIONG_DIR, ten)
            if os.path.exists(dich):
                if not self._hoi_xac_nhan("Mẫu đã có",
                                           "Đã có mẫu giọng tên %s. Ghi đè bằng file mới?" % ten):
                    self.log("Bỏ qua mẫu giọng (đã có): %s" % ten)
                    continue
            try:
                shutil.copy2(f, dich)
            except Exception as e:
                self.log("[LOI] Không copy được %s: %s" % (ten, e))
                continue
            self.log("[OK] Đã thêm mẫu giọng: %s" % ten)
        self.log("Chỉ dùng giọng người trong team, có đồng ý.")
        self.kiem_tra_trang_thai()

    def _doi_dung_1_lan(self, e):
        """Tick/bo tick 'Dung 1 lan': tao/xoa file danh dau dung-1-lan.txt
        trong da-doi — script OBS doc file nay moi vong phat. Worker lam
        so ban theo so mau giong (khong phu thuoc o nay)."""
        danh_dau = os.path.join(DA_DOI_DIR, "dung-1-lan.txt")
        try:
            if self.chk_dung_1_lan.value:
                os.makedirs(DA_DOI_DIR, exist_ok=True)
                with open(danh_dau, "w", encoding="utf-8") as f:
                    f.write("Chế độ dùng 1 lần: file audio phát xong sẽ chuyển vào da-dung.\n")
                self.log("[OK] Đã BẬT chế độ dùng 1 lần — file phát xong sẽ chuyển vào da-dung. "
                         "Worker làm %d bản (số mẫu × 5 cao độ) "
                         "(worker đang chạy giữ giới hạn cũ)." % self._tong_so_ban())
            else:
                if os.path.exists(danh_dau):
                    os.remove(danh_dau)
                self.log("Đã TẮT chế độ dùng 1 lần — audio sẽ xoay vòng lại như cũ (tối đa %d bản, "
                         "áp dụng cho lần chạy worker sau)." % self._tong_so_ban())
        except Exception as e:
            self.log("Không đổi được chế độ dùng 1 lần: %s" % e)
        self.kiem_tra_trang_thai()

    def _kiem_tra_ban_worker(self, worker):
        """Tra ve canh bao (chuoi) neu worker trong may cu hon bang, None
        neu khop. Worker chi duoc cap nhat khi bam buoc 1 'Cai dat ngay'."""
        try:
            with open(worker, "r", encoding="utf-8", errors="replace") as f:
                noi_dung = f.read()
            mm = re.search(r'WORKER_VERSION\s*=\s*"([^"]+)"', noi_dung)
            ban_worker = mm.group(1) if mm else "?"
            if ban_worker != PHIEN_BAN:
                return ("[CẢNH BÁO] Worker trong máy là bản %s, bảng là bản %s — "
                        "bấm 'Cài đặt ngay' ở bước 1 để cập nhật worker rồi chạy lại."
                        % (ban_worker, PHIEN_BAN))
        except Exception:
            pass
        return None

    # ------------------------------------------------------------- buoc 2 — tach video
    async def _chon_video(self, e):
        files = await self._file_picker.pick_files(
            dialog_title="Chọn video thật (quay sẵn, có tiếng)",
            file_type=ft.FilePickerFileType.CUSTOM,
            allowed_extensions=["mp4", "mov", "mkv"],
            allow_multiple=False)
        if not files or not files[0].path:
            return
        self.video_da_chon = files[0].path
        self.lbl_video.value = "Video đã chọn: %s" % os.path.basename(self.video_da_chon)
        self.log("Đã chọn video: %s" % self.video_da_chon)
        try:
            kq = chay_ngam(["ffprobe", "-hide_banner", "-v", "error",
                            "-show_entries", "format=duration",
                            "-of", "csv=p=0", self.video_da_chon], timeout=30)
            dai = float((kq.stdout or "0").strip())
            if dai > 0:
                self.log("Video dài %.1f giây (%.1f phút)." % (dai, dai / 60.0))
        except Exception:
            pass
        self.ui(lambda: None)

    def _obs_dang_chay(self):
        """True neu OBS dang mo (Windows: tasklist). Tach video khi OBS
        dang mo se bi OBS ghi de lai scene cu khi tat — nen chan truoc."""
        if os.name != "nt" or not shutil.which("tasklist"):
            return False
        try:
            kq = chay_ngam(["tasklist", "/FI", "IMAGENAME eq obs64.exe"], timeout=15)
            return "obs64.exe" in (kq.stdout or "").lower()
        except Exception:
            return False

    def _cap_nhat_scene_audio_v01(self):
        """Sau khi tach video moi, da-doi chi con v01 — sua scene collection
        cho Audio Giong tro ve v01, neu khong OBS mo len se bao thieu file
        (vi scene nho ban cuoi cung, vd v06, da bi xoa). Luu ban cu .bak."""
        appdata = os.environ.get("APPDATA", "")
        duong = os.path.join(appdata, "obs-studio", "basic", "scenes",
                             "TikTok Chong Phat Lap + Doi Giong.json")
        if not os.path.exists(duong):
            return
        try:
            with open(duong, "r", encoding="utf-8") as f:
                dl = json.load(f)
        except Exception as e:
            self.log("Không sửa được scene về v01 (không đọc được file scene): %s" % e)
            return

        def _tim(o):
            if isinstance(o, dict):
                if o.get("name") == "Audio Giong" and isinstance(o.get("settings"), dict):
                    return o
                for v in o.values():
                    r = _tim(v)
                    if r is not None:
                        return r
            elif isinstance(o, list):
                for v in o:
                    r = _tim(v)
                    if r is not None:
                        return r
            return None

        nguon = _tim(dl)
        if nguon is None:
            return
        v01 = os.path.join(DA_DOI_DIR, "giong-v01.wav")
        if nguon["settings"].get("local_file") == v01:
            return
        try:
            shutil.copy2(duong, duong + ".bak")
            nguon["settings"]["local_file"] = v01
            with open(duong, "w", encoding="utf-8") as f:
                json.dump(dl, f, ensure_ascii=False, indent=2)
            self.log("[OK] Đã sửa scene về audio v01 (bản gốc) — mở OBS sẽ không báo thiếu file nữa.")
        except Exception as e:
            self.log("Không sửa được scene về v01: %s" % e)

    def _hoi_xoa_phien_cu(self):
        """Dem du lieu phien cu (ban giong da doi, file mux, backup cu)
        roi hoi xac nhan XOA HAN truoc khi tach video moi. Khong co
        du lieu cu thi tra True luon, khong hoi. Tra False = dung lai,
        chua thay doi gi (goi truoc khi ffmpeg chay)."""
        cu_wav = []
        try:
            cu_wav = [f for f in os.listdir(DA_DOI_DIR)
                      if f.startswith("giong-v") and f.lower().endswith(".wav")]
        except Exception:
            pass
        cu_mux = []
        try:
            cu_mux = [f for f in os.listdir(DA_MUX_DIR)
                      if f.lower().endswith(".mp4")]
        except Exception:
            pass
        cu_backup = []
        try:
            cu_backup = [d for d in os.listdir(AUDIO_DIR)
                         if d.startswith("da-doi-cu-")
                         and os.path.isdir(os.path.join(AUDIO_DIR, d))]
        except Exception:
            pass
        if not cu_wav and not cu_mux and not cu_backup:
            return True
        chi_tiet = []
        if cu_wav:
            chi_tiet.append("%d bản giọng đã đổi" % len(cu_wav))
        if cu_mux:
            chi_tiet.append("%d file mux trong da-mux" % len(cu_mux))
        if cu_backup:
            chi_tiet.append("%d thư mục backup cũ" % len(cu_backup))
        return self._hoi_xac_nhan(
            "Tách video mới — xóa dữ liệu phiên cũ",
            "Đang có " + ", ".join(chi_tiet) + ". Tách video mới sẽ XÓA HẲN "
            "toàn bộ dữ liệu của video trước để tránh đầy ổ (không chuyển "
            "vào backup nữa). Mẫu giọng trong mau-giong được GIỮ NGUYÊN, "
            "dùng lại cho video mới. Tiếp tục?")

    def _don_sach_phien_cu(self):
        """XOA HAN du lieu cua video truoc (07/12/2026): ban giong da
        doi trong da-doi, file mux + file tam + dau video goc trong
        da-mux, doan audio nguon trong da-doi/_tam, thu muc backup cu,
        trang-thai.json. TUYET DOI KHONG dung toi mau-giong (mau dung
        chung qua nhieu video) va KHONG xoa file dich cao do
        (<mau>-dich+N.wav) trong _tam — xoa cache chi lam worker dich
        lai, cham them. Ghi log so file + so MB da don."""
        da_xoa = 0
        da_giai_phong = 0

        def _xoa_file(duong):
            nonlocal da_xoa, da_giai_phong
            try:
                if os.path.isfile(duong):
                    da_giai_phong += os.path.getsize(duong)
                    os.remove(duong)
                    da_xoa += 1
                    return True
            except Exception:
                pass
            return False

        def _xoa_thu_muc(duong):
            nonlocal da_xoa, da_giai_phong
            if not os.path.isdir(duong):
                return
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

        # 1) Ban giong da doi (v01 se duoc tao lai sau do).
        try:
            for f in os.listdir(DA_DOI_DIR):
                if f.startswith("giong-v") and f.lower().endswith(".wav"):
                    _xoa_file(os.path.join(DA_DOI_DIR, f))
        except Exception:
            pass
        # 2) Doan audio nguon cat tu video cu + file .tam do dang trong
        # _tam — giu lai file dich cao do (<mau>-dich+N.wav).
        try:
            for f in os.listdir(os.path.join(DA_DOI_DIR, "_tam")):
                if (f.startswith("doan-ov-") or ".tam." in f.lower()) \
                        and f.lower().endswith(".wav"):
                    _xoa_file(os.path.join(DA_DOI_DIR, "_tam", f))
        except Exception:
            pass
        # 3) File mux + file tam + dau video goc cua phien cu.
        try:
            for f in os.listdir(DA_MUX_DIR):
                if f.lower().endswith(".mp4") or f == ".video-goc.txt":
                    _xoa_file(os.path.join(DA_MUX_DIR, f))
        except Exception:
            pass
        # 4) Thu muc backup cua cac phien truoc nua.
        try:
            for d in os.listdir(AUDIO_DIR):
                if d.startswith("da-doi-cu-"):
                    _xoa_thu_muc(os.path.join(AUDIO_DIR, d))
        except Exception:
            pass
        # 5) Trang thai worker cua phien cu.
        _xoa_file(os.path.join(AUDIO_DIR, "trang-thai.json"))
        if da_xoa:
            self.log("[OK] Đã xóa hẳn dữ liệu video trước: %d mục, giải phóng %.1f GB "
                     "(mẫu giọng giữ nguyên)." % (da_xoa, da_giai_phong / (1024 ** 3)))

    def _cap_nhat_scene_video_cam_moi(self):
        """Sau khi tach video moi: neu Video Cam trong scene collection
        dang tro toi file mux cu (da bi xoa) hoac file khong con ton
        tai, tro no ve video-cam.mp4 (video moi, tieng goc) de mo OBS
        khong loi — worker xong se tu khoi phuc sang mux moi nhat.
        Chi sua khi can, co backup .bak nhu _cap_nhat_scene_audio_v01."""
        duong_scene = _tim_scene_file()
        if not duong_scene:
            return
        try:
            with open(duong_scene, encoding="utf-8") as f:
                dl = json.load(f)
        except Exception:
            return
        doi = False
        for s in dl.get("sources", []):
            if s.get("name") != "Video Cam":
                continue
            hien = (s.get("settings") or {}).get("local_file", "")
            if not hien:
                continue
            hien_chuan = os.path.normcase(os.path.normpath(hien))
            mux_chuan = os.path.normcase(os.path.normpath(DA_MUX_DIR))
            if hien_chuan.startswith(mux_chuan) or not os.path.exists(hien):
                s.setdefault("settings", {})["local_file"] = VIDEO_CAM
                doi = True
        if not doi:
            return
        try:
            shutil.copy2(duong_scene, duong_scene + ".bak")
            with open(duong_scene, "w", encoding="utf-8") as f:
                json.dump(dl, f, ensure_ascii=False, indent=2)
            self.log("[OK] Video Cam trong scene đã trỏ về video-cam.mp4 (video mới).")
        except Exception as e:
            self.log("[CANH BAO] Không cập nhật được Video Cam trong scene: %s" % e)

    def _khoi_phuc_scene_mux_tu_dong(self):
        """Sau khi worker chay xong thanh cong: sua cau truc scene sang
        ban mux 1 nguon ma KHONG mo OBS (07/12/2026) — chi xoa Audio
        Giong, bo Render Delay, Sync Offset ve 0; KHONG tro Video Cam
        sang file nao (file tron cu khong chung minh duoc chua tung
        phat). Mo OBS len, nap lai script de script chuan bi ban tron
        moi roi tu tro Video Cam vao do. CHI chay khi OBS khong mo
        (OBS dang mo ma sua file scene thi OBS ghi de lai khi tat);
        OBS mo thi chi nhac bam nut Khoi phuc."""
        if self._obs_dang_chay():
            self.log("Worker xong nhưng OBS đang mở — bấm nút 'Khôi phục scene Mux' "
                     "để sửa cấu trúc scene (panel không tự sửa scene khi OBS đang chạy).")
            return
        duong_scene = _tim_scene_file()
        if not duong_scene:
            self.log("[CANH BAO] Không tìm thấy file scene OBS — bấm 'Khôi phục scene Mux' để sửa tay.")
            return
        try:
            with open(duong_scene, encoding="utf-8") as f:
                dl = json.load(f)
            mau_scene = _doc_bo_scene_mau()
            dl, da_khoi_phuc = _sua_scene_mux_1_nguon(dl, mau_scene=mau_scene)
            if da_khoi_phuc:
                self.log("[OK] Đã khôi phục scene/nguồn bị thiếu: %s."
                         % ", ".join(da_khoi_phuc))
            shutil.copy2(duong_scene, duong_scene + ".bak")
            with open(duong_scene, "w", encoding="utf-8") as f:
                json.dump(dl, f, ensure_ascii=False, indent=2)
            self.log("[OK] Đã sửa xong cấu trúc scene. Mở OBS và nạp lại (reload) script để script "
                     "chuẩn bị bản trộn mới rồi tự trỏ Video Cam vào đó.")
        except Exception as e:
            self.log("[CANH BAO] Không tự khôi phục được cấu trúc scene: %s — "
                     "bấm nút 'Khôi phục scene Mux' để sửa tay." % e)

    def _dung_ffmpeg(self, e=None):
        """Giet cac tien trinh ffmpeg do panel khoi chay (tach video)
        dang chay — chi giet PID trong danh sach theo doi, KHONG giet
        ffmpeg cua CapCut hay app khac. Worker/OBS tu quan ly ffmpeg
        cua ho (nut 'Dung Worker' dung worker + cay tien trinh con)."""
        with _FFMPEG_KHOA:
            ds = list(_FFMPEG_DANG_CHAY)
        if not ds:
            self.log("Không có tiến trình ffmpeg nào do panel khởi chạy đang chạy.")
            return
        da_giet = 0
        for proc in ds:
            pid = getattr(proc, "pid", None)
            if not pid:
                continue
            try:
                if os.name == "nt":
                    chay_ngam(["taskkill", "/F", "/PID", str(pid)], timeout=15)
                else:
                    proc.kill()
                da_giet += 1
            except Exception:
                pass
        self.log("Đã dừng %d/%d tiến trình ffmpeg do panel khởi chạy."
                 % (da_giet, len(ds)))

    def tach_video(self):
        if not self.video_da_chon:
            self._hop_thoai("info", "Chưa chọn video", "Bấm 'Chọn video thật...' trước đã.")
            return
        if not shutil.which("ffmpeg"):
            self.log("[LOI] Chưa thấy ffmpeg. Bấm 'Cài ffmpeg' ở bước 1 trước.")
            return
        if self._obs_dang_chay():
            self._hop_thoai(
                "warning", "OBS đang mở",
                "Tắt OBS rồi bấm 'Tách video' lại.\n"
                "Tách video sẽ xóa hẳn dữ liệu của video trước (bản giọng đã đổi, "
                "file mux, backup cũ) — OBS đang mở sẽ không nhận được và còn ghi "
                "đè lại scene cũ khi tắt.")
            return
        # v1.2.6 (07/12): hoi TRUOC khi tach — tach xong moi hoi thi
        # video-cam.mp4/giong-goc.wav moi da ghi de len file cu, bam
        # "Khong" luc do van de lai trang thai do dang (video moi +
        # ban giong cu). Xac nhan o day thi tach xong don sach luon.
        if not self._hoi_xoa_phien_cu():
            self.log("Đã hủy tách video — giữ nguyên dữ liệu video trước.")
            return
        os.makedirs(AUDIO_DIR, exist_ok=True)
        os.makedirs(DA_DOI_DIR, exist_ok=True)
        self.log("Đang tách video (chờ 1-2 phút, đừng tắt cửa sổ)...")
        self._tien_do_vo_dinh("Đang tách video...")
        try:
            kp = chay_ngam(["ffprobe", "-hide_banner", "-v", "error",
                            "-show_entries", "stream=codec_type",
                            "-of", "csv=p=0", self.video_da_chon], timeout=30)
            loai = [x.strip() for x in (kp.stdout or "").splitlines()]
        except Exception:
            loai = []
        if loai and "video" not in loai:
            self._hop_thoai("warning", "Không phải video",
                            "File đã chọn không có luồng hình ảnh.\n"
                            "Chọn lại file video (.mp4/.mov/.mkv).")
            return
        try:
            kd = chay_ngam(["ffprobe", "-hide_banner", "-v", "error",
                            "-show_entries", "format=duration",
                            "-of", "csv=p=0", self.video_da_chon], timeout=30)
            tong_giay = float((kd.stdout or "0").strip())
        except Exception:
            tong_giay = None
        # Tach ra file TAM, chi doi ten thanh file that khi CA HAI deu
        # xong + co du lieu: tach video xong ma tach audio loi thi
        # video/audio se lech nhau (video moi + audio cu).
        # v1.2.6 (07/12): kiem tra o trong TRUOC khi copy — video 19,5
        # phut vai GB, o gan day thi copy loi -> nen lai cung loi vi
        # cung phai ghi file moi (gap 07/12 tren may Admin, o day 1
        # phan do da-mux khong tu don). Can toi thieu = 2 lan file
        # nguon + 512 MB du phong (audio .tam + file tam con sot).
        # Thieu thi dung som, bao ro so GB thay vi chay roi moi loi.
        try:
            kich_thuoc_nguon = os.path.getsize(self.video_da_chon)
            o_trong = shutil.disk_usage(AUDIO_DIR).free
            can_thieu = kich_thuoc_nguon * 2 + 512 * 1024 * 1024
            if o_trong < can_thieu:
                self.log("[LOI] Ổ đĩa sắp đầy: còn %.1f GB trống, tách video này cần ít nhất %.1f GB "
                         "(gấp 2 lần file nguồn %.1f GB + 512 MB dự phòng). Dọn file mux cũ trong "
                         "da-mux / xóa dữ liệu video cũ rồi thử lại."
                         % (o_trong / (1024 ** 3), can_thieu / (1024 ** 3),
                            kich_thuoc_nguon / (1024 ** 3)))
                return
            self.log("Ổ đĩa còn %.1f GB trống (cần %.1f GB) — đủ để tách video."
                     % (o_trong / (1024 ** 3), can_thieu / (1024 ** 3)))
        except Exception:
            pass
        # File nguon dang bi chuong trinh khac giu doc quyen thi ffmpeg
        # se loi "Permission denied" — thu mo doc truoc de bao ro.
        try:
            with open(self.video_da_chon, "rb") as _f:
                _f.read(1)
        except Exception as e:
            self.log("[LOI] Không đọc được file video (đang bị chương trình khác giữ?): %s — "
                     "tắt CapCut/VLC/Explorer preview rồi thử lại." % e)
            return
        video_tam = VIDEO_CAM + ".tam.mp4"
        giong_tam = GIONG_GOC + ".tam.wav"

        def _co_file(p):
            try:
                return os.path.exists(p) and os.path.getsize(p) > 0
            except Exception:
                return False

        # Ghi ro loi ffmpeg moi lan that bai (07/12/2026): log cu chi
        # bao "Copy video không được" / "Tách video thất bại" ma khong
        # ghi ma loi + stderr nen khong phan biet duoc het dia, file
        # bi khoa, hay codec khong copy duoc.
        def _loi_ffmpeg(kq, buoc):
            chi_tiet = ((kq.stderr or "") + (kq.stdout or "")).strip()
            if getattr(kq, "timed_out", False):
                self.log("[LOI] %s quá 30 phút không xong (timeout) — đã dừng tiến trình ffmpeg."
                         % buoc)
            elif chi_tiet:
                self.log("[LOI] %s lỗi (mã %s): %s" % (buoc, kq.returncode, chi_tiet[-500:]))
            else:
                self.log("[LOI] %s lỗi (mã %s), ffmpeg không in thêm gì." % (buoc, kq.returncode))

        kq = chay_ffmpeg_theo_doi(["ffmpeg", "-hide_banner", "-loglevel", "error", "-nostdin",
                                   "-y", "-i", self.video_da_chon, "-an", "-c:v", "copy", video_tam],
                                  timeout=1800)
        if kq.returncode != 0 or not _co_file(video_tam):
            _loi_ffmpeg(kq, "Copy video (-c:v copy)")
            self.log("Copy video không được, thử nén lại (chậm hơn 1 chút)...")
            kq = chay_ffmpeg_theo_doi(["ffmpeg", "-hide_banner", "-loglevel", "error", "-nostdin",
                                       "-y", "-i", self.video_da_chon, "-an",
                                       "-c:v", "libx264", "-crf", "20", "-preset", "fast", video_tam],
                                      timeout=1800)
        if kq.returncode != 0 or not _co_file(video_tam):
            _loi_ffmpeg(kq, "Nén lại video (libx264)")
            self.log("[LOI] Tách video thất bại — xem dòng lỗi ffmpeg ở trên. Hay gặp nhất: ổ đĩa "
                     "sắp đầy (còn ít hơn 2 lần file nguồn), hoặc file video đang bị CapCut/VLC giữ.")
            for p in (video_tam, giong_tam):
                try:
                    os.remove(p)
                except Exception:
                    pass
            return
        kq2 = chay_ffmpeg_theo_doi(["ffmpeg", "-hide_banner", "-loglevel", "error", "-nostdin",
                                    "-y", "-i", self.video_da_chon, "-vn",
                                    "-c:a", "pcm_s16le", giong_tam], timeout=1800)
        if kq2.returncode != 0 or not _co_file(giong_tam):
            _loi_ffmpeg(kq2, "Tách audio (pcm_s16le)")
            self.log("[LOI] Tách audio thất bại — kiểm tra lại file video rồi thử lại.")
            for p in (video_tam, giong_tam):
                try:
                    os.remove(p)
                except Exception:
                    pass
            return

        def do_dai(p):
            try:
                k = chay_ngam(["ffprobe", "-hide_banner", "-v", "error",
                               "-show_entries", "format=duration",
                               "-of", "csv=p=0", p], timeout=30)
            except Exception:
                return None
            try:
                return float((k.stdout or "0").strip())
            except ValueError:
                return 0.0

        dv, da = do_dai(video_tam), do_dai(giong_tam)
        if dv is not None and da is not None:
            self.log("[OK] Video cam: %.1f giây — Audio gốc: %.1f giây" % (dv, da))
            if abs(dv - da) > 2:
                self.log("CẢNH BÁO: video và audio lệch nhau %.1f giây — hình/tiếng có thể lệch khi phát." % abs(dv - da))
        else:
            self.log("Không có ffprobe nên bỏ qua kiểm tra thời lượng video/audio.")
        # v1.2.6b: kiem tra lai OBS ngay truoc khi doi ten — tach mat 1-2 phut,
        # user co the mo OBS trong luc do; check o dau ham khong bat duoc.
        # Loi 06/12 tren GTX 1050 Ti: doi ten that bai WinError 32 vi
        # video-cam.mp4 dang bi giu, du check dau ham da qua.
        if self._obs_dang_chay():
            self.log("[LOI] OBS vừa được mở trong lúc tách — file video-cam.mp4 đang bị giữ, chưa đổi tên được. File .tam đã tách xong vẫn còn, tắt OBS hẳn rồi bấm 'Tách video' lại.")
            self._hop_thoai("warning", "OBS đang mở",
                             "Tắt OBS hẳn (File > Exit) rồi bấm 'Tách video' lại.\n"
                             "File .tam đã tách xong vẫn còn trong thư mục.")
            return
        # Thu doi ten rieng tung file, toi da 3 lan, cach nhau 2 giay —
        # khoa tam thoi (trinh diet virus / Explorer preview) tu het sau
        # vai giay. Thu rieng tung file de file nao doi ten xong thi
        # khong bi thu lai (file .tam cua no khong con nua).
        def _doi_ten_thu_lai(tam, dich):
            loi = None
            for lan in range(3):
                try:
                    os.replace(tam, dich)
                    return True, None
                except Exception as e:
                    loi = e
                    if lan < 2:
                        time.sleep(2)
            return False, loi
        ok_video, loi_video = _doi_ten_thu_lai(video_tam, VIDEO_CAM)
        if not ok_video:
            self.log("[LOI] Không ghi được video/audio đã tách: %s" % loi_video)
            self.log("File .tam đã tách xong vẫn còn nguyên — tắt hết OBS/VLC/CapCut (hoặc khởi động lại máy) rồi bấm 'Tách video' lại, không cần chọn lại file.")
            return
        ok_audio, loi_audio = _doi_ten_thu_lai(giong_tam, GIONG_GOC)
        if not ok_audio:
            self.log("[LOI] Không ghi được video/audio đã tách: %s" % loi_audio)
            self.log("Video đã đổi tên xong, chỉ còn audio chưa ghi được — file .tam audio vẫn còn, tắt hết OBS/VLC/CapCut rồi bấm 'Tách video' lại.")
            return
        self._xong_tien_do("Tách video xong")
        # v1.2.6 (07/12): don SACH du lieu phien cu (da hoi xac nhan
        # truoc khi tach) — khong chuyen vao backup nua: backup moi
        # phien 1 thu muc (100 ban wav ~5 GB) la nguyen nhan o day dan
        # (gap 07/12). Mau giong trong mau-giong KHONG dong vao.
        self._don_sach_phien_cu()
        # Ban dau tien = giong goc, de chay ngay duoc khi chua doi giong.
        shutil.copy2(GIONG_GOC, os.path.join(DA_DOI_DIR, "giong-v01.wav"))
        self.log("[OK] Đã đặt giọng gốc làm bản v01 — mở OBS chạy thử được ngay.")
        self.log("Video mới nên bản đã đổi cũ đã xóa hết. Muốn đổi giọng thật: làm tiếp bước 3 (Chạy Worker).")
        self._cap_nhat_scene_audio_v01()
        self._cap_nhat_scene_video_cam_moi()
        self.kiem_tra_trang_thai()

    # ------------------------------------------------------------- buoc 3 — worker
    def chay_worker(self, tham_so=None):
        """Chay worker doi giong OpenVoice. tham_so=["--dong-bo"] thi chi
        can dong bo cac ban da doi san cho khop giong goc, khong convert
        lai. tham_so=["--test-30s"] thi chi test OpenVoice tren 30 giay
        dau roi dung. tham_so=["--kiem-tra"] thi chi kiem tra 9 muc."""
        if self._worker_proc is not None and self._worker_proc.poll() is None:
            self.log("Worker đang chạy rồi — đợi nó xong hoặc bấm 'Dừng Worker'.")
            return
        dong_bo = bool(tham_so and "--dong-bo" in tham_so)
        la_test = bool(tham_so and "--test-30s" in tham_so)
        la_kiem_tra = bool(tham_so and "--kiem-tra" in tham_so)
        # v1.2.6 (07/12): ghi nho loai chay de _doc_log_worker biet
        # chay nao duoc tu khoi phuc scene (chi convert that).
        self._worker_la_test = la_test
        self._worker_la_kiem_tra = la_kiem_tra
        if not la_kiem_tra and not os.path.exists(GIONG_GOC):
            # Test 30 giay duoc dung ca khi mat file goc: worker tu lay
            # doan doan-ov-*.wav dau tien trong _tam de test.
            co_doan = False
            try:
                tam = os.path.join(DA_DOI_DIR, "_tam")
                co_doan = os.path.isdir(tam) and any(
                    f.startswith("doan-ov-") and f.lower().endswith(".wav")
                    for f in os.listdir(tam))
            except Exception:
                co_doan = False
            if not la_test or not co_doan:
                self.log("[LOI] Chưa có audio gốc. Bấm 'Tách video' ở bước 2 trước.")
                return
        if not dong_bo and not la_kiem_tra and not _danh_sach_mau_giong():
            self.log("[LOI] Thư mục mau-giong trống. Bấm 'Thêm mẫu giọng...' ở bước 3 trước.")
            return
        tham_so = list(tham_so or [])
        if not dong_bo and not la_kiem_tra:
            tham_so.append("--tau")
            tham_so.append("%.1f" % self._tau)
            tham_so.append("--doan-giay")
            tham_so.append(str(self._doan_giay))
            if self.chk_khong_doi_cao_do.value:
                tham_so.append("--khong-doi-cao-do")
            if self.chk_mux.value:
                tham_so.append("--mux")
                tham_so.append("--mux-truoc")
                tham_so.append("3")
            else:
                tham_so.append("--khong-mux")
        # Worker: uu tien file trong AUDIO_DIR (buoc 1 da copy vao do),
        # neu chua co thi dung ban canh bang (chay tu source).
        worker = os.path.join(AUDIO_DIR, WORKER_TEN)
        if not os.path.exists(worker):
            worker = os.path.join(THU_MUC_GOC, WORKER_TEN)
        if not os.path.exists(worker):
            self.log("[LOI] Chưa thấy worker. Bấm 'Cài đặt ngay' ở bước 1 trước.")
            return
        canh_bao = self._kiem_tra_ban_worker(worker)
        if canh_bao:
            self.log(canh_bao)
        ten_tien_do = ("Kiểm tra OpenVoice" if la_kiem_tra else
                       "Test OpenVoice 30 giây" if la_test else
                       ("Đổi giọng (OpenVoice)" if not dong_bo else "Cân khớp khẩu hình"))
        self._bat_dau_tien_do(ten_tien_do)
        if dong_bo:
            self.log("Đang cân đồng bộ các bản đã đổi với giọng gốc (không convert lại)...")
        elif la_kiem_tra:
            self.log("Đang kiểm tra OpenVoice (9 mục) — kết quả hiện ở đây.")
        elif la_test:
            self.log("Đang test OpenVoice 30 giây (chỉ test rồi dừng, không đổi bản đầy đủ) — "
                     "cứ để cửa sổ này mở, log sẽ hiện ở đây.")
        else:
            self.log("Đang chạy Worker đổi giọng (OpenVoice V2, tau %.1f, đoạn %d giây). Bản đầu tiên xong sau vài phút — "
                     "cứ để cửa sổ này mở, log sẽ hiện ở đây." % (self._tau, self._doan_giay))
        kw = {}
        kw.update(_kw_an_cua_so())
        py_chay_worker = self.tim_python310()
        if py_chay_worker is None:
            py_chay_worker = [sys.executable]
            self.log("[CẢNH BÁO] Không thấy Python 3.10 — worker chạy bằng Python của bảng (%s); "
                     "có thể thiếu torch/numpy." % sys.executable)
        lenh = py_chay_worker + [worker] + list(tham_so or [])
        self._worker_proc = subprocess.Popen(
            lenh, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            text=True, encoding="utf-8", errors="replace", **kw)
        self._worker_dong_bo = dong_bo
        threading.Thread(target=self._doc_log_worker, daemon=True).start()
        self._cap_nhat_clone("Đang chuẩn bị đổi giọng...")

    def _doc_log_worker(self):
        try:
            for dong in self._worker_proc.stdout:
                dong = dong.rstrip()
                # Dong TIEN_DO: worker bao % de ve thanh tien do — khong ghi vao nhat ky
                if dong.startswith("TIEN_DO:"):
                    try:
                        _, phan = dong.split(":", 1)
                        pct_txt, text = phan.strip().split(" ", 1)
                        self._dat_tien_do(int(pct_txt), text.strip())
                        self._cap_nhat_clone(text.strip())
                    except Exception:
                        pass
                    continue
                self.log(dong)
        except Exception:
            pass
        self.log("=== Worker đã dừng (mã kết thúc: %s). Kiểm tra thư mục da-doi có file mới không. ==="
                 % self._worker_proc.poll())
        # v1.2.6 (07/12): worker chay xong thanh cong (convert that,
        # khong phai kiem-tra/test) thi tu tro scene sang mux moi nhat
        # — mo OBS len la phat dung video, khoi phai bam nut Khoi phuc.
        if self._worker_proc.poll() == 0 \
                and not getattr(self, "_worker_la_kiem_tra", False) \
                and not getattr(self, "_worker_la_test", False):
            self._khoi_phuc_scene_mux_tu_dong()
        # Worker dung giua chung (loi / bam Dung): giu % hien tai, doi chu
        # thanh bao dung — nhu ban chinh.
        if self.tien_do._pct < 100:
            self.ui(lambda: setattr(self.tien_do.lbl_chu, "value",
                                    "Worker đã dừng — kiểm tra nhật ký"))
        self.kiem_tra_trang_thai()

    def _dung_worker(self, e=None):
        proc = self._worker_proc
        if proc is not None and proc.poll() is None:
            pid = proc.pid
            da_dung = False
            if os.name == "nt":
                # taskkill /T: giet CA CAY tien trinh (worker + ffmpeg con)
                # — terminate() chi giet tien trinh cha, con van chay.
                try:
                    kq = chay_ngam(["taskkill", "/F", "/T", "/PID", str(pid)], timeout=30)
                    da_dung = (kq.returncode == 0)
                except Exception:
                    da_dung = False
            if not da_dung:
                try:
                    proc.terminate()
                    da_dung = True
                except Exception:
                    da_dung = False
            if da_dung:
                # OpenVoice giu nguyen thoi luong (sample-exact) nen KHONG
                # can tu can dong bo sau khi dung nhu ban Seed-VC.
                self.log("Đã bảo Worker dừng (cả tiến trình con).")
            else:
                self.log("[LOI] Không dừng được Worker — thử đóng bảng rồi mở lại.")
        else:
            self.log("Worker không chạy.")

    # ------------------------------------------------------------- buoc 3 — nghe thu + OBS
    def _nghe_thu_v02(self):
        """Mo ban v02 (hoac ban moi nhat neu chua co v02) bang trinh phat
        audio mac dinh cua Windows."""
        if os.name != "nt":
            self.log("[LOI] Nghe thử chỉ chạy trên Windows (os.startfile).")
            return
        ban = None
        v02 = os.path.join(DA_DOI_DIR, "giong-v02.wav")
        if os.path.exists(v02):
            ban = v02
        elif os.path.isdir(DA_DOI_DIR):
            ds = sorted(f for f in os.listdir(DA_DOI_DIR)
                        if re.match(r"giong-v\d+\.wav$", f.lower()))
            if ds:
                ban = os.path.join(DA_DOI_DIR, ds[-1])
        if ban is None:
            self.log("[LOI] Chưa có bản nào trong da-doi — chạy Worker đổi giọng trước.")
            return
        try:
            os.startfile(ban)
            self.log("Đang mở để nghe thử: %s" % os.path.basename(ban))
        except Exception as e:
            self.log("[LOI] Không mở được %s: %s" % (os.path.basename(ban), e))

    def _obs_dang_chay(self):
        """True neu OBS dang mo (Windows: tasklist)."""
        if os.name != "nt" or not shutil.which("tasklist"):
            return False
        try:
            kq = chay_ngam(["tasklist", "/FI", "IMAGENAME eq obs64.exe"], timeout=15)
            return "obs64.exe" in (kq.stdout or "").lower()
        except Exception:
            return False

    def _cai_torch_cuda(self, py310):
        """Cai torch CUDA 12.1 — LUON dung 2.4.1. Wheel 2.4.0 thieu
        libomp140.x86_64.dll (fbgemm.dll can no) nen `import torch` loi
        WinError 126 — da gap tren may GTX 1060 toi 29/11/2026, sua
        bang cach nang len 2.4.1 (wheel nay da co file do). Tra ve ma
        ket thuc (0 = xong). Dung chung cho buoc cai dat va nut tu sua."""
        return self._chay_lenh_vo_dinh(
            py310 + ["-m", "pip", "install", "--force-reinstall",
                     "--no-cache-dir", "torch==2.4.1",
                     "torchvision==0.19.1", "torchaudio==2.4.1",
                     "--extra-index-url",
                     "https://download.pytorch.org/whl/cu121"],
            "Đang cài torch 2.4.1 CUDA 12.1 (vài phút)")

    def _ha_numpy_neu_can(self, py310, tt):
        """Ha numpy 2.x xuong 1.26.4 neu dang 2.x (khong hop torch
        2.4.1). Tra ve True neu xong/khong can ha, False neu loi."""
        if tt["numpy"].split(".")[0] != "2":
            return True
        self.log("numpy %s không hợp torch 2.4.1 — đang hạ xuống numpy 1.26.4..." % tt["numpy"])
        rc = self._chay_lenh_vo_dinh(py310 + ["-m", "pip", "install", "numpy==1.26.4"],
                                     "Đang hạ numpy về 1.26.4")
        if rc != 0:
            self.log("[LOI] Hạ numpy thất bại — xem 20 dòng lỗi ở trên.")
            return False
        self.log("[OK] numpy đã về 1.26.4.")
        return True

    def _chan_doan_dll_torch(self, site):
        """Chan doan WinError 126 khi import torch — port tu
        chan-doan-torch.py cua ban Seed-VC (chay toi 29/11/2026, tim
        ra libomp140.x86_64.dll thieu): doc Import Table cua
        fbgemm.dll roi thu nap tung DLL phu thuoc bang ctypes, bao
        cai nao that su vang (file co trong torch/lib thi chi la loi
        gia do duong tim kiem). Tra ve danh sach DLL thieu, [] neu
        khong thieu gi, None neu khong chan doan duoc."""
        if os.name != "nt":
            return None
        try:
            import ctypes
        except Exception:
            return None
        lib = os.path.join(site, "torch", "lib")
        fbgemm = os.path.join(lib, "fbgemm.dll")
        if not os.path.exists(fbgemm):
            self.log("Không thấy fbgemm.dll trong %s — torch cài thiếu file." % lib)
            return []
        try:
            os.add_dll_directory(lib)
        except Exception:
            pass
        thieu = []
        for ten in _doc_dll_nhap(fbgemm):
            try:
                ok = bool(ctypes.windll.kernel32.LoadLibraryW(ten))
            except Exception:
                ok = False
            if not ok and not os.path.exists(os.path.join(lib, ten)):
                thieu.append(ten)
        if thieu:
            self.log("Chẩn đoán: thiếu/hỏng các DLL sau: %s" % ", ".join(thieu))
        else:
            self.log("Chẩn đoán: các DLL của fbgemm.dll đều nạp được — lỗi import có thể do 1 DLL gián tiếp khác.")
        return thieu

    def tu_kiem_tra_va_sua_loi(self):
        """Nut 'Tu kiem tra & sua loi cai dat' (v1.2.1): kiem tra tung
        thu roi tu sua — xoa thu muc ~orch hong, chan doan DLL torch
        thieu roi cai lai torch 2.4.1 / cai lai VC++ Redist, ha numpy
        2.x. Khong dong den repo OpenVoice hay checkpoint."""
        self.log("=== Tự kiểm tra & sửa lỗi cài đặt ===")
        if os.name != "nt":
            self.log("[LOI] Nút này chỉ chạy trên Windows.")
            return
        py310 = self.tim_python310()
        if py310 is None:
            self.log("[LOI] Chưa thấy Python 3.10 — bấm 'Cài đặt ngay' ở bước 1 để cài Python 3.10 trước, rồi bấm lại nút này.")
            return
        # 1. Thu muc site-packages cua Python 3.10 + xoa ~orch hong.
        kq = chay_ngam(py310 + ["-c", "import sysconfig; print(sysconfig.get_path('purelib'))"],
                       timeout=30)
        dong = (kq.stdout or "").strip().splitlines()
        site = dong[0].strip() if dong else ""
        if site and os.path.isdir(site):
            for ten in os.listdir(site):
                if ten.startswith("~"):
                    try:
                        shutil.rmtree(os.path.join(site, ten))
                        self.log("[OK] Đã xóa thư mục hỏng trong site-packages: %s" % ten)
                    except Exception as e:
                        self.log("[CẢNH BÁO] Không xóa được %s: %s" % (ten, e))
        # 2. Torch + CUDA da OK thi chi can kiem tra numpy.
        tt = self._kiem_tra_torch_cuda(py310)
        if tt is not None and tt["cuda"]:
            self.log("[OK] Torch %s, CUDA có, card: %s (%.1f GB VRAM)."
                     % (tt["torch"], tt["gpu"] or "?", tt["vram_gb"]))
            self._ha_numpy_neu_can(py310, tt)
            self.log("[OK] Kiểm tra xong — không còn lỗi cài đặt.")
            self.chay_nen(self.kiem_tra_tai_nguyen)
            return
        # 3. Import torch loi: chan doan DLL nao thieu.
        thieu = self._chan_doan_dll_torch(site) if site else None
        co_torch = os.path.isdir(os.path.join(site, "torch")) if site else False
        if not co_torch:
            self.log("Chưa có torch — đang cài torch 2.4.1 CUDA 12.1...")
        elif thieu is not None and "libomp140.x86_64.dll" in thieu:
            self.log("Thiếu libomp140.x86_64.dll — lỗi của wheel torch 2.4.0 (thiếu file này). "
                     "Đang nâng lên torch 2.4.1 (đã có file này)...")
        elif thieu:
            self.log("Thiếu DLL hệ thống (%s) — đang cài lại VC++ Redistributable bằng winget..."
                     % ", ".join(thieu))
            chay_ngam(_lenh_winget_cai("Microsoft.VCRedist.2015+.x64"), timeout=300)
            tt = self._kiem_tra_torch_cuda(py310)
            if tt is not None and tt["cuda"]:
                self.log("[OK] Đã sửa xong: Torch %s, CUDA có." % tt["torch"])
                self._ha_numpy_neu_can(py310, tt)
                self.chay_nen(self.kiem_tra_tai_nguyen)
                return
            self.log("[CẢNH BÁO] Cài lại VC++ xong vẫn chưa có CUDA — thử cài lại torch 2.4.1...")
        else:
            self.log("Chẩn đoán không tìm ra DLL thiếu — thử cài lại torch 2.4.1...")
        rc = self._cai_torch_cuda(py310)
        if rc != 0:
            self.log("[LOI] Cài torch 2.4.1 thất bại — xem 20 dòng lỗi ở trên, bấm 'Sao chép nhật ký' gửi tôi nếu cần.")
            return
        tt = self._kiem_tra_torch_cuda(py310)
        if tt is None or not tt["cuda"]:
            self.log("[LOI] Vẫn không có CUDA sau khi sửa — cập nhật driver NVIDIA (GeForce Experience "
                     "hoặc nvidia.com) rồi bấm lại nút này. Nếu vẫn lỗi, bấm 'Sao chép nhật ký' gửi tôi.")
            return
        self.log("[OK] Đã sửa xong: Torch %s, CUDA có, card: %s (%.1f GB VRAM)."
                 % (tt["torch"], tt["gpu"] or "?", tt["vram_gb"]))
        self._ha_numpy_neu_can(py310, tt)
        self.chay_nen(self.kiem_tra_tai_nguyen)

    def _sao_chep_vao_clipboard(self, text):
        """Copy text vao clipboard — tra ve True neu xong.
        Flet 1.1.2 KHONG co page.set_clipboard (da kiem tra tren VM:
        hasattr(ft.Page, 'set_clipboard') == False) nen mac dinh dung
        PowerShell Set-Clipboard nhu sao_chep_nhat_ky; neu ban flet
        moi hon co set_clipboard thi dung no truoc."""
        try:
            ham = getattr(self.page, "set_clipboard", None)
            if callable(ham):
                ham(text)
                return True
        except Exception:
            pass
        if os.name != "nt":
            return False
        try:
            tmp = os.path.join(tempfile.gettempdir(), "openvoice-clipboard.txt")
            with open(tmp, "w", encoding="utf-8") as f:
                f.write(text)
            kq = chay_ngam(["powershell", "-NoProfile", "-Command",
                            "Get-Content -Raw -LiteralPath '%s' | Set-Clipboard" % tmp],
                           timeout=30)
            return kq.returncode == 0
        except Exception:
            return False

    def _sao_chep_link_python_obs(self, e=None):
        """Nut 'Sao chep link': copy link tai Python 3.11 cho OBS."""
        if self._sao_chep_vao_clipboard(OBS_PYTHON_URL):
            self.log("[OK] Đã sao chép link Python 3.11 vào clipboard — dán (Ctrl+V) vào trình duyệt để tải.")
        else:
            self.log("[LOI] Không sao chép được — bôi đen link trong ô rồi Ctrl+C tay.")

    def _tim_python311(self):
        """Tim thu muc cai Python 3.11: registry HKLM/HKCU
        SOFTWARE\\Python\\PythonCore\\3.11\\InstallPath, roi thu muc
        mac dinh. Chi nhan neu co python311.dll (OBS can chinh file
        nay). Tra ve duong dan thu muc hoac None."""
        if os.name != "nt":
            return None
        ung_vien = []
        if winreg is not None:
            for goc in (winreg.HKEY_LOCAL_MACHINE, winreg.HKEY_CURRENT_USER):
                try:
                    with winreg.OpenKey(goc, r"SOFTWARE\Python\PythonCore\3.11\InstallPath") as k:
                        duong, _ = winreg.QueryValueEx(k, "")
                        if duong:
                            ung_vien.append(duong)
                except Exception:
                    pass
        ung_vien += [os.path.expandvars(r"%ProgramFiles%\Python311"),
                     os.path.expandvars(r"%LOCALAPPDATA%\Programs\Python\Python311"),
                     r"C:\Python311"]
        for thu_muc in ung_vien:
            if thu_muc and os.path.exists(os.path.join(thu_muc, "python311.dll")):
                return thu_muc
        return None

    def _bao_cao_tai_python_obs(self, so_block, kich_co_block, tong):
        """reporthook cua urlretrieve: log moc 25/50/75/100% (khong spam)."""
        if tong <= 0:
            return
        pct = int(min(100, so_block * kich_co_block * 100 / tong))
        moc = getattr(self, "_moc_tai_obs", -1)
        if pct >= moc + 25 or pct >= 100:
            self._moc_tai_obs = pct - (pct % 25) if pct < 100 else 100
            self.log("Đang tải Python 3.11 cho OBS: %d%%..." % pct)

    def _cai_ffmpeg(self):
        """Nut 'Cai ffmpeg' (v1.2.3): cai FFmpeg bang winget, LUON chi dung
        nguon 'winget' (xem _lenh_winget_cai) — nguon msstore mac dinh hay
        loi chung chi 0x8a15005e tren may moi, lam CA LENH that bai du goi
        da co san trong nguon winget (gap ngay 02/12/2026). Tra ve True
        neu xong ffmpeg da co trong PATH, False neu van thieu (khi do log
        cach cai tay bang file zip Gyan)."""
        self.log("=== Cài ffmpeg ===")
        if os.name != "nt":
            self.log("[LOI] Nút này chỉ chạy trên Windows.")
            return False
        if shutil.which("ffmpeg"):
            self.log("[OK] Đã có ffmpeg — không cần cài lại.")
            return True
        self.log("Chưa thấy ffmpeg. Đang cài bằng winget (chờ 1-2 phút)...")
        kq = chay_ngam(_lenh_winget_cai("Gyan.FFmpeg"), timeout=300)
        self._lam_moi_path()
        if shutil.which("ffmpeg"):
            self.log("[OK] Đã cài ffmpeg.")
            self.chay_nen(self.kiem_tra_tai_nguyen)
            return True
        self.log("[LOI] Cài ffmpeg bằng winget thất bại — xem lỗi ở trên.")
        self.log((kq.stdout or "")[-300:] + (kq.stderr or "")[-500:])
        self.log("Cài tay: tải https://www.gyan.dev/ffmpeg/builds/ffmpeg-release-essentials.zip, "
                 "giải nén, thêm thư mục bin vào PATH (vd C:\\ffmpeg\\bin), "
                 "đóng bảng điều khiển rồi mở lại, bấm 'Kiểm tra lại tài nguyên'.")
        return False

    def _cai_python_cho_obs(self):
        """Nut 'Cai Python cho OBS' (v1.2.2): may moi chua co Python cho
        OBS — kiem tra Python 3.11 co chua (co thi chi cau hinh OBS),
        chua co thi tai installer python.org ve thu muc tam roi cai im
        lang (/quiet, InstallAllUsers=1, PrependPath=0 de khong xao PATH
        cua Python 3.10/3.14 san co), xong ghi global.ini cua OBS de tro
        toi Python 3.11. OBS phai tat truoc khi ghi (OBS se ghi de lai
        file cau hinh khi tat)."""
        self.log("=== Cài Python cho OBS ===")
        if os.name != "nt":
            self.log("[LOI] Nút này chỉ chạy trên Windows.")
            return
        thu_muc = self._tim_python311()
        if thu_muc:
            self.log("[OK] Đã có Python 3.11 ở %s — bỏ qua tải/cài, chỉ trỏ OBS tới đó." % thu_muc)
        else:
            tam = os.path.join(tempfile.gettempdir(), OBS_PYTHON_TEN_FILE)
            if os.path.exists(tam):
                self.log("Đã có file cài Python 3.11 trong thư mục tạm — dùng luôn, không tải lại: %s" % tam)
            else:
                self.log("Chưa có Python 3.11. Đang tải installer (~25 MB) từ python.org...")
                self._moc_tai_obs = 0
                try:
                    urllib.request.urlretrieve(OBS_PYTHON_URL, tam, self._bao_cao_tai_python_obs)
                except Exception as e:
                    self.log("[LOI] Không tải được Python 3.11: %s — kiểm tra mạng rồi bấm lại, hoặc tải tay ở link trong ô rồi chạy file cài." % e)
                    return
                self.log("[OK] Đã tải xong: %s" % tam)
            self.log("Đang cài Python 3.11 (im lặng, 1-2 phút, không đổi PATH sẵn có)...")
            try:
                kq = chay_ngam([tam, "/quiet", "InstallAllUsers=1", "PrependPath=0",
                                "Include_test=0"], timeout=600)
            except Exception as e:
                self.log("[LOI] Chạy file cài lỗi: %s" % e)
                return
            if kq.returncode != 0:
                self.log("[LOI] Cài Python 3.11 lỗi (mã %s) — chạy tay file %s (double-click) rồi bấm lại nút này." % (kq.returncode, tam))
                self.log((kq.stdout or "")[-300:] + (kq.stderr or "")[-500:])
                return
            self._lam_moi_path()
            thu_muc = self._tim_python311()
            if thu_muc is None:
                self.log("[LOI] Cài xong mà vẫn không thấy python311.dll — cài tay: chạy lại file %s (double-click), xong bấm lại nút này." % tam)
                return
            self.log("[OK] Đã cài Python 3.11 ở %s." % thu_muc)
        # Cau hinh OBS — phai tat OBS truoc (OBS ghi de global.ini khi tat).
        if self._obs_dang_chay():
            if not self._hoi_xac_nhan("Tắt OBS để trỏ Python?",
                                      "OBS đang mở — phải tắt OBS trước khi ghi đường dẫn Python "
                                      "(OBS sẽ ghi đè lại file cấu hình khi tắt). Bấm 'Có, tiếp tục' "
                                      "để tắt OBS rồi ghi."):
                self.log("Đã hủy — OBS vẫn đang mở, chưa ghi cấu hình.")
                return
            self.log("Đang tắt OBS...")
            chay_ngam(["taskkill", "/IM", "obs64.exe", "/F"], timeout=30)
            time.sleep(3)
            if self._obs_dang_chay():
                self.log("[LOI] Không tắt được OBS — tắt tay rồi bấm lại nút này.")
                return
        if not self._ghi_duong_dan_python_obs(thu_muc):
            return
        self.log("[OK] Xong — mở lại OBS, vào Tools → Scripts → tab Python Settings: thấy 'Loaded Python Version 3.11...' là được, rồi thêm script obs-doi-video-mux-khi-het-video.py.")
        self._hop_thoai("info", "Xong — mở lại OBS kiểm tra",
                         "Đã cài Python 3.11 và trỏ OBS tới nó. Mở OBS, vào Tools → Scripts → "
                         "tab Python Settings: thấy 'Loaded Python Version 3.11...' là được, "
                         "rồi thêm script obs-doi-video-mux-khi-het-video.py như hướng dẫn.")

    def _ghi_duong_dan_python_obs(self, thu_muc):
        """Ghi Path64bit vao %APPDATA%\\obs-studio\\global.ini (section
        [Python] — ten key/section da xac minh: OBS Forum + GitHub issue
        obsproject/obs-studio#9487 deu thay global.ini co [Python]
        Path64bit=<duong dan>). Tao moi file neu chua co, giu nguyen moi
        noi dung khac. Doc lai de xac minh. Tra ve True neu xong."""
        appdata = os.environ.get("APPDATA", "")
        duong_ini = os.path.join(appdata, "obs-studio", "global.ini")
        try:
            os.makedirs(os.path.dirname(duong_ini), exist_ok=True)
        except Exception as e:
            self.log("[LOI] Không tạo được thư mục cấu hình OBS: %s" % e)
            return False
        try:
            noi_dung_cu = ""
            if os.path.exists(duong_ini):
                with open(duong_ini, "r", encoding="utf-8", errors="replace") as f:
                    noi_dung_cu = f.read()
        except Exception as e:
            self.log("[LOI] Không đọc được global.ini của OBS: %s" % e)
            return False
        noi_dung_moi, _ = _ghi_python_obs_ini(noi_dung_cu, thu_muc)
        try:
            with open(duong_ini, "w", encoding="utf-8") as f:
                f.write(noi_dung_moi)
        except Exception as e:
            self.log("[LOI] Không ghi được global.ini của OBS: %s" % e)
            return False
        try:
            with open(duong_ini, "r", encoding="utf-8", errors="replace") as f:
                kiem = _doc_python_obs_ini(f.read())
        except Exception as e:
            self.log("[LOI] Không đọc lại được global.ini để kiểm tra: %s" % e)
            return False
        if kiem is None or kiem.replace("/", "\\").lower() != thu_muc.replace("/", "\\").lower():
            self.log("[LOI] Ghi xong mà đọc lại không thấy đúng đường dẫn (đọc được: %s)." % kiem)
            return False
        self.log("[OK] Đã ghi global.ini: [Python] Path64bit=%s" % kiem)
        return True

    def khoi_phuc_scene_mux(self):
        """Nut 'Khoi phuc scene Mux' (v1.2.1, sua v1.2.4, sua 07/12/2026,
        sua v1.3.16 10/12/2026): sua cau truc Scene Collection OBS sang
        ban mux 1 nguon — xoa Audio Giong, bo filter Render Delay, Sync
        Offset ve 0, them lai scene + nguon bi thieu tu bo scene mau
        kem theo app va dua scene hien tai ve scene live (v1.3.16:
        file scene chi con scene 'Nghi Giai Lao' thi bam nut nay van
        co du bo scene tro lai). Tu 07/12/2026 KHONG tro Video Cam sang file nao nua: khong tro ve
        file mux thuan video-cam-v*.mp4 (worker mac dinh khong mux, file
        worker chi lam mau) va cung khong tro ve file tron cu
        video-cam-mix-*.mp4 (khong chung minh duoc chua tung phat —
        file dang phat do khi OBS sap van con trong da-mux, tro lai
        phat tiep se thanh phat lap). De nguyen file hien tai cua
        Video Cam — mo OBS roi nap lai script, script se chuan bi ban
        tron moi roi tu tro Video Cam vao do. Sua TAI CHO tren bo scene
        dang co (giu cac nguon rieng cua ban nhu Danh Sach Video); chi
        khi chua co bo scene nao moi chep nguyen bo scene Mux kem theo
        app (va de trong Video Cam trong bo scene vua chep, vi bo scene
        kem theo app tro ve video-cam-v01.mp4 — ban thuan, worker khong
        bao gio tao). Tat OBS truoc roi mo lai."""
        self.log("=== Khôi phục scene OBS sang bản Mux ===")
        if os.name != "nt":
            self.log("[LOI] Nút này chỉ chạy trên Windows (cần OBS + thư mục %APPDATA%).")
            return
        appdata = os.environ.get("APPDATA", "")
        duong = os.path.join(appdata, "obs-studio", "basic", "scenes",
                             SCENE_COLLECTION_TEN + ".json")
        nguon_mux = os.path.join(THU_MUC_GOC, MUX_SCENE_TEN)
        # Tat OBS neu dang mo — OBS dang mo se ghi de lai scene cu khi tat.
        if self._obs_dang_chay():
            self.log("Đang tắt OBS để sửa scene...")
            chay_ngam(["taskkill", "/IM", "obs64.exe", "/F"], timeout=30)
            time.sleep(3)
            if self._obs_dang_chay():
                self.log("[LOI] Không tắt được OBS — tắt tay rồi bấm lại nút này.")
                return
        if os.path.exists(duong):
            try:
                with open(duong, "r", encoding="utf-8") as f:
                    dl = json.load(f)
            except Exception as e:
                self.log("[LOI] Không đọc được file scene: %s" % e)
                return
            try:
                shutil.copy2(duong, duong + ".bak-" + time.strftime("%Y%m%d-%H%M%S"))
                self.log("[OK] Đã lưu bộ scene cũ (.bak-...).")
            except Exception:
                pass
            mau_scene = _doc_bo_scene_mau()
            dl, da_khoi_phuc = _sua_scene_mux_1_nguon(dl, mau_scene=mau_scene)
            if da_khoi_phuc:
                self.log("[OK] Đã khôi phục scene/nguồn bị thiếu: %s."
                         % ", ".join(da_khoi_phuc))
            try:
                with open(duong, "w", encoding="utf-8") as f:
                    json.dump(dl, f, ensure_ascii=False, indent=2)
            except Exception as e:
                self.log("[LOI] Không ghi được file scene: %s" % e)
                return
            self.log("[OK] Đã sửa xong cấu trúc scene: đã xóa Audio Giong, bỏ Render Delay, "
                     "Sync Offset về 0, scene hiện tại về scene live. "
                     "Video Cam giữ nguyên file hiện tại (để trống nếu vừa khôi phục lại).")
        elif os.path.exists(nguon_mux):
            try:
                os.makedirs(os.path.dirname(duong), exist_ok=True)
                shutil.copy2(nguon_mux, duong)
                # Bo scene kem theo app tro Video Cam ve video-cam-v01.mp4
                # (ban thuan, worker khong bao gio tao) — de trong de OBS
                # khong phat nham; script se tu tro vao ban tron moi khi nap.
                with open(duong, "r", encoding="utf-8") as f:
                    dl = json.load(f)
                for s in dl.get("sources", []):
                    if s.get("name") == "Video Cam":
                        s.setdefault("settings", {})["local_file"] = ""
                with open(duong, "w", encoding="utf-8") as f:
                    json.dump(dl, f, ensure_ascii=False, indent=2)
            except Exception as e:
                self.log("[LOI] Không chép được file scene Mux: %s" % e)
                return
            self.log("[OK] Đã chép bộ scene Mux vào OBS (trước đó chưa có bộ scene nào). "
                     "Video Cam để trống — script OBS sẽ tự trỏ vào bản trộn mới khi nạp.")
        else:
            self.log("[LOI] Không thấy file scene trong OBS lẫn file Mux kèm app — cài lại bản mới rồi bấm lại nút này.")
            return
        self.log("Đã sửa xong cấu trúc scene. Mở OBS và nạp lại (reload) script để script "
                 "chuẩn bị bản trộn mới rồi tự trỏ Video Cam vào đó.")
        self.log("Đang mở OBS...")
        self._mo_obs()

    def _duong_bang_lop_phu(self):
        """Duong dan bang-dieu-khien.html: uu tien ban da cai o ROOT
        (C:\\OBS-AntiReplay), neu chua co thi ban canh bang (THU_MUC_GOC)."""
        o_root = os.path.join(ROOT, BANG_DIEU_KHIEN_HTML_TEN)
        if os.path.exists(o_root):
            return o_root
        return os.path.join(THU_MUC_GOC, BANG_DIEU_KHIEN_HTML_TEN)

    def _mo_bang_lop_phu(self, e=None):
        """Mo bang sua lop phu dong bang trinh duyet mac dinh cua Windows."""
        if os.name != "nt":
            self.log("[LOI] Mở bảng lớp phủ chỉ chạy trên Windows (os.startfile).")
            return
        duong = self._duong_bang_lop_phu()
        if not os.path.exists(duong):
            self.log("[LOI] Không thấy %s (chưa cài đặt?) — bấm 'Cài đặt ngay' trước."
                     % BANG_DIEU_KHIEN_HTML_TEN)
            return
        try:
            os.startfile(duong)
            self.log("Đã mở bảng sửa lớp phủ: chỉnh chữ → tải overlay.html mới → "
                     "chép đè vào C:\\OBS-AntiReplay\\overlay.html → chuột phải nguồn "
                     "Lớp Phủ Động trong OBS → Làm mới.")
        except Exception as ex:
            self.log("[LOI] Không mở được bảng lớp phủ: %s" % ex)

    def _mo_obs(self, e=None):
        if not os.path.exists(OBS_EXE):
            self.log("[LOI] Chưa thấy OBS ở %s. Cài OBS Studio trước." % OBS_EXE)
            return
        if not os.path.exists(OBS_LOCALE):
            self.log("[LOI] OBS thiếu file ngôn ngữ (locale/en-US.ini) nên mở lên sẽ báo lỗi. "
                     "Cài lại OBS bằng app Thanh.ngvt chính rồi mở lại.")
            return
        if self._obs_dang_chay():
            self.log("OBS đang mở sẵn — lệnh mở sẽ không chuyển Scene Collection (OBS bỏ qua "
                     "cờ --collection khi đã chạy). Chọn tay trong OBS: Scene Collection -> "
                     "'TikTok Chong Phat Lap + Doi Giong'.")
            return
        chay_gui([OBS_EXE, "--collection", "TikTok Chong Phat Lap + Doi Giong"],
                 cwd=os.path.dirname(OBS_EXE))
        self.log("Đã mở OBS (Scene Collection: TikTok Chong Phat Lap + Doi Giong).")


def main(page: ft.Page):
    BangDieuKhienOpenVoice(page)


if __name__ == "__main__":
    # Chay desktop:  flet run bang-dieu-khien-openvoice.py
    # Chay web:      flet run --web --port 8551 bang-dieu-khien-openvoice.py
    ft.run(main)
