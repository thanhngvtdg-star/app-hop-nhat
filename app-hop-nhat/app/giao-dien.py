# -*- coding: utf-8 -*-
"""App hop nhat chong phat lap + doi giong v1.7.1 — backend + giao dien web cuc bo (du phong).

v1.7.0: giao dien chinh la cua so app desktop Flet app/app-desktop.py
(tieng Viet co dau); file nay la backend dung chung + ban web du phong.

4 tab: Chuan bi (chep loi, sua text) / Tao giong (OmniVoice chon/clone,
doc khop moc; OpenVoice cai + ren mau cao do 0) / Nhan ban (DSP 81 ban/giong)
/ Phat live (che do phat nguyen ban / tron doan + trang thai chong lap
+ huong dan gan script OBS).

v1.1 (chot 11/12/2026): OmniVoice tao nhieu kieu giong -> DSP 81
ban/giong -> pool cuc lon -> phat NGUYEN BAN tung vong, khong tron
doan; tron doan 60s chi cho OpenVoice pool mau nho. Che do luu o
du-lieu/cau-hinh-phat.json, script OBS doc moi vong nen doi che do co
hieu luc vong ke tiep, khong can dung OBS.
v1.2: GAN NHAN NGUON tung giong de script OBS NHAN RA ban nao
OpenVoice, ban nao OmniVoice ma tu quyet tron hay khong. Giong
OmniVoice tao/clone trong app tu gan nhan "omnivoice" o
du-lieu/giong/<giong>.json; nhan ban thi copy thanh
du-lieu/bien-tau/<giong>/nguon.json. Giong tha tay (OpenVoice/Hybrid)
chua co nhan thi gan tay o tab Nhan ban / Phat live; chua gan thi
"chua-ro", script OBS xu theo nguong pool nhu v1.1. Che do "tu-dong"
= theo nhan tung giong (omnivoice nguyen ban, openvoice tron doan);
"nguyen-ban"/"tron-doan" ghi de toan bo nhu v1.1.

Mo bang mo-app.bat o goc app, trinh duyet vao http://127.0.0.1:8765
Du lieu nam trong du-lieu/ o goc app (video-goc, giong, bien-tau, da-mux),
tao khi chay. Ke thua giao dien OmniVoice v0.5 (tu luu bang doan, chep
loi mau clone tu dong, tu mux video, GPU + fallback CPU).
"""
import difflib
import gc
import hashlib
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
import platform
import traceback
import wave
import zipfile
from io import BytesIO
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse, parse_qs, unquote

# Tranh duong torch.compile can triton (Windows hay thieu module nay)
os.environ.setdefault("TORCH_COMPILE_DISABLE", "1")
# Tranh loi 429 HuggingFace cho kernels-community/rotary trong transformers >=5.x
os.environ.setdefault("USE_HUB_KERNELS", "NO")
for _ssl_k in ("SSL_CERT_FILE", "REQUESTS_CA_BUNDLE", "CURL_CA_BUNDLE"):
    _ssl_cu = os.environ.get(_ssl_k, "")
    if _ssl_cu and ("_MEI" in _ssl_cu or not os.path.isfile(_ssl_cu)):
        os.environ.pop(_ssl_k, None)
if not os.environ.get("SSL_CERT_FILE"):
    try:
        import certifi as _certifi
        _ca = _certifi.where()
        if _ca and os.path.isfile(_ca) and "_MEI" not in _ca:
            os.environ["SSL_CERT_FILE"] = _ca
            os.environ["REQUESTS_CA_BUNDLE"] = _ca
    except Exception:
        pass

GOC = os.path.dirname(os.path.abspath(__file__))          # app/


def _kw_khong_cua_so():
    if os.name == "nt" and hasattr(subprocess, "CREATE_NO_WINDOW"):
        return {"creationflags": subprocess.CREATE_NO_WINDOW}
    return {}
GOC_APP = os.path.dirname(GOC)                            # goc app
# ffmpeg kem app (v1.5.3, di dong may moi): ban exe kem thu muc
# ffmpeg/ (ffmpeg.exe + ffprobe.exe) canh goc app — dua len dau PATH
# de server + moi tien trinh con (worker OpenVoice, DSP) deu nhan,
# may moi khong can cai ffmpeg. Khong co thu muc do thi dung ffmpeg
# he thong tren PATH nhu cu.
_FFMPEG_KEM = os.path.join(GOC_APP, "ffmpeg")
if os.path.isfile(os.path.join(_FFMPEG_KEM, "ffmpeg.exe")):
    _path_cu = os.environ.get("PATH", "")
    if _FFMPEG_KEM not in _path_cu.split(os.pathsep):
        os.environ["PATH"] = _FFMPEG_KEM + os.pathsep + _path_cu
THU_MUC_DU_LIEU = os.path.join(GOC_APP, "du-lieu")
LAM_VIEC = os.path.join(THU_MUC_DU_LIEU, "video-goc")
THU_MUC_GIONG = os.path.join(THU_MUC_DU_LIEU, "giong", "giong-mau")
THU_MUC_GIONG_NEN = os.path.join(THU_MUC_DU_LIEU, "giong")
THU_MUC_BIEN_TAU = os.path.join(THU_MUC_DU_LIEU, "bien-tau")
THU_MUC_MUX = os.path.join(THU_MUC_DU_LIEU, "da-mux")
FILE_STATE_TRON = os.path.join(THU_MUC_DU_LIEU, "tron-mux-state.json")
FILE_CAU_HINH_PHAT = os.path.join(THU_MUC_DU_LIEU, "cau-hinh-phat.json")
# Duong dan OBS chuan (v1.6.1): moi thu OBS lay deu suy tu goc app nay,
# khong hardcode C:\\OBS-AntiReplay cua panel cu. Scene mau trong obs/
# chi la mau; app sinh scene rieng cho may hien tai vao du-lieu/.
THU_MUC_OBS = os.path.join(GOC_APP, "obs")
FILE_SCENE_MAU = os.path.join(THU_MUC_OBS, "scene-mau.json")
FILE_SCENE_MAY_NAY = os.path.join(THU_MUC_DU_LIEU, "scene-obs-may-nay.json")
FILE_VIDEO_CAM = os.path.join(THU_MUC_DU_LIEU, "video-cam.mp4")
FILE_SCRIPT_OBS = os.path.join(THU_MUC_OBS, "obs-tron-app.py")
# Tu dong: pool trung binh >= nguong nay (ban/giong) thi phat nguyen
# ban — phai khop NGUONG_BAN_NGUYEN_BAN trong obs/obs-tron-app.py.
NGUONG_BAN_NGUYEN_BAN = 30
PHIEN_BAN = "1.7.7"
try:
    CONG = int(os.environ.get("APP_HOP_NHAT_CONG", "8765"))
    if not 1 <= CONG <= 65535:
        raise ValueError(CONG)
except ValueError:
    print("APP_HOP_NHAT_CONG khong hop le - dung cong 8765.")
    CONG = 8765
# Thu muc "test bug" o goc app (canh mo-app.bat, ten co dau cach theo
# yeu cau cua Dat 11/12/2026): moi loi tu dong ghi 1 file vao day de
# Dat gui lai 1 goi zip. Giai nen ban moi de len KHONG xoa thu muc nay.
THU_MUC_TEST_BUG = os.path.join(GOC_APP, "test bug")
FILE_LUU_DOAN = os.path.join(LAM_VIEC, "doan-da-chep.json")
# OpenVoice (v1.4): repo + checkpoint o C:\openvoice nhu panel cu
# (ghi de bang bien moi truong khi test). Mau giong panel cu nam o
# C:\OBS-AntiReplay\audio-doi-giong\mau-giong - app tu liet ke lam
# mau mac dinh neu thu muc do con ton tai.
OPENVOICE_DIR = os.environ.get(
    "APP_HOP_NHAT_OPENVOICE_DIR",
    r"C:\openvoice" if os.name == "nt"
    else os.path.join(os.path.expanduser("~"), "openvoice"))
THU_MUC_MAU_OV = os.path.join(THU_MUC_DU_LIEU, "mau-openvoice")
THU_MUC_REN_OV = os.path.join(THU_MUC_DU_LIEU, "openvoice-ren")
THU_MUC_MAU_CU = os.environ.get(
    "APP_HOP_NHAT_MAU_CU",
    r"C:\OBS-AntiReplay\audio-doi-giong\mau-giong")
OPENVOICE_GIT_URL = "https://github.com/myshell-ai/OpenVoice"
HF_CONFIG_URL = ("https://huggingface.co/myshell-ai/OpenVoiceV2/"
                 "resolve/main/converter/config.json")
HF_CKPT_URL = ("https://huggingface.co/myshell-ai/OpenVoiceV2/"
               "resolve/main/converter/checkpoint.pth")
# Goi nho can luc import openvoice.text (panel cu, pure-python).
GOI_NHO_OPENVOICE = ["librosa", "soundfile", "eng_to_ipa", "inflect",
                     "unidecode", "pypinyin", "cn2an", "jieba"]
DUOI_MAU_OV = (".wav", ".mp3", ".m4a", ".mp4", ".aac", ".ogg", ".flac")
# Tien trinh con dang chay (ren OpenVoice / nhan ban DSP) de nut Dung
# dung an toan duoc; None khi khong co.
TIEN_TRINH = {"proc": None, "dung_theo_yeu_cau": False}


class _DungViec(Exception):
    """Nguoi dung bam Dung: khong phai loi app, khong ghi test bug."""

CAU_MAU = ("Xin chào các mẹ, hôm nay mình giới thiệu một sản phẩm rất tiện "
           "cho bé, mẹ nào quan tâm thì nghe mình chia sẻ nhé.")


def _nap_module(ten, ten_file):
    spec = importlib.util.spec_from_file_location(
        ten, os.path.join(GOC, ten_file))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# Windows: faster-whisper (ctranslate2) can cuDNN/cuBLAS nam trong thu muc
# lib cua PyTorch CUDA - dang ky duong dan DLL de chep loi dung duoc GPU.
try:
    import torch as _torch
    _lib_torch = os.path.join(os.path.dirname(_torch.__file__), "lib")
    if os.path.isdir(_lib_torch) and hasattr(os, "add_dll_directory"):
        os.add_dll_directory(_lib_torch)
except Exception:
    pass

chep_mod = _nap_module("chep_loi", "chep-loi.py")
doc_mod = _nap_module("doc_omnivoice", "doc-omnivoice.py")
ghep_mod = _nap_module("ghep_khop", "ghep-khop.py")

# ---------------- trang thai dung chung ----------------
KHOA = threading.Lock()
TRANG_THAI = {"dang_chay": False, "viec": "", "log": [], "log_tong": 0,
              "xong": None, "tien_trinh": []}
DU_LIEU = {"file_goc": None, "file_sig": None, "tong_thoi_luong": 0, "cum": []}
MODEL = {"model": None, "thiet_bi": None, "da_nhuong_vram": False}
# Khoa nap OmniVoice (v1.5.4): nap truoc o luong nen luc mo app va
# viec tao/doc bam trong luc dang nap phai cho dung lan nap do,
# khong nap 2 lan song song.
KHOA_NAP_MODEL = threading.Lock()


def _cum_hop_le(cum):
    return isinstance(cum, list) and all(
        isinstance(d, dict) and isinstance(d.get("text"), str)
        and isinstance(d.get("start"), (int, float))
        and not isinstance(d.get("start"), bool)
        and isinstance(d.get("end"), (int, float))
        and not isinstance(d.get("end"), bool)
        and 0 <= d["start"] < d["end"] for d in cum)


def luu_du_lieu():
    """Luu bang doan da chep + text da sua, de mo lai giao dien khong mat."""
    try:
        os.makedirs(LAM_VIEC, exist_ok=True)
        with KHOA:
            du_lieu = dict(DU_LIEU)
        tam = FILE_LUU_DOAN + ".tam"
        with open(tam, "w", encoding="utf-8") as f:
            json.dump(du_lieu, f, ensure_ascii=False)
        os.replace(tam, FILE_LUU_DOAN)
    except Exception:
        pass


def khoi_phuc_du_lieu():
    """Nap lai bang doan tu lan chay truoc (neu file goc con trong du-lieu/video-goc)."""
    try:
        with open(FILE_LUU_DOAN, encoding="utf-8") as f:
            du_lieu = json.load(f)
        cum = du_lieu.get("cum") or []
        if not cum or not _cum_hop_le(cum):
            return
        file_goc = du_lieu.get("file_goc")
        if file_goc and not os.path.isfile(file_goc):
            ung_vien = os.path.join(LAM_VIEC, os.path.basename(file_goc))
            file_goc = ung_vien if os.path.isfile(ung_vien) else None
        with KHOA:
            DU_LIEU.update({
                "file_goc": file_goc,
                "file_sig": du_lieu.get("file_sig") or _chu_ky_file(file_goc),
                "tong_thoi_luong": du_lieu.get("tong_thoi_luong", 0),
                "cum": cum})
        print(f"Da khoi phuc {len(cum)} doan da chep tu lan chay truoc.")
    except Exception:
        pass


def _chu_ky_file(duong):
    """Chu ky (ten, size, sha1_64k) de phat hien doi video ke ca trung ten."""
    if not duong or not os.path.isfile(duong):
        return None
    try:
        st = os.stat(duong)
        h = hashlib.sha1()
        with open(duong, "rb") as f:
            h.update(f.read(65536))
        return f"{os.path.basename(duong).lower()}:{st.st_size}:{h.hexdigest()[:16]}"
    except OSError:
        return None


def _xoa_file_an_toan(duong):
    try:
        if os.path.isfile(duong):
            os.remove(duong)
            return 1
    except OSError:
        return -1
    return 0


def _xoa_thu_muc_an_toan(duong):
    try:
        if os.path.isdir(duong):
            shutil.rmtree(duong, ignore_errors=False)
            return 1
    except OSError:
        shutil.rmtree(duong, ignore_errors=True)
        return -1
    return 0


def don_du_lieu_video_cu(giu_file=None, xoa_ca_da_chep=True):
    """Xoa sach du lieu phat sinh cua video cu (giong nen, OpenVoice da ren,
    bien tau 81 ban, da-mux, state chong lap, file trung gian) NHUNG GIU NGUYEN
    kho giong mau dung chung (giong-mau/, mau-openvoice/)."""
    giu_norm = (os.path.normcase(os.path.abspath(giu_file))
                if giu_file else None)
    xoa_giong, xoa_ren, xoa_bt, xoa_mux, bi_khoa = 0, 0, 0, 0, 0

    # 1. Xoa giong nen truc tiep trong du-lieu/giong/ (KHONG dung toi thu muc con giong-mau/)
    if os.path.isdir(THU_MUC_GIONG_NEN):
        for entry in list(os.scandir(THU_MUC_GIONG_NEN)):
            if entry.is_file():
                kq = _xoa_file_an_toan(entry.path)
                if kq > 0 and entry.name.lower().endswith(".wav"):
                    xoa_giong += 1
                elif kq < 0:
                    bi_khoa += 1

    # 2. Xoa ban OpenVoice da ren trong du-lieu/openvoice-ren/
    if os.path.isdir(THU_MUC_REN_OV):
        for entry in list(os.scandir(THU_MUC_REN_OV)):
            if entry.is_file():
                kq = _xoa_file_an_toan(entry.path)
                if kq > 0 and entry.name.lower().endswith(".wav"):
                    xoa_ren += 1
                elif kq < 0:
                    bi_khoa += 1
            elif entry.is_dir():
                _xoa_thu_muc_an_toan(entry.path)

    # 3. Xoa pool 81 ban bien tau trong du-lieu/bien-tau/
    if os.path.isdir(THU_MUC_BIEN_TAU):
        for entry in list(os.scandir(THU_MUC_BIEN_TAU)):
            if entry.is_dir():
                if _xoa_thu_muc_an_toan(entry.path) > 0:
                    xoa_bt += 1
                else:
                    bi_khoa += 1
            elif entry.is_file():
                _xoa_file_an_toan(entry.path)

    # 4. Xoa tat ca ban mix cu trong du-lieu/da-mux/ va state chong lap
    if os.path.isdir(THU_MUC_MUX):
        for entry in list(os.scandir(THU_MUC_MUX)):
            if entry.is_file():
                kq = _xoa_file_an_toan(entry.path)
                if kq > 0 and entry.name.lower().endswith(".mp4"):
                    xoa_mux += 1
                elif kq < 0:
                    bi_khoa += 1
    _xoa_file_an_toan(FILE_STATE_TRON)

    # 5. Xoa file trung gian cua video cu trong du-lieu/video-goc/
    if os.path.isdir(LAM_VIEC):
        trung_gian = ("doan.json", "doan.txt", "audio-khop.wav",
                      "video-khop.mp4", "giong-goc-openvoice.wav",
                      "giong-clone.wav")
        for ten in trung_gian:
            p = os.path.join(LAM_VIEC, ten)
            if giu_norm and os.path.normcase(os.path.abspath(p)) == giu_norm:
                continue
            _xoa_file_an_toan(p)
        _xoa_thu_muc_an_toan(os.path.join(LAM_VIEC, "doan-tts"))
        if xoa_ca_da_chep:
            with KHOA:
                cu = DU_LIEU.get("file_goc")
            if cu and os.path.isfile(cu):
                cu_norm = os.path.normcase(os.path.abspath(cu))
                lam_norm = os.path.normcase(os.path.abspath(LAM_VIEC))
                if (not giu_norm or cu_norm != giu_norm) and \
                        os.path.commonpath([cu_norm, lam_norm]) == lam_norm:
                    _xoa_file_an_toan(cu)
            _xoa_file_an_toan(FILE_LUU_DOAN)
            with KHOA:
                DU_LIEU.update({"tong_thoi_luong": 0, "cum": []})
                if giu_file and os.path.isfile(giu_file):
                    DU_LIEU["file_goc"] = giu_file
                    DU_LIEU["file_sig"] = _chu_ky_file(giu_file)
                else:
                    DU_LIEU["file_goc"] = None
                    DU_LIEU["file_sig"] = None
    tong_xoa = xoa_giong + xoa_ren + xoa_bt + xoa_mux
    if tong_xoa or bi_khoa:
        ghi_log(
            f"Da don du lieu video cu: xoa {xoa_giong} giong nen, "
            f"{xoa_ren} ban ren OpenVoice, {xoa_bt} nhom bien tau, "
            f"{xoa_mux} file da-mux (giu nguyen giong-mau/ va mau-openvoice/)"
            + (f"; {bi_khoa} file dang bi khoa (vd OBS dang phat)" if bi_khoa else "")
            + ".")
    else:
        ghi_log("Da don du lieu trung gian video cu (giu nguyen kho giong mau).")
    return {
        "xoa_giong_nen": xoa_giong,
        "xoa_openvoice_ren": xoa_ren,
        "xoa_bien_tau": xoa_bt,
        "xoa_da_mux": xoa_mux,
        "dang_bi_khoa": bi_khoa,
    }


def dat_video_goc_moi(duong_file, ep_xoa=False):
    """Goi ngay khi chon hoac chep loi video moi: neu khac video hien tai
    thi tu xoa giong/ban ren/bien tau/da-mux cua video cu, dong bo
    du-lieu/video-cam.mp4 va cap nhat DU_LIEU['file_goc'] ngay."""
    if not duong_file or not os.path.isfile(duong_file):
        raise ValueError(f"Khong thay file goc: {duong_file}")
    sig_moi = _chu_ky_file(duong_file)
    moi_norm = os.path.normcase(os.path.abspath(duong_file))
    with KHOA:
        cu = DU_LIEU.get("file_goc")
        sig_cu = DU_LIEU.get("file_sig") or (_chu_ky_file(cu) if cu else None)
    cu_norm = os.path.normcase(os.path.abspath(cu)) if cu else None
    da_doi = ep_xoa or (sig_cu != sig_moi) or (cu_norm != moi_norm)
    if da_doi:
        don_du_lieu_video_cu(giu_file=duong_file, xoa_ca_da_chep=True)
        try:
            if _co_luong_video(duong_file):
                os.makedirs(THU_MUC_DU_LIEU, exist_ok=True)
                shutil.copyfile(duong_file, FILE_VIDEO_CAM)
                ghi_log("Da cap nhat du-lieu/video-cam.mp4 theo video moi.")
            else:
                _xoa_file_an_toan(FILE_VIDEO_CAM)
        except Exception as e:
            ghi_log(f"CANH BAO: khong cap nhat duoc video-cam.mp4 ({e}).")
        with KHOA:
            DU_LIEU.update({"file_goc": duong_file, "file_sig": sig_moi,
                            "tong_thoi_luong": 0, "cum": []})
        luu_du_lieu()
    return {"file_goc": duong_file, "da_doi_video": da_doi}


def xoa_da_ren_openvoice(ds_ten=None):
    """Xoa cac ban OpenVoice da ren (tat ca hoac theo danh sach)."""
    os.makedirs(THU_MUC_REN_OV, exist_ok=True)
    muc_tieu = set(ten_an_toan(t) for t in ds_ten) if ds_ten else None
    da_xoa = 0
    for entry in list(os.scandir(THU_MUC_REN_OV)):
        if entry.is_file() and (muc_tieu is None or entry.name in muc_tieu):
            if _xoa_file_an_toan(entry.path) > 0 and entry.name.lower().endswith(".wav"):
                da_xoa += 1
        elif entry.is_dir() and muc_tieu is None:
            _xoa_thu_muc_an_toan(entry.path)
    ghi_log(f"Da xoa {da_xoa} ban OpenVoice da ren.")
    return {"da_xoa": da_xoa, "openvoice": trang_thai_openvoice()}


def xoa_giong_nen(ten=None, xoa_bien_tau=True):
    """Xoa 1 hoac tat ca giong nen trong du-lieu/giong/ (GIU NGUYEN giong-mau/)."""
    os.makedirs(THU_MUC_GIONG_NEN, exist_ok=True)
    da_xoa = 0
    if ten:
        ten = ten_an_toan(ten)
        stem = os.path.splitext(ten)[0]
        if _xoa_file_an_toan(os.path.join(THU_MUC_GIONG_NEN, ten)) > 0:
            da_xoa += 1
        _xoa_file_an_toan(_duong_nhan_giong_nen(ten))
        if xoa_bien_tau:
            _xoa_thu_muc_an_toan(os.path.join(THU_MUC_BIEN_TAU, stem))
    else:
        for entry in list(os.scandir(THU_MUC_GIONG_NEN)):
            if entry.is_file():
                if _xoa_file_an_toan(entry.path) > 0 and entry.name.lower().endswith(".wav"):
                    da_xoa += 1
        if xoa_bien_tau and os.path.isdir(THU_MUC_BIEN_TAU):
            for entry in list(os.scandir(THU_MUC_BIEN_TAU)):
                if entry.is_dir():
                    _xoa_thu_muc_an_toan(entry.path)
    ghi_log(f"Da xoa {da_xoa} giong nen (giu nguyen thu muc giong-mau/).")
    return dict({"da_xoa": da_xoa}, **danh_sach_giong_nen())


def ghi_log(dong):
    with KHOA:
        TRANG_THAI["log"].append(str(dong))
        TRANG_THAI["log_tong"] = TRANG_THAI.get("log_tong", 0) + 1
        if len(TRANG_THAI["log"]) > 300:
            TRANG_THAI["log"] = TRANG_THAI["log"][-300:]
    print(dong, flush=True)


# ---------------- tien trinh % that + ETA (v1.7.0) ----------------
# Moi viec do duoc tong (doan/giong/ban/file/giay audio) co 1 muc:
# % = da_xong/tong that, ETA = thoi gian da chay * (con lai/da xong).
# Viec khong do duoc tong thi tong=None -> chi hien "dang chay",
# KHONG bia %. Desktop + web doc danh_sach_tien_trinh().
_DEM_TIEN_TRINH = [0]


def dinh_dang_eta(giay):
    """Giay -> 'phut:giay' (vd 754 -> '12:34'); None -> None."""
    if giay is None:
        return None
    giay = max(0, int(round(giay)))
    return f"{giay // 60}:{giay % 60:02d}"


def tao_tien_trinh(ten, tong=None, don_vi=""):
    """Tao 1 muc tien trinh, tra ve id. tong=None/<=0 = khong do
    duoc tong (hien dang chay, khong % gia)."""
    with KHOA:
        _DEM_TIEN_TRINH[0] += 1
        ma = _DEM_TIEN_TRINH[0]
        TRANG_THAI["tien_trinh"].append({
            "id": ma, "ten": str(ten),
            "tong": (float(tong) if tong and float(tong) > 0 else None),
            "da_xong": 0.0, "don_vi": don_vi,
            "trang_thai": "dang-chay", "bat_dau": time.time(),
            "ket_thuc": None})
        # Giu toi da 12 muc: bo muc da xong cu nhat truoc.
        while len(TRANG_THAI["tien_trinh"]) > 12:
            cu = next((m for m in TRANG_THAI["tien_trinh"]
                       if m["trang_thai"] != "dang-chay"), None)
            if cu is None:
                break
            TRANG_THAI["tien_trinh"].remove(cu)
    return ma


def _muc_tien_trinh(ma):
    for m in TRANG_THAI["tien_trinh"]:
        if m["id"] == ma:
            return m
    return None


def cap_nhat_tien_trinh(ma, da_xong=None, tang=0, tong=None, ten=None):
    """Cap nhat da_xong (tuyet doi) hoac tang them; kep trong [0,tong]."""
    with KHOA:
        m = _muc_tien_trinh(ma)
        if m is None:
            return
        if ten is not None:
            m["ten"] = str(ten)
        if tong is not None and float(tong) > 0:
            m["tong"] = float(tong)
        if da_xong is not None:
            m["da_xong"] = float(da_xong)
        if tang:
            m["da_xong"] += float(tang)
        m["da_xong"] = max(m.get("_da_xong_max", 0.0), m["da_xong"], 0.0)
        m["_da_xong_max"] = m["da_xong"]
        if m["tong"]:
            m["da_xong"] = min(m["da_xong"], m["tong"])


def ket_thuc_tien_trinh(ma, ok=True):
    with KHOA:
        m = _muc_tien_trinh(ma)
        if m is None or m["trang_thai"] == "hoan-thanh":
            return
        if m["trang_thai"] == "loi" and not ok:
            return
        if ok and m["tong"]:
            m["da_xong"] = m["tong"]
        m["trang_thai"] = "hoan-thanh" if ok else "loi"
        m["ket_thuc"] = time.time()


def danh_sach_tien_trinh():
    """Danh sach tien trinh kem % + ETA tinh tai thoi diem doc.
    ETA (giay) = da_chay * (tong-da_xong)/da_xong khi da_xong>0 va
    chua xong; xong -> 0; khong do duoc/chua xong muc nao -> None."""
    bay_gio = time.time()
    ket_qua = []
    with KHOA:
        cac_muc = [dict(m) for m in TRANG_THAI["tien_trinh"]]
    for m in cac_muc:
        tong, da = m["tong"], m["da_xong"]
        da_chay = (m["ket_thuc"] or bay_gio) - m["bat_dau"]
        phan_tram = (round(min(100.0, da / tong * 100.0), 1)
                     if tong else None)
        if m["trang_thai"] == "hoan-thanh":
            eta = 0.0
        elif tong and 0 < da < tong:
            eta = da_chay * (tong - da) / da
        elif tong and da >= tong:
            eta = 0.0
        else:
            eta = None
        ket_qua.append({
            "id": m["id"], "ten": m["ten"], "tong": tong,
            "da_xong": da, "don_vi": m["don_vi"],
            "trang_thai": m["trang_thai"],
            "phan_tram": phan_tram,
            "eta_giay": (round(eta, 1) if eta is not None else None),
            "eta": dinh_dang_eta(eta),
            "da_chay_giay": round(da_chay, 1),
            "da_chay": dinh_dang_eta(da_chay)})
    return ket_qua


def _tom_tat_pool_state():
    """Tom tat pool/state cho file bao loi; loi o day khong duoc lam
    hong viec ghi loi chinh."""
    try:
        bt = trang_thai_bien_tau()
        pool = "; ".join(
            f"{n['giong']} engine={n['engine']} ban={n['so_ban']} "
            f"che_do={n['che_do_ap_dung']} vong_sach_con={n['vong_sach_con']}"
            for n in bt["nhom"]) or "(pool rong)"
    except Exception as e:
        pool = f"(khong doc duoc pool: {e})"
    try:
        st = _doc_state_tron()
        state = (f"so_tron_tiep={st.get('so_tron_tiep')} "
                 f"da_tron_xong={st.get('da_tron_xong')} "
                 f"so_doan={st.get('so_doan')} "
                 f"ban_da_phat={len(st.get('ban_da_phat') or [])} "
                 f"cap_da_dung={len(st.get('cap_da_dung') or [])} "
                 f"luot_dung_nhom={st.get('luot_dung_nhom')}")
    except Exception as e:
        state = f"(khong doc duoc state: {e})"
    return pool, state


def ghi_loi_test_bug(viec, loi, tb_text=None):
    """Ghi 1 file loi vao thu muc 'test bug' o goc app, tra ve duong dan
    hoac None. Khong bao gio nem loi ra ngoai (ghi loi ma loi thi chi
    in console) de khong lam hong viec chinh."""
    try:
        os.makedirs(THU_MUC_TEST_BUG, exist_ok=True)
        moc = time.strftime("%Y%m%d-%H%M%S")
        duong = os.path.join(THU_MUC_TEST_BUG, f"loi-{moc}.txt")
        dem = 2
        while os.path.exists(duong):
            duong = os.path.join(THU_MUC_TEST_BUG, f"loi-{moc}-{dem}.txt")
            dem += 1
        gpu = MODEL.get("thiet_bi") or "chua nap model"
        try:
            import torch as _t
            gpu += " | torch.cuda.is_available()=" + str(
                _t.cuda.is_available())
            if _t.cuda.is_available():
                gpu += " | " + _t.cuda.get_device_name(0)
        except Exception as e:
            gpu += f" | khong kiem tra duoc torch ({e})"
        pool, state = _tom_tat_pool_state()
        try:
            o_trong = f"{shutil.disk_usage(GOC_APP).free / 1073741824:.1f} GB"
        except Exception:
            o_trong = "?"
        noi_dung = (
            f"Thoi gian: {time.strftime('%Y-%m-%d %H:%M:%S')}\n"
            f"App hop nhat v{PHIEN_BAN} (server giao dien)\n"
            f"Viec dang lam: {viec}\n"
            f"Loi: {loi}\n"
            f"He dieu hanh: {platform.platform()}\n"
            f"Python: {sys.version}\n"
            f"GPU: {gpu}\n"
            f"Cau hinh phat: {doc_cau_hinh_phat()}\n"
            f"Pool bien tau: {pool}\n"
            f"State chong lap: {state}\n"
            f"O dia trong (o chua app): {o_trong}\n"
            f"Duong dan app: {GOC_APP}\n\n"
            f"--- Traceback ---\n{tb_text or '(khong co)'}\n")
        with open(duong, "w", encoding="utf-8") as f:
            f.write(noi_dung)
        return duong
    except Exception:
        traceback.print_exc()
        return None


def danh_sach_file_loi():
    try:
        return sorted(f for f in os.listdir(THU_MUC_TEST_BUG)
                      if f.lower().startswith("loi-")
                      and f.lower().endswith(".txt"))
    except Exception:
        return []


def chay_viec(ten_viec, ham):
    """Chay 1 viec nen; tra False neu dang co viec khac chay."""
    with KHOA:
        if TRANG_THAI["dang_chay"]:
            return False
        TIEN_TRINH["dung_theo_yeu_cau"] = False
        TRANG_THAI.update({"dang_chay": True, "viec": ten_viec,
                           "log": [], "xong": None})
        # Viec moi: bo muc tien trinh da xong cua viec truoc, giu muc
        # dang chay song song (vd nap model o nen).
        TRANG_THAI["tien_trinh"] = [
            m for m in TRANG_THAI["tien_trinh"]
            if m["trang_thai"] == "dang-chay"]
    ma_chinh = tao_tien_trinh(ten_viec)

    def _chay():
        try:
            ket_qua = ham()
            ket_thuc_tien_trinh(ma_chinh, ok=True)
            with KHOA:
                TRANG_THAI["xong"] = {"ok": True, "ket_qua": ket_qua}
        except _DungViec as e:
            ket_thuc_tien_trinh(ma_chinh, ok=False)
            ghi_log(f"Da dung viec theo yeu cau: {e}")
            with KHOA:
                TRANG_THAI["xong"] = {"ok": False, "loi": str(e),
                                      "da_dung": True}
        except Exception as e:
            ket_thuc_tien_trinh(ma_chinh, ok=False)
            tb = traceback.format_exc()
            traceback.print_exc()
            ghi_log(f"LOI: {e}")
            duong_loi = ghi_loi_test_bug(ten_viec, e, tb)
            if duong_loi:
                ghi_log("Da ghi chi tiet loi vao thu muc 'test bug': "
                        + os.path.basename(duong_loi)
                        + " (gui goi test bug o cuoi trang cho Muse).")
            with KHOA:
                TRANG_THAI["xong"] = {"ok": False, "loi": str(e)}
        finally:
            with KHOA:
                TRANG_THAI["dang_chay"] = False

    threading.Thread(target=_chay, daemon=True).start()
    return True


def nap_model(nap_truoc=False):
    """Nap OmniVoice 1 lan trong tien trinh server, cache lai.

    v1.5.4: server nap truoc o luong nen ngay khi mo app; viec
    tao/doc bam trong luc dang nap se cho dung lan nap do (khoa
    KHOA_NAP_MODEL) thay vi nap lan hai. Nap loi thi MODEL de trong,
    lan bam tao/doc sau se thu nap lai va bao loi ro nhu cu."""
    if MODEL["model"] is not None:
        if not nap_truoc:
            ghi_log("Model OmniVoice da san sang - khong nap lai.")
        return MODEL["model"]
    with KHOA_NAP_MODEL:
        if MODEL["model"] is not None:
            if not nap_truoc:
                ghi_log("Model OmniVoice da san sang - khong nap lai.")
            return MODEL["model"]
        if nap_truoc:
            ghi_log("Dang nap truoc model OmniVoice o luong nen "
                    "(thuong 1-2 phut tren GPU 6GB, giao dien dung "
                    "duoc ngay, lan tao/doc dau tien se khong phai "
                    "cho nap)...")
        else:
            ghi_log("Dang nap model OmniVoice (chi nap 1 lan, cac "
                    "lan tao/doc sau khong nap lai)...")
        ma_tt = tao_tien_trinh("Nạp model OmniVoice")
        try:
            ket_qua_nap = _nap_model_that()
            ket_thuc_tien_trinh(ma_tt, ok=True)
            return ket_qua_nap
        except Exception as e:
            ket_thuc_tien_trinh(ma_tt, ok=False)
            # Het VRAM co the do Whisper large-v3 dang cache tren GPU
            # 6GB: giai phong Whisper roi thu nap lai 1 lan.
            if "out of memory" in str(e).lower() \
                    and chep_mod.giai_phong_whisper():
                ghi_log("GPU het VRAM khi nap OmniVoice - da giai "
                        "phong Whisper dang cache, thu nap lai...")
                try:
                    import torch
                    torch.cuda.empty_cache()
                except Exception:
                    pass
                ket_qua_nap = _nap_model_that()
                ket_thuc_tien_trinh(ma_tt, ok=True)
                return ket_qua_nap
            raise


def _nap_model_that():
    import torch
    from omnivoice import OmniVoice
    co_gpu = torch.cuda.is_available()
    MODEL["thiet_bi"] = "GPU CUDA" if co_gpu else "CPU (se rat cham)"
    MODEL["da_nhuong_vram"] = False
    ghi_log(f"Thiet bi: {MODEL['thiet_bi']}")
    MODEL["model"] = OmniVoice.from_pretrained(
        "k2-fsa/OmniVoice",
        device_map="cuda:0" if co_gpu else "cpu",
        dtype=torch.float16 if co_gpu else torch.float32)
    ghi_log("Model OmniVoice da san sang - cac lan tao/doc sau "
            "khong nap lai.")
    return MODEL["model"]


def _giai_phong_omnivoice_truoc_whisper():
    """Tren GPU 6GB (GTX 1660 / RTX 2060 / GTX 1060), OmniVoice chiem
    ~3.5-4.5GB VRAM nen nap them Whisper large-v3 de bi spill sang RAM
    (chay cham gap 10 lan) hoac OOM. Nhuong VRAM truoc khi Whisper chay."""
    with KHOA_NAP_MODEL:
        if MODEL["model"] is None:
            return False
        MODEL["model"] = None
        MODEL["da_nhuong_vram"] = True
    gc.collect()
    try:
        import torch
        if torch.cuda.is_available():
            torch.cuda.empty_cache()
    except Exception:
        pass
    ghi_log("Tam nha OmniVoice de nhuong VRAM cho Whisper (se tu nap lai "
            "khi tao/doc giong).")
    return True


def nap_truoc_model():
    """Nap truoc OmniVoice o luong nen khi mo app (v1.5.4).

    Loi nap truoc (thieu mang/model) chi ghi log + test bug, app van
    mo binh thuong; lan bam tao/doc sau se thu nap lai."""
    try:
        nap_model(nap_truoc=True)
    except Exception as e:
        tb = traceback.format_exc()
        traceback.print_exc()
        ghi_log(f"Nap truoc model OmniVoice loi ({e}). App van dung "
                "duoc; bam tao/doc se thu nap lai. Kiem tra mang "
                "(lan dau can tai model) roi thu lai.")
        duong_loi = ghi_loi_test_bug("nap truoc model OmniVoice", e, tb)
        if duong_loi:
            ghi_log("Da ghi chi tiet loi vao thu muc 'test bug': "
                    + os.path.basename(duong_loi)
                    + " (gui goi test bug o cuoi trang cho Muse).")


def ten_an_toan(ten):
    ten = os.path.basename(unquote(str(ten or "file")))
    ten = re.sub(r"[^\w.\- ]", "_", ten, flags=re.UNICODE).strip(" .")
    if not ten or ten in (".", ".."):
        return "file"
    if ten.startswith("."):
        ten = "file" + ten
    return ten


# ---------------- cac viec chinh ----------------
def _giai_phong_whisper_sau_viec():
    """Nha Whisper sau viec chep loi/cham diem: GPU 6GB, OmniVoice +
    Whisper large-v3 cung nap chi con ~300MB VRAM trong (do that
    RTX 2060 12/12/2026) - doc khop moc sau do de OOM. Nap lai
    Whisper chi ~7 giay, doi lay an toan VRAM."""
    try:
        if chep_mod.giai_phong_whisper():
            ghi_log("Da giai phong Whisper khoi GPU de nhuong VRAM "
                    "cho OmniVoice (nap lai khi can chi vai giay).")
    except Exception:
        pass


def _kiem_tra_dung(viec="viec dang chay"):
    if TIEN_TRINH.get("dung_theo_yeu_cau"):
        raise _DungViec(f"Da dung {viec} theo yeu cau.")


def _chuan_hoa_num_step(num_step):
    try:
        v = int(num_step)
    except (TypeError, ValueError) as err:
        raise ValueError(
            f"num_step khong hop le: {num_step!r} (chon 16, 24 hoac 32)."
        ) from err
    if not 8 <= v <= 64:
        raise ValueError(f"num_step phai trong khoang 8-64 (nhan {v}).")
    return v


def _viec_chep_loi_that(duong_file, model_asr):
    dat_video_goc_moi(duong_file)
    _giai_phong_omnivoice_truoc_whisper()
    audio = chep_mod.doc_audio_16k(duong_file)
    tong = len(audio) / 16000.0
    ghi_log(f"File: {os.path.basename(duong_file)} ({tong:.1f} giay). "
            f"Dang chep loi bang Whisper {model_asr}...")
    if len(audio) == 0:
        raise ValueError("File khong co tieng (audio rong) - kiem tra lai "
                         "file goc co luong tieng khong.")
    ma_tt = tao_tien_trinh("Chép lời theo đoạn", tong=tong, don_vi="giây")
    def _tien_do_chep(giay):
        cap_nhat_tien_trinh(ma_tt, da_xong=min(giay, tong))
        _kiem_tra_dung("chep loi")
    try:
        doan_asr, info = chep_mod.chep_loi(
            audio, model_asr, ghi_log=ghi_log,
            tien_do=_tien_do_chep)
    except Exception:
        ket_thuc_tien_trinh(ma_tt, ok=False)
        raise
    cum = chep_mod.chia_cum(doan_asr)
    if not cum:
        ket_thuc_tien_trinh(ma_tt, ok=False)
        raise ValueError("Khong nghe thay loi thoai nao trong file - "
                         "kiem tra file co tieng noi ro khong, hoac thu "
                         "model chep loi lon hon.")
    ket_thuc_tien_trinh(ma_tt, ok=True)
    with KHOA:
        DU_LIEU.update({"file_goc": duong_file,
                        "file_sig": _chu_ky_file(duong_file),
                        "tong_thoi_luong": round(tong, 3), "cum": cum})
    luu_du_lieu()
    if _co_luong_video(duong_file):
        try:
            os.makedirs(THU_MUC_DU_LIEU, exist_ok=True)
            shutil.copyfile(duong_file,
                            os.path.join(THU_MUC_DU_LIEU, "video-cam.mp4"))
            ghi_log("Da copy video goc thanh du-lieu/video-cam.mp4 "
                    "(script OBS tron tieng vao file nay khi live).")
        except Exception as e:
            ghi_log(f"Khong copy duoc video-cam.mp4 ({e}) - copy tay "
                    "video goc vao du-lieu/video-cam.mp4 truoc khi live.")
    ghi_log(f"Xong: {len(cum)} doan. Doc lai va sua text o bang ben duoi "
            "truoc khi doc (ten san pham, so tien ASR hay nghe sai). "
            "Bang doan da duoc luu, tat/mo lai giao dien khong mat.")
    return {"tong_thoi_luong": round(tong, 3), "cum": cum}


def _viec_chep_loi_mau_that(ten_file, model_asr):
    _giai_phong_omnivoice_truoc_whisper()
    duong_file = os.path.join(LAM_VIEC, ten_an_toan(ten_file))
    audio = chep_mod.doc_audio_16k(duong_file)
    ghi_log(f"Dang chep loi file mau clone bang Whisper {model_asr}...")
    tong_mau = len(audio) / 16000.0
    ma_tt = tao_tien_trinh("Chép lời mẫu clone theo đoạn",
                           tong=tong_mau, don_vi="giây")
    def _tien_do_mau(giay):
        cap_nhat_tien_trinh(ma_tt, da_xong=min(giay, tong_mau))
        _kiem_tra_dung("chep loi mau")
    try:
        doan_asr, info = chep_mod.chep_loi(
            audio, model_asr, ghi_log=ghi_log,
            tien_do=_tien_do_mau)
    except Exception:
        ket_thuc_tien_trinh(ma_tt, ok=False)
        raise
    text = " ".join(d["text"].strip() for d in doan_asr if d["text"].strip())
    if not text:
        ket_thuc_tien_trinh(ma_tt, ok=False)
        raise ValueError("Khong nghe thay loi thoai nao trong file mau - "
                         "kiem tra file mau co tieng noi ro khong.")
    ket_thuc_tien_trinh(ma_tt, ok=True)
    ghi_log(f"Loi mau nghe duoc: {text}")
    ghi_log("Kiem tra lai o o loi thoai, sua cho dung tung chu roi moi doc.")
    return {"text": text}


def viec_chep_loi(duong_file, model_asr):
    try:
        return _viec_chep_loi_that(duong_file, model_asr)
    finally:
        _giai_phong_whisper_sau_viec()


def viec_chep_loi_mau(ten_file, model_asr):
    try:
        return _viec_chep_loi_mau_that(ten_file, model_asr)
    finally:
        _giai_phong_whisper_sau_viec()


INSTRUCT_GIOI_TINH = {"nu": "female, young adult",
                      "nam": "male, young adult", "ca-hai": None}


def _chuan_hoa_chu(text):
    text = (text or "").lower()
    text = re.sub(r"[^\w\s]", " ", text, flags=re.UNICODE)
    return re.sub(r"\s+", " ", text).strip()


def _do_ro_chu(text_nghe):
    """Do ro chu 0-1: Whisper nghe lai cau mau giong bao nhieu so voi
    cau mau goc (ti le giong nhau tren chu da chuan hoa)."""
    return difflib.SequenceMatcher(
        None, _chuan_hoa_chu(CAU_MAU), _chuan_hoa_chu(text_nghe)).ratio()


def _diem_audio(mang):
    """Diem audio co ban 0-3: tru diem vo tieng (clip), qua nho,
    khoang lang bat thuong. Tra ve (diem, chi_tiet)."""
    import numpy as np
    x = np.asarray(mang, dtype=np.float64).ravel()
    if x.size == 0:
        return 0.0, {"loi": "audio rong"}
    peak = float(np.max(np.abs(x)))
    clip = float(np.mean(np.abs(x) >= 0.999))
    rms = float(np.sqrt(np.mean(x ** 2)))
    lang = float(np.mean(np.abs(x) < 0.01))
    diem = 3.0
    if clip > 0.01:
        diem -= 3.0
    elif clip > 0.001:
        diem -= 1.5
    if peak < 0.1:
        diem -= 1.0
    if rms < 0.02:
        diem -= 1.0
    if lang > 0.7:
        diem -= 2.0
    elif lang > 0.4:
        diem -= 1.0
    return max(0.0, diem), {"peak": round(peak, 3),
                            "vo_tieng_%": round(clip * 100, 2),
                            "rms": round(rms, 4),
                            "lang_%": round(lang * 100, 1)}


def _cham_diem_giong_mau(ds_ten):
    """Cham diem tu dong 0-10 tung giong mau vua tao: do ro chu
    (Whisper large-v3 nghe lai cau mau — lau nhat, chinh xac nhat,
    toi da 7 diem) + audio co ban
    (toi da 3 diem). Luu sidecar <ten>.json canh file wav. Day la
    danh gia tu dong do ro chu - Dat nghe va xoa giong khong ung la
    quyet dinh cuoi. Whisper loi thi cham theo audio + ghi ro."""
    _giai_phong_omnivoice_truoc_whisper()
    model_asr = None
    loi_asr = None
    try:
        # Dung chung cache Whisper voi khau chep loi (v1.5.4): da nap
        # large-v3 luc chep loi thi cham diem khong nap lai.
        model_asr = chep_mod.nap_whisper("large-v3", ghi_log=ghi_log)
    except Exception as e:
        loi_asr = str(e)
    ma_tt = tao_tien_trinh("Chấm điểm giọng mẫu", tong=len(ds_ten), don_vi="giọng")
    try:
        try:
            return _cham_diem_giong_mau_that(ds_ten, model_asr,
                                             loi_asr, ma_tt)
        finally:
            _giai_phong_whisper_sau_viec()
    except Exception:
        ket_thuc_tien_trinh(ma_tt, ok=False)
        raise


def _cham_diem_giong_mau_that(ds_ten, model_asr, loi_asr, ma_tt):
    import soundfile as sf
    ket_qua = {}
    for _i_cham, ten in enumerate(ds_ten, 1):
        duong = os.path.join(THU_MUC_GIONG, ten)
        try:
            mang, _sr = sf.read(duong)
        except Exception:
            mang = []
        diem_audio, chi_tiet = _diem_audio(mang)
        ro_chu = None
        text_nghe = ""
        if model_asr is not None:
            try:
                segments, _info = model_asr.transcribe(
                    duong, language="vi", vad_filter=True)
                text_nghe = " ".join(seg.text.strip()
                                     for seg in segments).strip()
                ro_chu = _do_ro_chu(text_nghe)
            except Exception as e:
                loi_asr = str(e)
        if ro_chu is None:
            diem = round(diem_audio / 3.0 * 10.0, 1)
            chi_tiet["ghi_chu"] = ("khong cham duoc do ro chu "
                                   f"({loi_asr}), diem theo audio")
        else:
            diem = round(min(10.0, ro_chu * 7.0 + diem_audio), 1)
            chi_tiet["do_ro_chu"] = round(ro_chu, 3)
            chi_tiet["nghe_lai"] = text_nghe
        chi_tiet["diem_audio"] = round(diem_audio, 2)
        ban_ghi = {"diem": diem, "chi_tiet": chi_tiet,
                   "ngay_cham": time.strftime("%Y-%m-%d %H:%M:%S")}
        try:
            _ghi_json_atomic(duong + ".json", ban_ghi)
        except Exception:
            pass
        ket_qua[ten] = diem
        ghi_log(f"Diem tu dong {ten}: {diem}/10 "
                f"(ro chu {chi_tiet.get('do_ro_chu', '?')}, "
                f"audio {chi_tiet['diem_audio']}/3)")
        cap_nhat_tien_trinh(ma_tt, da_xong=_i_cham)
    ket_thuc_tien_trinh(ma_tt, ok=True)
    return ket_qua


def danh_sach_giong_mau():
    """Giong mau OmniVoice kem diem tu dong, hay nhat len dau."""
    os.makedirs(THU_MUC_GIONG, exist_ok=True)
    ds = []
    for ten in os.listdir(THU_MUC_GIONG):
        if not ten.lower().endswith(".wav"):
            continue
        diem = None
        try:
            with open(os.path.join(THU_MUC_GIONG, ten + ".json"),
                      encoding="utf-8") as f:
                diem = json.load(f).get("diem")
        except Exception:
            pass
        ds.append({"ten": ten, "diem": diem})
    ds.sort(key=lambda g: (-(g["diem"] if g["diem"] is not None else -1),
                           g["ten"]))
    return ds


def xoa_giong_mau(ten):
    """Xoa 1 giong mau khong on (wav + txt + diem). Giong con lai
    dung het cho doc + nhan ban."""
    ten = ten_an_toan(ten)
    if not ten.lower().endswith(".wav"):
        raise ValueError("Ten giong mau khong hop le.")
    da_xoa = False
    for hau_to in ("", ".txt", ".json"):
        duong = os.path.join(THU_MUC_GIONG, ten + hau_to)
        if os.path.isfile(duong):
            os.remove(duong)
            da_xoa = True
    if not da_xoa:
        raise ValueError(f"Khong thay giong mau {ten}")
    ghi_log(f"Da xoa giong mau {ten} (giong con lai dung het).")
    return {"giong": danh_sach_giong_mau()}


def viec_tao_giong(so_luong, gioi_tinh="nu"):
    try:
        so_luong = max(1, min(50, int(so_luong)))
    except (TypeError, ValueError) as err:
        raise ValueError(f"So giong khong hop le: {so_luong!r} (1-50).") from err
    if gioi_tinh not in INSTRUCT_GIOI_TINH:
        raise ValueError(f"Gioi tinh khong hop le: {gioi_tinh} "
                         "(nu / nam / ca-hai)")
    nap_model()
    os.makedirs(THU_MUC_GIONG, exist_ok=True)
    co_san = [f for f in os.listdir(THU_MUC_GIONG) if f.endswith(".wav")]
    # Danh so theo so lon nhat da co + 1 (dem so file se trung ten khi
    # Dat xoa 1 giong o giua, ghi de giong cu).
    cac_so = [int(m.group(1)) for f in co_san
              for m in [re.match(r"giong-(\d+)\.wav$", f)] if m]
    bat_dau = (max(cac_so) + 1) if cac_so else 1
    instruct = INSTRUCT_GIOI_TINH[gioi_tinh]
    ma_tt = tao_tien_trinh("Tạo giọng OmniVoice", tong=so_luong, don_vi="giọng")
    try:
        return _tao_giong_that(so_luong, instruct, bat_dau, ma_tt)
    except Exception:
        ket_thuc_tien_trinh(ma_tt, ok=False)
        raise


def _tao_giong_that(so_luong, instruct, bat_dau, ma_tt):
    import soundfile as sf
    moi = []
    for i in range(so_luong):
        _kiem_tra_dung("tao giong")
        kwargs = {"instruct": instruct} if instruct else {}
        audio = nap_model().generate(text=CAU_MAU, language="vi",
                               num_step=32, **kwargs)
        mang = audio[0] if isinstance(audio, (list, tuple)) else audio
        ten = f"giong-{bat_dau + i:02d}.wav"
        sf.write(os.path.join(THU_MUC_GIONG, ten), mang, 24000)
        with open(os.path.join(THU_MUC_GIONG, ten + ".txt"), "w",
                  encoding="utf-8") as f:
            f.write(CAU_MAU)
        moi.append(ten)
        ghi_log(f"Da tao {ten} ({i + 1}/{so_luong})")
        cap_nhat_tien_trinh(ma_tt, da_xong=i + 1)
    ket_thuc_tien_trinh(ma_tt, ok=True)
    ghi_log("Dang cham diem tu dong tung giong (Whisper large-v3 "
            "nghe lai cau "
            "mau + kiem tra audio)...")
    diem = _cham_diem_giong_mau(moi)
    ghi_log("Nghe thu, xoa giong khong on; giong con lai dung het cho "
            "doc + nhan ban (mac dinh tick tat ca, hay nhat len dau).")
    return {"giong_moi": moi, "diem": diem,
            "giong": danh_sach_giong_mau()}


def _co_luong_video(duong_file):
    """True neu file goc co luong hinh (ffprobe); khong chac thi cu thu."""
    try:
        ket = subprocess.run(
            ["ffprobe", "-v", "error", "-select_streams", "v:0",
             "-show_entries", "stream=codec_type", "-of", "csv=p=0",
             duong_file],
            capture_output=True, text=True, timeout=30, **_kw_khong_cua_so())
        return bool(ket.stdout.strip())
    except Exception:
        return True


def ghep_video(file_goc, duong_audio):
    """Mux audio-khop.wav vao video goc -> du-lieu/video-goc/video-khop.mp4.

    Giu nguyen hinh goc (-c:v copy, khong ren lai), chi thay tieng.
    File goc chi co tieng (khong hinh) hoac mux loi thi tra None,
    ket qua audio-khop.wav van dung duoc nhu cu.
    """
    if not file_goc or not os.path.isfile(file_goc):
        return None
    if not _co_luong_video(file_goc):
        ghi_log("File goc khong co hinh - chi xuat audio-khop.wav.")
        return None
    duong_ra = os.path.join(LAM_VIEC, "video-khop.mp4")
    try:
        subprocess.run(
            ["ffmpeg", "-y", "-v", "error", "-i", file_goc,
             "-i", duong_audio, "-map", "0:v:0", "-map", "1:a:0",
             "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
             "-movflags", "+faststart", duong_ra],
            check=True, capture_output=True, text=True, timeout=600,
            **_kw_khong_cua_so())
    except Exception as e:
        ghi_log(f"Khong mux duoc video ({e}) - dung audio-khop.wav "
                "mux tay nhu cu.")
        return None
    ghi_log("Da ghep tieng vao video goc: video-khop.mp4 "
            "(hinh giu nguyen, chi thay tieng).")
    return "video-khop.mp4"


def _doc_va_ghep(ref_wav, ref_text, giu_nen, ten_nen="omnivoice",
                 diem=None, snapshot=None, num_step=32):
    num_step = _chuan_hoa_num_step(num_step)
    if snapshot is not None:
        cum, tong, file_goc = snapshot
        cum = [dict(d) for d in cum]
    else:
        with KHOA:
            cum = [dict(d) for d in DU_LIEU["cum"]]
            tong = DU_LIEU["tong_thoi_luong"]
            file_goc = DU_LIEU["file_goc"]
    if not cum:
        raise ValueError("Chua co doan nao - chep loi truoc da.")
    if not _cum_hop_le(cum):
        raise ValueError("Bang doan khong hop le (moc ket thuc phai lon "
                         "hon moc bat dau >= 0, text phai la chu).")
    thu_muc_tts = os.path.join(LAM_VIEC, "doan-tts")
    os.makedirs(thu_muc_tts, exist_ok=True)
    for entry in os.scandir(thu_muc_tts):
        if entry.is_file() and entry.name.lower().endswith(".wav"):
            try:
                os.remove(entry.path)
            except OSError:
                pass
    ma_tt = tao_tien_trinh("Đọc theo đoạn", tong=len(cum), don_vi="đoạn")
    try:
        return _doc_va_ghep_that(ref_wav, ref_text, giu_nen, ten_nen,
                                 diem, cum, tong, file_goc, thu_muc_tts,
                                 ma_tt, num_step=num_step)
    except Exception:
        ket_thuc_tien_trinh(ma_tt, ok=False)
        raise


def _doc_va_ghep_that(ref_wav, ref_text, giu_nen, ten_nen, diem, cum,
                      tong, file_goc, thu_muc_tts, ma_tt, num_step=32):
    import soundfile as sf
    model = nap_model()
    for i, d in enumerate(cum, 1):
        _kiem_tra_dung("doc giong OmniVoice")
        muc_tieu = round(d["end"] - d["start"], 3)
        text = doc_mod.chuan_hoa_text(d["text"])
        audio = model.generate(
            text=text, language="vi", duration=muc_tieu, num_step=num_step,
            postprocess_output=False, pad_duration=0.0, fade_duration=0.02,
            ref_audio=ref_wav, ref_text=ref_text)
        mang = audio[0] if isinstance(audio, (list, tuple)) else audio
        sf.write(os.path.join(thu_muc_tts, f"doan-{i:03d}.wav"), mang, 24000)
        lech = len(mang) / 24000.0 - muc_tieu
        ghi_log(f"[{i}/{len(cum)}] muc tieu {muc_tieu:.2f}s "
                f"(lech {lech:+.2f}s) | {text[:50]}")
        cap_nhat_tien_trinh(ma_tt, da_xong=i)
    ket_thuc_tien_trinh(ma_tt, ok=True)
    ma_ghep = tao_tien_trinh("Ghép audio + video khớp mốc")
    try:
        return _ghep_va_luu_giong_nen(cum, tong, thu_muc_tts, giu_nen,
                                      file_goc, ten_nen, diem, ma_ghep)
    except Exception:
        ket_thuc_tien_trinh(ma_ghep, ok=False)
        raise


def _ghep_va_luu_giong_nen(cum, tong, thu_muc_tts, giu_nen, file_goc,
                           ten_nen, diem, ma_ghep):
    nen = file_goc if (giu_nen and file_goc) else None
    audio_ghep, bao_cao = ghep_mod.ghep(cum, tong, thu_muc_tts, nen_goc=nen)
    duong_ra = os.path.join(LAM_VIEC, "audio-khop.wav")
    ghep_mod.ghi_wav(duong_ra, audio_ghep)
    lech_lon = max((abs(b["lech"]) for b in bao_cao if "lech" in b),
                   default=0.0)
    ghi_log(f"Xong: audio-khop.wav ({len(audio_ghep) / 24000:.2f}s, "
            f"goc {tong:.2f}s, lech lon nhat {lech_lon:.2f}s).")
    ten_video = ghep_video(file_goc, duong_ra)
    ten_giong_nen = None
    try:
        os.makedirs(THU_MUC_GIONG_NEN, exist_ok=True)
        ten_giong_nen = ten_an_toan(ten_nen) + ".wav"
        if os.path.exists(os.path.join(THU_MUC_GIONG_NEN, ten_giong_nen)):
            goc_ten = os.path.splitext(ten_giong_nen)[0]
            dem = 2
            while os.path.exists(os.path.join(
                    THU_MUC_GIONG_NEN, f"{goc_ten}-{dem}.wav")):
                dem += 1
            ten_giong_nen = f"{goc_ten}-{dem}.wav"
            ghi_log(f"Ten giong nen da co, luu thanh {ten_giong_nen} "
                    "de khong ghi de giong cu (pool bien tau cu giu nguyen).")
        shutil.copyfile(duong_ra,
                        os.path.join(THU_MUC_GIONG_NEN, ten_giong_nen))
        # v1.2: giong OmniVoice tu gan nhan nguon de script OBS nhan ra
        # ma phat nguyen ban (khong tron doan).
        ghi_nhan_giong(ten_giong_nen, "omnivoice",
                       "OmniVoice tao/clone trong app", diem=diem)
        ghi_log(f"Da luu giong nen du-lieu/giong/{ten_giong_nen} "
                "(nhan engine=omnivoice) - qua tab Nhan ban de nhan "
                "81 ban DSP.")
    except Exception as e:
        ghi_log(f"Khong luu duoc giong nen ({e}).")
    ket_thuc_tien_trinh(ma_ghep, ok=True)
    return {"file_ra": "audio-khop.wav", "file_video": ten_video,
            "giong_nen": ten_giong_nen, "bao_cao": bao_cao}


def viec_doc_giong_co_san(ten_giong, giu_nen, snapshot=None, num_step=32):
    num_step = _chuan_hoa_num_step(num_step)
    ref_wav = os.path.join(THU_MUC_GIONG, ten_an_toan(ten_giong))
    if not os.path.exists(ref_wav):
        raise ValueError(f"Khong thay giong {ten_giong}")
    ref_text = CAU_MAU
    duong_txt = ref_wav + ".txt"
    if os.path.exists(duong_txt):
        with open(duong_txt, encoding="utf-8") as f:
            ref_text = f.read().strip() or CAU_MAU
    diem = None
    try:
        with open(ref_wav + ".json", encoding="utf-8") as f:
            diem = json.load(f).get("diem")
    except Exception:
        pass
    ghi_log(f"Doc bang giong {ten_giong} (num_step={num_step})"
            + (f" (diem tu dong {diem}/10)" if diem is not None else "")
            + " (khoa 1 giong cho moi doan)")
    return _doc_va_ghep(ref_wav, ref_text, giu_nen,
                        ten_nen=os.path.splitext(ten_giong)[0] + "-omnivoice",
                        diem=diem, snapshot=snapshot, num_step=num_step)


def viec_doc_nhieu_giong(ds_ten, giu_nen, num_step=32):
    """Doc bang TAT CA giong mau con lai (da tick): moi giong thanh 1
    giong nen gan nhan omnivoice kem diem, vao pool phat. Giong loi
    ghi log + tiep tuc giong sau; loi het thi nem loi ghi test bug."""
    num_step = _chuan_hoa_num_step(num_step)
    if not ds_ten:
        raise ValueError("Chua tick giong mau nao de doc.")
    if not isinstance(ds_ten, list) or not all(
            isinstance(t, str) for t in ds_ten):
        raise ValueError("Danh sach giong khong hop le.")
    with KHOA:
        snapshot = ([dict(d) for d in DU_LIEU["cum"]],
                    DU_LIEU["tong_thoi_luong"], DU_LIEU["file_goc"])
    ket_qua, loi = [], []
    ma_tt = tao_tien_trinh(f"Đọc nhiều giọng (step {num_step})",
                           tong=len(ds_ten), don_vi="giọng")
    for i, ten in enumerate(ds_ten, 1):
        _kiem_tra_dung("doc nhieu giong")
        ghi_log(f"=== Doc giong {i}/{len(ds_ten)}: {ten} (num_step={num_step}) ===")
        try:
            ket_qua.append(viec_doc_giong_co_san(
                ten, giu_nen, snapshot=snapshot, num_step=num_step))
        except _DungViec:
            ket_thuc_tien_trinh(ma_tt, ok=False)
            raise
        except Exception as e:
            traceback.print_exc()
            ghi_log(f"LOI doc giong {ten}: {e}")
            loi.append(f"{ten}: {e}")
        cap_nhat_tien_trinh(ma_tt, da_xong=len(ket_qua))
    ket_thuc_tien_trinh(ma_tt, ok=not loi)
    if not ket_qua:
        raise RuntimeError("Doc that bai tat ca giong: " + "; ".join(loi))
    ghi_log(f"Doc xong {len(ket_qua)}/{len(ds_ten)} giong - qua tab "
            "Nhan ban nhan 81 ban moi giong (nut nhan tat ca).")
    return {"da_doc": ket_qua, "loi": loi}


def viec_doc_clone(ten_file_mau, loi_mau, giu_nen, num_step=32):
    num_step = _chuan_hoa_num_step(num_step)
    goc_mau = os.path.join(LAM_VIEC, ten_an_toan(ten_file_mau))
    if not os.path.exists(goc_mau):
        raise ValueError(f"Khong thay file mau {ten_file_mau}")
    if not isinstance(loi_mau, str) or not loi_mau.strip():
        raise ValueError("Can go loi thoai cua file mau giong de clone.")
    # chuan hoa mau ve wav 24k mono cho chac
    ref_wav = os.path.join(LAM_VIEC, "giong-clone.wav")
    ket = subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", goc_mau,
                          "-vn", "-ar", "24000", "-ac", "1", ref_wav],
                         capture_output=True, text=True, timeout=300,
                         **_kw_khong_cua_so())
    if ket.returncode != 0:
        raise RuntimeError("ffmpeg chuan hoa mau clone loi: "
                           + (ket.stderr or "").strip()[-500:])
    ghi_log(f"Clone giong tu {ten_file_mau} (num_step={num_step}, khoa 1 giong cho moi doan)")
    return _doc_va_ghep(ref_wav, loi_mau.strip(), giu_nen,
                        ten_nen="clone-omnivoice", num_step=num_step)




# ---------------- OpenVoice ren mau (v1.4) ----------------
# Cai dat tai dung logic panel cu: clone myshell-ai/OpenVoice vao
# C:\openvoice, pip --no-deps -e + goi nho, tai checkpoint V2 tu
# Hugging Face. Ren chay tien trinh con app/ren-openvoice.py (worker
# v1.3.18) de loi OpenVoice khong sap server; loi ghi test bug.
_PYTHON_OV = {"cmd": None}


def _python_openvoice():
    """Python chay OpenVoice: uu tien Python 3.10 (moi truong panel cu
    da cai torch CUDA san tren may Dat), khong co thi dung Python cua
    app. Tra ve list lenh, vd ["py", "-3.10"] hoac [sys.executable]."""
    if _PYTHON_OV["cmd"] is not None:
        return _PYTHON_OV["cmd"]
    cmd = [sys.executable]
    ghi_de = os.environ.get("APP_HOP_NHAT_PYTHON_OV")
    if ghi_de:
        cmd = ghi_de.split()
    elif os.name == "nt":
        try:
            kq = subprocess.run(["py", "-3.10", "--version"],
                                capture_output=True, text=True, timeout=30,
                                **_kw_khong_cua_so())
            if kq.returncode == 0:
                cmd = ["py", "-3.10"]
        except Exception:
            pass
    _PYTHON_OV["cmd"] = cmd
    return cmd


def trang_thai_openvoice():
    """Da cai OpenVoice chua (repo + checkpoint du) + danh sach mau +
    ban da ren cho nghe chon. Khong nem loi khi chua cai."""
    api = os.path.join(OPENVOICE_DIR, "openvoice", "api.py")
    ckpt_dir = os.path.join(OPENVOICE_DIR, "checkpoints_v2", "converter")
    cfg = os.path.join(ckpt_dir, "config.json")
    ckpt = os.path.join(ckpt_dir, "checkpoint.pth")
    try:
        mb = os.path.getsize(ckpt) / 1048576.0 if os.path.exists(ckpt) else 0
    except Exception:
        mb = 0
    try:
        cfg_ok = os.path.isfile(cfg) and os.path.getsize(cfg) > 0
    except OSError:
        cfg_ok = False
    da_cai = os.path.isfile(api) and cfg_ok and mb > 100
    mau = []
    for nguon, thu_muc in (("app", THU_MUC_MAU_OV),
                           ("panel-cu", THU_MUC_MAU_CU)):
        try:
            for ten in sorted(os.listdir(thu_muc)):
                duong = os.path.join(thu_muc, ten)
                if os.path.isfile(duong) and \
                        ten.lower().endswith(DUOI_MAU_OV) and \
                        ".tam." not in ten.lower():
                    mau.append({"ten": ten, "nguon": nguon,
                                "thoi_luong_giay": round(
                                    _thoi_luong_wav(duong) or 0.0, 1)})
        except Exception:
            continue
    da_ren = []
    try:
        for ten in sorted(os.listdir(THU_MUC_REN_OV)):
            duong = os.path.join(THU_MUC_REN_OV, ten)
            if os.path.isfile(duong) and ten.lower().endswith(".wav") \
                    and ".tam." not in ten.lower():
                da_ren.append({"ten": ten,
                               "thoi_luong_giay": round(
                                   _thoi_luong_wav(duong) or 0.0, 1)})
    except Exception:
        pass
    return {"da_cai": da_cai, "thu_muc": OPENVOICE_DIR,
            "co_repo": os.path.isfile(api), "checkpoint_mb": round(mb, 1),
            "python": " ".join(_python_openvoice()),
            "mau": mau, "da_ren": da_ren}


def _chay_lenh_stream(cmd, mo_ta, on_dong=None):
    """Chay lenh dai, ghi tung dong output vao nhat ky giao dien, dang
    ky tien trinh de nut Dung dung duoc. Loi -> RuntimeError kem duoi
    output (chay_viec ghi test bug)."""
    ghi_log(f"{mo_ta}: {' '.join(str(c) for c in cmd)}")
    try:
        proc = subprocess.Popen(
            cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            text=True, encoding="utf-8", errors="replace",
            **_kw_khong_cua_so())
    except FileNotFoundError as e:
        raise RuntimeError(f"Khong chay duoc lenh ({e}): {cmd[0]}") from e
    TIEN_TRINH["proc"] = proc
    duoi = []
    try:
        for dong in proc.stdout:
            dong = dong.rstrip()
            if dong:
                ghi_log(dong)
                if on_dong is not None:
                    try:
                        on_dong(dong)
                    except Exception:
                        pass
                duoi.append(dong)
                duoi = duoi[-30:]
        proc.wait()
    finally:
        TIEN_TRINH["proc"] = None
        if proc.stdout:
            proc.stdout.close()
    if proc.returncode != 0:
        if TIEN_TRINH.get("dung_theo_yeu_cau"):
            raise _DungViec(f"{mo_ta} da dung theo yeu cau "
                            f"(ma {proc.returncode}).")
        raise RuntimeError(
            f"{mo_ta} that bai (ma {proc.returncode}). "
            "30 dong cuoi:\n" + "\n".join(duoi))
    return proc.returncode


def _tim_git():
    g = shutil.which("git")
    if g:
        return g
    for duong in (r"C:\Program Files\Git\bin\git.exe",
                  r"C:\Program Files (x86)\Git\bin\git.exe",
                  os.path.expandvars(
                      r"%LOCALAPPDATA%\Programs\Git\bin\git.exe")):
        if os.path.exists(duong):
            return duong
    return None


def _tai_file(url, dich):
    """Tai 1 file (checkpoint) ghi .tam roi doi ten, log moi ~10MB.
    File du san (config > 0 byte, checkpoint > 100MB) thi bo qua."""
    import urllib.request
    ten = os.path.basename(dich)
    if os.path.isfile(dich):
        mb = os.path.getsize(dich) / 1048576.0
        if mb > 100 or (ten == "config.json" and mb > 0):
            ghi_log(f"[OK] {ten} da co san ({mb:.1f} MB) - khong tai lai.")
            return
    ghi_log(f"Dang tai {ten} tu Hugging Face...")
    tam = dich + ".tam"
    ma_tt = None
    try:
        yeu_cau = urllib.request.Request(
            url, headers={"User-Agent": "Mozilla/5.0"})
        tong = moc = 0
        with urllib.request.urlopen(yeu_cau, timeout=120) as phan_hoi, \
                open(tam, "wb") as f:
            try:
                tong_tai = int(phan_hoi.headers.get("Content-Length") or 0)
            except Exception:
                tong_tai = 0
            ma_tt = tao_tien_trinh(
                f"Tải {ten}",
                tong=(tong_tai / 1048576.0 if tong_tai else None),
                don_vi="MB")
            while True:
                khoi = phan_hoi.read(1024 * 1024)
                if not khoi:
                    break
                f.write(khoi)
                tong += len(khoi)
                if ma_tt is not None:
                    cap_nhat_tien_trinh(ma_tt, da_xong=tong / 1048576.0)
                if tong - moc >= 10 * 1024 * 1024:
                    moc = tong
                    ghi_log(f"  ... da tai {tong / 1048576.0:.0f} MB")
        if tong <= 0:
            raise RuntimeError("file tai ve rong")
        os.replace(tam, dich)
        if ma_tt is not None:
            ket_thuc_tien_trinh(ma_tt, ok=True)
        ghi_log(f"[OK] Da tai {ten} ({tong / 1048576.0:.1f} MB).")
    except Exception as e:
        if ma_tt is not None:
            ket_thuc_tien_trinh(ma_tt, ok=False)
        try:
            if os.path.exists(tam):
                os.remove(tam)
        except Exception:
            pass
        raise RuntimeError(f"Khong tai duoc {ten} ({e}) - kiem tra mang "
                           "roi bam lai nut Cai OpenVoice.") from e


def viec_cai_openvoice():
    """Cai OpenVoice 1 lan (idempotent, cai nao co thi bo qua): clone
    repo, pip --no-deps -e + goi nho vao Python OpenVoice, tai
    checkpoint V2. Loi nem RuntimeError -> ghi test bug."""
    ghi_log("=== Cai OpenVoice (lan dau, chi lam 1 lan) ===")
    ma_tt = tao_tien_trinh("Cài OpenVoice")
    tt = trang_thai_openvoice()
    if tt["da_cai"]:
        ghi_log(f"OpenVoice da cai du o {OPENVOICE_DIR} "
                f"(checkpoint {tt['checkpoint_mb']} MB) - khong cai lai.")
        ket_thuc_tien_trinh(ma_tt, ok=True)
        return {"openvoice": tt}
    try:
        return _cai_openvoice_that(ma_tt)
    except Exception:
        ket_thuc_tien_trinh(ma_tt, ok=False)
        raise


def _cai_openvoice_that(ma_tt):
    py = _python_openvoice()
    ghi_log(f"Python chay OpenVoice: {' '.join(py)}")
    # 1. Clone repo (khong tao truoc thu muc checkpoint con ben trong,
    #    git clone tu choi thu muc khong rong - loi panel cu v1.0).
    api = os.path.join(OPENVOICE_DIR, "openvoice", "api.py")
    if not os.path.isfile(api):
        git = _tim_git()
        if not git:
            raise RuntimeError(
                "Khong tim thay git de tai OpenVoice. Cai git tu "
                "git-scm.com/download/win roi bam lai nut nay.")
        if os.path.isdir(OPENVOICE_DIR) and os.listdir(OPENVOICE_DIR):
            ten_loi = (OPENVOICE_DIR.rstrip("\\/")
                       + "-loi-" + time.strftime("%Y%m%d-%H%M%S"))
            os.rename(OPENVOICE_DIR, ten_loi)
            ghi_log(f"Thu muc {OPENVOICE_DIR} cu khong phai repo dung, "
                    f"da doi ten thanh {ten_loi} (khong xoa) de tai lai.")
        _chay_lenh_stream([git, "clone", "--depth", "1", "--progress",
                           OPENVOICE_GIT_URL, OPENVOICE_DIR],
                          "Tai ma nguon OpenVoice (git clone)")
        if not os.path.isfile(api):
            raise RuntimeError("Clone xong nhung khong thay "
                               "openvoice/api.py - kiem tra lai mang/"
                               "thu muc " + OPENVOICE_DIR)
    ghi_log("[OK] Da co ma nguon OpenVoice.")
    # 2. Torch trong Python OpenVoice (may Dat da co san tu panel cu;
    #    Python 3.10 moi tinh thi cai torch 2.4.1 CUDA 12.1 nhu panel).
    kq = subprocess.run(py + ["-c", "import torch; "
                             "print(torch.__version__, "
                             "torch.cuda.is_available())"],
                        capture_output=True, text=True, timeout=300,
                        **_kw_khong_cua_so())
    if kq.returncode != 0:
        ghi_log("Python OpenVoice chua co torch - dang cai torch "
                "2.4.1 CUDA 12.1 (tai lau, chi 1 lan)...")
        _chay_lenh_stream(
            py + ["-m", "pip", "install", "torch==2.4.1",
                  "torchaudio==2.4.1", "--index-url",
                  "https://download.pytorch.org/whl/cu121"],
            "Cai torch CUDA cho OpenVoice")
    else:
        ghi_log(f"[OK] Torch trong Python OpenVoice: "
                f"{(kq.stdout or '').strip()}")
    # 3. Goi openvoice --no-deps + goi nho (khong keo theo
    #    faster-whisper/gradio/MeloTTS, khong ha numpy).
    _chay_lenh_stream(py + ["-m", "pip", "install", "--no-deps",
                            "-e", OPENVOICE_DIR],
                      "Cai goi openvoice (--no-deps)")
    _chay_lenh_stream(py + ["-m", "pip", "install"] + GOI_NHO_OPENVOICE,
                      "Cai goi nho cho OpenVoice")
    # 4. Checkpoint V2 (tao thu muc SAU khi clone xong).
    ckpt_dir = os.path.join(OPENVOICE_DIR, "checkpoints_v2", "converter")
    os.makedirs(ckpt_dir, exist_ok=True)
    _tai_file(HF_CONFIG_URL, os.path.join(ckpt_dir, "config.json"))
    _tai_file(HF_CKPT_URL, os.path.join(ckpt_dir, "checkpoint.pth"))
    tt = trang_thai_openvoice()
    if not tt["da_cai"]:
        raise RuntimeError(
            f"Cai xong nhung kiem tra van thieu (repo={tt['co_repo']}, "
            f"checkpoint {tt['checkpoint_mb']} MB, can > 100 MB).")
    ket_thuc_tien_trinh(ma_tt, ok=True)
    ghi_log(f"[OK] Cai OpenVoice xong ({OPENVOICE_DIR}, checkpoint "
            f"{tt['checkpoint_mb']} MB). Chon mau giong roi bam Ren mau.")
    return {"openvoice": tt}


def viec_them_mau_openvoice(ten_file):
    """Copy file mau vua tai len vao du-lieu/mau-openvoice/."""
    nguon = os.path.join(LAM_VIEC, ten_an_toan(ten_file))
    if not os.path.isfile(nguon):
        raise ValueError(f"Khong thay file mau {ten_file}")
    if not ten_file.lower().endswith(DUOI_MAU_OV):
        raise ValueError("File mau phai la audio/video: "
                         + ", ".join(DUOI_MAU_OV))
    os.makedirs(THU_MUC_MAU_OV, exist_ok=True)
    dich = os.path.join(THU_MUC_MAU_OV, ten_an_toan(ten_file))
    shutil.copyfile(nguon, dich)
    ghi_log(f"Da them mau OpenVoice: {os.path.basename(dich)}")
    return {"openvoice": trang_thai_openvoice()}


def viec_ren_openvoice(mau_chon, tau):
    """Ren cac mau da tick o cao do 0 tu audio goc tab Chuan bi, ra
    du-lieu/openvoice-ren/ cho nghe chon. Chua cai OpenVoice thi loi
    ro rang + ghi test bug (chay_viec lo phan ghi)."""
    if not mau_chon or not isinstance(mau_chon, list) or not all(
            isinstance(m, dict) and isinstance(m.get("ten"), str)
            for m in mau_chon):
        raise ValueError("Chua tick mau giong nao de ren (hoac danh sach "
                         "mau khong hop le).")
    try:
        tau = float(tau)
    except (TypeError, ValueError) as err:
        raise ValueError(f"Tau khong hop le: {tau!r} (0,1-0,7).") from err
    tau = max(0.1, min(0.7, tau))
    tt = trang_thai_openvoice()
    if not tt["da_cai"]:
        raise RuntimeError(
            f"Chua cai OpenVoice (thu muc {OPENVOICE_DIR}, repo="
            f"{tt['co_repo']}, checkpoint {tt['checkpoint_mb']} MB) - "
            "bam nut 'Cai OpenVoice (lan dau)' truoc roi ren lai.")
    with KHOA:
        file_goc = DU_LIEU["file_goc"]
    if not file_goc or not os.path.isfile(file_goc):
        raise ValueError("Chua co file goc - qua tab Chuan bi chep loi "
                         "video/audio goc truoc da.")
    os.makedirs(THU_MUC_REN_OV, exist_ok=True)
    sig_goc = _chu_ky_file(file_goc)
    file_sig_ren = os.path.join(THU_MUC_REN_OV, ".nguon-video.json")
    sig_ren_cu = None
    try:
        with open(file_sig_ren, encoding="utf-8") as f:
            sig_ren_cu = json.load(f).get("file_sig")
    except Exception:
        pass
    if sig_ren_cu != sig_goc:
        co_wav = any(
            e.is_file() and e.name.lower().endswith(".wav")
            for e in os.scandir(THU_MUC_REN_OV))
        if co_wav:
            ghi_log("Phat hien ban ren OpenVoice thuoc video cu - tu xoa "
                    "truoc khi ren theo video moi.")
            xoa_da_ren_openvoice()
    _ghi_json_atomic(file_sig_ren, {
        "file_goc": os.path.basename(file_goc),
        "file_sig": sig_goc,
        "cap_nhat": time.strftime("%Y-%m-%d %H:%M:%S"),
    })
    # Tach audio goc thanh wav 24k mono lam nguon ren (worker can wav).
    goc_wav = os.path.join(LAM_VIEC, "giong-goc-openvoice.wav")
    if os.path.isfile(goc_wav):
        try:
            os.remove(goc_wav)
        except OSError:
            pass
    ghi_log(f"Dang tach audio tu video hien tai: {os.path.basename(file_goc)}")
    ket = subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", file_goc,
                          "-vn", "-ar", "24000", "-ac", "1",
                          "-c:a", "pcm_s16le", goc_wav],
                         capture_output=True, text=True, timeout=600,
                         **_kw_khong_cua_so())
    if ket.returncode != 0 or not os.path.isfile(goc_wav):
        raise RuntimeError("ffmpeg tach audio goc loi: "
                           + (ket.stderr or "").strip()[-500:])
    viec = []
    for muc in mau_chon:
        ten = ten_an_toan(muc.get("ten", ""))
        thu_muc = (THU_MUC_MAU_CU if muc.get("nguon") == "panel-cu"
                   else THU_MUC_MAU_OV)
        duong_mau = os.path.join(thu_muc, ten)
        if not os.path.isfile(duong_mau):
            raise ValueError(f"Khong thay mau {ten} ({muc.get('nguon')})")
        stem = os.path.splitext(ten)[0]
        ten_ra = f"openvoice-{stem}.wav"
        if any(os.path.basename(v["ra"]) == ten_ra for v in viec):
            ten_ra = f"openvoice-{stem}-{muc.get('nguon') or 'app'}.wav"
        viec.append({"mau": duong_mau,
                     "ra": os.path.join(THU_MUC_REN_OV, ten_ra)})
    ke_hoach = {"goc": goc_wav, "tau": tau,
                "openvoice_dir": OPENVOICE_DIR, "viec": viec}
    duong_ke_hoach = os.path.join(THU_MUC_REN_OV, "ke-hoach-ren.json")
    _ghi_json_atomic(duong_ke_hoach, ke_hoach)
    ghi_log(f"Ren {len(viec)} mau OpenVoice (cao do 0, tau {tau:.2f}) "
            f"tu {os.path.basename(file_goc)} - nghe chon o danh sach "
            "ben duoi khi xong...")
    ma_tt = tao_tien_trinh("Ren mẫu OpenVoice", tong=len(viec),
                           don_vi="mẫu")
    _mau_xong = set()

    def _theo_doi_ren(dong):
        m = re.match(r"\[(\d+)/(\d+)\] Xong ", dong)
        if m:
            _mau_xong.add(int(m.group(1)))
            cap_nhat_tien_trinh(ma_tt, da_xong=len(_mau_xong))

    try:
        _chay_lenh_stream(_python_openvoice()
                          + [os.path.join(GOC, "ren-openvoice.py"),
                             "--ke-hoach", duong_ke_hoach],
                          "Ren mau OpenVoice", on_dong=_theo_doi_ren)
    except Exception:
        ket_thuc_tien_trinh(ma_tt, ok=False)
        raise
    ket_thuc_tien_trinh(ma_tt, ok=True)
    ghi_log("Ren xong - nghe tung mau, tick mau hay nhat roi bam "
            "'Luu mau da tick thanh giong nen'.")
    return {"openvoice": trang_thai_openvoice()}


def viec_luu_giong_openvoice(ten_files):
    """Copy cac ban da ren duoc tick thanh giong nen du-lieu/giong/,
    tu gan nhan engine=openvoice de qua tab Nhan ban nhan 81 ban."""
    if not ten_files:
        raise ValueError("Chua tick ban da ren nao de luu.")
    os.makedirs(THU_MUC_GIONG_NEN, exist_ok=True)
    if not isinstance(ten_files, list) or not all(
            isinstance(t, str) for t in ten_files):
        raise ValueError("Danh sach ban da ren khong hop le.")
    da_luu = []
    ma_tt = tao_tien_trinh("Lưu giọng nền OpenVoice", tong=len(ten_files), don_vi="giọng")
    try:
        return _luu_giong_openvoice_that(ten_files, da_luu, ma_tt)
    except Exception:
        ket_thuc_tien_trinh(ma_tt, ok=False)
        raise


def _luu_giong_openvoice_that(ten_files, da_luu, ma_tt):
    for _i_luu, ten in enumerate(ten_files, 1):
        ten = ten_an_toan(ten)
        nguon = os.path.join(THU_MUC_REN_OV, ten)
        if not os.path.isfile(nguon):
            raise ValueError(f"Khong thay ban da ren {ten}")
        dich_ten = ten
        if os.path.exists(os.path.join(THU_MUC_GIONG_NEN, dich_ten)):
            goc_ten = os.path.splitext(ten)[0]
            dem = 2
            while os.path.exists(os.path.join(
                    THU_MUC_GIONG_NEN, f"{goc_ten}-{dem}.wav")):
                dem += 1
            dich_ten = f"{goc_ten}-{dem}.wav"
        shutil.copyfile(nguon, os.path.join(THU_MUC_GIONG_NEN, dich_ten))
        ghi_nhan_giong(dich_ten, "openvoice",
                       "OpenVoice ren trong app (cao do 0)")
        da_luu.append(dich_ten)
        ghi_log(f"Da luu giong nen du-lieu/giong/{dich_ten} "
                "(nhan engine=openvoice).")
        cap_nhat_tien_trinh(ma_tt, da_xong=_i_luu)
    ket_thuc_tien_trinh(ma_tt, ok=True)
    ghi_log("Qua tab Nhan ban de nhan 81 ban DSP cho cac giong nay.")
    return {"da_luu": da_luu, "openvoice": trang_thai_openvoice()}


def dung_viec_hien_tai():
    """Dung bat ky viec nao dang chay (OmniVoice, Whisper, OpenVoice, DSP):
    dat co dung hop tac + terminate tien trinh con neu co."""
    with KHOA:
        dang_chay = bool(TRANG_THAI.get("dang_chay"))
        ten_viec = TRANG_THAI.get("viec") or ""
    proc = TIEN_TRINH.get("proc")
    co_proc = proc is not None and proc.poll() is None
    if not co_proc and not dang_chay:
        return {"da_dung": False}
    TIEN_TRINH["dung_theo_yeu_cau"] = True
    if co_proc:
        try:
            proc.terminate()
            proc.wait(timeout=10)
        except Exception:
            try:
                proc.kill()
            except Exception:
                pass
        ghi_log(f"Da dung tien trinh '{ten_viec}' theo yeu cau.")
    else:
        ghi_log(f"Da bam Dung viec '{ten_viec}' — se dung ngay sau doan "
                "dang xu ly (vai giay; cac giong da xong van duoc giu lai).")
    return {"da_dung": True, "viec": ten_viec}


# ---------------- nhan nguon giong (v1.2) ----------------
# Moi giong nen co file nhan du-lieu/giong/<ten-giong>.json:
# {"engine": "omnivoice"|"openvoice", "ngay_tao": ..., "ghi_chu": ...}
# Nhan ban thi copy thanh du-lieu/bien-tau/<giong>/nguon.json de script
# OBS doc moi vong va tu quyet: omnivoice phat nguyen ban, openvoice
# tron doan 60s. Khong co nhan = "chua-ro" (script OBS xu theo nguong
# pool nhu v1.1; gan nhan tay o tab Nhan ban / Phat live).
ENGINE_HOP_LE = ("omnivoice", "openvoice")


def _ghi_json_atomic(duong, du_lieu):
    os.makedirs(os.path.dirname(duong), exist_ok=True)
    tam = duong + ".tam"
    with open(tam, "w", encoding="utf-8") as f:
        json.dump(du_lieu, f, ensure_ascii=False, indent=2)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tam, duong)


def _doc_nhan(duong):
    """Doc 1 file nhan nguon, tra ve dict nhan hoac None neu thieu/hong."""
    try:
        with open(duong, encoding="utf-8") as f:
            du_lieu = json.load(f)
        if isinstance(du_lieu, dict) and \
                du_lieu.get("engine") in ENGINE_HOP_LE:
            return du_lieu
    except Exception:
        pass
    return None


def _duong_nhan_giong_nen(ten_giong):
    stem = os.path.splitext(ten_an_toan(ten_giong))[0]
    return os.path.join(THU_MUC_GIONG_NEN, stem + ".json")


def _duong_nhan_bien_tau(ten_giong):
    return os.path.join(THU_MUC_BIEN_TAU, ten_an_toan(ten_giong),
                        "nguon.json")


def engine_giong_nen(ten_giong):
    nhan = _doc_nhan(_duong_nhan_giong_nen(ten_giong))
    return nhan["engine"] if nhan else "chua-ro"


def engine_bien_tau(ten_giong):
    nhan = _doc_nhan(_duong_nhan_bien_tau(ten_giong))
    return nhan["engine"] if nhan else "chua-ro"


def ghi_nhan_giong(ten_giong, engine, ghi_chu="", diem=None):
    """Gan nhan nguon cho 1 giong, dong bo ca 2 noi: file nhan canh
    giong nen du-lieu/giong/<giong>.json va nguon.json trong thu muc
    bien-tau (neu da nhan ban) de script OBS nhan ra ngay vong sau.
    ten_giong nhan ca ten file .wav lan ten nhom bien-tau."""
    if engine not in ENGINE_HOP_LE:
        raise ValueError(f"Engine khong hop le: {engine} "
                         f"(chi {ENGINE_HOP_LE})")
    if not isinstance(ten_giong, str) or not ten_giong.strip(" ."):
        raise ValueError("Ten giong khong hop le (trong).")
    if not isinstance(ghi_chu, str):
        ghi_chu = str(ghi_chu or "")
    stem = os.path.splitext(ten_an_toan(ten_giong))[0]
    if not stem or stem == "file":
        raise ValueError("Ten giong khong hop le.")
    nhan_cu = _doc_nhan(_duong_nhan_giong_nen(stem)) or \
        _doc_nhan(_duong_nhan_bien_tau(stem)) or {}
    nhan = {"engine": engine,
            "ngay_tao": nhan_cu.get("ngay_tao") or
            time.strftime("%Y-%m-%d %H:%M:%S"),
            "ghi_chu": ghi_chu or nhan_cu.get("ghi_chu", "")}
    # Diem tu dong (v1.4): script OBS hoa luot dung thi giong diem cao
    # xoay truoc; moi giong con lai van dung het de toi da vong sach.
    diem_luu = diem if diem is not None else nhan_cu.get("diem")
    if diem_luu is not None:
        try:
            nhan["diem"] = round(float(diem_luu), 1)
        except Exception:
            pass
    _ghi_json_atomic(_duong_nhan_giong_nen(stem), nhan)
    thu_muc_bt = os.path.join(THU_MUC_BIEN_TAU, stem)
    if os.path.isdir(thu_muc_bt):
        _ghi_json_atomic(_duong_nhan_bien_tau(stem), nhan)
    ghi_log(f"Da gan nhan giong {stem}: engine={engine} "
            "(script OBS ap dung tu vong ke tiep).")
    return {"giong": stem, "engine": engine, "nhan": nhan}


def che_do_ap_dung(engine, so_ban, trung_binh_ban, cau_hinh):
    """Che do script OBS se ap cho 1 giong (khop che_do_cua_giong trong
    obs/obs-tron-app.py): cau hinh ghi de thang nhan; tu-dong thi
    omnivoice nguyen ban, openvoice tron doan, chua-ro theo nguong
    pool trung binh nhu v1.1."""
    if cau_hinh in ("nguyen-ban", "tron-doan"):
        return cau_hinh
    if engine == "omnivoice":
        return "nguyen-ban"
    if engine == "openvoice":
        return "tron-doan"
    return ("nguyen-ban" if trung_binh_ban >= NGUONG_BAN_NGUYEN_BAN
            else "tron-doan")


# ---------------- nhan ban DSP + trang thai live ----------------
def _thoi_luong_wav(duong):
    """Thoi luong giay cua file wav (wave module), None neu khong doc duoc."""
    try:
        with wave.open(duong) as w:
            return w.getnframes() / float(w.getframerate())
    except Exception:
        return None


def _kich_thuoc_thu_muc(thu_muc):
    tong = 0
    try:
        with os.scandir(thu_muc) as it:
            for entry in it:
                if entry.is_file(follow_symlinks=False):
                    tong += entry.stat(follow_symlinks=False).st_size
    except Exception:
        pass
    return tong


def _doc_state_tron():
    try:
        with open(FILE_STATE_TRON, encoding="utf-8") as f:
            state = json.load(f)
        return state if isinstance(state, dict) else {}
    except Exception:
        return {}


def vong_sach_con_cua_giong(giong, so_ban, che_do, state):
    """Vong sach con lai cua 1 giong trong pool lan (v1.2), tra ve
    (so_vong, la_uoc_tinh):
    - Che do nguyen-ban (giong OmniVoice): so ban CHUA phat trong
      state["ban_da_phat"] — con so chac chan, khong phai uoc tinh.
    - Che do tron-doan (giong OpenVoice): UOC TINH theo nguon/vi tri
      chua dung — moi vong tron dung 1 nguon o moi vi tri doan, vong
      sach ket thuc khi 1 vi tri het nguon chua dung o vi tri do, nen
      vong con lai = so nguon chua dung it nhat tren cac vi tri (suy
      tu cap_da_dung [X, Y, i]: X dung o vi tri i, Y o vi tri i+1).
      Chua co state/so_doan thi uoc tinh = so_ban (pool moi tinh).
    Tong vong sach pool lan = cong tung giong (OBS chon giong it luot
    dung nhat truoc nen cac giong tieu hao song song)."""
    if che_do == "nguyen-ban":
        da_phat = [k for k in (state.get("ban_da_phat") or [])
                   if isinstance(k, str) and k.startswith(giong + "/")]
        return max(0, so_ban - len(set(da_phat))), False
    so_doan = state.get("so_doan") or 0
    if not so_doan or so_doan < 1:
        return so_ban, True
    dung_theo_vi_tri = [set() for _ in range(so_doan)]
    for c in state.get("cap_da_dung") or []:
        if isinstance(c, (list, tuple)) and len(c) == 3:
            try:
                i = int(c[2])
            except Exception:
                continue
            for khoa, vi_tri in ((c[0], i), (c[1], i + 1)):
                if isinstance(khoa, str) and \
                        khoa.startswith(giong + "/") and \
                        0 <= vi_tri < so_doan:
                    dung_theo_vi_tri[vi_tri].add(khoa)
    con_lai = [max(0, so_ban - len(dung)) for dung in dung_theo_vi_tri]
    return (min(con_lai) if con_lai else so_ban), True


def trang_thai_bien_tau():
    """Cac nhom ban DSP trong du-lieu/bien-tau/<giong>/ + gio sach uoc tinh.

    Gio sach 1 giong = so ban x do dai video (gio): moi vong live dung
    1 ban o moi vi tri doan, pool K ban sach duoc K vong. Tong = cong
    cac giong (chon giong it dung nhat truoc). VD video 30 phut, 81 ban
    -> 40,5 gio/giong.
    """
    tong_gio = 0.0
    try:
        cac_giong = sorted(d for d in os.listdir(THU_MUC_BIEN_TAU)
                           if os.path.isdir(os.path.join(THU_MUC_BIEN_TAU, d)))
    except Exception:
        cac_giong = []
    tho = []
    for giong in cac_giong:
        thu_muc = os.path.join(THU_MUC_BIEN_TAU, giong)
        try:
            files = []
            tong_bytes = 0
            with os.scandir(thu_muc) as it:
                for entry in it:
                    if entry.is_file(follow_symlinks=False):
                        st = entry.stat(follow_symlinks=False)
                        tong_bytes += st.st_size
                        ten_l = entry.name.lower()
                        if ten_l.endswith(".wav") and "_ban" in ten_l \
                                and ".tam." not in ten_l:
                            files.append(entry.name)
            files.sort()
        except Exception:
            continue
        if not files:
            continue
        thoi_luong = _thoi_luong_wav(os.path.join(thu_muc, files[0])) or 0.0
        gio_sach = len(files) * thoi_luong / 3600.0
        tong_gio += gio_sach
        tho.append({"giong": giong, "so_ban": len(files),
                    "thoi_luong_giay": round(thoi_luong, 1),
                    "dung_luong_mb": round(tong_bytes / 1048576.0, 1),
                    "gio_sach": round(gio_sach, 2),
                    "engine": engine_bien_tau(giong)})
    trung_binh = (sum(n["so_ban"] for n in tho) / len(tho)) if tho else 0
    cau_hinh = doc_cau_hinh_phat()
    state = _doc_state_tron()
    tong_vong_sach_con = 0
    for n in tho:
        n["che_do_ap_dung"] = che_do_ap_dung(
            n["engine"], n["so_ban"], trung_binh, cau_hinh)
        vong, uoc_tinh = vong_sach_con_cua_giong(
            n["giong"], n["so_ban"], n["che_do_ap_dung"], state)
        n["vong_sach_con"] = vong
        n["vong_sach_uoc_tinh"] = uoc_tinh
        tong_vong_sach_con += vong
    return {"nhom": tho, "tong_gio_sach": round(tong_gio, 2),
            "tong_vong_sach_con": tong_vong_sach_con}


def danh_sach_giong_nen():
    """File giong nen .wav trong du-lieu/giong/ (OmniVoice doc xong tu
    luu vao day; giong OpenVoice ren bang Hybrid v1.0 thi tha file vao
    day). Thu muc con giong-mau la giong mau ngan, khong tinh."""
    os.makedirs(THU_MUC_GIONG_NEN, exist_ok=True)
    ds = []
    for ten in sorted(os.listdir(THU_MUC_GIONG_NEN)):
        duong = os.path.join(THU_MUC_GIONG_NEN, ten)
        try:
            if os.path.isfile(duong) and ten.lower().endswith(".wav"):
                ds.append({"ten": ten,
                           "engine": engine_giong_nen(ten),
                           "thoi_luong_giay": round(
                               _thoi_luong_wav(duong) or 0.0, 1),
                           "dung_luong_mb": round(
                               os.path.getsize(duong) / 1048576.0, 1)})
        except Exception:
            continue
    return {"giong_nen": ds, "bien_tau": trang_thai_bien_tau()}


def viec_nhan_ban(ten_giong, so_ban):
    """Chay DSP doi_nhan_nha.py nhan so_ban ban cho 1 giong nen, ra
    du-lieu/bien-tau/<ten-giong>/<ten-giong>_ban<N>.wav (pool cho OBS)."""
    ten_giong = ten_an_toan(ten_giong)
    nguon = os.path.join(THU_MUC_GIONG_NEN, ten_giong)
    if not os.path.isfile(nguon):
        raise ValueError(f"Khong thay giong nen {ten_giong} trong du-lieu/giong/")
    try:
        so_ban = max(1, min(int(so_ban), 81))
    except (TypeError, ValueError) as err:
        raise ValueError(f"So ban khong hop le: {so_ban!r} (1-81).") from err
    ten_nhom = os.path.splitext(ten_giong)[0]
    thu_muc_ra = os.path.join(THU_MUC_BIEN_TAU, ten_nhom)
    os.makedirs(thu_muc_ra, exist_ok=True)
    # Kiem tra o trong TRUOC khi ren (81 ban video 30 phut ~4,7GB):
    # het o giua chung de lai pool do dang, OBS phat ban loi.
    thoi_luong = _thoi_luong_wav(nguon) or 0.0
    can = int(so_ban * max(thoi_luong * 32000, os.path.getsize(nguon))
              * 1.2) + 500 * 1024 * 1024
    trong = shutil.disk_usage(THU_MUC_DU_LIEU).free
    if trong < can:
        raise RuntimeError(
            f"O dia chi con {trong / 1073741824:.1f} GB, nhan {so_ban} ban "
            f"can khoang {can / 1073741824:.1f} GB - don o hoac chuyen "
            "thu muc app sang o con trong roi nhan lai.")
    ghi_log(f"Nhan {so_ban} ban DSP cho giong {ten_giong} "
            f"-> du-lieu/bien-tau/{ten_nhom}/ (da nhan CPU + PSOLA trong RAM)...")
    lenh = [sys.executable, os.path.join(GOC, "doi_nhan_nha.py"), nguon,
            "--lam-nhieu-ban", str(so_ban), "--song-song", "0",
            "--kiem-tra", "--outdir", thu_muc_ra]
    ma_tt = tao_tien_trinh(f"Nhân bản DSP {ten_giong}", tong=so_ban,
                           don_vi="bản")
    try:
        tien_trinh = subprocess.Popen(
            lenh, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            text=True, encoding="utf-8", errors="replace",
            **_kw_khong_cua_so())
    except Exception:
        ket_thuc_tien_trinh(ma_tt, ok=False)
        raise
    TIEN_TRINH["proc"] = tien_trinh
    _ban_xong = set()
    try:
        for dong in tien_trinh.stdout:
            dong = dong.rstrip()
            if dong:
                ghi_log(dong)
                m_ban = re.search(r"\bBan (\d+):", dong)
                if m_ban:
                    _ban_xong.add(int(m_ban.group(1)))
                    cap_nhat_tien_trinh(ma_tt, da_xong=len(_ban_xong))
        tien_trinh.wait()
    finally:
        TIEN_TRINH["proc"] = None
        try:
            if tien_trinh.stdout:
                tien_trinh.stdout.close()
        except Exception:
            pass
    ket_thuc_tien_trinh(ma_tt, ok=(tien_trinh.returncode == 0))
    if tien_trinh.returncode != 0:
        if TIEN_TRINH.get("dung_theo_yeu_cau"):
            raise _DungViec("Nhan ban DSP da dung theo yeu cau "
                            f"(ma {tien_trinh.returncode}).")
        raise RuntimeError(f"DSP nhan ban loi (ma {tien_trinh.returncode}), "
                           "xem nhat ky phia tren.")
    # v1.2: copy nhan nguon vao bien-tau/<giong>/nguon.json de script
    # OBS nhan ra giong nay la OmniVoice hay OpenVoice. Giong nen chua
    # co nhan (tha tay) thi ghi "chua-ro" ro rang, gan nhan sau tren
    # giao dien la script ap dung ngay vong ke tiep.
    nhan = _doc_nhan(_duong_nhan_giong_nen(ten_giong))
    if nhan:
        _ghi_json_atomic(_duong_nhan_bien_tau(ten_nhom), nhan)
        ghi_log(f"Da copy nhan nguon engine={nhan['engine']} vao "
                f"du-lieu/bien-tau/{ten_nhom}/nguon.json.")
    else:
        _ghi_json_atomic(_duong_nhan_bien_tau(ten_nhom),
                         {"engine": "chua-ro",
                          "ngay_tao": time.strftime("%Y-%m-%d %H:%M:%S"),
                          "ghi_chu": "Giong tha tay chua gan nhan - gan "
                                     "o tab Nhan ban / Phat live"})
        ghi_log(f"CANH BAO: giong {ten_nhom} chua co nhan nguon "
                "(chua-ro) - script OBS tam xu theo nguong pool. Gan "
                "nhan OmniVoice/OpenVoice o tab Nhan ban hoac Phat "
                "live de script quyet dung tron hay khong.")
    trang_thai = trang_thai_bien_tau()
    ghi_log(f"Xong nhan ban. Tong gio sach uoc tinh: "
            f"{trang_thai['tong_gio_sach']} gio. Qua tab Phat live.")
    return {"bien_tau": trang_thai}


def viec_nhan_ban_tat_ca(so_ban=81):
    """Nhan ban DSP cho TAT CA giong nen con lai (moi giong 81 ban,
    vao pool phat). Giong loi ghi log + tiep tuc; loi het nem loi."""
    ds = danh_sach_giong_nen()["giong_nen"]
    if not ds:
        raise ValueError("Chua co giong nen nao trong du-lieu/giong/.")
    ghi_log(f"Nhan ban tat ca {len(ds)} giong nen x {so_ban} ban "
            "(video 30 phut uoc tinh ~40 phut + ~4,7GB moi giong)...")
    loi = []
    thanh_cong = 0
    ma_tt = tao_tien_trinh("Nhân bản tất cả giọng", tong=len(ds), don_vi="giọng")
    for i, g in enumerate(ds, 1):
        _kiem_tra_dung("nhan ban tat ca")
        ghi_log(f"=== Nhan ban giong {i}/{len(ds)}: {g['ten']} ===")
        try:
            viec_nhan_ban(g["ten"], so_ban)
            thanh_cong += 1
        except _DungViec:
            ket_thuc_tien_trinh(ma_tt, ok=False)
            raise
        except Exception as e:
            traceback.print_exc()
            ghi_log(f"LOI nhan ban {g['ten']}: {e}")
            loi.append(f"{g['ten']}: {e}")
        cap_nhat_tien_trinh(ma_tt, da_xong=thanh_cong)
    ket_thuc_tien_trinh(ma_tt, ok=not loi)
    if len(loi) == len(ds):
        raise RuntimeError("Nhan ban that bai tat ca: " + "; ".join(loi))
    return {"bien_tau": trang_thai_bien_tau(), "loi": loi}


def doc_cau_hinh_phat():
    """Che do phat da luu (du-lieu/cau-hinh-phat.json), mac dinh tu-dong."""
    try:
        with open(FILE_CAU_HINH_PHAT, encoding="utf-8") as f:
            che_do = json.load(f).get("che_do")
        if che_do in ("nguyen-ban", "tron-doan", "tu-dong"):
            return che_do
    except Exception:
        pass
    return "tu-dong"


def luu_cau_hinh_phat(che_do):
    """Ghi che do phat atomic (file tam + doi ten) de script OBS doc
    khong bao gio gap file nua voi. Doi che do co hieu luc vong ke
    tiep, khong can dung OBS / add lai script."""
    if che_do not in ("nguyen-ban", "tron-doan", "tu-dong"):
        raise ValueError(f"Che do phat khong hop le: {che_do}")
    os.makedirs(THU_MUC_DU_LIEU, exist_ok=True)
    tam = FILE_CAU_HINH_PHAT + ".tam"
    with open(tam, "w", encoding="utf-8") as f:
        json.dump({"che_do": che_do}, f, ensure_ascii=False, indent=2)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tam, FILE_CAU_HINH_PHAT)
    ghi_log(f"Da luu che do phat: {che_do} (hieu luc vong ke tiep, "
            "khong can dung OBS).")
    return {"che_do": che_do}


# ---------------- duong dan OBS + sinh scene cho may nay (v1.6.1) ----------------
def duong_dan_obs(goc_app=None):
    """Bang duong dan OBS chuan suy tu goc app (khong hardcode may cu).

    OBS chi can add script 1 lan tu <goc app>/obs/obs-tron-app.py;
    script tu suy thu_muc_mux = <goc app>/du-lieu/da-mux tu vi tri cua
    no, roi lay video goc/pool/state/cau hinh/ffmpeg quanh do. Scene
    sinh ra (tao_scene_obs) tro Video Cam + shader + overlay/grain/
    interstitial ve dung cac duong dan nay cua may hien tai."""
    goc = os.path.abspath(goc_app or GOC_APP)
    du_lieu = os.path.join(goc, "du-lieu")
    obs = os.path.join(goc, "obs")
    ffmpeg_kem = os.path.join(goc, "ffmpeg", "ffmpeg.exe")
    ffprobe_kem = os.path.join(goc, "ffmpeg", "ffprobe.exe")
    return {
        "goc_app": goc,
        "script_obs": os.path.join(obs, "obs-tron-app.py"),
        "scene_mau": os.path.join(obs, "scene-mau.json"),
        "scene_may_nay": os.path.join(du_lieu, "scene-obs-may-nay.json"),
        "shader": os.path.join(obs, "chong-phat-lap.shader"),
        "overlay": os.path.join(obs, "overlay.html"),
        "grain": os.path.join(obs, "grain.html"),
        "interstitial": os.path.join(obs, "interstitial.html"),
        "du_lieu": du_lieu,
        "thu_muc_mux": os.path.join(du_lieu, "da-mux"),
        "video_cam": os.path.join(du_lieu, "video-cam.mp4"),
        "bien_tau": os.path.join(du_lieu, "bien-tau"),
        "cau_hinh_phat": os.path.join(du_lieu, "cau-hinh-phat.json"),
        "state_chong_lap": os.path.join(du_lieu, "tron-mux-state.json"),
        "ffmpeg": ffmpeg_kem if os.path.isfile(ffmpeg_kem) else "ffmpeg",
        "ffprobe": ffprobe_kem if os.path.isfile(ffprobe_kem) else "ffprobe",
        "test_bug": os.path.join(goc, "test bug"),
    }


def _file_mix_moi_nhat(thu_muc_mux):
    """File video-cam-mix-NNN.mp4 moi nhat (so lon nhat, >0 byte, khong
    phai file tam dang mux) trong da-mux; None neu chua co ban nao."""
    tot_nhat = None
    try:
        ten_files = os.listdir(thu_muc_mux)
    except OSError:
        return None
    for ten in ten_files:
        m = re.fullmatch(r"video-cam-mix-(\d+)\.mp4", ten)
        if not m:
            continue
        duong = os.path.join(thu_muc_mux, ten)
        try:
            if not os.path.isfile(duong) or os.path.getsize(duong) <= 0:
                continue
        except OSError:
            continue
        so = int(m.group(1))
        if tot_nhat is None or so > tot_nhat[0]:
            tot_nhat = (so, duong)
    return tot_nhat[1] if tot_nhat else None


def tao_scene_obs(goc_app=None):
    """Sinh du-lieu/scene-obs-may-nay.json tu obs/scene-mau.json voi
    duong dan that cua may/thu muc app hien tai (v1.6.1).

    Scene mau ke thua panel cu con hardcode C:\\OBS-AntiReplay\\...
    (Video Cam, shader, overlay/grain/interstitial) — import nguyen
    tren may moi/thu muc khac la sai het duong dan. Ham nay thay moi
    duong dan cu do bang duong dan trong thu muc app nay: Video Cam
    tro file mix moi nhat trong du-lieu/da-mux (chua co thi
    video-cam-mix-001.mp4, script OBS se tu tro lai khi mux xong),
    shader + 3 file HTML tro vao obs/ cua app. Ra soat scene mau
    11/12/2026: chi co 5 duong dan tuyet doi do, khong co font/anh
    tuyet doi nao khac. Ghi atomic, kiem tra khong con chuoi
    OBS-AntiReplay trong file sinh ra."""
    ma_tt = tao_tien_trinh("Chuẩn bị live: tạo scene OBS")
    try:
        ket_qua = _tao_scene_obs_that(goc_app)
    except Exception:
        ket_thuc_tien_trinh(ma_tt, ok=False)
        raise
    ket_thuc_tien_trinh(ma_tt, ok=True)
    return ket_qua


def _tao_scene_obs_that(goc_app=None):
    dd = duong_dan_obs(goc_app)
    if not os.path.isfile(dd["scene_mau"]):
        raise ValueError(
            f"Khong thay scene mau {dd['scene_mau']} - giai nen thieu "
            "thu muc obs/? Giai nen lai tron goi app roi thu lai.")
    with open(dd["scene_mau"], encoding="utf-8") as f:
        scene = json.load(f)
    os.makedirs(dd["thu_muc_mux"], exist_ok=True)
    # Neu chua co file mix nao trong da-mux thi de trong local_file ("")
    # de OBS khong bat hop thoai Missing Files luc mo; script OBS se tu
    # mux mix-001 va nap vao Video Cam ngay khi san sang.
    video_cam_mix = _file_mix_moi_nhat(dd["thu_muc_mux"]) or ""
    theo_ten_file = {
        "chong-phat-lap.shader": dd["shader"],
        "overlay.html": dd["overlay"],
        "grain.html": dd["grain"],
        "interstitial.html": dd["interstitial"],
    }

    def _thay(gia_tri):
        if isinstance(gia_tri, dict):
            return {k: _thay(v) for k, v in gia_tri.items()}
        if isinstance(gia_tri, list):
            return [_thay(v) for v in gia_tri]
        if not isinstance(gia_tri, str) or "OBS-AntiReplay" not in gia_tri:
            return gia_tri
        ten_file = gia_tri.replace("\\", "/").rstrip("/").rsplit("/", 1)[-1]
        if ten_file.lower().endswith(".mp4"):
            dich = video_cam_mix
        elif ten_file in theo_ten_file:
            dich = theo_ten_file[ten_file]
        else:
            dich = os.path.join(dd["goc_app"], "obs", ten_file)
        if gia_tri.startswith("file://"):
            if not dich:
                return ""
            try:
                return Path(dich).as_uri()
            except ValueError:
                return dich
        return dich

    scene = _thay(scene)
    # Gan san script obs-tron-app.py vao modules.scripts-tool trong scene
    # de khi Import (hoac cai thang vao OBS) tu nap script + dung thu_muc_mux.
    if not isinstance(scene, dict):
        raise ValueError("Scene mau khong phai JSON object - giai nen "
                         "lai tron goi app roi thu lai.")
    modules = scene.get("modules")
    if not isinstance(modules, dict):
        modules = {}
        scene["modules"] = modules
    script_cu = modules.get("scripts-tool")
    giu_script = [m for m in script_cu if isinstance(m, dict)
                  and os.path.basename(str(m.get("path", "")))
                  != "obs-tron-app.py"] if isinstance(script_cu, list) else []
    modules["scripts-tool"] = giu_script + [{
        "path": dd["script_obs"].replace("\\", "/"),
        "settings": {
            "ten_nguon_video": "Video Cam",
            "thu_muc_mux": dd["thu_muc_mux"],
        },
    }]
    # Chot cung nguon Video Cam: dung ten script OBS tim, file local,
    # tat Loop (script tu doi ban moi vong).
    co_video_cam = False
    for nguon in scene.get("sources") or []:
        if isinstance(nguon, dict) and nguon.get("name") == "Video Cam":
            co_video_cam = True
            cai = nguon.get("settings")
            if not isinstance(cai, dict):
                cai = {}
                nguon["settings"] = cai
            cai["local_file"] = video_cam_mix
            cai["is_local_file"] = True
            cai["looping"] = False
    if not co_video_cam:
        raise ValueError(
            "Scene mau khong co nguon ten 'Video Cam' - file obs/"
            "scene-mau.json co the da bi sua hong, giai nen lai tron "
            "goi app roi thu lai.")
    noi_dung = json.dumps(scene, ensure_ascii=False, indent=2)
    if "OBS-AntiReplay" in noi_dung:
        raise ValueError(
            "Scene sinh ra van con duong dan cu OBS-AntiReplay - "
            "scene mau co duong dan la chua xu ly, bao lai kem file "
            "test bug.")
    os.makedirs(dd["du_lieu"], exist_ok=True)
    tam = dd["scene_may_nay"] + ".tam"
    with open(tam, "w", encoding="utf-8") as f:
        f.write(noi_dung + "\n")
    os.replace(tam, dd["scene_may_nay"])
    ghi_log(f"Da tao scene OBS cho may nay: {dd['scene_may_nay']} "
            f"(Video Cam -> {video_cam_mix})")
    return {
        "file_scene": dd["scene_may_nay"],
        "video_cam_mix": video_cam_mix,
        "duong_dan": dd,
        "huong_dan": [
            "OBS: Scene Collection > Import > chon file scene vua tao "
            f"({dd['scene_may_nay']}), roi chon bo scene do (da gan san script).",
            "Neu chua thay script trong OBS Tools > Scripts, bam + chon "
            f"{dd['script_obs']} (chi add 1 lan).",
            "Nguon video trong scene ten dung 'Video Cam', TAT Loop, "
            "Render Delay ve 0; xoa/an nguon Audio Giong neu co.",
            "Kiem tra thu_muc_mux trong Tools > Scripts tro dung "
            f"{dd['thu_muc_mux']} (script tu suy tu vi tri cua no; "
            "log OBS khi nap ghi ro cac duong dan dang dung).",
        ],
    }


# ---------------- don video da dung trong da-mux (v1.6.2) ----------------
_MAU_FILE_MUX_DON = (
    re.compile(r"video-cam-mix-(\d+)\.mp4", re.IGNORECASE),
    re.compile(r"video-cam-v\d+\.mp4", re.IGNORECASE),
)


def _la_file_don_da_mux(ten):
    """File app/script OBS sinh trong da-mux duoc phep don: ban mix
    dung 1 lan, ban mux thuan cu, file tam dang ghep do. File khac
    (nguoi dung tu bo vao) khong dung toi."""
    t = ten.lower()
    return bool(_MAU_FILE_MUX_DON[0].fullmatch(ten)
                or _MAU_FILE_MUX_DON[1].fullmatch(ten)
                or t.endswith(".tam.mp4") or t.endswith(".tam.wav"))


def thong_tin_da_mux(thu_muc_mux=None):
    """Dung luong + so file hien co trong du-lieu/da-mux (chi tinh
    file thuong o cap tren cung, khong de quy)."""
    thu_muc = thu_muc_mux or THU_MUC_MUX
    so_file = 0
    tong_byte = 0
    try:
        ten_files = os.listdir(thu_muc)
    except OSError:
        ten_files = []
    for ten in ten_files:
        duong = os.path.join(thu_muc, ten)
        try:
            if os.path.isfile(duong):
                so_file += 1
                tong_byte += os.path.getsize(duong)
        except OSError:
            continue
    giu = _file_mix_moi_nhat(thu_muc)
    return {
        "thu_muc_mux": thu_muc,
        "so_file": so_file,
        "dung_luong_mb": round(tong_byte / 1048576.0, 1),
        "file_giu_lai": giu,
        "ten_file_giu_lai": os.path.basename(giu) if giu else None,
    }


def don_video_da_dung(thu_muc_mux=None):
    """Don video da dung/thua trong du-lieu/da-mux (v1.6.2).

    Script OBS da tu xoa ban mux sau moi vong live, nhung khi OBS
    khong chay/live da tat thi file thua + file tam con nam lai.
    Quy tac: xoa video-cam-mix-*.mp4 cu, video-cam-v*.mp4 va
    *.tam.mp4/*.tam.wav do; GIU file mix moi nhat (so lon nhat,
    khong rong) de OBS con file phat ngay khi mo. Chi quet cap tren
    cung cua da-mux nen khong bao gio dung toi du-lieu/video-cam.mp4
    goc, pool bien-tau/, giong nen hay state chong lap. File dang bi
    OBS khoa (Windows khong xoa duoc) thi bo qua + dem rieng, khong
    lam sap app. Tra ve so file da xoa + MB giai phong + so file
    chua xoa duoc, dong thoi ghi nhat ky ro."""
    thu_muc = thu_muc_mux or THU_MUC_MUX
    truoc = thong_tin_da_mux(thu_muc)
    giu = truoc["file_giu_lai"]
    giu_chuan = os.path.normcase(os.path.abspath(giu)) if giu else None
    da_xoa = 0
    byte_da_xoa = 0
    chua_xoa_duoc = 0
    try:
        ten_files = sorted(os.listdir(thu_muc))
    except OSError:
        ten_files = []
    _ung_vien = [t for t in ten_files if _la_file_don_da_mux(t)]
    ma_tt = tao_tien_trinh("Dọn video đã dùng", tong=len(_ung_vien),
                           don_vi="file")
    _da_quet = 0
    for ten in ten_files:
        if not _la_file_don_da_mux(ten):
            continue
        _da_quet += 1
        cap_nhat_tien_trinh(ma_tt, da_xong=_da_quet)
        duong = os.path.join(thu_muc, ten)
        if giu_chuan and os.path.normcase(os.path.abspath(duong)) == giu_chuan:
            continue
        try:
            if not os.path.isfile(duong):
                continue
            kich_thuoc = os.path.getsize(duong)
            os.remove(duong)
        except OSError:
            chua_xoa_duoc += 1
            continue
        da_xoa += 1
        byte_da_xoa += kich_thuoc
    ket_thuc_tien_trinh(ma_tt, ok=True)
    sau = thong_tin_da_mux(thu_muc)
    ket_qua = {
        "so_file_da_xoa": da_xoa,
        "dung_luong_giai_phong_mb": round(byte_da_xoa / 1048576.0, 1),
        "so_file_chua_xoa_duoc": chua_xoa_duoc,
        "file_giu_lai": sau["file_giu_lai"],
        "ten_file_giu_lai": sau["ten_file_giu_lai"],
        "da_mux_truoc": truoc,
        "da_mux_sau": sau,
    }
    dong_log = (
        f"Don video da dung trong da-mux: da xoa {da_xoa} file, "
        f"giai phong {ket_qua['dung_luong_giai_phong_mb']} MB"
        + (f", giu lai ban moi nhat {sau['ten_file_giu_lai']} de OBS "
           "phat ngay khi mo" if sau["ten_file_giu_lai"]
           else ", chua co ban mix nao de giu lai")
        + (f"; {chua_xoa_duoc} file chua xoa duoc (co the OBS dang "
           "khoa/dang phat, lan don sau se thu lai)"
           if chua_xoa_duoc else "")
        + ". Khong dung toi video-cam.mp4 goc, pool bien-tau hay state.")
    ghi_log(dong_log)
    ket_qua["thong_bao"] = dong_log
    return ket_qua


def tu_don_video_khi_mo_app():
    """Tu don video da dung 1 lan o luong nen khi mo app (v1.6.2),
    giu ban mix moi nhat. Tat bang APP_HOP_NHAT_KHONG_TU_DON=1
    (khi test). Loi don khong duoc lam sap app."""
    if os.environ.get("APP_HOP_NHAT_KHONG_TU_DON") == "1":
        ghi_log("Da tat tu don video khi mo app "
                "(APP_HOP_NHAT_KHONG_TU_DON=1).")
        return None
    try:
        return don_video_da_dung()
    except Exception as e:
        ghi_log(f"Tu don video khi mo app loi (bo qua, app van chay): {e}")
        return None




def _obs_dang_chay():
    """True neu obs64.exe dang chay tren Windows."""
    if os.name != "nt":
        return False
    try:
        p = subprocess.run(
            ["tasklist", "/FI", "IMAGENAME eq obs64.exe", "/NH"],
            capture_output=True, text=True, timeout=10,
            **_kw_khong_cua_so())
        return "obs64.exe" in (p.stdout or "").lower()
    except Exception:
        return False


def _sao_luu_file(duong):
    """Sao luu <file>.bak truoc khi sua (ini OBS/scene cu); tra duong
    backup hoac None neu file chua co."""
    if not os.path.isfile(duong):
        return None
    bak = duong + ".bak"
    try:
        shutil.copyfile(duong, bak)
        return bak
    except OSError:
        return None


def _cap_nhat_ini_obs(duong_ini, section, cap_nhat):
    """Cap nhat cac khoa trong 1 section cua file .ini OBS, giu nguyen
    cac section/dong khac. File chua co thi tao moi (user.ini OBS moi
    cai co the chua co); file da co thi sao luu .bak truoc khi sua.
    Ten section/khoa so khong phan biet hoa thuong/dau cach quanh []."""
    if os.path.isfile(duong_ini):
        _sao_luu_file(duong_ini)
        with open(duong_ini, encoding="utf-8-sig") as f:
            lines = f.read().splitlines()
    else:
        thu_muc = os.path.dirname(os.path.abspath(duong_ini))
        os.makedirs(thu_muc, exist_ok=True)
        lines = []
    out = []
    in_sec = False
    found_sec = False
    da_ghi = set()
    sec_hdr = f"[{section}]"
    for line in lines:
        s = line.strip()
        if s.startswith("[") and s.endswith("]"):
            if in_sec:
                for k, v in cap_nhat.items():
                    if k not in da_ghi:
                        out.append(f"{k}={v}")
                        da_ghi.add(k)
            in_sec = (s[1:-1].strip().lower() == section.lower())
            if in_sec:
                found_sec = True
            out.append(line)
            continue
        if in_sec and "=" in line and not s.startswith("#") and not s.startswith(";"):
            k = line.split("=", 1)[0].strip()
            khoa = next((kk for kk in cap_nhat
                         if kk.lower() == k.lower()), None)
            if khoa is not None:
                if khoa not in da_ghi:
                    out.append(f"{khoa}={cap_nhat[khoa]}")
                    da_ghi.add(khoa)
                continue
        out.append(line)
    if in_sec:
        for k, v in cap_nhat.items():
            if k not in da_ghi:
                out.append(f"{k}={v}")
                da_ghi.add(k)
    if not found_sec:
        out.append("")
        out.append(sec_hdr)
        for k, v in cap_nhat.items():
            out.append(f"{k}={v}")
    tam = duong_ini + ".tam"
    with open(tam, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(out) + "\n")
    os.replace(tam, duong_ini)
    return True


def _thu_muc_python_cho_obs():
    """Thu muc Python day du cho OBS ([Python] Path64bit): uu tien
    Python he thong tren PATH / py launcher, tranh python-nhung
    embeddable cua app (OBS khong nap script bang ban nhung duoc).
    Khong tim thay thi tra thu muc Python dang chay app."""
    ung_vien = []
    if os.path.basename(os.path.dirname(sys.executable)).lower() \
            != "python-nhung":
        ung_vien.append(sys.executable)
    for ten in ("python", "python3"):
        duong = shutil.which(ten)
        if duong:
            ung_vien.append(duong)
    # py launcher: hoi duong dan that cua Python 3.11/3.10/3.12
    for phien_ban in ("-3.11", "-3.10", "-3.12", "-3"):
        try:
            kq = subprocess.run(
                ["py", phien_ban, "-c",
                 "import sys; print(sys.executable)"],
                capture_output=True, text=True, timeout=15,
                **_kw_khong_cua_so())
            if kq.returncode == 0 and (kq.stdout or "").strip():
                ung_vien.append(kq.stdout.strip().splitlines()[-1].strip())
        except Exception:
            pass
    for duong in ung_vien:
        thu_muc = os.path.dirname(os.path.abspath(duong))
        if os.path.basename(thu_muc).lower() == "python-nhung":
            continue
        # Python day du: co Lib/ (thu vien chuan) canh exe
        if os.path.isdir(os.path.join(thu_muc, "Lib")):
            return thu_muc
    return os.path.dirname(os.path.abspath(sys.executable))


def _doc_khoa_ini(duong_ini, section, khoa):
    """Doc 1 khoa trong section cua file .ini OBS; None neu khong co."""
    try:
        with open(duong_ini, encoding="utf-8-sig") as f:
            lines = f.read().splitlines()
    except OSError:
        return None
    in_sec = False
    for line in lines:
        s = line.strip()
        if s.startswith("[") and s.endswith("]"):
            in_sec = (s[1:-1].strip().lower() == section.lower())
            continue
        if in_sec and "=" in line and not s.startswith(("#", ";")):
            k, v = line.split("=", 1)
            if k.strip().lower() == khoa.lower():
                return v.strip()
    return None


def _ghi_python_vao_ini_obs(duong_ini, py_dir):
    """Ghi [Python] Path64bit=<py_dir> vao global.ini OBS (escape
    backslash dung chuan ini OBS: moi \\ ghi thanh \\\\).
    Da co duong dan khac con hop le (thu muc ton tai, co Lib) thi
    GIU NGUYEN, khong ghi de. Tra ve dict mo ta ket qua."""
    hien_co = _doc_khoa_ini(duong_ini, "Python", "Path64bit")
    if hien_co:
        thu_muc_cu = hien_co.replace("\\\\", "\\")
        if os.path.isdir(thu_muc_cu) and os.path.isdir(
                os.path.join(thu_muc_cu, "Lib")):
            return {"path64bit": thu_muc_cu, "da_ghi": False,
                    "ghi_chu": "giu nguyen Path64bit hop le da co"}
    gia_tri = py_dir.replace("\\", "\\\\")
    # global.ini chua co thi tao moi (OBS se doc khi mo)
    if not os.path.isfile(duong_ini):
        os.makedirs(os.path.dirname(duong_ini), exist_ok=True)
        with open(duong_ini, "w", encoding="utf-8", newline="\n") as f:
            f.write("[Python]\nPath64bit=" + gia_tri + "\n")
    else:
        _cap_nhat_ini_obs(duong_ini, "Python", {"Path64bit": gia_tri})
    ghi_chu = "da ghi Path64bit vao global.ini (ban cu sao luu .bak)"
    if os.path.basename(os.path.normpath(py_dir)).lower() == "python-nhung":
        ghi_chu += (" - CANH BAO: day la Python nhung embeddable, OBS co "
                    "the khong nap duoc script; cai Python 3.11 day du "
                    "tu python.org roi bam cai lai")
    return {"path64bit": py_dir, "da_ghi": True, "ghi_chu": ghi_chu}



def cai_vao_obs(goc_app=None, bo_qua_kiem_tra_chay=False):
    """Cai thang bo scene + script obs-tron-app.py vao thu muc cau hinh
    OBS Studio (%APPDATA%/obs-studio) de mo OBS len la dung ngay."""
    if os.name != "nt":
        raise ValueError("Chi ho tro cai thang vao OBS tren Windows.")
    if not bo_qua_kiem_tra_chay and _obs_dang_chay():
        raise ValueError(
            "OBS Studio dang mo — dong OBS truoc khi bam 'Cai thang vao OBS' "
            "de OBS khong ghi de cau hinh khi thoat.")
    ma_tt = tao_tien_trinh("Chuẩn bị live: cài thẳng vào OBS")
    try:
        kq = tao_scene_obs(goc_app=goc_app)
        appdata = os.environ.get("APPDATA")
        if not appdata:
            raise RuntimeError("Khong tim thay bien moi truong APPDATA.")
        obs_dir = os.path.join(appdata, "obs-studio")
        scenes_dir = os.path.join(obs_dir, "basic", "scenes")
        os.makedirs(scenes_dir, exist_ok=True)
        ten_bo = "App Hop Nhat Chong Phat Lap"
        ten_file = "App_Hop_Nhat_Chong_Lap.json"
        dich_scene = os.path.join(scenes_dir, ten_file)
        with open(kq["file_scene"], encoding="utf-8") as f:
            scene = json.load(f)
        scene["name"] = ten_bo
        bak_scene = _sao_luu_file(dich_scene)
        tam = dich_scene + ".tam"
        with open(tam, "w", encoding="utf-8") as f:
            json.dump(scene, f, ensure_ascii=False, indent=2)
            f.write("\n")
        os.replace(tam, dich_scene)
        # OBS nap script Python can [Python] Path64bit trong global.ini
        # tro toi thu muc Python cai day du (co python311.dll + Lib).
        # Python nhung (embeddable) khong du de OBS nap script nen uu tien
        # Python he thong; khong co thi moi dung thu muc cua app.
        py_dir = _thu_muc_python_cho_obs()
        python_ini = _ghi_python_vao_ini_obs(
            os.path.join(obs_dir, "global.ini"), py_dir)
        _cap_nhat_ini_obs(os.path.join(obs_dir, "user.ini"), "Basic", {
            "SceneCollection": ten_bo,
            "SceneCollectionFile": ten_file,
        })
        _cap_nhat_ini_obs(os.path.join(obs_dir, "global.ini"), "Basic", {
            "SceneCollection": ten_bo,
            "SceneCollectionFile": ten_file,
        })
        ghi_log(f"Da cai thang scene + script vao OBS: {dich_scene} (mo OBS len la chon san bo '{ten_bo}').")
        ghi_log(f"Python cho OBS ([Python] Path64bit): "
                f"{python_ini['path64bit']} ({python_ini['ghi_chu']}).")
        kq["obs_python"] = python_ini
        kq["obs_scene_installed"] = dich_scene
        kq["obs_collection_name"] = ten_bo
        kq["obs_backup"] = [b for b in (
            bak_scene,
            os.path.join(obs_dir, "global.ini.bak")
            if os.path.isfile(os.path.join(obs_dir, "global.ini.bak"))
            else None,
            os.path.join(obs_dir, "user.ini.bak")
            if os.path.isfile(os.path.join(obs_dir, "user.ini.bak"))
            else None) if b]
        ket_thuc_tien_trinh(ma_tt, ok=True)
        return kq
    except Exception:
        ket_thuc_tien_trinh(ma_tt, ok=False)
        raise


def _tim_obs_exe():
    """Tim duong dan obs64.exe tren Windows (mac dinh C:\\Program Files\\obs-studio\\...)."""
    ung_vien = [
        r"C:\Program Files\obs-studio\bin\64bit\obs64.exe",
        os.path.join(os.environ.get("ProgramFiles", r"C:\Program Files"),
                     "obs-studio", "bin", "64bit", "obs64.exe"),
        os.path.join(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)"),
                     "obs-studio", "bin", "64bit", "obs64.exe"),
    ]
    trung_which = shutil.which("obs64") or shutil.which("obs64.exe")
    if trung_which:
        ung_vien.append(trung_which)
    for duong in ung_vien:
        if duong and os.path.isfile(duong):
            return duong
    return None


def mo_obs(tu_dong_cai_scene=True, goc_app=None):
    """Cai/cap nhat scene neu OBS dang tat roi mo OBS Studio kem co
    --collection "App Hop Nhat Chong Phat Lap" giong app OpenVoice cu."""
    if os.name != "nt":
        raise ValueError("Chi ho tro mo OBS tu app tren Windows.")
    obs_exe = _tim_obs_exe()
    if not obs_exe:
        raise RuntimeError(
            "Chua thay obs64.exe trong Program Files\\obs-studio\\bin\\64bit. "
            "Hay cai OBS Studio truoc roi bam lai.")
    ten_bo = "App Hop Nhat Chong Phat Lap"
    if _obs_dang_chay():
        ghi_log("OBS Studio dang mo san — OBS se bo qua co --collection khi "
                "dang chay. Dong OBS roi bam lai de tu ap dung Scene, hoac "
                f"chon tay trong OBS: Scene Collection -> '{ten_bo}'.")
        return {
            "da_mo": False,
            "dang_chay": True,
            "obs_exe": obs_exe,
            "obs_collection_name": ten_bo,
            "thong_bao": ("OBS Studio đang mở sẵn — đóng OBS rồi bấm lại "
                          "để áp dụng Scene tự động, hoặc chọn tay Scene "
                          f"Collection → '{ten_bo}' ngay trong OBS."),
        }
    kq_cai = None
    if tu_dong_cai_scene:
        kq_cai = cai_vao_obs(goc_app=goc_app, bo_qua_kiem_tra_chay=True)
    subprocess.Popen(
        [obs_exe, "--collection", ten_bo],
        cwd=os.path.dirname(obs_exe),
        close_fds=True)
    ghi_log(f"Da mo OBS Studio va ap dung Scene Collection '{ten_bo}'.")
    return {
        "da_mo": True,
        "dang_chay": False,
        "obs_exe": obs_exe,
        "obs_collection_name": ten_bo,
        "cai_obs": kq_cai,
        "thong_bao": (f"Đã cài & mở OBS Studio với bộ scene '{ten_bo}' "
                      "(gắn sẵn script obs-tron-app.py)."),
    }


def dong_goi_chuyen_may(duong_zip=None, gom_giong_mau=True, gom_bien_tau=False):
    """Dong goi cac file giong da ren xong + video-cam + bang doan thanh 1 file
    .zip de chuyen sang may khac. Co the goi ngay trong luc dang ren giong ke
    (bo qua file .tam va thu muc doan-tts dang ghi do)."""
    os.makedirs(THU_MUC_DU_LIEU, exist_ok=True)
    if not duong_zip:
        moc = time.strftime("%Y%m%d-%H%M%S")
        duong_zip = os.path.join(GOC_APP, f"goi-giong-da-ren-{moc}.zip")
    duong_zip = os.path.abspath(duong_zip)
    os.makedirs(os.path.dirname(duong_zip), exist_ok=True)
    tam_zip = duong_zip + ".tam"
    ds_tep = []  # (duong_that, arcname)

    def _them_file(src, arc):
        if not src or not os.path.isfile(src):
            return
        ten = os.path.basename(src).lower()
        if ".tam" in ten:
            return
        ds_tep.append((src, arc.replace("\\", "/")))

    def _them_thu_muc(thu_muc, arc_prefix, de_quy=False):
        if not os.path.isdir(thu_muc):
            return
        for entry in sorted(os.scandir(thu_muc), key=lambda e: e.name):
            if entry.is_file():
                _them_file(entry.path, f"{arc_prefix}/{entry.name}")
            elif de_quy and entry.is_dir() and not entry.name.startswith("_"):
                _them_thu_muc(entry.path, f"{arc_prefix}/{entry.name}", de_quy=True)

    # 1. Giong nen da ren trong du-lieu/giong/*.wav|*.json
    so_giong_nen = 0
    if os.path.isdir(THU_MUC_GIONG_NEN):
        for entry in sorted(os.scandir(THU_MUC_GIONG_NEN), key=lambda e: e.name):
            if entry.is_file() and entry.name.lower().endswith((".wav", ".json")):
                _them_file(entry.path, f"du-lieu/giong/{entry.name}")
                if entry.name.lower().endswith(".wav"):
                    so_giong_nen += 1

    # 2. Ban OpenVoice da ren
    so_ov_ren = 0
    if os.path.isdir(THU_MUC_REN_OV):
        for entry in sorted(os.scandir(THU_MUC_REN_OV), key=lambda e: e.name):
            if entry.is_file() and (entry.name.lower().endswith(".wav")
                                    or entry.name == ".nguon-video.json"):
                _them_file(entry.path, f"du-lieu/openvoice-ren/{entry.name}")
                if entry.name.lower().endswith(".wav"):
                    so_ov_ren += 1

    # 3. Video cam + bang doan + ket qua ghep khop (bo qua doan-tts tam)
    _them_file(FILE_VIDEO_CAM, "du-lieu/video-cam.mp4")
    for ten in ("doan-da-chep.json", "doan.json", "doan.txt",
                "audio-khop.wav", "video-khop.mp4"):
        _them_file(os.path.join(LAM_VIEC, ten), f"du-lieu/video-goc/{ten}")
    with KHOA:
        fg = DU_LIEU.get("file_goc")
    if fg and os.path.isfile(fg):
        fg_norm = os.path.normcase(os.path.abspath(fg))
        lam_norm = os.path.normcase(os.path.abspath(LAM_VIEC))
        if os.path.commonpath([fg_norm, lam_norm]) == lam_norm:
            _them_file(fg, f"du-lieu/video-goc/{os.path.basename(fg)}")

    # 4. Kho giong mau dung chung (tuy chon)
    if gom_giong_mau:
        _them_thu_muc(THU_MUC_GIONG, "du-lieu/giong/giong-mau", de_quy=False)
        _them_thu_muc(THU_MUC_MAU_OV, "du-lieu/mau-openvoice", de_quy=False)

    # 5. Pool 81 ban bien tau (tuy chon vi nang)
    if gom_bien_tau:
        _them_thu_muc(THU_MUC_BIEN_TAU, "du-lieu/bien-tau", de_quy=True)
        _them_file(FILE_STATE_TRON, "du-lieu/tron-mux-state.json")

    if not ds_tep:
        raise ValueError(
            "Chua co du lieu nao da ren (giong nen / OpenVoice / video-cam) "
            "de dong goi chuyen may.")

    manifest = {
        "phien_ban": PHIEN_BAN,
        "ngay_dong_goi": time.strftime("%Y-%m-%d %H:%M:%S"),
        "so_giong_nen": so_giong_nen,
        "so_openvoice_ren": so_ov_ren,
        "co_video_cam": os.path.isfile(FILE_VIDEO_CAM),
        "gom_giong_mau": bool(gom_giong_mau),
        "gom_bien_tau": bool(gom_bien_tau),
        "so_file": len(ds_tep),
    }
    media_ext = (".wav", ".mp4", ".mov", ".mkv", ".mp3", ".m4a", ".aac", ".ogg", ".flac")
    try:
        with zipfile.ZipFile(tam_zip, "w", allowZip64=True) as z:
            z.writestr(
                "goi-thong-tin.json",
                json.dumps(manifest, ensure_ascii=False, indent=2).encode("utf-8"),
                compress_type=zipfile.ZIP_DEFLATED)
            for src, arc in ds_tep:
                kieu = (zipfile.ZIP_STORED
                        if src.lower().endswith(media_ext)
                        else zipfile.ZIP_DEFLATED)
                z.write(src, arc, compress_type=kieu)
        os.replace(tam_zip, duong_zip)
    except BaseException:
        _xoa_file_an_toan(tam_zip)
        raise

    mb = round(os.path.getsize(duong_zip) / 1048576.0, 1)
    ghi_log(f"Da dong goi {len(ds_tep)} file ({so_giong_nen} giong nen, "
            f"{so_ov_ren} ban OpenVoice, {mb} MB) -> {duong_zip}")
    return {
        "file_zip": duong_zip,
        "ten_file": os.path.basename(duong_zip),
        "dung_luong_mb": mb,
        "so_file": len(ds_tep),
        "so_giong_nen": so_giong_nen,
        "so_openvoice_ren": so_ov_ren,
        "co_video_cam": os.path.isfile(FILE_VIDEO_CAM),
    }


def nhap_goi_chuyen_may(duong_zip, don_cu=True):
    """Nhap goi .zip da dong goi tu may khac vao du-lieu/ va nap lai ngay."""
    if not duong_zip or not os.path.isfile(duong_zip):
        raise ValueError(f"Khong thay file zip: {duong_zip}")
    if not zipfile.is_zipfile(duong_zip):
        raise ValueError("File chon khong phai file zip hop le.")
    cho_phep = ("du-lieu/giong/", "du-lieu/openvoice-ren/", "du-lieu/video-goc/",
                "du-lieu/mau-openvoice/", "du-lieu/bien-tau/")
    tep_don = ("du-lieu/video-cam.mp4", "du-lieu/tron-mux-state.json")
    hop_le = []
    with zipfile.ZipFile(duong_zip, "r") as z:
        for info in z.infolist():
            if info.is_dir():
                continue
            # Chan symlink / zip traversal
            if (info.external_attr >> 16) & 0o170000 == 0o120000:
                continue
            ten = info.filename.replace("\\", "/").lstrip("/")
            if ".." in ten.split("/"):
                continue
            if ten in tep_don or any(ten.startswith(p) for p in cho_phep):
                hop_le.append((info, ten))
        if not hop_le:
            raise ValueError(
                "Goi zip khong chua thu muc du-lieu/ hop le cua App Hop Nhat.")
        if don_cu:
            don_du_lieu_video_cu(giu_file=None, xoa_ca_da_chep=True)
        goc_real = os.path.dirname(os.path.realpath(THU_MUC_DU_LIEU))
        da_nhap = 0
        for info, ten in hop_le:
            dich = os.path.realpath(os.path.join(goc_real, ten))
            if os.path.commonpath([dich, goc_real]) != goc_real:
                continue
            os.makedirs(os.path.dirname(dich), exist_ok=True)
            tam = dich + ".tam-nhap"
            with z.open(info, "r") as src, open(tam, "wb") as out:
                shutil.copyfileobj(src, out, 1024 * 1024)
            os.replace(tam, dich)
            da_nhap += 1
    khoi_phuc_du_lieu()
    ghi_log(f"Da nhap xong goi tu may khac ({da_nhap} file) tu {os.path.basename(duong_zip)}.")
    return {"so_file": da_nhap, "giong_nen": danh_sach_giong_nen()}

def trang_thai_live(bien_tau=None, state=None):
    """Doc state chong lap du-lieu/tron-mux-state.json (script OBS ghi)
    + pool bien-tau, tinh vong sach con lai theo cong thuc da xac minh
    tu code v1.3.14: int(((tong cap - cap da dung) // (so doan - 1))
    x 0,56), tong cap = tong cac giong (so doan - 1) x ban x (ban - 1)."""
    if state is None:
        state = _doc_state_tron()
    if bien_tau is None:
        bien_tau = trang_thai_bien_tau()
    # Che do phat (v1.1): cau hinh da luu + che do hieu luc suy tu pool
    # (khop logic xac_dinh_che_do trong script OBS).
    che_do_cau_hinh = doc_cau_hinh_phat()
    tong_ban = sum(n["so_ban"] for n in bien_tau["nhom"])
    trung_binh_ban = (tong_ban / len(bien_tau["nhom"])
                      if bien_tau["nhom"] else 0)
    if che_do_cau_hinh in ("nguyen-ban", "tron-doan"):
        che_do_hieu_luc = che_do_cau_hinh
    elif bien_tau["nhom"]:
        # v1.2 tu-dong = theo nhan tung giong, khong con 1 che do chung
        # cho ca pool; chi tiet tung giong o bien_tau.nhom[].che_do_ap_dung.
        che_do_hieu_luc = "theo-nhan"
    else:
        che_do_hieu_luc = None
    so_ban_da_phat = len(state.get("ban_da_phat") or [])
    so_doan = state.get("so_doan") or 0
    cap_da_dung = len(state.get("cap_da_dung") or [])
    vong_sach_con = None
    if so_doan and so_doan > 1 and bien_tau["nhom"]:
        tong_cap = sum((so_doan - 1) * n["so_ban"] * (n["so_ban"] - 1)
                       for n in bien_tau["nhom"])
        vong_sach_con = int(((tong_cap - cap_da_dung)
                             // (so_doan - 1)) * 0.56)
    # Tong vong sach con lai cong don tung giong pool lan (v1.2):
    # omnivoice = ban chua phat (chac chan), openvoice = uoc tinh
    # nguon/vi tri chua dung. Quy ra gio theo do dai video (state ghi,
    # chua co thi lay do dai ban bien tau dai nhat).
    tong_vong_sach_con = bien_tau.get("tong_vong_sach_con", 0)
    do_dai_video = state.get("thoi_luong") or max(
        (n["thoi_luong_giay"] for n in bien_tau["nhom"]), default=0)
    gio_sach_con = (round(tong_vong_sach_con * do_dai_video / 3600.0, 1)
                    if do_dai_video else None)
    return {
        "tong_vong_sach_con": tong_vong_sach_con,
        "gio_sach_con": gio_sach_con,
        "co_state": bool(state),
        "so_tron_tiep": state.get("so_tron_tiep"),
        "da_tron_xong": state.get("da_tron_xong"),
        "so_doan": so_doan,
        "thoi_luong_giay": state.get("thoi_luong"),
        "cap_da_dung": cap_da_dung,
        "pattern_da_dung": len(state.get("hash_pattern") or []),
        "luot_dung_nhom": state.get("luot_dung_nhom") or {},
        "vong_sach_con": vong_sach_con,
        "che_do_cau_hinh": che_do_cau_hinh,
        "che_do_hieu_luc": che_do_hieu_luc,
        "tong_ban": tong_ban,
        "trung_binh_ban_moi_giong": round(trung_binh_ban, 1),
        "so_ban_da_phat": so_ban_da_phat,
        "vong_nguyen_ban_con": max(0, tong_ban - so_ban_da_phat),
        "so_chu_ky_nguyen_ban": state.get("so_chu_ky_nguyen_ban") or 0,
        "bien_tau": bien_tau,
        "co_video_cam": os.path.isfile(os.path.join(THU_MUC_DU_LIEU, "video-cam.mp4")),
        "thu_muc_mux": THU_MUC_MUX,
        "da_mux": thong_tin_da_mux(),
    }


# ---------------- giao dien web ----------------
TRANG_HTML = """<!DOCTYPE html>
<html lang="vi"><head><meta charset="utf-8">
<title>App hop nhat - chong phat lap + doi giong</title>
<style>
 body{font-family:system-ui,sans-serif;max-width:900px;margin:24px auto;padding:0 16px;line-height:1.5;color:#1a1a1a;background:#fff}
 @media (max-width:640px){body{padding:0 10px}button{width:100%;margin:4px 0}
  .tab{display:block;border-radius:8px;margin:4px 0;text-align:center}
  table{font-size:14px}td input{min-width:120px}}
 h1{font-size:22px} h2{font-size:17px;margin-top:28px;border-bottom:2px solid #ddd;padding-bottom:4px}
 button{background:#0B6B4F;color:#fff;border:0;border-radius:6px;padding:9px 16px;font-size:15px;cursor:pointer}
 button:disabled{background:#aaa;cursor:wait}
 input[type=text],textarea,select{width:100%;padding:8px;border:1px solid #bbb;border-radius:6px;font-size:15px}
 table{width:100%;border-collapse:collapse} td,th{border-bottom:1px solid #eee;padding:5px;vertical-align:top}
 td input{width:100%;padding:6px;border:1px solid #ccc;border-radius:4px}
 #log{background:#111;color:#9f9;padding:12px;border-radius:8px;height:180px;overflow:auto;
      font-family:monospace;font-size:13px;white-space:pre-wrap}
 .giong{display:flex;align-items:center;gap:10px;padding:6px 0;border-bottom:1px solid #eee}
 .tab{display:inline-block;padding:8px 14px;border:1px solid #bbb;border-bottom:0;border-radius:8px 8px 0 0;cursor:pointer}
 .tab.chon{background:#0B6B4F;color:#fff}
 .hop{border:1px solid #bbb;border-radius:0 8px 8px 8px;padding:14px}
 .nho{color:#3d3d3d;font-size:14px}
 .chu-thich{color:#333;font-size:14px;margin:4px 0 12px 2px}
 .chu-thich b{color:#000}
 label{font-size:16px}
 input[type=checkbox],input[type=radio]{width:18px;height:18px;vertical-align:-3px}
 .canh-bao{background:#fff3cd;border:1px solid #d9a400;border-radius:8px;padding:10px 14px}
 .muc{background:#f4f7f5;border:1px solid #cfd8d2;border-radius:8px;padding:12px 16px;margin:12px 0}
</style></head><body>
<h1>Thanh.ngvt (thanh.ngvt.dg) - App hop nhat v1.7.1 (ban web du phong)</h1>
<p class="nho">Chuan bi video goc sach (ro tieng, khong nhac nen) -> tao giong
-> nhan 81 ban DSP/giong -> phat live bang OBS (nguyen ban / tron doan).</p>
<div>
 <span class="tab chon" id="tabbtn-chuan-bi" onclick="doiTabChinh('chuan-bi')">1. Chuan bi</span>
 <span class="tab" id="tabbtn-tao-giong" onclick="doiTabChinh('tao-giong')">2. Tao giong</span>
 <span class="tab" id="tabbtn-nhan-ban" onclick="doiTabChinh('nhan-ban')">3. Nhan ban</span>
 <span class="tab" id="tabbtn-phat-live" onclick="doiTabChinh('phat-live')">4. Phat live</span>
</div>

<div id="tab-chuan-bi" class="tab-chinh">
<h2>Chuan bi: video / audio goc</h2>
<div class="muc"><b>Buoc 1a — Chon file video/audio goc</b>
<p class="chu-thich">Video goc sach, ro tieng, khong nhac nen. App se
chep loi thanh bang doan co moc thoi gian, dong thoi copy video thanh
du-lieu/video-cam.mp4 cho OBS dung khi live.</p>
<input type="file" id="fileVideo" accept="video/*,audio/*"></div>
<div class="muc"><b>Buoc 1b — Model chep loi (Whisper)</b>
<p class="chu-thich">Mac dinh <b>large-v3</b> — che do <b>lau nhat
nhung chinh xac nhat</b> (ten san pham, so tien it sai), lan dau tai
model khoang 3GB. Muon nhanh thi chon <b>medium</b> hoac <b>small</b>
(nhanh hon, de sai ten san pham/so tien hon). Moi khau chep loi trong
app (chep loi video, chep loi mau clone, cham diem giong) deu mac dinh
large-v3.</p>
<label>Model chep loi:
 <select id="modelAsr" style="width:auto">
  <option value="large-v3" selected>large-v3 (mac dinh: lau nhat, chinh xac nhat)</option>
  <option value="medium">medium (nhanh hon)</option>
  <option value="small">small (nhanh nhat, kem chinh xac)</option>
 </select></label>
<button id="nutChep" onclick="chepLoi()">Chep loi</button>
<p class="chu-thich">Bam xong cho bang doan hien ben duoi roi sua text
sai (ten san pham, so tien). Bang doan tu luu, tat app mo lai khong mat.</p></div>
<div id="bangDoan"></div>

</div>
<div id="tab-tao-giong" class="tab-chinh" style="display:none">
<h2>Tao giong: chon hoac clone (OmniVoice, hop video khong lo mat)</h2>
<span class="tab chon" id="tabCoSan" onclick="doiTab(true)">Giong co san (nghe va chon)</span>
<span class="tab" id="tabClone" onclick="doiTab(false)">Clone giong cua minh</span>
<div class="hop" id="hopCoSan">
 <label><b>So giong can tao</b> (mac dinh 8, nhap 1-50):
 <input type="number" id="soGiong" value="8" min="1" max="50" style="width:80px"></label>
 <p class="chu-thich">Tao cang nhieu giong thi pool phat cang lon,
 live sach cang lau (moi giong nhan 81 ban = 81 vong sach). Tao
 them luc nao cung duoc, khong xoa giong cu.</p>
 <b>Gioi tinh giong:</b>
 <label><input type="radio" name="gioiTinh" value="nu" checked> Nu</label>
 <label><input type="radio" name="gioiTinh" value="nam"> Nam</label>
 <label><input type="radio" name="gioiTinh" value="ca-hai"> Ca hai</label>
 <p class="chu-thich">Yeu cau giong nu/nam cho model (chua kiem chung
 do on dinh tieng Viet - nghe thu roi xoa giong khong on). Ca hai =
 khong yeu cau, giong ngau nhien.</p>
 <button id="nutTaoGiong" onclick="taoGiong()">Tao giong mau</button>
 <p class="chu-thich">Moi giong tao xong duoc <b>cham diem tu dong
 0-10</b> (Whisper large-v3 nghe lai cau mau do ro chu + kiem tra vo tieng/
 khoang lang/do lon), hay nhat xep len dau. Diem la danh gia tu dong
 do ro chu — <b>Dat nghe va xoa giong khong ung la quyet dinh
 cuoi</b>. Giong con lai mac dinh tick dung het; bo tick neu muon
 loai tam 1 giong khoi lan doc nay.</p>
 <div id="dsGiong"></div>
</div>
<div class="hop" id="hopClone" style="display:none">
 <p class="nho">File mau 3-10 giay, tieng Viet, sach tieng on, chi dung giong ma ban co quyen dung.</p>
 <input type="file" id="fileMau" accept="audio/*,video/*">
 <p class="chu-thich">Mau giong that 3-10 giay, tieng Viet, sach tieng
 on. Lay doan co lay hoi, noi tu nhien nhu live thi giong clone bot
 giong long tieng hon mau phong thu sach.</p>
 <button id="nutChepMau" onclick="chepLoiMau()">Chep loi mau tu dong</button>
 <p class="chu-thich">App tu nghe bang Whisper large-v3 (lau nhat,
 chinh xac nhat) va dien loi thoai cua file mau vao o duoi. Bat buoc
 kiem tra lai tung chu: loi thoai sai thi giong clone se doc sai theo.</p>
 <p><b>Loi thoai cua file mau</b> (go dung tung chu, hoac bam nut tren roi sua lai):</p>
 <textarea id="loiMau" rows="2"></textarea>
</div>

<h2>Doc + ghep khop</h2>
<label><input type="checkbox" id="giuNen">
<b>Giu nhac/hieu ung o khoang lang cua video goc</b> (mac dinh TAT)</label>
<p class="chu-thich">Tat: khoang khong co loi thoai la im lang (sach,
nen dung khi video goc khong nhac nen). Bat: giu nhac/hieu ung goc o
khoang lang, chi thay phan loi thoai. Chi bat khi video goc co nhac
nen/hieu ung chen ma ban muon giu.</p>
<button id="nutDoc" onclick="docVaGhep()">Doc bang tat ca giong da tick + ghep khop</button>
<p class="chu-thich">Doc tung doan dung moc thoi gian goc bang MOI
giong con lai da tick (clone thi 1 giong), moi giong thanh 1 giong
nen kem nhan OmniVoice + diem vao pool phat. Doc o muc chat luong cao
nhat (num_step 32 — lau hon, giong hay hon). Video-khop.mp4 xem
ngay ben duoi la ban cua giong doc cuoi cung.</p>
<div id="ketQua"></div>

<div class="hop" style="margin-top:14px">
 <h3 style="margin-top:0">OpenVoice (video lo mat) — ren mau giong</h3>
 <p class="chu-thich">Doi giong audio goc o tab Chuan bi sang tung mau
 giong dich (chi dung giong nguoi trong team, co dong y). Ren o
 <b>cao do 0</b> de qua tab Nhan ban nhan 81 ban DSP. App tu lo phan
 con lai: ban phat dung 1 lan roi xoa, mux just-in-time luc live,
 DSP gom san cac muc cao do — khong co o tick nao phai chon.</p>
 <div id="trangThaiOpenVoice"><p class="nho">Dang kiem tra OpenVoice...</p></div>
 <button id="nutCaiOV" onclick="caiOpenVoice()">Cai OpenVoice (lan dau)</button>
 <p class="chu-thich">Chi bam lan dau (hoac khi bao chua cai): app tu
 tai ma nguon OpenVoice + checkpoint V2 (khoang 125MB) ve C:\\openvoice
 va cai goi phu. Da cai roi thi bo qua, khong tai lai. Can mang.</p>
 <div class="muc"><b>Mau giong dich</b> (10-30 giay/mau, sach tieng on)
 <p class="chu-thich">Mau co san cua panel cu tu hien o danh sach duoi.
 Them mau moi: chon 1 hay nhieu file roi bam Them mau. Tick cac mau
 muon ren.</p>
 <input type="file" id="fileMauOV" accept="audio/*,video/*" multiple>
 <button id="nutThemMauOV" onclick="themMauOpenVoice()">Them mau</button>
 <div id="dsMauOV"></div></div>
 <label><b>Do manh doi giong (tau): <span id="tauGiaTri">0,30</span></b></label>
 <input type="range" id="tauOV" min="0.1" max="0.7" step="0.05" value="0.3"
  style="width:100%" oninput="document.getElementById('tauGiaTri').textContent=
  parseFloat(this.value).toFixed(2).replace('.',',')">
 <p class="chu-thich">0,1 = nhe (con giong goc nhieu), 0,7 = manh
 (giong dich ro, de meo/robot). Mac dinh 0,30 vua; thu 0,3 truoc,
 nghe chua du khac thi tang dan.</p>
 <button id="nutRenOV" onclick="renOpenVoice()">Ren mau OpenVoice</button>
 <button id="nutDungViec" onclick="dungViec()">Dung ren</button>
 <p class="chu-thich">Ren tung mau da tick tu audio goc tab Chuan bi.
 Video 30 phut moi mau vai phut tren GPU. Dung giua chung khong de
 file do dang; mau ren xong truoc do van giu.</p>
 <div id="dsDaRenOV"></div>
 <button id="nutLuuOV" onclick="luuGiongOpenVoice()">Luu mau da tick thanh giong nen</button>
 <p class="chu-thich">Nghe tung ban da ren o tren, tick ban hay nhat
 roi bam nut nay: app luu thanh giong nen kem nhan OpenVoice, qua
 tab Nhan ban nhan 81 ban DSP ngay duoc.</p>
</div>
</div>

<div id="tab-nhan-ban" class="tab-chinh" style="display:none">
<h2>Nhan ban DSP: moi giong 81 ban bien the</h2>
<p class="nho">Moi giong nen nhan thanh 81 ban (9 cao do x 9 do lech f0,
giu nguyen thoi luong) vao du-lieu/bien-tau/&lt;giong&gt;/. Moi giong co
<b>nhan nguon</b> de script OBS nhan ra: <b>OmniVoice</b> (tu gan khi doc
trong app) phat NGUYEN BAN tung vong khong tron; <b>OpenVoice</b> tron
doan 60s. Giong tha tay vao du-lieu/giong/ chua co nhan thi chon nhan o
danh sach duoi day truoc khi nhan ban (hoac gan bo sung o bang bien tau /
tab Phat live). Gio sach uoc tinh = so ban x do dai video x so giong
(video 30 phut: 40,5 gio/giong).</p>
<div id="dsGiongNen">Dang tai danh sach giong nen...</div>
<label><b>So ban moi giong</b> (mac dinh 81 = toi da):
 <input type="number" id="soBan" value="81" min="1" max="81" style="width:80px"></label>
<p class="chu-thich">81 ban = 81 vong sach cho giong do. Chi giam khi
muon ren thu nhanh nghe chat luong; live that de nguyen 81.</p>
<button id="nutNhanBan" onclick="nhanBan()">Nhan ban giong da chon</button>
<p class="chu-thich">Tick 1 giong nen o danh sach tren (kiem tra nhan
OmniVoice/OpenVoice canh ten giong truoc), roi bam nut nay. Video 30
phut uoc tinh ~40 phut CPU va ~4,7GB moi giong — app kiem tra o trong
truoc khi ren.</p>
<button id="nutNhanBanTatCa" onclick="nhanBanTatCa()">Nhan ban TAT CA giong nen</button>
<p class="chu-thich">Nhan 81 ban cho moi giong nen con lai (dung het
pool). Video 30 phut uoc tinh ~40 phut + ~4,7GB moi giong — app kiem
tra o trong tung giong truoc khi ren.</p>
<button onclick="taiGiongNen()">Tai lai danh sach</button>
<p class="chu-thich">Bam sau khi tha them file giong .wav vao
du-lieu/giong/ bang tay de danh sach hien giong moi.</p>
<div id="trangThaiBienTau"></div>
</div>

<div id="tab-phat-live" class="tab-chinh" style="display:none">
<h2>Phat live: che do phat + trang thai chong lap + gan OBS</h2>
<h3>Che do phat</h3>
<label><input type="radio" name="cheDoPhat" value="tu-dong"
 onchange="doiCheDoPhat(this.value)"> <b>Tu dong theo nhan giong</b>
 (khuyen dung: script OBS doc nhan nguon tung giong — giong
 <b>OmniVoice</b> phat nguyen ban khong tron, giong <b>OpenVoice</b>
 tron doan 60s, giong chua gan nhan thi theo nguong pool 30 ban/giong.
 Pool lan 2 loai van dung tung vong)</label><br>
<label><input type="radio" name="cheDoPhat" value="nguyen-ban"
 onchange="doiCheDoPhat(this.value)"> <b>Nguyen ban</b> — moi vong phat
 nguyen 1 ban bien tau chua phat. Dung cho <b>OmniVoice + DSP</b>
 (nhieu giong x 81 ban, pool cuc lon, khong can tron doan)</label><br>
<label><input type="radio" name="cheDoPhat" value="tron-doan"
 onchange="doiCheDoPhat(this.value)"> <b>Tron doan 60s</b> — ghep doan
 just-in-time. Chi cho <b>OpenVoice</b> pool mau nho</label>
<p class="nho">Doi che do / gan nhan o day co hieu luc <b>vong ke
tiep</b>, khong can dung OBS, khong can add lai script. Bang duoi day
liet ke tung giong trong pool kem nhan engine va che do script OBS se
ap cho giong do; giong <b>chua-ro</b> hay gan nhan ngay tai bang.</p>
<button onclick="taiLive()">Tai trang thai live</button>
<p class="chu-thich">Doc lai pool + state chong lap ngay luc nay (sau
khi gan nhan, nhan ban xong, hoac dang live muon xem con bao nhieu
vong sach).</p>
<div id="liveTrangThai"><p class="nho">Bam nut tren de xem pool ban DSP,
so ban da phat, vong con lai.</p></div>
<div class="muc"><b>Don video da dung (du-lieu/da-mux)</b>
<p class="chu-thich">App tu don 1 lan khi mo app va script OBS tu xoa ban
mux sau moi vong live. Bam nut nay de don ngay file mix cu + file tam con
nam lai khi OBS khong chay. <b>Giu lai ban mix moi nhat</b> de OBS con file
phat ngay khi mo; <b>khong xoa</b> video goc du-lieu/video-cam.mp4, pool
giong bien-tau hay state chong lap. File dang bi OBS khoa se bo qua.</p>
<p id="daMuxTrangThai" class="nho">Dung luong da-mux: bam Tai trang thai
live de xem.</p>
<button id="nutDonVideo" onclick="donVideoDaDung()">Don video da dung ngay</button>
<div id="donVideoKetQua"></div></div>
<h3>Cach gan OBS (lam 1 lan)</h3>
<div class="muc"><b>Tao scene OBS cho may nay</b>
<p class="chu-thich">Scene mau <b>obs/scene-mau.json</b> con duong dan cu
C:\\OBS-AntiReplay cua panel cu, import nguyen tren may moi/thu muc khac
la sai duong dan. Bam nut nay app sinh <b>du-lieu/scene-obs-may-nay.json</b>
voi duong dan that cua thu muc app nay (Video Cam, shader, overlay,
grain, man hinh nghi). Chuyen may/chuyen thu muc thi bam lai nut nay
roi import lai.</p>
<button id="nutTaoScene" onclick="taoSceneObs()">Tao scene OBS cho may nay</button>
<div id="sceneObsKetQua"></div></div>
<ol>
 <li>Video goc da tu copy thanh <b>du-lieu/video-cam.mp4</b> khi chep loi
 (chua co thi copy tay video goc vao dung duong dan do). Day la file
 script OBS ghep tieng vao, KHONG phai file Video Cam phat thang.</li>
 <li>OBS: <b>Scene Collection -&gt; Import</b> -&gt; chon file scene vua
 tao o tren (<b>du-lieu/scene-obs-may-nay.json</b>), roi chon bo scene do.</li>
 <li>OBS: Tools (Cong cu) -&gt; Scripts -&gt; + -&gt; chon
 <b>obs/obs-tron-app.py</b> trong thu muc app nay. <b>Chi add 1 lan</b>:
 app cap nhat file script tai cho cung duong dan thi OBS tu nap ban moi
 khi khoi dong lai, hoac bam nut <b>Reload</b> trong hop Scripts — khong
 phai add lai, cai dat script duoc giu nguyen. Chi add lai khi doi thu
 muc app. thu_muc_mux script tu suy la du-lieu/da-mux cua app nay; log
 OBS khi nap ghi ro cac duong dan dang dung de doi chieu.</li>
 <li>Nguon video trong scene ten dung <b>Video Cam</b> (script tim theo
 ten nay), tro file mix trong du-lieu/da-mux: TAT Loop, Render Delay
 ve 0. XOA hoac AN nguon <b>Audio Giong</b> (tieng nam trong file mix).</li>
 <li>Mo OBS truoc live vai phut de ban phat #1 san sang (Video Cam den
 toi khi mux xong roi tu tro vao ban #1).</li>
</ol>
<p class="nho">File giong mau goc khong bao gio phat thang; ban DSP duoc
mux nguyen ban (che do nguyen ban) hoac lam nguon tron doan (che do tron
doan). State chong lap: du-lieu/tron-mux-state.json - dung xoa tay,
xoa la mat lich su chong lap.</p>
</div>

<h2>Nhat ky</h2>
<div id="tienTrinh"></div>
<div id="log"></div>

<h2>Test bug (bao loi)</h2>
<p class="nho">Moi loi cua app va script OBS tu dong ghi 1 file vao thu
muc <b>test bug</b> canh mo-app.bat. Khi bao loi, bam nut duoi day tai
1 file zip gui cho Muse la du (khong can chup man hinh nhat ky).
Giai nen ban app moi de len KHONG xoa thu muc test bug.</p>
<p>So file loi dang co: <b id="soFileLoi">?</b>
<button onclick="taiTestBug()">Tai lai so file loi</button>
<a href="/api/test-bug.zip" download><button type="button">Tai goi test bug (.zip)</button></a></p>

<script>
let cum = [], dungClone = false, tenFileMau = null;
function esc(x) { return String(x ?? '').replace(/&/g,'&amp;')
  .replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;')
  .replace(/'/g,'&#39;'); }
let henLuuTimer = null;
function henLuu() {
  clearTimeout(henLuuTimer);
  henLuuTimer = setTimeout(async () => {
    cum.forEach((d,i) => { const o = document.getElementById('doan'+i);
      if (o) d.text = o.value; });
    try { await fetch('/api/luu-doan', {method:'POST',
      headers:{'Content-Type':'application/json'},
      body:JSON.stringify({cum:cum})}); } catch(e) {}
  }, 600);
}
async function taiDoanDaLuu() {
  try {
    const r = await fetch('/api/doan-da-luu'); const j = await r.json();
    if (j.ok && j.cum && j.cum.length) {
      cum = j.cum; veBangDoan();
      const ghi = document.createElement('p'); ghi.className = 'nho';
      ghi.textContent = 'Da khoi phuc bang doan tu lan chay truoc' +
        (j.ten_file ? ' (' + j.ten_file + ')' : '') +
        ' - sua tiep hoac qua tab Tao giong, khong phai chep loi lai.';
      document.getElementById('bangDoan').prepend(ghi);
    }
  } catch(e) {}
}

async function taiLen(file) {
  const r = await fetch('/api/tai-len?ten=' + encodeURIComponent(file.name),
    {method:'POST', body:file});
  const j = await r.json();
  if (!j.ok) throw new Error(j.loi || 'tai len loi');
  return j.ten;
}
async function goiApi(duong, duLieu) {
  const r = await fetch(duong, {method:'POST',
    headers:{'Content-Type':'application/json'}, body:JSON.stringify(duLieu)});
  const j = await r.json();
  if (!j.ok) { alert(j.loi || 'co loi'); return null; }
  return j;
}
async function choXong() {
  let loiMang = 0;
  while (true) {
    let j;
    try {
      const r = await fetch('/api/trang-thai'); j = await r.json();
      loiMang = 0;
    } catch(e) {
      if (++loiMang >= 10) throw new Error(
        'Mat ket noi toi app - kiem tra cua so app con mo khong.');
      await new Promise(s => setTimeout(s, 800)); continue;
    }
    document.getElementById('log').textContent = j.log.join('\\n');
    const tt = document.getElementById('tienTrinh');
    tt.innerHTML = (j.tien_trinh || []).map(m => {
      const pct = m.phan_tram;
      const chiTiet = m.trang_thai === 'hoan-thanh' ? 'Hoan thanh'
        : m.trang_thai === 'loi' ? 'Loi'
        : pct !== null ? Math.round(pct) + '%' +
            (m.eta ? ' - con khoang ' + m.eta : '')
        : 'Dang chay... da chay ' + (m.da_chay || '');
      const bar = pct !== null
        ? `<progress value="${pct}" max="100" style="width:100%"></progress>`
        : '<progress style="width:100%"></progress>';
      return `<div class="muc"><b>${esc(m.ten)}</b> - ${esc(chiTiet)}${bar}</div>`;
    }).join('');
    const log = document.getElementById('log'); log.scrollTop = log.scrollHeight;
    if (!j.dang_chay && j.xong) return j.xong;
    await new Promise(s => setTimeout(s, 800));
  }
}
function khoaNut(khoa) {
  ['nutChep','nutTaoGiong','nutDoc','nutChepMau','nutNhanBan',
    'nutCaiOV','nutThemMauOV','nutRenOV','nutLuuOV','nutNhanBanTatCa',
    'nutDonVideo','nutTaoScene'].forEach(id => {
      const o = document.getElementById(id); if (o) o.disabled = khoa; });
  document.querySelectorAll('.nutXoaGiong,.oGanNhan').forEach(
    o => o.disabled = khoa);
}
async function chepLoi() {
  const f = document.getElementById('fileVideo').files[0];
  if (!f) { alert('Chon file video/audio truoc da'); return; }
  khoaNut(true);
  try {
    const ten = await taiLen(f);
    if (!await goiApi('/api/chep-loi',
        {ten:ten, model:document.getElementById('modelAsr').value})) return;
    const xong = await choXong();
    if (xong.ok) { cum = xong.ket_qua.cum; veBangDoan(); }
  } catch(e) { alert(e.message); } finally { khoaNut(false); }
}
function veBangDoan() {
  let h = '<p class="nho">Sua text neu ASR nghe sai (ten san pham, so tien) roi moi doc.</p><table>';
  cum.forEach((d,i) => {
    h += `<tr><td style="white-space:nowrap">${Number(d.start).toFixed(2)}s</td>
      <td style="white-space:nowrap">${(Number(d.end)-Number(d.start)).toFixed(2)}s</td>
      <td><input id="doan${i}" oninput="henLuu()" value="${esc(d.text)}"></td></tr>`;
  });
  document.getElementById('bangDoan').innerHTML = h + '</table>';
}
function doiTab(coSan) {
  dungClone = !coSan;
  document.getElementById('hopCoSan').style.display = coSan ? '' : 'none';
  document.getElementById('hopClone').style.display = coSan ? 'none' : '';
  document.getElementById('tabCoSan').className = 'tab' + (coSan ? ' chon' : '');
  document.getElementById('tabClone').className = 'tab' + (coSan ? '' : ' chon');
}
async function taiDsGiong() {
  const r = await fetch('/api/giong-co-san'); const j = await r.json();
  let h = '';
  j.giong.forEach(g => {
    h += `<div class="giong"><input type="checkbox" class="giongMau" ` +
      `value="${esc(g.ten)}" checked> <b>${esc(g.ten)}</b> ` +
      `<span class="nho">diem tu dong: <b>${g.diem !== null && g.diem !== undefined ? esc(g.diem) + '/10' : 'chua cham'}</b></span> ` +
      `<audio controls src="/api/file/giong/giong-mau/${encodeURIComponent(g.ten)}"></audio> ` +
      `<button type="button" class="nutXoaGiong" data-ten="${esc(g.ten)}" onclick="xoaGiongMau(this.dataset.ten)">Xoa</button></div>`;
  });
  document.getElementById('dsGiong').innerHTML = h ||
    '<p class="nho">Chua co giong mau nao - chon so giong roi bam "Tao giong mau".</p>';
}
async function xoaGiongMau(ten) {
  if (!confirm('Xoa giong mau ' + ten + '? Giong con lai dung het.')) return;
  try {
    const r = await fetch('/api/xoa-giong-mau', {method:'POST',
      headers:{'Content-Type':'application/json'},
      body:JSON.stringify({ten:ten})});
    const j = await r.json();
    if (!j.ok) { alert(j.loi || 'xoa loi'); return; }
    await taiDsGiong();
  } catch(e) { alert(e.message); }
}
async function chepLoiMau() {
  const f = document.getElementById('fileMau').files[0];
  if (!f) { alert('Chon file mau giong truoc da'); return; }
  khoaNut(true);
  try {
    const ten = await taiLen(f);
    if (!await goiApi('/api/chep-loi-mau',
        {ten:ten, model:document.getElementById('modelAsr').value})) return;
    const xong = await choXong();
    if (xong.ok) document.getElementById('loiMau').value = xong.ket_qua.text;
  } catch(e) { alert(e.message); } finally { khoaNut(false); }
}
async function taoGiong() {
  const so = Math.max(1, Math.min(50,
    parseInt(document.getElementById('soGiong').value || '8')));
  const gt = document.querySelector('input[name=gioiTinh]:checked').value;
  khoaNut(true);
  try {
    if (!await goiApi('/api/tao-giong', {so_luong:so, gioi_tinh:gt})) return;
    await choXong(); await taiDsGiong();
  } catch(e) { alert(e.message); } finally { khoaNut(false); }
}
async function docVaGhep() {
  if (!cum.length) { alert('Chep loi truoc da'); return; }
  cum.forEach((d,i) => d.text = document.getElementById('doan'+i).value);
  const giuNen = document.getElementById('giuNen').checked;
  khoaNut(true);
  try {
    let j;
    if (dungClone) {
      const f = document.getElementById('fileMau').files[0];
      if (!f) { alert('Chon file mau giong truoc da'); return; }
      if (!document.getElementById('loiMau').value.trim()) {
        alert('Chua co loi thoai cua file mau. Bam "Chep loi mau tu dong" roi sua lai cho dung, hoac go tay.');
        return;
      }
      tenFileMau = await taiLen(f);
      j = await goiApi('/api/doc-clone', {cum:cum, ten_file_mau:tenFileMau,
        loi_mau:document.getElementById('loiMau').value, giu_nen:giuNen});
    } else {
      const ds = [...document.querySelectorAll('.giongMau:checked')]
        .map(o => o.value);
      if (!ds.length) { alert('Tick it nhat 1 giong mau (mac dinh dung tat ca giong con lai)'); return; }
      j = await goiApi('/api/doc-nhieu-giong',
        {cum:cum, ds_giong:ds, giu_nen:giuNen});
    }
    if (!j) return;
    const xong = await choXong();
    if (xong.ok) {
      const soGiong = xong.ket_qua.da_doc ? xong.ket_qua.da_doc.length : 1;
      let h = `<p><b>Xong doc ${soGiong} giong!</b> Nghe thu ban cuoi:</p>
         <audio controls src="/api/file/video-goc/audio-khop.wav?t=${Date.now()}"></audio><br>
         <a href="/api/file/video-goc/audio-khop.wav" download>Tai audio-khop.wav</a>`;
      if (xong.ket_qua.file_video) {
        h += `<p><b>Video da ghep tieng moi</b> - xem khop khau hinh ngay tai day:</p>
         <video controls style="width:100%" src="/api/file/video-goc/video-khop.mp4?t=${Date.now()}"></video><br>
         <a href="/api/file/video-goc/video-khop.mp4" download>Tai video-khop.mp4</a>`;
      }
      document.getElementById('ketQua').innerHTML = h;
    }
  } catch(e) { alert(e.message); } finally { khoaNut(false); }
}
let giongNenChon = null;
function doiTabChinh(ten) {
  ['chuan-bi','tao-giong','nhan-ban','phat-live'].forEach(t => {
    document.getElementById('tab-' + t).style.display = t === ten ? '' : 'none';
    document.getElementById('tabbtn-' + t).className =
      'tab' + (t === ten ? ' chon' : '');
  });
  if (ten === 'tao-giong') taiOpenVoice();
  if (ten === 'nhan-ban') taiGiongNen();
  if (ten === 'phat-live') taiLive();
}
const TEN_ENGINE = {'omnivoice':'OmniVoice', 'openvoice':'OpenVoice',
                    'chua-ro':'CHUA RO'};
const TEN_CHE_DO = {'nguyen-ban':'Nguyen ban', 'tron-doan':'Tron doan 60s'};
function oGanNhan(tenGiong, engine) {
  const chon = e => engine === e ? ' selected' : '';
  return `<select class="oGanNhan" data-ten="${esc(tenGiong)}" onchange="ganNhan(this.dataset.ten, this.value)" ` +
    `style="width:auto;padding:4px">` +
    `<option value=""${engine === 'chua-ro' ? ' selected' : ''}>` +
    `Chua gan nhan</option>` +
    `<option value="omnivoice"${chon('omnivoice')}>OmniVoice</option>` +
    `<option value="openvoice"${chon('openvoice')}>OpenVoice</option>` +
    `</select>`;
}
async function ganNhan(tenGiong, engine) {
  if (!engine) return;
  try {
    const r = await fetch('/api/gan-nhan', {method:'POST',
      headers:{'Content-Type':'application/json'},
      body:JSON.stringify({ten_giong:tenGiong, engine:engine})});
    const j = await r.json();
    if (!j.ok) { alert(j.loi || 'gan nhan loi'); return; }
    await taiGiongNen(); await taiLive();
  } catch(e) { alert(e.message); }
}
function veBienTau(bt) {
  if (!bt || !bt.nhom.length)
    return '<p class="nho">Chua co ban DSP nao trong du-lieu/bien-tau/.</p>';
  let h = '<table><tr><th>Giong</th><th>Nhan nguon</th><th>Che do ap dung</th>' +
          '<th>So ban</th><th>Vong sach con</th><th>Do dai</th>' +
          '<th>Dung luong</th></tr>';
  bt.nhom.forEach(n => {
    h += `<tr><td>${esc(n.giong)}</td>` +
         `<td>${oGanNhan(n.giong, n.engine)}</td>` +
         `<td>${TEN_CHE_DO[n.che_do_ap_dung] || n.che_do_ap_dung}</td>` +
         `<td>${n.so_ban}</td>` +
         `<td><b>${n.vong_sach_con}</b>${n.vong_sach_uoc_tinh ? ' (uoc tinh)' : ''}</td>` +
         `<td>${n.thoi_luong_giay}s</td><td>${n.dung_luong_mb} MB</td></tr>`;
  });
  return h + `</table><p class="nho">Vong sach con: giong nguyen ban ` +
    `(OmniVoice) = so ban chua phat, chac chan; giong tron doan ` +
    `(OpenVoice) = <b>uoc tinh</b> theo nguon/vi tri chua dung.</p>`;
}
async function taiGiongNen() {
  try {
    const r = await fetch('/api/giong-nen'); const j = await r.json();
    let h = '';
    j.giong_nen.forEach(g => {
      h += `<div class="giong"><input type="radio" name="giongNen" ` +
        `value="${esc(g.ten)}" onchange="giongNenChon=this.value"> <b>${esc(g.ten)}</b>` +
        ` <span class="nho">${g.thoi_luong_giay}s, ${g.dung_luong_mb} MB, ` +
        `nhan: ${TEN_ENGINE[g.engine] || g.engine}</span> ` +
        oGanNhan(g.ten, g.engine) + `</div>`;
    });
    document.getElementById('dsGiongNen').innerHTML = h ||
      '<p class="nho">Chua co giong nen nao trong du-lieu/giong/. ' +
      'Doc bang OmniVoice o tab Tao giong, hoac tha file giong OpenVoice ' +
      '.wav vao du-lieu/giong/ roi tai lai danh sach.</p>';
    document.getElementById('trangThaiBienTau').innerHTML =
      veBienTau(j.bien_tau);
  } catch(e) { alert(e.message); }
}
async function nhanBan() {
  if (!giongNenChon) { alert('Chon 1 giong nen truoc da'); return; }
  khoaNut(true);
  try {
    if (!await goiApi('/api/nhan-ban', {ten_giong:giongNenChon,
        so_ban:parseInt(document.getElementById('soBan').value || '81')}))
      return;
    const xong = await choXong();
    if (xong.ok) await taiGiongNen();
  } catch(e) { alert(e.message); } finally { khoaNut(false); }
}
async function nhanBanTatCa() {
  khoaNut(true);
  try {
    if (!await goiApi('/api/nhan-ban-tat-ca',
        {so_ban:parseInt(document.getElementById('soBan').value || '81')}))
      return;
    const xong = await choXong();
    if (xong.ok) await taiGiongNen();
  } catch(e) { alert(e.message); } finally { khoaNut(false); }
}
async function doiCheDoPhat(cheDo) {
  try {
    const r = await fetch('/api/che-do-phat', {method:'POST',
      headers:{'Content-Type':'application/json'},
      body:JSON.stringify({che_do:cheDo})});
    const j = await r.json();
    if (!j.ok) { alert(j.loi || 'luu che do loi'); return; }
    await taiLive();
  } catch(e) { alert(e.message); }
}
async function taiLive() {
  try {
    const r = await fetch('/api/live'); const j = await r.json();
    document.querySelectorAll('input[name=cheDoPhat]').forEach(o => {
      o.checked = (o.value === j.che_do_cau_hinh); });
    let h = veBienTau(j.bien_tau);
    const tenCheDo = {'nguyen-ban':'NGUYEN BAN (ghi de toan bo)',
                      'tron-doan':'TRON DOAN 60s (ghi de toan bo)',
                      'theo-nhan':'THEO NHAN TUNG GIONG (OmniVoice nguyen ' +
                                  'ban, OpenVoice tron doan)'};
    h += `<p>Che do da luu: <b>${j.che_do_cau_hinh}</b> | che do hieu luc: ` +
         `<b>${j.che_do_hieu_luc ? tenCheDo[j.che_do_hieu_luc] : 'chua co pool'}</b> ` +
         `(pool trung binh ${j.trung_binh_ban_moi_giong} ban/giong)<br>` +
         `Tong so ban bien tau: <b>${j.tong_ban}</b> | da phat nguyen ban: ` +
         `<b>${j.so_ban_da_phat}</b>` +
         (j.so_chu_ky_nguyen_ban ? ` (da qua ${j.so_chu_ky_nguyen_ban} chu ky het pool)` : '') +
         `</p>`;
    h += `<p style="font-size:17px"><b>Tong vong sach con lai (cong don ` +
         `tung giong): ${j.tong_vong_sach_con} vong` +
         (j.gio_sach_con !== null && j.gio_sach_con !== undefined
           ? ` = khoang ${j.gio_sach_con} gio live` : '') + `</b><br>` +
         `<span class="nho">Goi y keo dai: them 1 giong OmniVoice ` +
         `(nhan 81 ban) = <b>+81 vong sach</b>; them 1 mau OpenVoice ` +
         `vao pool tron kieu cu = <b>khoang +2,5 vong</b>. Muon sach ` +
         `lau nhat thi tao them giong OmniVoice.</span></p>`;
    h += `<p>Video goc cho OBS (du-lieu/video-cam.mp4): ` +
         `<b>${j.co_video_cam ? 'da co' : 'CHUA CO - copy video goc vao du-lieu/video-cam.mp4'}</b><br>` +
         `Thu muc ban phat (thu_muc_mux): ${j.thu_muc_mux}</p>`;
    if (j.da_mux) {
      document.getElementById('daMuxTrangThai').innerHTML =
        `Dung luong da-mux hien tai: <b>${j.da_mux.dung_luong_mb} MB</b> ` +
        `(${j.da_mux.so_file} file)` +
        (j.da_mux.ten_file_giu_lai
          ? `; ban moi nhat se giu lai: <b>${j.da_mux.ten_file_giu_lai}</b>`
          : '; chua co ban mix nao');
    }
    if (j.co_state) {
      h += `<p>Ban phat tiep theo: #${j.so_tron_tiep} | da chuan bi xong: ` +
           `${j.da_tron_xong} | doan/vong: ${j.so_doan} | ` +
           `cap doan da dung: ${j.cap_da_dung} | pattern da dung: ` +
           `${j.pattern_da_dung}<br>Luot dung tung giong: ` +
           `${JSON.stringify(j.luot_dung_nhom)}<br>` +
           `<span class="nho">(vong sach con lai xem tong cong don o tren; ` +
           `phan tron doan la uoc tinh theo nguon/vi tri chua dung)</span></p>`;
    } else {
      h += '<p class="nho">Chua co state chong lap - script OBS se tao ' +
           'du-lieu/tron-mux-state.json khi live lan dau.</p>';
    }
    document.getElementById('liveTrangThai').innerHTML = h;
  } catch(e) { alert(e.message); }
}
async function donVideoDaDung() {
  try {
    const r = await fetch('/api/don-video-da-dung', {method:'POST',
      headers:{'Content-Type':'application/json'}, body:'{}'});
    const j = await r.json();
    if (!j.ok) { alert(j.loi || 'don video loi'); return; }
    document.getElementById('donVideoKetQua').innerHTML =
      `<p><b>Da xoa ${j.so_file_da_xoa} file, giai phong ` +
      `${j.dung_luong_giai_phong_mb} MB.</b>` +
      (j.ten_file_giu_lai ? ` Giu lai ban moi nhat ${j.ten_file_giu_lai}.` : '') +
      (j.so_file_chua_xoa_duoc
        ? ` ${j.so_file_chua_xoa_duoc} file chua xoa duoc (OBS dang khoa?).`
        : '') + '</p>';
    await taiLive();
  } catch(e) { alert(e.message); }
}
async function taoSceneObs() {
  try {
    const r = await fetch('/api/tao-scene-obs', {method:'POST',
      headers:{'Content-Type':'application/json'}, body:'{}'});
    const j = await r.json();
    if (!j.ok) { alert(j.loi || 'tao scene loi'); return; }
    let h = `<p><b>Da tao scene OBS cho may nay:</b><br>${j.file_scene}<br>` +
      `Video Cam tro: ${esc(j.video_cam_mix || '(chua co ban mix - script OBS se tu nap ban dau tien)')}</p><ol>`;
    j.huong_dan.forEach(d => { h += `<li>${esc(d)}</li>`; });
    h += '</ol>';
    document.getElementById('sceneObsKetQua').innerHTML = h;
  } catch(e) { alert(e.message); }
}
async function taiTestBug() {
  try {
    const r = await fetch('/api/test-bug'); const j = await r.json();
    document.getElementById('soFileLoi').textContent = j.so_file;
  } catch(e) {}
}

async function taiOpenVoice() {
  try {
    const r = await fetch('/api/openvoice'); const j = await r.json();
    document.getElementById('trangThaiOpenVoice').innerHTML =
      j.da_cai
        ? `<p>Trang thai: <b>da cai</b> o ${j.thu_muc} (checkpoint ` +
          `${j.checkpoint_mb} MB, Python: ${j.python}). Chon mau roi ren.</p>`
        : `<p class="canh-bao">Trang thai: <b>chua cai du</b> o ` +
          `${j.thu_muc} (ma nguon: ${j.co_repo ? 'co' : 'THIEU'}, ` +
          `checkpoint: ${j.checkpoint_mb} MB). Bam nut Cai OpenVoice ` +
          `ben duoi (chi lan dau).</p>`;
    let h = '';
    j.mau.forEach((m, i) => {
      h += `<div class="giong"><input type="checkbox" class="mauOV" ` +
        `value="${esc(m.ten)}" data-nguon="${esc(m.nguon)}"> <b>${esc(m.ten)}</b> ` +
        `<span class="nho">${m.nguon === 'panel-cu' ? 'mau panel cu' : 'mau da them'}` +
        `${m.thoi_luong_giay ? ', ' + m.thoi_luong_giay + 's' : ''}</span> ` +
        `<audio controls src="/api/openvoice/nghe?nguon=${m.nguon}` +
        `&ten=${encodeURIComponent(m.ten)}"></audio></div>`;
    });
    document.getElementById('dsMauOV').innerHTML = h ||
      '<p class="nho">Chua co mau giong nao - them file mau 10-30 giay o tren.</p>';
    let h2 = '';
    j.da_ren.forEach(m => {
      h2 += `<div class="giong"><input type="checkbox" class="daRenOV" ` +
        `value="${esc(m.ten)}"> <b>${esc(m.ten)}</b> ` +
        `<span class="nho">${m.thoi_luong_giay}s</span> ` +
        `<audio controls src="/api/file/openvoice-ren/${encodeURIComponent(m.ten)}">` +
        `</audio></div>`;
    });
    document.getElementById('dsDaRenOV').innerHTML = h2
      ? '<p><b>Ban da ren (nghe va tick ban hay nhat):</b></p>' + h2 : '';
  } catch(e) { alert(e.message); }
}
async function caiOpenVoice() {
  khoaNut(true);
  try {
    if (!await goiApi('/api/openvoice/cai', {})) return;
    await choXong(); await taiOpenVoice();
  } catch(e) { alert(e.message); } finally { khoaNut(false); }
}
async function themMauOpenVoice() {
  const ds = document.getElementById('fileMauOV').files;
  if (!ds.length) { alert('Chon file mau giong truoc da'); return; }
  khoaNut(true);
  try {
    for (const f of ds) {
      const ten = await taiLen(f);
      if (!await goiApi('/api/openvoice/them-mau', {ten:ten})) return;
      await choXong();
    }
    await taiOpenVoice();
  } catch(e) { alert(e.message); } finally { khoaNut(false); }
}
async function renOpenVoice() {
  const mau = [...document.querySelectorAll('.mauOV:checked')]
    .map(o => ({ten:o.value, nguon:o.dataset.nguon}));
  if (!mau.length) { alert('Tick mau giong muon ren truoc da'); return; }
  khoaNut(true);
  try {
    if (!await goiApi('/api/openvoice/ren',
        {mau:mau, tau:parseFloat(document.getElementById('tauOV').value)}))
      return;
    await choXong(); await taiOpenVoice(); await taiTestBug();
  } catch(e) { alert(e.message); } finally { khoaNut(false); }
}
async function luuGiongOpenVoice() {
  const ds = [...document.querySelectorAll('.daRenOV:checked')]
    .map(o => o.value);
  if (!ds.length) { alert('Tick ban da ren hay nhat truoc da'); return; }
  khoaNut(true);
  try {
    if (!await goiApi('/api/openvoice/luu', {files:ds})) return;
    const xong = await choXong();
    if (xong.ok) alert('Da luu thanh giong nen (nhan OpenVoice). ' +
                       'Qua tab Nhan ban de nhan 81 ban DSP.');
  } catch(e) { alert(e.message); } finally { khoaNut(false); }
}
async function dungViec() {
  try {
    const r = await fetch('/api/dung-viec', {method:'POST',
      headers:{'Content-Type':'application/json'}, body:'{}'});
    const j = await r.json();
    if (!j.da_dung) alert('Khong co viec nao dang chay de dung.');
  } catch(e) { alert(e.message); }
}
taiDsGiong(); taiDoanDaLuu(); taiTestBug(); taiOpenVoice();
</script></body></html>
"""


class XuLy(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def _json(self, du_lieu, ma=200):
        than = json.dumps(du_lieu, ensure_ascii=False).encode("utf-8")
        self.send_response(ma)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(than)))
        self.end_headers()
        self.wfile.write(than)

    def _doc_json(self):
        try:
            n = int(self.headers.get("Content-Length", 0))
        except (TypeError, ValueError) as err:
            raise ValueError("Content-Length khong hop le.") from err
        if n < 0 or n > 10 * 1024 * 1024:
            raise ValueError("Du lieu gui len qua lon hoac khong hop le.")
        if not n:
            return {}
        du_lieu = json.loads(self.rfile.read(n).decode("utf-8"))
        if not isinstance(du_lieu, dict):
            raise ValueError("Du lieu phai la JSON object.")
        return du_lieu

    def _dang_ban(self):
        with KHOA:
            return TRANG_THAI["dang_chay"]

    def do_GET(self):
        try:
            self._do_get()
        except (BrokenPipeError, ConnectionResetError):
            pass
        except Exception as e:
            tb = traceback.format_exc()
            traceback.print_exc()
            ghi_loi_test_bug("GET " + self.path, e, tb)
            try:
                self._json({"ok": False, "loi": str(e)}, 500)
            except Exception:
                pass

    def _do_get(self):
        duong = urlparse(self.path).path
        if duong == "/":
            than = TRANG_HTML.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(than)))
            self.end_headers()
            self.wfile.write(than)
        elif duong == "/api/trang-thai":
            with KHOA:
                du_lieu_tt = dict(TRANG_THAI)
            du_lieu_tt["tien_trinh"] = danh_sach_tien_trinh()
            self._json(du_lieu_tt)
        elif duong == "/api/doan-da-luu":
            with KHOA:
                self._json({"ok": True, "cum": DU_LIEU["cum"],
                            "tong_thoi_luong": DU_LIEU["tong_thoi_luong"],
                            "ten_file": os.path.basename(
                                DU_LIEU["file_goc"] or "")})
        elif duong == "/api/giong-nen":
            self._json(dict({"ok": True}, **danh_sach_giong_nen()))
        elif duong == "/api/test-bug":
            ds = danh_sach_file_loi()
            self._json({"ok": True, "so_file": len(ds), "files": ds})
        elif duong == "/api/test-bug.zip":
            dem = BytesIO()
            with zipfile.ZipFile(dem, "w", zipfile.ZIP_DEFLATED) as z:
                readme = os.path.join(THU_MUC_TEST_BUG, "README.txt")
                if os.path.isfile(readme):
                    z.write(readme, "test bug/README.txt")
                for ten in danh_sach_file_loi():
                    z.write(os.path.join(THU_MUC_TEST_BUG, ten),
                            "test bug/" + ten)
            than = dem.getvalue()
            self.send_response(200)
            self.send_header("Content-Type", "application/zip")
            self.send_header("Content-Disposition",
                             'attachment; filename="test-bug.zip"')
            self.send_header("Content-Length", str(len(than)))
            self.end_headers()
            self.wfile.write(than)
        elif duong == "/api/openvoice":
            self._json(dict({"ok": True}, **trang_thai_openvoice()))
        elif duong == "/api/openvoice/nghe":
            # Nghe mau giong (mau app hoac mau panel cu ngoai du-lieu):
            # chi phuc vu file trong 2 thu muc mau, chong lo duong dan.
            q = parse_qs(urlparse(self.path).query)
            thu_muc = (THU_MUC_MAU_CU if q.get("nguon", [""])[0] == "panel-cu"
                       else THU_MUC_MAU_OV)
            dich = os.path.realpath(os.path.join(
                thu_muc, ten_an_toan(q.get("ten", [""])[0])))
            if os.path.commonpath([dich, os.path.realpath(thu_muc)]) \
                    != os.path.realpath(thu_muc) \
                    or not os.path.isfile(dich):
                self._json({"ok": False, "loi": "khong thay mau"}, 404)
                return
            with open(dich, "rb") as f:
                than = f.read()
            self.send_response(200)
            self.send_header("Content-Type", "audio/wav")
            self.send_header("Content-Length", str(len(than)))
            self.end_headers()
            self.wfile.write(than)
        elif duong == "/api/live":
            self._json(dict({"ok": True}, **trang_thai_live()))
        elif duong == "/api/giong-co-san":
            self._json({"ok": True, "giong": danh_sach_giong_mau()})
        elif duong.startswith("/api/file/"):
            tuong_doi = unquote(duong[len("/api/file/"):])
            dich = os.path.realpath(os.path.join(THU_MUC_DU_LIEU, tuong_doi))
            # realpath + commonpath: chan ../, thu muc anh em cung tien
            # to va symlink trong du-lieu tro ra ngoai.
            if os.path.commonpath([dich, os.path.realpath(THU_MUC_DU_LIEU)]) \
                    != os.path.realpath(THU_MUC_DU_LIEU) \
                    or not os.path.isfile(dich):
                self._json({"ok": False, "loi": "khong thay file"}, 404)
                return
            with open(dich, "rb") as f:
                than = f.read()
            kieu = {".mp4": "video/mp4", ".wav": "audio/wav",
                    ".mp3": "audio/mpeg"}.get(
                        os.path.splitext(dich)[1].lower(),
                        "application/octet-stream")
            self.send_response(200)
            self.send_header("Content-Type", kieu)
            self.send_header("Content-Length", str(len(than)))
            self.end_headers()
            self.wfile.write(than)
        else:
            self._json({"ok": False, "loi": "khong co duong nay"}, 404)

    def do_POST(self):
        phan = urlparse(self.path)
        duong = phan.path
        try:
            if duong == "/api/tai-len":
                ten = ten_an_toan(parse_qs(phan.query).get("ten", ["file"])[0])
                os.makedirs(LAM_VIEC, exist_ok=True)
                try:
                    n = int(self.headers.get("Content-Length", 0))
                except (TypeError, ValueError):
                    self._json({"ok": False,
                                "loi": "Content-Length khong hop le."}, 400)
                    return
                if n <= 0:
                    self._json({"ok": False,
                                "loi": "File tai len rong (0 byte)."}, 400)
                    return
                if shutil.disk_usage(LAM_VIEC).free < n + 100 * 1024 * 1024:
                    self._json({"ok": False,
                                "loi": "O dia khong du cho de tai file len."},
                               400)
                    return
                dich_tai = os.path.join(LAM_VIEC, ten)
                tam_tai = dich_tai + ".tam-tai"
                con = n
                with open(tam_tai, "wb") as f:
                    while con > 0:
                        khoi = self.rfile.read(min(1 << 20, con))
                        if not khoi:
                            break
                        f.write(khoi)
                        con -= len(khoi)
                if con > 0:
                    try:
                        os.remove(tam_tai)
                    except OSError:
                        pass
                    self._json({"ok": False,
                                "loi": "Tai len bi dut giua chung - "
                                       "thu lai."}, 400)
                    return
                os.replace(tam_tai, dich_tai)
                self._json({"ok": True, "ten": ten})
                return
            du_lieu = self._doc_json()
            if duong in ("/api/don-video-da-dung", "/api/don-video-cu",
                         "/api/chon-video", "/api/xoa-da-ren",
                         "/api/xoa-giong-nen", "/api/nhap-goi-chuyen-may",
                         "/api/cai-vao-obs",
                         "/api/tao-scene-obs", "/api/xoa-giong-mau",
                         "/api/luu-doan") and self._dang_ban():
                self._json({"ok": False,
                            "loi": "Dang co viec khac chay, cho xong da."},
                           409)
                return
            if duong == "/api/don-video-da-dung":
                self._json(dict({"ok": True}, **don_video_da_dung()))
                return
            if duong == "/api/don-video-cu":
                self._json(dict({"ok": True}, **don_du_lieu_video_cu(
                    giu_file=DU_LIEU.get("file_goc"), xoa_ca_da_chep=False)))
                return
            if duong == "/api/chon-video":
                ten_v = ten_an_toan(du_lieu.get("ten", ""))
                duong_v = os.path.join(LAM_VIEC, ten_v)
                self._json(dict({"ok": True}, **dat_video_goc_moi(duong_v)))
                return
            if duong == "/api/xoa-da-ren":
                self._json(dict({"ok": True}, **xoa_da_ren_openvoice(
                    du_lieu.get("files"))))
                return
            if duong == "/api/xoa-giong-nen":
                self._json(dict({"ok": True}, **xoa_giong_nen(
                    du_lieu.get("ten"))))
                return
            if duong == "/api/cai-vao-obs":
                self._json(dict({"ok": True}, **cai_vao_obs()))
                return
            if duong == "/api/mo-obs":
                self._json(dict({"ok": True}, **mo_obs(
                    tu_dong_cai_scene=bool(du_lieu.get("tu_dong_cai_scene", True)))))
                return
            if duong == "/api/dong-goi-chuyen-may":
                self._json(dict({"ok": True}, **dong_goi_chuyen_may(
                    gom_giong_mau=bool(du_lieu.get("gom_giong_mau", True)),
                    gom_bien_tau=bool(du_lieu.get("gom_bien_tau", False)))))
                return
            if duong == "/api/nhap-goi-chuyen-may":
                duong_zip = str(du_lieu.get("file_zip") or "")
                self._json(dict({"ok": True}, **nhap_goi_chuyen_may(duong_zip)))
                return
            if duong == "/api/tao-scene-obs":
                self._json(dict({"ok": True}, **tao_scene_obs()))
                return
            if duong == "/api/che-do-phat":
                self._json(dict({"ok": True},
                                **luu_cau_hinh_phat(du_lieu.get("che_do"))))
                return
            if duong == "/api/gan-nhan":
                # Gan nhan nguon (omnivoice/openvoice) cho 1 giong nen
                # hoac 1 nhom bien-tau; dong bo ca 2 noi, script OBS
                # ap dung tu vong ke tiep.
                self._json(dict({"ok": True}, **ghi_nhan_giong(
                    du_lieu.get("ten_giong", ""),
                    du_lieu.get("engine", ""),
                    du_lieu.get("ghi_chu", ""))))
                return
            if duong == "/api/luu-doan":
                cum_moi = du_lieu.get("cum")
                if not _cum_hop_le(cum_moi):
                    raise ValueError("Bang doan khong hop le.")
                with KHOA:
                    DU_LIEU["cum"] = cum_moi
                luu_du_lieu()
                self._json({"ok": True})
                return
            if duong == "/api/dung-viec":
                self._json(dict({"ok": True}, **dung_viec_hien_tai()))
                return
            if duong == "/api/openvoice/cai":
                ok = chay_viec("cai-openvoice", viec_cai_openvoice)
            elif duong == "/api/openvoice/them-mau":
                ten_mau = du_lieu.get("ten")
                if not isinstance(ten_mau, str) or not ten_mau:
                    raise ValueError("Thieu ten file mau.")
                ok = chay_viec("them-mau-openvoice",
                               lambda ten_mau=ten_mau:
                               viec_them_mau_openvoice(ten_mau))
            elif duong == "/api/openvoice/ren":
                mau_chon = du_lieu.get("mau") or []
                tau = du_lieu.get("tau", 0.3)
                if not isinstance(mau_chon, list) or not all(
                        isinstance(m, dict)
                        and isinstance(m.get("ten"), str) for m in mau_chon):
                    raise ValueError("Danh sach mau khong hop le.")
                try:
                    tau = float(tau)
                except (TypeError, ValueError) as err:
                    raise ValueError("Tau khong hop le (0,1-0,7).") from err
                ok = chay_viec("ren-openvoice",
                               lambda mau_chon=mau_chon, tau=tau:
                               viec_ren_openvoice(mau_chon, tau))
            elif duong == "/api/openvoice/luu":
                ds_file = du_lieu.get("files") or []
                if not isinstance(ds_file, list) or not all(
                        isinstance(t, str) for t in ds_file):
                    raise ValueError("Danh sach file khong hop le.")
                ok = chay_viec("luu-giong-openvoice",
                               lambda ds_file=ds_file:
                               viec_luu_giong_openvoice(ds_file))
            elif duong == "/api/chep-loi":
                if not isinstance(du_lieu.get("ten"), str):
                    raise ValueError("Thieu ten file goc.")
                duong_file = os.path.join(
                    LAM_VIEC, ten_an_toan(du_lieu["ten"]))
                model_asr = du_lieu.get("model", "large-v3")
                if model_asr not in ("large-v3", "medium", "small"):
                    raise ValueError("Model chep loi khong hop le.")
                ok = chay_viec("chep-loi",
                               lambda duong_file=duong_file,
                               model_asr=model_asr:
                               viec_chep_loi(duong_file, model_asr))
            elif duong == "/api/chep-loi-mau":
                if not isinstance(du_lieu.get("ten"), str):
                    raise ValueError("Thieu ten file mau.")
                ten_mau = du_lieu["ten"]
                model_asr = du_lieu.get("model", "large-v3")
                if model_asr not in ("large-v3", "medium", "small"):
                    raise ValueError("Model chep loi khong hop le.")
                ok = chay_viec("chep-loi-mau",
                               lambda ten_mau=ten_mau, model_asr=model_asr:
                               viec_chep_loi_mau(ten_mau, model_asr))
            elif duong == "/api/nhan-ban":
                if not isinstance(du_lieu.get("ten_giong"), str):
                    raise ValueError("Thieu ten giong nen.")
                ten_giong = du_lieu["ten_giong"]
                try:
                    so_ban = int(du_lieu.get("so_ban", 81))
                except (TypeError, ValueError) as err:
                    raise ValueError("So ban khong hop le (1-81).") from err
                ok = chay_viec("nhan-ban",
                               lambda ten_giong=ten_giong, so_ban=so_ban:
                               viec_nhan_ban(ten_giong, so_ban))
            elif duong == "/api/tao-giong":
                try:
                    so_luong = int(du_lieu.get("so_luong", 8))
                except (TypeError, ValueError) as err:
                    raise ValueError("So giong khong hop le (1-50).") from err
                gioi_tinh = du_lieu.get("gioi_tinh", "nu")
                if gioi_tinh not in INSTRUCT_GIOI_TINH:
                    raise ValueError("Gioi tinh khong hop le.")
                ok = chay_viec("tao-giong",
                               lambda so_luong=so_luong,
                               gioi_tinh=gioi_tinh:
                               viec_tao_giong(so_luong, gioi_tinh))
            elif duong == "/api/xoa-giong-mau":
                self._json(dict({"ok": True},
                                **xoa_giong_mau(du_lieu.get("ten", ""))))
                return
            elif duong == "/api/nhan-ban-tat-ca":
                try:
                    so_ban = int(du_lieu.get("so_ban", 81))
                except (TypeError, ValueError) as err:
                    raise ValueError("So ban khong hop le (1-81).") from err
                ok = chay_viec("nhan-ban-tat-ca",
                               lambda so_ban=so_ban:
                               viec_nhan_ban_tat_ca(so_ban))
            elif duong in ("/api/doc-giong-co-san", "/api/doc-clone",
                           "/api/doc-nhieu-giong"):
                cum_moi = du_lieu.get("cum")
                if cum_moi:
                    if not _cum_hop_le(cum_moi):
                        raise ValueError(
                            "Bang doan khong hop le (moc ket thuc phai "
                            "lon hon moc bat dau >= 0, text phai la chu).")
                    with KHOA:
                        DU_LIEU["cum"] = cum_moi
                    luu_du_lieu()
                giu_nen = bool(du_lieu.get("giu_nen"))
                num_step = _chuan_hoa_num_step(du_lieu.get("num_step", 32))
                if duong == "/api/doc-giong-co-san":
                    if not isinstance(du_lieu.get("ten_giong"), str):
                        raise ValueError("Thieu ten giong.")
                    ten_giong = du_lieu["ten_giong"]
                    ok = chay_viec("doc",
                                   lambda ten_giong=ten_giong,
                                   giu_nen=giu_nen, num_step=num_step:
                                   viec_doc_giong_co_san(ten_giong, giu_nen,
                                                         num_step=num_step))
                elif duong == "/api/doc-nhieu-giong":
                    ds_giong = du_lieu.get("ds_giong") or []
                    if not isinstance(ds_giong, list) or not all(
                            isinstance(t, str) for t in ds_giong):
                        raise ValueError("Danh sach giong khong hop le.")
                    ok = chay_viec("doc-nhieu-giong",
                                   lambda ds_giong=ds_giong,
                                   giu_nen=giu_nen, num_step=num_step:
                                   viec_doc_nhieu_giong(ds_giong, giu_nen,
                                                        num_step=num_step))
                else:
                    if not isinstance(du_lieu.get("ten_file_mau"), str):
                        raise ValueError("Thieu ten file mau clone.")
                    ten_mau = du_lieu["ten_file_mau"]
                    loi_mau = du_lieu.get("loi_mau", "")
                    if not isinstance(loi_mau, str) or not loi_mau.strip():
                        raise ValueError("Thieu loi thoai file mau.")
                    ok = chay_viec("doc",
                                   lambda ten_mau=ten_mau, loi_mau=loi_mau,
                                   giu_nen=giu_nen, num_step=num_step:
                                   viec_doc_clone(ten_mau, loi_mau, giu_nen,
                                                  num_step=num_step))
            else:
                self._json({"ok": False, "loi": "khong co duong nay"}, 404)
                return
            self._json({"ok": ok,
                        "loi": None if ok else "Dang co viec khac chay, cho ti."})
        except (ValueError, KeyError) as e:
            # Loi du lieu vao (thieu truong, gia tri sai) — bao ro cho
            # giao dien, khong phai bug cua app nen khong ghi test bug.
            self._json({"ok": False, "loi": f"Du lieu khong hop le: {e}"},
                       400)
        except (BrokenPipeError, ConnectionResetError):
            pass
        except Exception as e:
            tb = traceback.format_exc()
            traceback.print_exc()
            ghi_loi_test_bug("POST " + duong, e, tb)
            ghi_log(f"LOI API {duong}: {e} (da ghi vao thu muc 'test bug')")
            try:
                self._json({"ok": False, "loi": str(e)}, 500)
            except Exception:
                pass


def main():
    for thu_muc in (LAM_VIEC, THU_MUC_GIONG, THU_MUC_BIEN_TAU, THU_MUC_MUX,
                    THU_MUC_MAU_OV, THU_MUC_REN_OV, THU_MUC_TEST_BUG):
        os.makedirs(thu_muc, exist_ok=True)
    khoi_phuc_du_lieu()
    try:
        may_chu = ThreadingHTTPServer(("127.0.0.1", CONG), XuLy)
    except OSError as e:
        ghi_loi_test_bug("mo server giao dien", e, traceback.format_exc())
        print(f"Khong mo duoc cong {CONG} ({e}). Co the app dang chay o "
              "cua so cmd khac - dong cua so cu roi chay lai, hoac mo "
              f"thang http://127.0.0.1:{CONG} tren trinh duyet.")
        return
    dia_chi = f"http://127.0.0.1:{CONG}"
    print(f"App hop nhat dang chay tai {dia_chi}")
    # Nap truoc OmniVoice o luong nen (v1.5.4): giao dien mo ngay,
    # lan tao/doc dau tien khong phai cho nap model. Tat bang bien
    # moi truong APP_HOP_NHAT_KHONG_NAP_TRUOC=1 (khi test).
    if os.environ.get("APP_HOP_NHAT_KHONG_NAP_TRUOC") != "1":
        threading.Thread(target=nap_truoc_model, daemon=True).start()
    # Tu don video da dung 1 lan o nen khi mo app (v1.6.2), giu ban
    # mix moi nhat; tat bang APP_HOP_NHAT_KHONG_TU_DON=1.
    threading.Thread(target=tu_don_video_khi_mo_app, daemon=True).start()
    print("Giu cua so nay mo trong luc dung. Ctrl+C de dung.")
    if not os.environ.get("APP_HOP_NHAT_KHONG_MO_TRINH_DUYET"):
        threading.Timer(1.0, lambda: webbrowser.open(dia_chi)).start()
    try:
        may_chu.serve_forever()
    except KeyboardInterrupt:
        print("Da dung.")


if __name__ == "__main__":
    main()
