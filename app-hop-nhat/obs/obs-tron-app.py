# -*- coding: utf-8 -*-
"""
Script OBS APP HOP NHAT v1.7.1 (12/12/2026, ke thua hybrid OpenVoice + DSP): 1 NGUON DUY NHAT -
Video Cam chay file video DA GHEP TIENG (video-cam-mix-NNN.mp4: video goc
+ audio chuan bi just-in-time). HAI CHE DO PHAT (chot 11/12/2026):
  * NGUYEN BAN (mac dinh cho OmniVoice + DSP): OmniVoice tao nhieu kieu
    giong, moi giong DSP nhan 81 ban -> pool cuc lon, moi vong mux
    NGUYEN 1 ban bien tau voi video roi phat, KHONG tron doan nua.
    Ban da phat ghi vao state (ban_da_phat), khong phat lap cho toi khi
    het pool; het pool thi canh bao + bat dau chu ky moi.
  * TRON DOAN 60s (chi cho duong OpenVoice, pool mau nho): tron
    just-in-time nhu v1.0, pattern khong lap.
Che do doc tu du-lieu/cau-hinh-phat.json MOI VONG (app ghi, doi tren
app co hieu luc vong ke tiep, khong can dung OBS):
  {"che_do": "nguyen-ban" | "tron-doan" | "tu-dong"}
Mac dinh "tu-dong" (v1.2): script NHAN RA nguon tung giong qua nhan
bien-tau/<giong>/nguon.json ({"engine": "omnivoice"|"openvoice"} app
ghi khi tao/nhan ban giong, hoac Dat gan tay tren giao dien). Moi vong
chon giong it luot dung nhat truoc roi ap che do CUA GIONG DO:
omnivoice -> phat nguyen ban, openvoice -> tron doan 60s trong pool
cua giong do, chua co nhan (chua-ro) -> nguong pool trung binh nhu
v1.1 (>= 30 ban/giong nguyen ban, it hon tron doan). Pool lan 2 loai
van dung tung vong. "nguyen-ban"/"tron-doan" trong cau hinh ghi de
toan bo nhu v1.1. File mau goc KHONG BAO GIO phat thang.

POOL HYBRID (khac ban OpenVoice v1.3.18):
  * Moi mau giong hay nhat (file OpenVoice giong-vNN.wav, muc cao do 0)
    duoc chay script DSP doi_nhan_nha.py v4.4 ra 81 ban bien the
    (9 cao do x 9 do lech f0, Praat PSOLA, giu nguyen thoi luong), dat
    trong bien-tau/<ten-mau>/*_ban<N>.wav.
  * 1 vong live chi tron trong 1 MAU (1 thu muc con) de giong noi lien
    mach 1 nguoi trong suot 30 phut; mau duoc chon theo luot dung IT
    NHAT truoc (khong xao ngau nhien) de tien sat moc ly thuyet.
  * Thoi luong sach: moi mau 81 vong (40,5 gio); K mau -> K*81 vong.
    Mo phong 5 mau x 81 ban: 0% trung nguon o dung vi tri toi vong 330
    (165 gio), trung dau tien trung binh vong 352 (~176 gio), moc ly
    thuyet 405 vong (202,5 gio).
  * Quy tac cap doan + nguon-theo-vi-tri (v1.3.18) giu nguyen; moi doan
    van duoc bien doi cao do/khau do rieng bang rubberband (seed theo
    pattern). Khong co worker nen khong co cap_danh_sach / anh xa cao
    do; file state rieng tron-mux-state.json (khong dung chung
    voi ban OpenVoice).
  * Shader hat / overlay / scene nam trong obs/ cua app (shader da
    quan thoi gian hat theo 1 gio, v1.3.18). Pool nam trong
    du-lieu/bien-tau/<giong>/, ban tron trong du-lieu/da-mux/, video
    goc du-lieu/video-cam.mp4, state du-lieu/tron-mux-state.json.
    thu_muc_mux mac dinh suy tu vi tri script, doi duoc trong
    Tools > Scripts khi chuyen thu muc app.

Dat trong OBS: Tools (Cong cu) -> Scripts -> + -> chon file nay. CHI
ADD 1 LAN: app cap nhat file script tai cho cung duong dan thi OBS tu
nap ban moi khi khoi dong lai, hoac bam nut Reload trong hop Scripts —
khong phai add lai, cai dat script duoc giu nguyen. Chi add lai khi
doi thu muc app. Truoc do: XOA hoac AN nguon "Audio Giong", dat file dau
tien cua Video Cam la 1 file mix (video-cam-mix-NNN.mp4) hoac de trong
— script tu tro lai ban tron moi khi nap, TAT Loop.
Xem HUONG-DAN-hybrid.txt de biet cach chon mau hay nhat va tao 81 ban.
"""

import hashlib
import json
import math
import os
import random
import re
import platform
import shutil
import subprocess
import time
import traceback
from collections import Counter

import obspython as obs

# ------------------------------------------------------------------ cau hinh
ten_nguon_video = "Video Cam"
PHIEN_BAN = "1.7.1"

def _goc_app_tu_script():
    """Goc app suy tu vi tri file script nay (obs/obs-tron-app.py ->
    <goc app>). None neu OBS khong cho __file__ (hiem)."""
    try:
        return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    except Exception:
        return None


def _thu_muc_mux_mac_dinh():
    """Mac dinh: <goc app>/du-lieu/da-mux suy tu vi tri file script nay
    (obs/obs-tron-app.py). OBS khong cho __file__ thi dung
    C:\\OBS-AntiReplay-App\\du-lieu\\da-mux. Doi duoc trong
    Tools > Scripts > thu_muc_mux khi chuyen thu muc app."""
    goc_app = _goc_app_tu_script()
    if goc_app:
        return os.path.join(goc_app, "du-lieu", "da-mux")
    return r"C:\OBS-AntiReplay-App\du-lieu\da-mux"

thu_muc_mux = _thu_muc_mux_mac_dinh()

# ------------------------------------------------------------------ tron just-in-time
# Hybrid: khong co DICH_CAO_DO — nhom tron la MAU GIONG (thu muc con
# trong bien-tau), moi nhom 81 ban DSP; cao do da nam trong luoi DSP.
DOAN_GIAY = 60                 # do dai moi doan tron (giay, chi che do tron-doan)
# Che do phat (v1.1): doc tu du-lieu/cau-hinh-phat.json moi vong.
# v1.2: nhan nguon tung giong o bien-tau/<giong>/nguon.json.
CAU_HINH_PHAT_TEN = "cau-hinh-phat.json"
NHAN_NGUON_TEN = "nguon.json"
CHE_DO_MAC_DINH = "tu-dong"
# Tu-dong: pool trung binh >= nguong nay (ban/giong) thi phat nguyen
# ban (OmniVoice + DSP 81 ban/giong), it hon thi tron doan (OpenVoice
# pool mau nho can ghep doan de nhan to hop).
NGUONG_BAN_NGUYEN_BAN = 30
CROSSFADE_GIAY = 0.02          # crossfade moi noi doan (20ms)

# Bien doi cao do/khau do RIENG TUNG DOAN (sua 08/12/2026, v1.3.3 — loi lap 12h):
# truoc day moi doan chi doi GIONG + NHOM CAO DO (chon nguon khac trong
# 1 nhom), khong doi cao do rieng tung doan, nen cung 1 vi tri timeline
# chi co 3*N ban am thanh khac nhau (N = so mau, 3 nhom cao do). Mo phong
# N=10, video 30 phut: sau 12 vong ~16% doan trung y het 1 vong cu o cung
# vi tri, sau 24 vong (12 tieng) ~30% doan trung (N=5: ~49% sau 24 vong)
# — van tay ngan cua TikTok van thay ban cu, du pattern ca file chua
# tung lap. Tu gio moi doan duoc bien doi them cao do/khau do rieng
# (rubberband, giu nguyen thoi luong) nen cung 1 nguon o cung vi tri van
# ra van tay khac nhau moi vong. Bien do nho (cao do 0,5-1,0 thay vi
# 0,5-1,5 ban am nhu worker) de giong khong nhay qua manh giua 2 doan ke
# nhau (toi da 2 ban am).
CAO_DO_DOAN_TOI_THIEU = 0.5   # nua cung
CAO_DO_DOAN_TOI_DA = 1.0
KHAU_DO_DOAN_TOI_THIEU = 0.3
KHAU_DO_DOAN_TOI_DA = 0.7
TRON_STATE_TEN = "tron-mux-state.json"  # state tron hybrid, dat canh thu muc bien-tau
tron_dang_chay = None          # tien trinh chuan bi dang chay (tron/mux)
mix_da_chuan_bi = None         # ban tron da san sang: {"so","cao_do","pattern","hash","duong_mux"}

# ------------------------------------------------------------------ state phat
da_phat = []           # lich su file da phat (moi nhat cuoi danh sach)
dang_doi = False       # khoa chong goi chong cheo khi het video
da_noi_tin_hieu = False
_ten_nguon_da_noi = ""  # ten nguon da noi media_ended (doi ten trong settings thi noi lai)
yeu_cau_doi_ban = False  # v1.3.15: media_ended chi dat co nay (xem on_media_ended)
_da_chuan_bi_vong_dau = False  # chuan bi ban tron #1 + don file thua 1 lan khi nap script
_cho_phat_mix_dau = False      # True khi mo OBS ma Video Cam chua co file mix -> phat ngay khi mix #1 xong
_lan_chuan_bi_tron_that_bai = 0.0  # moc thoi gian lan chuan bi tron that bai gan nhat (thu lai sau 60 giay)
# Gioi han 1 lan ghep mux nen (giay) — ffmpeg treo qua muc nay thi dung
# (07/12/2026): truoc day Popen khong co timeout, ffmpeg treo thi
# mux_dang_chay ket mai, khong bao gio ghep ban moi.
THOI_GIAN_MUX_TOI_DA = 1800
# Tron audio: toi da max(600 giay, 2x do dai video) — chi la gioi han
# chong treo, thuc te tron 30 phut chi mat 1-2 phut.
THOI_GIAN_TRON_TOI_DA_CO_SO = 600
thoi_gian_doi_cuoi = 0.0
# Sau khi doi xong, video can vai giay de khoi dong lai; trong luc do
# trang thai van la ENDED nen timer 2 giay de doi kep (bo qua 1 ban).
# Chan moi lan kich hoat trong 5 giay sau 1 lan doi.
THOI_GIAN_CHO_GIAY = 5.0
FADE_NHO_NHAT = 0.4    # thoi gian mo dan toi thieu moi vong (giay, v1.3.6)
FADE_LON_NHAT = 0.7    # thoi gian mo dan toi da moi vong (giay, v1.3.6)
FADE_BUOC_MS = 50      # buoc tang/giam mo dan (ms)
trang_thai_video_truoc = None
TEN_TRANG_THAI = {
    0: "NONE", 1: "PLAYING", 2: "OPENING", 3: "BUFFERING",
    4: "PAUSED", 5: "STOPPED", 6: "ENDED", 7: "ERRORED",
}
# OBS khong phai ban nao cung expose het cac hang OBS_MEDIA_STATE_* trong
# obspython (OBS 32.2.1 tren may ban thieu OBS_MEDIA_STATE_ERRORED - goi
# thang obs.OBS_MEDIA_STATE_ERRORED gay AttributeError moi 2 giay, timer
# chet, video khong bao gio lap lai). Dung getattr + so nguyen mac dinh
# theo enum obs_media_state: NONE=0, PLAYING=1, OPENING=2, BUFFERING=3,
# PAUSED=4, STOPPED=5, ENDED=6, ERRORED=7.
def _tt(ten, mac_dinh):
    return getattr(obs, "OBS_MEDIA_STATE_" + ten, mac_dinh)
TT_NONE = _tt("NONE", 0)
TT_PLAYING = _tt("PLAYING", 1)
TT_OPENING = _tt("OPENING", 2)
TT_BUFFERING = _tt("BUFFERING", 3)
TT_PAUSED = _tt("PAUSED", 4)
TT_STOPPED = _tt("STOPPED", 5)
TT_ENDED = _tt("ENDED", 6)
TT_ERRORED = _tt("ERRORED", 7)

# ------------------------------------------------------------------ helpers
def ghi_log(msg):
    obs.script_log(obs.LOG_INFO, "[doi-mux] %s" % msg)

def ghi_log_tron(msg):
    obs.script_log(obs.LOG_INFO, "[tron-mux] %s" % msg)

def la_file_video_da_ghep(ten_file):
    """File video da ghep tieng (thuan video-cam-vXX.mp4 hoac tron
    video-cam-mix-NNN.mp4), loai file tam .tam.* dang ghep do."""
    t = ten_file.lower()
    return ((t.startswith("video-cam-v") or t.startswith("video-cam-mix-"))
            and t.endswith(".mp4") and ".tam." not in t)

def duong_dan_audio():
    """Thu muc du-lieu = thu muc cha cua da-mux (suy ra tu
    thu_muc_mux, khong hardcode duong dan C:\\)."""
    return os.path.dirname(thu_muc_mux.rstrip("\\/"))

def duong_video_goc():
    """File video cam goc (video-cam.mp4) — nam cung thu muc cha da-mux."""
    return os.path.join(duong_dan_audio(), "video-cam.mp4")

# ------------------------------------------------------------------ test bug
# Thu muc "test bug" o goc app (canh mo-app.bat): loi tron/mux/doc state
# tu ghi 1 file vao day de Dat gui goi zip cho Muse. Suy tu thu_muc_mux:
# du-lieu = cha cua da-mux, goc app = cha cua du-lieu.
_da_ghi_loi_test_bug = {}   # khoa loi -> moc ghi gan nhat (chong spam)

def _thu_muc_test_bug():
    # Uu tien "test bug" o goc app chua script nay (v1.6.1): ke ca khi
    # thu_muc_mux trong settings OBS bi tro sai cho khac, file loi van
    # ve dung thu muc app de Dat gui goi zip. Khong suy duoc vi tri
    # script thi moi suy tu thu_muc_mux nhu cu.
    goc_app = _goc_app_tu_script()
    if goc_app:
        return os.path.join(goc_app, "test bug")
    return os.path.join(os.path.dirname(duong_dan_audio()), "test bug")

def ghi_loi_test_bug(viec, loi, tb_text=None, tiet_che_giay=0):
    """Ghi 1 file loi vao 'test bug', tra ve duong dan hoac None.
    tiet_che_giay > 0: cung 1 viec chi ghi lai sau khoang do (tranh
    spam hang tram file khi loi lap moi 2 giay). Khong bao gio nem loi
    ra ngoai — ghi loi ma loi thi chi log OBS, khong lam dung live."""
    try:
        if tiet_che_giay:
            lan_truoc = _da_ghi_loi_test_bug.get(viec, 0)
            if time.time() - lan_truoc < tiet_che_giay:
                return None
            _da_ghi_loi_test_bug[viec] = time.time()
        thu_muc = _thu_muc_test_bug()
        os.makedirs(thu_muc, exist_ok=True)
        moc = time.strftime("%Y%m%d-%H%M%S")
        duong = os.path.join(thu_muc, "loi-%s.txt" % moc)
        dem = 2
        while os.path.exists(duong):
            duong = os.path.join(thu_muc, "loi-%s-%d.txt" % (moc, dem))
            dem += 1
        try:
            nhom = phan_nhom_mau_giong(doc_state_tron())
            nhan = doc_nhan_giong(nhom)
            pool = "; ".join("%s engine=%s ban=%d" % (m, nhan.get(m), len(v))
                             for m, v in sorted(nhom.items())) or "(pool rong)"
        except Exception as e:
            pool = "(khong doc duoc pool: %s)" % e
        try:
            st = doc_state_tron()
            state = ("so_tron_tiep=%s da_tron_xong=%s so_doan=%s "
                     "ban_da_phat=%d cap_da_dung=%d luot_dung_nhom=%s"
                     % (st.get("so_tron_tiep"), st.get("da_tron_xong"),
                        st.get("so_doan"), len(st.get("ban_da_phat") or []),
                        len(st.get("cap_da_dung") or []),
                        st.get("luot_dung_nhom")))
        except Exception as e:
            state = "(khong doc duoc state: %s)" % e
        try:
            o_trong = "%.1f GB" % (shutil.disk_usage(thu_muc_mux).free
                                   / 1073741824.0)
        except Exception:
            o_trong = "?"
        noi_dung = (
            "Thoi gian: %s\n"
            "App hop nhat v%s (script OBS)\n"
            "Viec dang lam: %s\n"
            "Loi: %s\n"
            "He dieu hanh: %s\n"
            "Cau hinh phat: %s\n"
            "Pool bien tau: %s\n"
            "State chong lap: %s\n"
            "thu_muc_mux: %s\n"
            "O dia trong (o chua da-mux): %s\n\n"
            "--- Traceback / chi tiet ---\n%s\n"
            % (time.strftime("%Y-%m-%d %H:%M:%S"), PHIEN_BAN, viec, loi,
               platform.platform(), doc_cau_hinh_phat(), pool, state,
               thu_muc_mux, o_trong, tb_text or "(khong co)"))
        with open(duong, "w", encoding="utf-8") as f:
            f.write(noi_dung)
        ghi_log_tron("Da ghi chi tiet loi vao thu muc 'test bug': %s"
                     % os.path.basename(duong))
        return duong
    except Exception:
        return None


_da_bao_loi_nguon = {}

def lay_nguon(ten):
    src = obs.obs_get_source_by_name(ten)
    if src is None:
        bay_gio = time.time()
        lan_truoc = _da_bao_loi_nguon.get(ten, 0)
        if bay_gio - lan_truoc >= 60:
            ghi_log("KHONG TIM THAY nguon ten '%s' trong OBS. Kiem tra lai ten nguon." % ten)
            _da_bao_loi_nguon[ten] = bay_gio
    return src

def dat_file_video(nguon_video, duong_dan):
    settings = obs.obs_source_get_settings(nguon_video)
    obs.obs_data_set_string(settings, "local_file", duong_dan)
    obs.obs_source_update(nguon_video, settings)
    obs.obs_data_release(settings)

def khoi_dong_lai(nguon):
    obs.obs_source_media_restart(nguon)

def _duong_mix_tiep_theo():
    """Duong dan dich cua ban tron tiep theo (theo so_tron_tiep trong
    state) — dung de tro Video Cam toi truoc khi file ton tai."""
    state = doc_state_tron()
    so = state.get("so_tron_tiep") or 1
    return os.path.join(thu_muc_mux, "video-cam-mix-%03d.mp4" % so)


def _thu_bat_dau_chuan_bi_tron():
    """Bat dau chuan bi tron co tiet che: that bai thi chi thu lai sau
    60 giay (tranh spam log moi 2 giay khi thieu nguon). Tra ve True
    neu da co ban san sang / dang chay / vua bat dau."""
    global _lan_chuan_bi_tron_that_bai
    if tron_dang_chay is not None or mix_da_chuan_bi is not None:
        return True
    if time.time() - _lan_chuan_bi_tron_that_bai < 60:
        return False
    if bat_dau_chuan_bi_tron():
        return True
    _lan_chuan_bi_tron_that_bai = time.time()
    return False


def _tim_mix_moi_nhat():
    """Tim file tron video-cam-mix-*.mp4 moi nhat (so lon nhat) trong
    da-mux, con ton tai va co kich thuoc > 0. Chi nhan file co thoi
    luong khop video goc hien tai (lech <= 2 giay) khi ca 2 deu doc
    duoc — tranh phat nham ban tron cua video cu neu doi video ma file
    cu chua bi don. Khong doc duoc thoi luong thi van nhan (truong hop
    thuong gap la dung video). Tra ve duong dan day du hoac None."""
    try:
        ung = []
        for fn in os.listdir(thu_muc_mux):
            t = fn.lower()
            if not (t.startswith("video-cam-mix-") and t.endswith(".mp4") and ".tam." not in t):
                continue
            duong = os.path.join(thu_muc_mux, fn)
            try:
                if os.path.getsize(duong) <= 0:
                    continue
                so = int(fn[len("video-cam-mix-"):-len(".mp4")])
            except Exception:
                continue
            ung.append((so, duong))
    except Exception:
        return None
    if not ung:
        return None
    ung.sort(reverse=True)
    thoi_luong_goc = _lay_thoi_luong(duong_video_goc())
    for _so, duong in ung:
        if thoi_luong_goc is None:
            return duong
        d = _lay_thoi_luong(duong)
        if d is None or abs(d - thoi_luong_goc) <= 2.0:
            return duong
        ghi_log_tron("Bo qua file tron %s (thoi luong %.1fs khac video goc %.1fs — co the cua video cu)."
                     % (os.path.basename(duong), d, thoi_luong_goc))
    return None


def _chuan_bi_vong_dau_khi_nap():
    """Chuan bi vong dau + don file thua khi moi nap script (07/12/2026,
    thay _don_mux_het_han_khi_nap cu; sua v1.3.14: tu tro Video Cam ve
    ban tron da ghep san co thay vi de man den). Chay 1 lan moi lan nap:
      * Neu Video Cam dang tro toi file tron con ton tai -> GIU NGUYEN
        (dang phat tot, doi het vong thi doi nhu thuong).
      * Neu file hien tai da mat (bi xoa sau khi phat xong, vd tat nham
        OBS roi mo lai) hoac la ban thuan (video-cam-v*.mp4, khong bao
        gio phat) -> tro ngay sang ban tron moi nhat con trong da-mux
        (da tron xong, chua phat — khong phai phat lap) de live sang
        lai ngay, khoi cho doi tron ban moi. Khong co ban tron san thi
        tro ve duong dan ban tron tiep theo (file chua co -> OBS den
        toi khi tron xong).
      * Don file thua: mux thuan + tron thua + tam, TRU file Video Cam
        dang tro toi (sau khi hoi phuc, neu co).
      * Bat dau chuan bi ban tron tiep theo o nen NGAY.
    Chua co nguon video / video goc thi tra False de thu lai o tick sau
    (nguon co the xuat hien muon)."""
    global _da_chuan_bi_vong_dau, _cho_phat_mix_dau
    if _da_chuan_bi_vong_dau:
        return True
    video_goc = duong_video_goc()
    if not video_goc or not os.path.exists(video_goc):
        return False
    video = lay_nguon(ten_nguon_video)
    if video is None:
        return False
    try:
        s = obs.obs_source_get_settings(video)
        duong_dan_cu = obs.obs_data_get_string(s, "local_file")
        obs.obs_data_release(s)
        ten_cu = os.path.basename(duong_dan_cu or "").lower()
        la_ban_tron = (ten_cu.startswith("video-cam-mix-") and ten_cu.endswith(".mp4")
                       and ".tam." not in ten_cu)
        file_cu_con = bool(duong_dan_cu) and os.path.exists(duong_dan_cu)
        # Hoi phuc (v1.3.14): file hien tai da mat / la ban thuan -> tro
        # ngay sang ban tron moi nhat san co, khoi cho doi tron ban moi.
        if not (la_ban_tron and file_cu_con):
            moi_nhat = _tim_mix_moi_nhat()
            if moi_nhat and os.path.normcase(moi_nhat) != os.path.normcase(duong_dan_cu or ""):
                dat_file_video(video, moi_nhat)
                khoi_dong_lai(video)
                ghi_log("Video Cam tro toi file cu da mat / ban thuan — da hoi phuc sang ban tron san co %s."
                        % os.path.basename(moi_nhat))
                duong_dan_cu = moi_nhat
        # Don file thua: mux thuan + tron thua + tam. Giu lai file
        # Video Cam dang tro toi (sau khi hoi phuc, neu co).
        dem_thuan = 0
        dem_tron = 0
        giu = os.path.normcase(duong_dan_cu) if duong_dan_cu else ""
        try:
            for fn in os.listdir(thu_muc_mux):
                t = fn.lower()
                duong = os.path.join(thu_muc_mux, fn)
                if os.path.normcase(duong) == giu:
                    continue
                if t.startswith("video-cam-v") and t.endswith(".mp4") and ".tam." not in t:
                    try:
                        os.remove(duong)
                        dem_thuan += 1
                    except Exception:
                        pass
                elif (t.startswith("video-cam-mix-") and t.endswith(".mp4")) \
                        or t.endswith(".tam.wav") or t.endswith(".tam.mp4") \
                        or t.endswith(".tam.log"):
                    try:
                        os.remove(duong)
                        dem_tron += 1
                    except Exception:
                        pass
        except Exception:
            pass
        if dem_thuan:
            ghi_log_tron("Da xoa %d file mux thuan (video-cam-v*.mp4) — file worker chi lam mau, khong phat ban thuan nua." % dem_thuan)
        if dem_tron:
            ghi_log_tron("Da xoa %d file tron/tam thua tu phien truoc (dung 1 lan, khong phat lai)." % dem_tron)
        # Bat dau chuan bi ban tron tiep theo o nen ngay.
        if tron_dang_chay is None and mix_da_chuan_bi is None:
            if bat_dau_chuan_bi_tron():
                ghi_log_tron("Dang chuan bi ban tron dau tien o nen — mo OBS truoc vai phut de ban tron san sang truoc khi live.")
            else:
                ghi_log_tron("Chua chuan bi duoc ban tron dau tien — se thu lai sau (kiem tra ban DSP trong bien-tau/<mau>).")
        # Khi Video Cam chua co file mix hop le luc nap script: dat co
        # _cho_phat_mix_dau de ngay khi mix #1 xong thi doi_ban_va_phat_lai
        # tu tro file + khoi dong lai luon (khong tro truoc vao file chua
        # ton tai gay Missing Files / sai trang thai PLAYING).
        ten_hien = os.path.basename(duong_dan_cu or "").lower()
        dang_phat_tron = (ten_hien.startswith("video-cam-mix-") and ten_hien.endswith(".mp4")
                          and ".tam." not in ten_hien and os.path.exists(duong_dan_cu))
        if not dang_phat_tron:
            _cho_phat_mix_dau = True
            if mix_da_chuan_bi is not None and os.path.exists(mix_da_chuan_bi["duong_mux"]):
                dich = mix_da_chuan_bi["duong_mux"]
                dat_file_video(video, dich)
                khoi_dong_lai(video)
                _cho_phat_mix_dau = False
                ghi_log("Video Cam dang tro toi file cu — da chuyen sang ban tron %s."
                        % os.path.basename(dich))
            else:
                if duong_dan_cu:
                    dat_file_video(video, "")
                ghi_log("Video Cam dang cho ban tron dau tien mux xong (se tu phat ngay khi xong).")
    finally:
        obs.obs_source_release(video)
    _da_chuan_bi_vong_dau = True
    return True


def don_file_da_phat(duong_moi):
    """Don file video sau khi doi sang vong moi (dung 1 lan roi xoa):
    xoa MOI file video da ghep trong da-mux NGOAI TRU file dang phat
    (va file tron dang chuan bi o nen, neu co). File vua phat xong, file
    tron thua, file thuan chua phat — deu xoa, khong de lai nang may.
    Khong bao gio xoa video-cam.mp4 goc, file .tam.* dang ghep, hay file
    .wav trong bien-tau (pool nguon giu nguyen)."""
    bao_ve = {os.path.normcase(duong_moi)}
    if mix_da_chuan_bi is not None:
        bao_ve.add(os.path.normcase(mix_da_chuan_bi["duong_mux"]))
    if tron_dang_chay is not None:
        dich = tron_dang_chay.get("dich_mux")
        if dich:
            bao_ve.add(os.path.normcase(dich))
    try:
        files = [os.path.join(thu_muc_mux, f) for f in os.listdir(thu_muc_mux)
                 if la_file_video_da_ghep(f)]
    except Exception as e:
        ghi_log("Khong quet duoc thu muc mux de don file cu: %s" % e)
        return
    for p in files:
        if os.path.normcase(p) in bao_ve:
            continue
        try:
            os.remove(p)
            ghi_log("Da xoa file video da ghep %s (dung 1 lan)." % os.path.basename(p))
        except Exception as e:
            ghi_log("Khong xoa duoc %s: %s — se thu lai lan doi video sau."
                    % (os.path.basename(p), e))

# ------------------------------------------------------------------ tron just-in-time
# State tron-mux-state.json (dat canh thu muc bien-tau):
# chi nho hash pattern da dung + so thu tu ban tron + luot dung tung
# mau. File NGUON trong bien-tau KHONG bi xoa trong luc live — pool
# co dinh, dung lai qua cac ban tron; chi pattern la khong bao gio lap
# lai. KHONG dung chung file state voi ban OpenVoice.
def _duong_state_tron():
    return os.path.join(duong_dan_audio(), TRON_STATE_TEN)

def _mac_dinh_state_tron():
    # Hybrid: khong co worker nen khong co cap_danh_sach / cap_loi /
    # anh_xa_cao_do. Them luot_dung_nhom {ten mau: so vong da dung} de
    # chon nhom it dung nhat truoc (sat moc ly thuyet K*81 vong).
    # v1.1 them ban_da_phat (khoa "giong/file" da phat o che do nguyen
    # ban) + so_chu_ky_nguyen_ban — chi THEM truong, state cu doc duoc.
    return {"phien_ban": 1, "so_tron_tiep": 1, "so_doan": 0, "thoi_luong": 0.0,
            "video_ky": "", "luot_dung_nhom": {}, "hash_pattern": [],
            "da_tron_xong": 0, "so_lan_reset_pattern": 0, "cap_da_dung": [],
            "ban_da_phat": [], "so_chu_ky_nguyen_ban": 0}

_da_canh_bao_state = set()

def doc_state_tron():
    """Doc tron-mux-state.json, validate kieu tung truong. File thieu /
    hong / sai kieu thi tra ve mac dinh (khong dung script)."""
    duong = _duong_state_tron()
    mac_dinh = _mac_dinh_state_tron()
    try:
        # utf-8-sig: file sua tay bang Notepad/PowerShell co BOM van doc
        # duoc, khong mat tri nho chong lap oan.
        with open(duong, "r", encoding="utf-8-sig") as f:
            du_lieu = json.load(f)
    except Exception:
        return mac_dinh
    if not isinstance(du_lieu, dict):
        ghi_log_tron("CANH BAO: %s khong phai dict — dung trang thai mac dinh." % TRON_STATE_TEN)
        return mac_dinh
    for truong in ("so_tron_tiep", "so_doan", "da_tron_xong", "so_lan_reset_pattern",
                   "so_chu_ky_nguyen_ban"):
        if not isinstance(du_lieu.get(truong), int) or isinstance(du_lieu.get(truong), bool):
            # Chi canh bao 1 lan/truong moi lan nap script (doc state
            # rat thuong xuyen, canh bao moi lan se spam log).
            if truong not in _da_canh_bao_state:
                _da_canh_bao_state.add(truong)
                ghi_log_tron("CANH BAO: %s: %s sai kieu — dat lai %s."
                             % (TRON_STATE_TEN, truong, mac_dinh[truong]))
            du_lieu[truong] = mac_dinh[truong]
    # Kep gia tri am (state sua tay/hong): so_tron_tiep am sinh ten file
    # video-cam-mix--05.mp4, luot_dung_nhom am khien 1 giong chiem het
    # cac vong sau de "bat kip".
    du_lieu["so_tron_tiep"] = max(1, du_lieu["so_tron_tiep"])
    for truong in ("so_doan", "da_tron_xong", "so_lan_reset_pattern",
                   "so_chu_ky_nguyen_ban"):
        du_lieu[truong] = max(0, du_lieu[truong])
    if not isinstance(du_lieu.get("thoi_luong"), (int, float)) \
            or isinstance(du_lieu.get("thoi_luong"), bool) \
            or not math.isfinite(du_lieu["thoi_luong"]) \
            or du_lieu["thoi_luong"] < 0:
        du_lieu["thoi_luong"] = 0.0
    if not isinstance(du_lieu.get("video_ky"), str):
        du_lieu["video_ky"] = ""
    if not isinstance(du_lieu.get("luot_dung_nhom"), dict):
        du_lieu["luot_dung_nhom"] = {}
    else:
        # Gia tri luot phai la so nguyen (state hong tay sua co the chua
        # chu -> sort chon giong se crash giua live).
        du_lieu["luot_dung_nhom"] = {
            k: max(0, v) for k, v in du_lieu["luot_dung_nhom"].items()
            if isinstance(k, str) and isinstance(v, int)
            and not isinstance(v, bool)}
    if not isinstance(du_lieu.get("hash_pattern"), list):
        du_lieu["hash_pattern"] = []
    else:
        du_lieu["hash_pattern"] = [h for h in du_lieu["hash_pattern"]
                                   if isinstance(h, str)]
    if not isinstance(du_lieu.get("cap_da_dung"), list):
        du_lieu["cap_da_dung"] = []
    if not isinstance(du_lieu.get("ban_da_phat"), list):
        du_lieu["ban_da_phat"] = []
    else:
        du_lieu["ban_da_phat"] = [k for k in du_lieu["ban_da_phat"]
                                  if isinstance(k, str)]
    for truong, gia_tri in mac_dinh.items():
        du_lieu.setdefault(truong, gia_tri)
    return du_lieu

def _doi_ten_thu_lai(nguon, dich, lan=3, cho=1.0):
    """Doi ten co thu lai (phong file dich bi khoa tam thoi tren Windows)."""
    for i in range(lan):
        try:
            os.replace(nguon, dich)
            return True
        except Exception:
            if i < lan - 1:
                time.sleep(cho)
    return False

def ghi_state_tron(state):
    """Ghi tron-mux-state.json kieu atomic: ghi file tam cung thu muc,
    flush + fsync, roi os.replace — crash/mat dien giua luc ghi khong
    de lai file nua voi."""
    duong = _duong_state_tron()
    try:
        tam = duong + ".tam"
        with open(tam, "w", encoding="utf-8") as f:
            json.dump(state, f, ensure_ascii=False, indent=2)
            f.flush()
            os.fsync(f.fileno())
        if not _doi_ten_thu_lai(tam, duong):
            ghi_log_tron("CANH BAO: khong ghi duoc %s (doi ten that bai)." % TRON_STATE_TEN)
            ghi_loi_test_bug("ghi state chong lap",
                             "doi ten file state that bai (file bi khoa?)",
                             tiet_che_giay=600)
    except Exception as e:
        ghi_log_tron("CANH BAO: khong ghi duoc %s: %s" % (TRON_STATE_TEN, e))
        ghi_loi_test_bug("ghi state chong lap", e, traceback.format_exc(),
                         tiet_che_giay=600)

def _cong_cu_kem_app(ten):
    """ffmpeg/ffprobe kem app (v1.5.3, di dong may moi): ban exe kem
    thu muc ffmpeg/ o goc app — uu tien ban kem do (suy tu vi tri
    script obs/ nay, roi tu thu_muc_mux: da-mux -> du-lieu -> goc
    app), khong co moi dung ban tren PATH he thong nhu cu. OBS tren
    may moi thuong khong co ffmpeg tren PATH nen ban kem la duong
    chinh."""
    ung_vien = []
    try:
        goc_script = os.path.dirname(os.path.dirname(
            os.path.abspath(__file__)))
        ung_vien.append(os.path.join(goc_script, "ffmpeg", ten))
    except Exception:
        pass
    try:
        goc_mux = os.path.dirname(duong_dan_audio())
        ung_vien.append(os.path.join(goc_mux, "ffmpeg", ten))
    except Exception:
        pass
    for duong in ung_vien:
        if os.path.isfile(duong):
            return duong
    return ten[:-4] if ten.endswith(".exe") else ten


def _ffmpeg():
    return _cong_cu_kem_app("ffmpeg.exe")


def _ffprobe():
    return _cong_cu_kem_app("ffprobe.exe")


_da_canh_bao_duong_dan = set()


def _chuan_hoa_duong(duong):
    return os.path.normcase(os.path.normpath(duong or ""))


def _kiem_tra_duong_dan_obs():
    """Log ro cac duong dan OBS dang dung khi nap script (v1.6.1) de
    Dat doi chieu, va CANH BAO neu thu_muc_mux luu trong settings OBS
    khong phai du-lieu/da-mux cua app chua script nay (vd con tro
    thu muc app cu sau khi chuyen may/chuyen thu muc) hoac khong ton
    tai. Khong tu doi im lang: script van dung gia tri trong settings,
    Dat sua o Tools > Scripts > thu_muc_mux hoac add lai script tu
    thu muc app moi. Canh bao ghi ca vao test bug (tiet che 1 gio)."""
    goc_app = _goc_app_tu_script()
    mac_dinh = _thu_muc_mux_mac_dinh()
    try:
        duong_script = os.path.abspath(__file__)
    except Exception:
        duong_script = "(OBS khong cho biet vi tri script)"
    ghi_log("Duong dan OBS dang dung (v%s):" % PHIEN_BAN)
    ghi_log("  script: %s" % duong_script)
    ghi_log("  thu_muc_mux (settings OBS): %s" % thu_muc_mux)
    ghi_log("  thu_muc_mux chuan cua app nay: %s" % mac_dinh)
    ghi_log("  video goc: %s (%s)" % (
        duong_video_goc(),
        "da co" if os.path.isfile(duong_video_goc()) else "CHUA CO"))
    ghi_log("  pool bien-tau: %s" % _thu_muc_bien_tau())
    ghi_log("  cau hinh phat: %s" % os.path.join(
        duong_dan_audio(), CAU_HINH_PHAT_TEN))
    ghi_log("  state chong lap: %s" % os.path.join(
        duong_dan_audio(), TRON_STATE_TEN))
    ghi_log("  ffmpeg: %s | ffprobe: %s" % (_ffmpeg(), _ffprobe()))
    ghi_log("  test bug: %s" % _thu_muc_test_bug())
    van_de = []
    if not os.path.isdir(thu_muc_mux):
        van_de.append(
            "thu_muc_mux '%s' KHONG TON TAI" % thu_muc_mux)
    if goc_app and _chuan_hoa_duong(thu_muc_mux) != _chuan_hoa_duong(mac_dinh):
        van_de.append(
            "thu_muc_mux trong settings OBS ('%s') KHONG phai "
            "du-lieu/da-mux cua app chua script nay ('%s') - co the "
            "con tro thu muc app cu sau khi chuyen may/chuyen thu muc"
            % (thu_muc_mux, mac_dinh))
    if van_de:
        thong_diep = (
            "CANH BAO DUONG DAN OBS: " + "; ".join(van_de) +
            ". Script KHONG tu doi, van dung gia tri trong settings. "
            "Sua o Tools > Scripts > thu_muc_mux thanh '%s', hoac xoa "
            "script cu va add lai obs/obs-tron-app.py tu thu muc app "
            "hien tai; scene thi bam 'Tao scene OBS cho may nay' o tab "
            "Phat live cua app roi import lai." % mac_dinh)
        ghi_log(thong_diep)
        khoa = _chuan_hoa_duong(thu_muc_mux)
        if khoa not in _da_canh_bao_duong_dan:
            _da_canh_bao_duong_dan.add(khoa)
            ghi_loi_test_bug("canh bao duong dan OBS (thu_muc_mux lech)",
                             thong_diep, tiet_che_giay=3600)
    return not van_de


def _kw_khong_cua_so():
    """Windows: chay ffmpeg con KHONG hien cua so cmd (giong worker
    _kw_khong_cua_so): CREATE_NO_WINDOW + STARTUPINFO SW_HIDE. getattr
    de chay duoc ca khi test tren Linux."""
    if os.name == "nt":
        kw = {"creationflags": getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)}
        si_cls = getattr(subprocess, "STARTUPINFO", None)
        if si_cls is not None:
            si = si_cls()
            si.dwFlags |= getattr(subprocess, "STARTF_USESHOWWINDOW", 0x00000001)
            si.wShowWindow = getattr(subprocess, "SW_HIDE", 0)
            kw["startupinfo"] = si
        return kw
    return {}

def _lay_thoi_luong(duong):
    """Thoi luong (giay) cua 1 file audio/video bang ffprobe, None neu loi."""
    try:
        p = subprocess.run(
            [_ffprobe(), "-v", "error", "-show_entries", "format=duration",
             "-of", "default=noprint_wrappers=1:nokey=1", duong],
            stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            text=True, timeout=60, **_kw_khong_cua_so())
        if p.returncode == 0 and p.stdout.strip():
            return float(p.stdout.strip())
    except Exception:
        pass
    return None

def _video_ky():
    """Dau hieu nhan dang video goc hien tai: kich thuoc + thoi luong
    (ffprobe) + sha1 cua 1MB dau file. On dinh khi copy lai cung 1 file
    (mtime moi khong doi ky) — copy lai video khong reset tri nho
    pattern hash, video dung lai nhieu lan khong lap pattern qua cac
    phien. Doi video that (noi dung khac) -> reset trang thai tron
    (pattern + anh xa cao do cu khong con y nghia voi video moi).
    Chu y: ky cu (kich thuoc-mtime) khong khop dinh dang moi nen lan
    chay dau sau khi cap nhat se reset pattern 1 lan, sau do on dinh."""
    video = duong_video_goc()
    try:
        kich_thuoc = os.path.getsize(video)
    except Exception:
        return ""
    thoi_luong = _lay_thoi_luong(video)
    sha = ""
    try:
        h = hashlib.sha1()
        with open(video, "rb") as f:
            h.update(f.read(1024 * 1024))
        sha = h.hexdigest()[:16]
    except Exception:
        sha = ""
    if not thoi_luong or thoi_luong <= 0 or not sha:
        # Khong doc duoc (ffprobe loi tam thoi/file dang bi khoa): tra ""
        # = chua biet, nguoi goi giu ky cu. Tra ky nua voi (thoi luong -1)
        # se khac ky cu -> reset toan bo tri nho chong lap + danh so ban
        # tron lai tu #1 de len file dang phat.
        return ""
    return "%d-%.3f-%s" % (kich_thuoc, thoi_luong, sha)

def _thu_muc_bien_tau():
    """Thu muc bien-tau: moi thu muc con la 1 mau giong (goc), chua
    cac ban DSP *_ban<N>.wav cua mau do."""
    return os.path.join(duong_dan_audio(), "bien-tau")

def _khoa_nguon(mau, ten_file):
    """Khoa duy nhat cua 1 file nguon trong pool: 'mau/ten-file'."""
    return "%s/%s" % (mau, ten_file)

def _duong_nguon(khoa):
    """Duong dan day du cua 1 khoa nguon."""
    mau, ten_file = khoa.split("/", 1)
    return os.path.join(_thu_muc_bien_tau(), mau, ten_file)

def phan_nhom_mau_giong(state):
    """Tra ve {ten mau: [khoa nguon]} cho cac ban DSP con ton tai trong
    bien-tau/<mau>/*_ban<N>.wav. Moi thu muc con la 1 nhom (1 mau
    giong goc); 1 vong live chi tron trong 1 nhom de giong noi lien
    mach 1 nguoi trong suot 30 phut. File khong theo mau *_ban*.wav
    (vd file goc copy nho, file _audio-goc.wav) thi bo qua. Khong can
    anh xa cao do nhu ban OpenVoice (nhom o day la mau giong, khong
    phai muc cao do)."""
    thu_muc = _thu_muc_bien_tau()
    nhom = {}
    try:
        cac_mau = sorted(d for d in os.listdir(thu_muc)
                         if os.path.isdir(os.path.join(thu_muc, d)))
    except Exception as e:
        ghi_log_tron("Khong doc duoc thu muc bien-tau: %s" % e)
        return {}
    for mau in cac_mau:
        thu_muc_mau = os.path.join(thu_muc, mau)
        try:
            files = sorted(
                f for f in os.listdir(thu_muc_mau)
                if re.search(r"_ban\d+\.wav$", f.lower())
                and ".tam." not in f.lower()
                and ".pcm." not in f.lower()
                # Loai thu muc ten *_ban.wav va file 0 byte (ren do dang
                # ghi): chon trung la ffmpeg loi, dot ban/pattern oan.
                and os.path.isfile(os.path.join(thu_muc_mau, f))
                and os.path.getsize(os.path.join(thu_muc_mau, f)) > 0)
        except Exception:
            continue
        if files:
            nhom[mau] = [_khoa_nguon(mau, f) for f in files]
    return nhom

def doc_cau_hinh_phat():
    """Doc du-lieu/cau-hinh-phat.json (app ghi khi doi che do o tab Phat
    live). Goi MOI VONG khi chuan bi ban phat nen doi che do tren app co
    hieu luc vong ke tiep, khong can dung OBS / add lai script. File
    thieu/hong/gia tri la -> "tu-dong"."""
    try:
        with open(os.path.join(duong_dan_audio(), CAU_HINH_PHAT_TEN),
                  "r", encoding="utf-8-sig") as f:
            du_lieu = json.load(f)
        che_do = du_lieu.get("che_do") if isinstance(du_lieu, dict) else None
        if che_do in ("nguyen-ban", "tron-doan", "tu-dong"):
            return che_do
    except Exception:
        pass
    return CHE_DO_MAC_DINH


def xac_dinh_che_do(nhom, cau_hinh=None):
    """Che do theo nguong pool (logic v1.1, giu lam du phong cho giong
    chua co nhan nguon): cau hinh ro rang thi theo cau hinh; "tu-dong"
    thi pool trung binh >= NGUONG_BAN_NGUYEN_BAN ban/giong -> nguyen
    ban, it hon -> tron doan. Pool rong -> tron-doan."""
    if cau_hinh is None:
        cau_hinh = doc_cau_hinh_phat()
    if cau_hinh in ("nguyen-ban", "tron-doan"):
        return cau_hinh
    cac_nhom = [c for c in nhom if nhom[c]]
    if not cac_nhom:
        return "tron-doan"
    trung_binh = sum(len(nhom[c]) for c in cac_nhom) / float(len(cac_nhom))
    return "nguyen-ban" if trung_binh >= NGUONG_BAN_NGUYEN_BAN else "tron-doan"


def doc_nhan_giong(nhom):
    """Nhan nguon tung giong trong pool (v1.2): doc
    bien-tau/<giong>/nguon.json (app ghi khi tao/nhan ban giong hoac
    Dat gan tay tren giao dien). Tra ve {ten giong: engine} voi engine
    "omnivoice" | "openvoice" | "chua-ro" (thieu file / hong / gia tri
    la). Doc MOI VONG cung cau hinh phat nen gan nhan tren app co hieu
    luc vong ke tiep, khong can dung OBS."""
    nhan = {}
    for mau in nhom:
        engine = "chua-ro"
        try:
            with open(os.path.join(_thu_muc_bien_tau(), mau, NHAN_NGUON_TEN),
                      "r", encoding="utf-8-sig") as f:
                du_lieu = json.load(f)
            gia_tri = du_lieu.get("engine") if isinstance(du_lieu, dict) else None
            if gia_tri in ("omnivoice", "openvoice"):
                engine = gia_tri
        except Exception:
            pass
        nhan[mau] = engine
    return nhan


def doc_diem_giong(nhom):
    """Diem tu dong tung giong (v1.4, app cham do ro chu 0-10, ghi o
    bien-tau/<giong>/nguon.json truong "diem"). Tra ve {giong: diem},
    giong khong co diem = 0. Hoa luot dung thi giong diem cao xoay
    truoc; moi giong con lai van dung het de toi da vong sach."""
    diem = {}
    for mau in nhom:
        gia_tri = 0.0
        try:
            with open(os.path.join(_thu_muc_bien_tau(), mau,
                                   NHAN_NGUON_TEN),
                      "r", encoding="utf-8-sig") as f:
                du_lieu = json.load(f)
            if isinstance(du_lieu, dict):
                tho = du_lieu.get("diem")
                gia_tri = float(tho) if isinstance(tho, (int, float)) \
                    and not isinstance(tho, bool) else 0.0
                # NaN/inf (JSON cho phep literal NaN) lam sort chon giong
                # ra thu tu bat dinh; kep ve thang diem 0-10 cua app.
                if not math.isfinite(gia_tri):
                    gia_tri = 0.0
                gia_tri = max(0.0, min(10.0, gia_tri))
        except Exception:
            pass
        diem[mau] = gia_tri
    return diem


def che_do_cua_giong(mau, nhom, nhan, cau_hinh):
    """Che do ap dung cho 1 giong cu the (v1.2): cau hinh ghi de
    ("nguyen-ban"/"tron-doan") thang nhan; "tu-dong" thi theo nhan
    engine cua giong do — omnivoice phat nguyen ban (pool 81 ban/giong
    cuc lon, khong can tron), openvoice tron doan 60s (pool mau nho
    can ghep doan nhan to hop), chua-ro theo nguong pool nhu v1.1."""
    if cau_hinh in ("nguyen-ban", "tron-doan"):
        return cau_hinh
    engine = (nhan or {}).get(mau, "chua-ro")
    if engine == "omnivoice":
        return "nguyen-ban"
    if engine == "openvoice":
        return "tron-doan"
    return xac_dinh_che_do(nhom, "tu-dong")


def chon_giong_va_che_do(state, nhom, nhan, cau_hinh):
    """Chon giong cho vong nay + che do cua giong do (v1.2, pool lan
    OmniVoice/OpenVoice van dung tung vong): ung vien la cac giong
    phat duoc — giong ap che do nguyen-ban chi la ung vien khi con ban
    chua phat (het ban cua rieng giong do thi tam nghi, giong khac
    phat tiep); giong tron-doan luon la ung vien. Chon giong it luot
    dung nhat truoc (luot_dung_nhom dung chung 2 che do). Neu MOI giong
    nguyen-ban deu het ban va khong con ung vien nao (pool toan
    nguyen-ban da phat het) thi canh bao + reset ban_da_phat bat dau
    chu ky moi nhu v1.1, khong dung hinh. Tra ve (ten giong, che_do)
    hoac None khi pool rong."""
    cac_nhom = [c for c in nhom if nhom[c]]
    if not cac_nhom:
        return None
    che_do_theo_giong = {mau: che_do_cua_giong(mau, nhom, nhan, cau_hinh)
                         for mau in cac_nhom}
    da_phat = set(state.get("ban_da_phat") or [])

    def _ung_vien():
        ds = []
        for mau in cac_nhom:
            if che_do_theo_giong[mau] == "nguyen-ban" and \
                    all(k in da_phat for k in nhom[mau]):
                continue
            ds.append(mau)
        return ds

    ung_vien = _ung_vien()
    if not ung_vien:
        tong = sum(len(nhom[mau]) for mau in cac_nhom)
        state["so_chu_ky_nguyen_ban"] = state.get("so_chu_ky_nguyen_ban", 0) + 1
        ghi_log_tron("CANH BAO: da phat het %d ban bien tau (het pool nguyen ban) "
                     "— bat dau chu ky moi lan %d, cac ban se phat lai tu dau. "
                     "Them giong / nhan them ban DSP de keo dai chu ky sach."
                     % (tong, state["so_chu_ky_nguyen_ban"]))
        state["ban_da_phat"] = []
        da_phat = set()
        ung_vien = _ung_vien()
    luot = state.get("luot_dung_nhom") or {}
    diem = doc_diem_giong(nhom)
    random.shuffle(ung_vien)
    # It luot dung nhat truoc; hoa luot thi giong diem cao xoay truoc.
    ung_vien.sort(key=lambda m: (luot.get(m, 0), -diem.get(m, 0), m))
    mau = ung_vien[0]
    return mau, che_do_theo_giong[mau]


def chon_ban_nguyen_ban(state, nhom, mau_chon=None):
    """Chon 1 ban bien tau de phat NGUYEN BAN vong nay (v1.1, duong
    OmniVoice + DSP): chi chon ban CHUA phat (khong nam trong
    state["ban_da_phat"]), uu tien GIONG IT LUOT PHAT NHAT (luot_dung_nhom,
    dung chung voi che do tron) de cac giong xoay deu; trong giong chon
    ngau nhien 1 ban chua phat. Het pool (moi ban da phat 1 lan) thi ghi
    log CANH BAO ro + xoa ban_da_phat bat dau chu ky moi, khong dung
    hinh. Ghi ban vua chon vao state ngay (nguoi goi ghi state truoc khi
    chay ffmpeg, crash cung khong phat lap mu). Tra ve (ten giong, khoa
    nguon) hoac None khi pool rong. v1.2: mau_chon la giong da duoc
    chon_giong_va_che_do chon san theo nhan engine — chi chon ban trong
    giong do (viec het pool/chu ky moi da xu ly o buoc chon giong)."""
    cac_nhom = [c for c in nhom if nhom[c]]
    if mau_chon is not None:
        cac_nhom = [mau_chon] if nhom.get(mau_chon) else []
    if not cac_nhom:
        return None
    da_phat = set(state.get("ban_da_phat") or [])
    con_lai = {mau: [k for k in nhom[mau] if k not in da_phat]
               for mau in cac_nhom}
    if not any(con_lai.values()):
        tong = sum(len(nhom[mau]) for mau in cac_nhom)
        state["so_chu_ky_nguyen_ban"] = state.get("so_chu_ky_nguyen_ban", 0) + 1
        ghi_log_tron("CANH BAO: da phat het %d ban bien tau (het pool nguyen ban) "
                     "— bat dau chu ky moi lan %d, cac ban se phat lai tu dau. "
                     "Them giong / nhan them ban DSP de keo dai chu ky sach."
                     % (tong, state["so_chu_ky_nguyen_ban"]))
        state["ban_da_phat"] = []
        da_phat = set()
        con_lai = {mau: list(nhom[mau]) for mau in cac_nhom}
    luot = state.get("luot_dung_nhom") or {}
    diem = doc_diem_giong(nhom)
    ung_vien = [mau for mau in cac_nhom if con_lai[mau]]
    random.shuffle(ung_vien)
    ung_vien.sort(key=lambda m: (luot.get(m, 0), -diem.get(m, 0), m))
    mau = ung_vien[0]
    khoa = random.choice(con_lai[mau])
    state["ban_da_phat"] = list(state.get("ban_da_phat") or []) + [khoa]
    state["luot_dung_nhom"] = dict(luot)
    state["luot_dung_nhom"][mau] = luot.get(mau, 0) + 1
    return mau, khoa


def _hash_pattern(cao_do, lua_chon):
    """Hash pattern 1 ban tron (cao do + day nguon tung doan)."""
    chuoi = json.dumps([cao_do, list(lua_chon)], ensure_ascii=False,
                       separators=(",", ":"))
    return hashlib.sha1(chuoi.encode("utf-8")).hexdigest()

def _cap_doan_cua_pattern(lua_chon):
    """Danh sach cap doan cua 1 pattern: cap ke o vi tri i la
    (doan i cua file X, doan i+1 cua file Y) — dinh danh bang
    (X, Y, i) vi doan i cua file X la noi dung khac doan j cua file X."""
    return [(lua_chon[i], lua_chon[i + 1], i) for i in range(len(lua_chon) - 1)]


def _chon_greedy_theo_vi_tri(nguon, so_doan, da_dung_vi_tri, cap_cam_nguon,
                             nguon_da_dung_vi_tri=None):
    """Chon pattern tham lam theo quy tac cap doan (v1.3.9): cap ke o vi
    tri i chi cam khi cap (X, Y) da dung o DUNG vi tri i truoc day —
    cung cap (X, Y) o vi tri khac la doan am thanh khac nen duoc phep.
    Moi buoc uu tien cap chua dung o vi tri do, neu het thi chon cap it
    dung nhat o vi tri do. Khong bao gio ket tron.
    (v1.3.18) Them quy tac nguon-theo-vi-tri: cung nguon X dung lai o
    DUNG vi tri i qua cac vong se cho doan am thanh giong het vong cu o
    dung cho do tren timeline — sau ~24 vong (~12 gio, 20 mau) ~30%
    doan lap lai kieu nay. Moi buoc, sau quy tac cap doan, uu tien
    nguon chua/ it dung o vi tri doan sap chon. Khi pool 20 nguon da
    dung het o 1 vi tri (sau ~20 vong) thi lap nguon la bat buoc —
    luc do moi doan van duoc bien doi cao do/khau do rieng (seed theo
    pattern) nen am thanh van khac vong cu."""
    nguon_da_dung_vi_tri = nguon_da_dung_vi_tri or {}
    lua_chon = []
    for _i in range(so_doan):
        if not lua_chon:
            # Doan dau (vi tri 0): uu tien nguon it dung nhat o vi tri 0.
            dem0 = nguon_da_dung_vi_tri.get(0, {})
            tot = min(dem0.get(s, 0) for s in nguon)
            lua_chon.append(random.choice([s for s in nguon
                                           if dem0.get(s, 0) == tot]))
            continue
        vi_tri = len(lua_chon) - 1  # cap (lua_chon[-1], moi) o vi tri nay
        truoc = lua_chon[-1]
        ung = [s for s in nguon if s != truoc]
        if not ung:
            ung = list(nguon)
        cam_i = da_dung_vi_tri.get(vi_tri, {})
        # Nguon ung vien se nam o vi tri vi_tri + 1 tren timeline.
        dem_nguon_i = nguon_da_dung_vi_tri.get(vi_tri + 1, {})

        def _diem(s, _truoc=truoc, _cam_i=cam_i, _dem_nguon_i=dem_nguon_i):
            c = (_truoc, s)
            if c in cap_cam_nguon:
                return (1, 0, _dem_nguon_i.get(s, 0))
            # (a) cap (truoc, s) da dung o vi tri nay -> tranh truoc
            #     (quy tac cu, giu uu tien cao nhat);
            # (b) trong so cap chua dung, uu tien cap it dung nhat;
            # (c) roi moi den nguon it dung nhat o vi tri sap chon.
            return (0, _cam_i.get(c, 0), _dem_nguon_i.get(s, 0))
        ung.sort(key=_diem)
        tot_nhat = _diem(ung[0])
        ung = [s for s in ung if _diem(s) == tot_nhat]
        lua_chon.append(random.choice(ung))
    return lua_chon


def chon_ban_tron(state, nhom, so_doan, mau_chon=None):
    """Chon 1 ban tron (hybrid): 1 vong dung 1 MAU GIONG (1 thu muc con
    trong bien-tau), moi doan 60 giay lay 1 ban DSP cua mau do.
    Khac ban OpenVoice: nhom o day la mau giong chu khong phai muc cao
    do, va nhom duoc chon theo luot dung IT NHAT truoc (khong xao ngau
    nhien) de tien sat moc ly thuyet K*81 vong sach — mo phong 5 mau x
    81 ban: chon ngau nhien thi trung dau tien o vong ~352, chon it
    dung nhat thi sat 405 vong (202,5 gio).
    Quy tac cap doan + nguon-theo-vi-tri (v1.3.18) giu nguyen: cap ke
    (X, Y) chi cam khi da dung o DUNG vi tri i; nguon X tranh lap lai
    o dung vi tri i qua cac vong. Pool moi mau co 81 ban DSP (9 cao do
    x 9 do lech f0) nen moi mau dung duoc toi da 81 vong sach.
    Tra ve (ten mau, lua_chon, hash) hoac None."""
    hash_da_dung = set(state.get("hash_pattern") or [])
    cap_da_dung = state.get("cap_da_dung") or []
    # da_dung_vi_tri[i] = Counter cap (X, Y) da dung o vi tri i.
    # Muc 2 phan tu [X, Y] (ban cu v1.3.8) hieu la cam o MOI vi tri.
    da_dung_vi_tri = {}
    cap_cam_nguon = set()
    # nguon_da_dung_vi_tri[i] = Counter nguon da dung o vi tri i — suy
    # RA TU cap_da_dung san co, khong them truong state moi: cap
    # [X, Y, i] nghia la X dung o vi tri i va Y dung o vi tri i+1.
    nguon_da_dung_vi_tri = {}
    for c in cap_da_dung:
        if isinstance(c, (list, tuple)) and len(c) == 3:
            try:
                vi_tri = int(c[2])
                if not (isinstance(c[0], str) and isinstance(c[1], str)
                        and 0 <= vi_tri <= 100000):
                    continue
                da_dung_vi_tri.setdefault(vi_tri, Counter())[(c[0], c[1])] += 1
                nguon_da_dung_vi_tri.setdefault(vi_tri, Counter())[c[0]] += 1
                nguon_da_dung_vi_tri.setdefault(vi_tri + 1, Counter())[c[1]] += 1
            except Exception:
                pass
        elif isinstance(c, (list, tuple)) and len(c) == 2 \
                and isinstance(c[0], str) and isinstance(c[1], str):
            cap_cam_nguon.add((c[0], c[1]))
    cac_nhom = [c for c in nhom if nhom[c]]
    if mau_chon is not None:
        # v1.2: giong da chon san theo nhan engine — chi tron trong
        # pool cua giong do, khong nhay sang giong khac (giong do la
        # OpenVoice thi tron, giong OmniVoice khong bi tron lan).
        cac_nhom = [mau_chon] if nhom.get(mau_chon) else []
    if not cac_nhom:
        return None
    # Uu tien nhom it dung nhat (so vong da dung luu trong state);
    # cung luot thi xao de khong cung 1 thu tu moi lan nap script.
    luot = state.get("luot_dung_nhom") or {}
    diem = doc_diem_giong(nhom)
    random.shuffle(cac_nhom)
    cac_nhom.sort(key=lambda m: (luot.get(m, 0), -diem.get(m, 0), m))
    for mau in cac_nhom:
        nguon = nhom[mau]
        for _ in range(100):
            lua_chon = _chon_greedy_theo_vi_tri(
                nguon, so_doan, da_dung_vi_tri, cap_cam_nguon,
                nguon_da_dung_vi_tri)
            h = _hash_pattern(mau, lua_chon)
            if h not in hash_da_dung:
                # Ghi cac cap doan vua dung vao state (nguoi goi ghi state
                # ngay sau) de cac vong sau khong dung lai cap doan nay nua.
                moi = _cap_doan_cua_pattern(lua_chon)
                state["cap_da_dung"] = cap_da_dung + [[a, b, i] for a, b, i in moi]
                state["luot_dung_nhom"] = dict(luot)
                state["luot_dung_nhom"][mau] = luot.get(mau, 0) + 1
                lap_lai = sum(
                    1 for a, b, i in moi
                    if da_dung_vi_tri.get(i, {}).get((a, b), 0) > 0
                    or (a, b) in cap_cam_nguon)
                if lap_lai:
                    ghi_log_tron("CANH BAO: vong nay phai lap lai %d cap doan da dung (pool cap gan het — them mau giong / them ban DSP de het lap)." % lap_lai)
                return mau, lua_chon, h
    return None

def _reset_pattern_khi_het(state):
    """Phao cuu sinh khi het pattern (pool mau nho): reset danh sach hash
    pattern da dung de live chay tiep bang pattern cu, thay vi dung hinh.
    Giu lai hash vua dung (vong dang phat) de vong sau khong lap ngay.
    Tang bo dem so_lan_reset_pattern de panel bao. Nguoi goi ghi state
    ngay sau khi chon duoc pattern moi. Tra ve True."""
    da_dung = list(state.get("hash_pattern") or [])
    state["hash_pattern"] = da_dung[-1:]
    state["so_lan_reset_pattern"] = state.get("so_lan_reset_pattern", 0) + 1
    ghi_log_tron("CANH BAO: het pattern sau %d ban (pool mau nho?) — reset danh sach pattern da dung (lan %d) de live chay tiep. Them mau giong de het lap."
                 % (len(da_dung), state["so_lan_reset_pattern"]))
    return True


def _bien_doi_doan(cao_do, lua_chon, i):
    """Thong so bien doi cao do/khau do cho doan i cua 1 ban tron.
    Xac dinh boi (ten mau, lua_chon, i) — cung 1 pattern thi luon ra cung
    1 bo thong so, nen hash pattern van dinh danh duy nhat ban tron (ke
    ca khi tron lai bang concat thuong sau khi crossfade loi), va 2 ban
    tron khac pattern/nhom thi thong so cung khac nhau."""
    rng = random.Random("tron|%s|%s|%d" % (
        cao_do,
        json.dumps(list(lua_chon), ensure_ascii=False, separators=(",", ":")),
        i))
    def _rut(lo, hi):
        v = rng.uniform(lo, hi)
        return v if rng.random() < 0.5 else -v
    return {"cao_do_ban_am": round(_rut(CAO_DO_DOAN_TOI_THIEU, CAO_DO_DOAN_TOI_DA), 2),
            "khau_do_ban_am": round(_rut(KHAU_DO_DOAN_TOI_THIEU, KHAU_DO_DOAN_TOI_DA), 2)}


def _loc_rubberband(cao_do, khau_do):
    """Chuoi bo loc ffmpeg doi cao do P va khau do F (don vi nua cung),
    doc lap nhau, giu nguyen thoi luong (giong worker _loc_rubberband)."""
    r1 = 2.0 ** (khau_do / 12.0)
    r2 = 2.0 ** ((cao_do - khau_do) / 12.0)
    if abs(khau_do) < 0.01:
        return "rubberband=pitch=%.6f:formant=preserved" % (2.0 ** (cao_do / 12.0))
    if abs(cao_do - khau_do) < 0.01:
        return "rubberband=pitch=%.6f:formant=shifted" % r1
    return ("rubberband=pitch=%.6f:formant=shifted,"
            "rubberband=pitch=%.6f:formant=preserved" % (r1, r2))


def _lenh_ffmpeg_tron(ds_duong_dan, lua_chon, doan_giay, thoi_luong, dich_wav,
                     dung_crossfade=True, cao_do=0):
    """Lenh ffmpeg ghep 1 file tron tu lua_chon (danh sach ten file theo
    tung doan). ds_duong_dan: dict ten file -> duong dan day du.
    Crossfade 20ms: doan i (i < S-1) lay thua 0.02 giay cuoi, noi bang
    chuoi acrossfade=d=0.02 — tong thoi luong ra CHINH XAC bang goc va
    noi dung khop timeline video. Doan cuoi ngan hon 0.05 giay thi noi
    cuoi bang concat thuong (acrossfade doi doan dai hon 0.02 giay).
    dung_crossfade=False: ghep bang concat thuong (nhu tool noi ghep)."""
    so_doan = len(lua_chon)
    ds_rieng = []
    chi_so = {}
    for ten in lua_chon:
        if ten not in chi_so:
            chi_so[ten] = len(ds_rieng)
            ds_rieng.append(ten)
    doan_cuoi = thoi_luong - (so_doan - 1) * doan_giay
    noi_cuoi_thuong = (so_doan > 1 and doan_cuoi < 0.05)
    parts = []
    for i, ten in enumerate(lua_chon):
        idx = chi_so[ten]
        bat_dau = i * doan_giay
        if i < so_doan - 1:
            ket_thuc = min((i + 1) * doan_giay + (CROSSFADE_GIAY if dung_crossfade else 0.0),
                           thoi_luong)
        else:
            ket_thuc = thoi_luong
        # Bien doi cao do/khau do RIENG tung doan (sua 08/12/2026): doan
        # ngan hon 1 giay thi bo qua de tranh loi rubberband.
        loc_doan = ""
        if ket_thuc - bat_dau >= 1.0:
            bd = _bien_doi_doan(cao_do, lua_chon, i)
            loc_doan = "," + _loc_rubberband(bd["cao_do_ban_am"], bd["khau_do_ban_am"])
        parts.append("[%d:a]atrim=%.3f:%.3f,asetpts=PTS-STARTPTS,"
                     "aformat=sample_rates=24000:channel_layouts=mono%s[s%d]"
                     % (idx, bat_dau, ket_thuc, loc_doan, i))
    if so_doan == 1:
        parts.append("[s0]anull[out]")
    elif dung_crossfade:
        cur = "s0"
        for i in range(1, so_doan):
            if i == so_doan - 1 and noi_cuoi_thuong:
                parts.append("[%s][s%d]concat=n=2:v=0:a=1[out]" % (cur, i))
                cur = "out"
            else:
                parts.append("[%s][s%d]acrossfade=d=%.2f:c1=tri:c2=tri[x%d]"
                             % (cur, i, CROSSFADE_GIAY, i))
                cur = "x%d" % i
        if cur != "out":
            parts.append("[%s]anull[out]" % cur)
    else:
        noi = "".join("[s%d]" % i for i in range(so_doan))
        parts.append("%sconcat=n=%d:v=0:a=1[out]" % (noi, so_doan))
    filter_complex = ";".join(parts)
    cmd = [_ffmpeg(), "-nostdin", "-hide_banner", "-loglevel", "error", "-y"]
    for ten in ds_rieng:
        cmd += ["-i", ds_duong_dan[ten]]
    cmd += ["-filter_complex", filter_complex, "-map", "[out]",
            "-c:a", "pcm_s16le", dich_wav]
    return cmd

def _reset_neu_so_doan_doi(state, so_doan_moi):
    """Reset pattern + cap doan da dung neu so_doan doi trong khi video
    khong doi (nguoi dung doi DOAN_GIAY, vd 60s -> 30s). Cung video
    nhung doan dai khac nhau thi vi tri i la am thanh khac nhau, nen cap
    doan cu (X, Y, i) khong con y nghia — giu lai chi cam nham cap moi.
    Tra ve True neu da reset."""
    so_doan_cu = state.get("so_doan")
    if so_doan_cu and so_doan_cu != so_doan_moi:
        ghi_log_tron("So doan doi (%s -> %s) — reset pattern + cap doan da dung."
                     % (so_doan_cu, so_doan_moi))
        state["hash_pattern"] = []
        state["cap_da_dung"] = []
        return True
    return False


def _mo_stderr_ffmpeg(so_tron):
    """Mo file tam chua stderr cua ffmpeg chuan bi ban #so_tron.
    Khong dung PIPE: ffmpeg in loi nhieu (>64KB, vd file nguon hong
    spew loi giai ma) thi pipe day, ffmpeg ket ghi, tien trinh khong
    bao gio ket thuc -> treo toi timeout mux/tron (30 phut) moi phat
    hien. Ghi ra file tam trong da-mux thi khong ket, xong doc duoi
    file ghi vao test bug roi xoa. Mo loi thi tra (duong, None) ->
    nguoi goi dung DEVNULL nhu ban cu."""
    duong = os.path.join(thu_muc_mux,
                         "video-cam-mix-%03d.tam.log" % so_tron)
    try:
        return duong, open(duong, "w+b")
    except Exception:
        return duong, None


def _doc_stderr_ffmpeg():
    """Doc 2000 ky tu cuoi stderr ffmpeg cua ban dang chuan bi."""
    if tron_dang_chay is None:
        return ""
    fh = tron_dang_chay.get("stderr_file")
    if fh is None:
        return tron_dang_chay.get("stderr_cuoi") or ""
    try:
        fh.flush()
        fh.seek(0)
        return fh.read().decode("utf-8", "replace")[-2000:]
    except Exception:
        return ""


def _dong_stderr_ffmpeg():
    """Dong + xoa file log stderr tam cua ban dang chuan bi."""
    if tron_dang_chay is None:
        return
    fh = tron_dang_chay.get("stderr_file")
    tron_dang_chay["stderr_file"] = None
    if fh is not None:
        try:
            fh.close()
        except Exception:
            pass
    duong = tron_dang_chay.get("stderr_duong")
    if duong:
        try:
            if os.path.exists(duong):
                os.remove(duong)
        except Exception:
            pass


def _stderr_cho_popen():
    """stderr cho tien trinh ffmpeg tiep theo cua ban dang chuan bi
    (tron -> mux / thu concat): dung lai file log, xoa noi dung cu."""
    fh = tron_dang_chay.get("stderr_file") if tron_dang_chay else None
    if fh is None:
        return subprocess.DEVNULL
    try:
        fh.seek(0)
        fh.truncate()
    except Exception:
        pass
    return fh


def _bat_dau_chuan_bi_nguyen_ban(state, nhom, thoi_luong, video_goc,
                                 mau_chon=None, engine="chua-ro"):
    """Chuan bi ban phat NGUYEN BAN o nen (v1.1, duong OmniVoice + DSP):
    chon 1 ban bien tau chua phat (giong it luot phat nhat truoc) ->
    ghi state ngay (ban_da_phat, chong crash phat lap mu) -> mux NGUYEN
    file ban do voi video-cam.mp4 (ffmpeg -c:v copy -c:a aac) ra
    da-mux/video-cam-mix-NNN.mp4 nhu ban tron, dung xong xoa. Khong tron
    doan, khong bien doi cao do tung doan: giong lien mach ca vong.
    Tra ve True neu da bat dau mux."""
    global tron_dang_chay
    ket_qua = chon_ban_nguyen_ban(state, nhom, mau_chon=mau_chon)
    if ket_qua is None:
        ghi_log_tron("Pool bien tau rong — chua chuan bi duoc ban nguyen ban.")
        ghi_state_tron(state)
        return False
    mau, khoa = ket_qua
    so_tron = state.get("so_tron_tiep") or 1
    state["so_tron_tiep"] = so_tron + 1
    ghi_state_tron(state)
    tam_mux = os.path.join(thu_muc_mux, "video-cam-mix-%03d.tam.mp4" % so_tron)
    dich_mux = os.path.join(thu_muc_mux, "video-cam-mix-%03d.mp4" % so_tron)
    # (O trong da kiem tra o bat_dau_chuan_bi_tron TRUOC khi ghi state.)
    try:
        if os.path.exists(tam_mux):
            os.remove(tam_mux)
    except Exception:
        pass
    stderr_duong, stderr_file = _mo_stderr_ffmpeg(so_tron)
    try:
        tien_trinh = subprocess.Popen(
            [_ffmpeg(), "-nostdin", "-hide_banner", "-loglevel", "error",
             "-y", "-i", video_goc, "-i", _duong_nguon(khoa),
             "-map", "0:v:0", "-map", "1:a:0",
             "-c:v", "copy", "-c:a", "aac", "-b:a", "128k",
             "-movflags", "+faststart", tam_mux],
            stdout=subprocess.DEVNULL,
            stderr=stderr_file if stderr_file is not None
            else subprocess.DEVNULL,
            **_kw_khong_cua_so())
    except Exception as e:
        if stderr_file is not None:
            try:
                stderr_file.close()
                os.remove(stderr_duong)
            except Exception:
                pass
        ghi_log_tron("Khong chay duoc ffmpeg de mux ban nguyen ban #%d: %s"
                     % (so_tron, e))
        return False
    tron_dang_chay = {"giai_doan": "mux", "tien_trinh": tien_trinh,
                      "stderr_duong": stderr_duong,
                      "stderr_file": stderr_file,
                      "tam_wav": None, "tam_mux": tam_mux, "dich_mux": dich_mux,
                      "so_tron": so_tron, "cao_do": mau, "pattern": [khoa],
                      "hash": "", "thoi_luong": thoi_luong,
                      "ds_duong_dan": {khoa: _duong_nguon(khoa)},
                      "bat_dau": time.time(), "da_thu_concat": True,
                      "che_do": "nguyen-ban", "engine": engine}
    tong_ban = sum(len(v) for v in nhom.values())
    ghi_log_tron("Dang mux ban NGUYEN BAN #%d (giong %s, engine %s, %s) o nen — da phat %d/%d ban, "
                 "se san sang truoc khi het vong nay."
                 % (so_tron, mau, engine, os.path.basename(khoa),
                    len(state.get("ban_da_phat") or []), tong_ban))
    return True


def bat_dau_chuan_bi_tron():
    """Bat dau chuan bi ban tron tiep theo o nen (khong block OBS).
    Chon pattern moi -> ghi state ngay (chong crash dung lai mu) ->
    chay ffmpeg tron o nen; xong tron thi mux voi video; xong mux thi
    file audio tron xoa ngay, ban tron danh dau san sang.
    Tra ve True neu da bat dau (hoac da co ban san sang / dang chay)."""
    global tron_dang_chay
    if tron_dang_chay is not None or mix_da_chuan_bi is not None:
        return True
    video_goc = duong_video_goc()
    if not os.path.exists(video_goc):
        return False
    thoi_luong = _lay_thoi_luong(video_goc)
    if not thoi_luong or thoi_luong <= 0:
        # Du phong: lay thoi luong tu file wav DSP dau tien.
        try:
            thu_muc_bt = _thu_muc_bien_tau()
            for mau in sorted(os.listdir(thu_muc_bt)):
                thu_muc_mau = os.path.join(thu_muc_bt, mau)
                if not os.path.isdir(thu_muc_mau):
                    continue
                for f in sorted(os.listdir(thu_muc_mau)):
                    if f.lower().endswith(".wav"):
                        thoi_luong = _lay_thoi_luong(os.path.join(thu_muc_mau, f))
                        if thoi_luong and thoi_luong > 0:
                            break
                if thoi_luong and thoi_luong > 0:
                    break
        except Exception:
            pass
        if not thoi_luong or thoi_luong <= 0:
            ghi_log_tron("Khong doc duoc thoi luong video/audio — chua tron duoc.")
            return False
    so_doan = int(math.ceil(thoi_luong / DOAN_GIAY))
    if so_doan < 1:
        so_doan = 1
    state = doc_state_tron()
    # Video goc doi -> reset trang thai tron (pattern + anh xa cu khong
    # con y nghia voi video moi) + danh so ban tron lai tu #1 (v1.3.13).
    ky = _video_ky()
    video_doi = bool(state.get("video_ky") and state["video_ky"] != ky)
    if video_doi:
        ghi_log_tron("Video goc da doi — reset pattern + luot dung mau da dung, danh so ban tron lai tu #1.")
        state["luot_dung_nhom"] = {}
        state["hash_pattern"] = []
        state["cap_da_dung"] = []
        state["ban_da_phat"] = []
        state["so_chu_ky_nguyen_ban"] = 0
        state["so_tron_tiep"] = 1
    state["video_ky"] = ky or state.get("video_ky", "")
    state["thoi_luong"] = round(thoi_luong, 3)
    # Cung video nhung so_doan doi (nguoi dung doi DOAN_GIAY): vi tri
    # doan gio la am thanh khac nen cap doan cu khong con y nghia.
    if not video_doi:
        _reset_neu_so_doan_doi(state, so_doan)
    state["so_doan"] = so_doan
    # Hybrid: khong co worker — pool la file DSP tinh, khong doi trong
    # luc live. Them mau moi (them thu muc con trong bien-tau) thi
    # script tu nhan o vong sau, khong reset pattern da dung.
    # Phan nhom mau giong tu file DSP dang co.
    nhom = phan_nhom_mau_giong(state)
    if not nhom:
        ghi_log_tron("Khong phan duoc nhom mau giong (thieu ban DSP trong bien-tau/<mau>/*_ban*.wav) — chua chuan bi duoc ban phat.")
        ghi_loi_test_bug("chuan bi ban phat - pool rong",
                         "khong co ban DSP *_ban*.wav trong bien-tau/",
                         tiet_che_giay=1800)
        ghi_state_tron(state)
        return False
    # v1.1: che do phat doc tu cau-hinh-phat.json MOI VONG — doi che do
    # tren app co hieu luc vong ke tiep, khong can dung OBS.
    # v1.2: doc them nhan nguon tung giong (nguon.json) MOI VONG —
    # chon giong it luot dung nhat truoc roi ap che do cua giong do
    # (omnivoice nguyen ban, openvoice tron doan, chua-ro theo nguong
    # pool); cau hinh ghi de thi thang nhan nhu v1.1.
    # Kiem tra o trong TRUOC khi chon ban/ghi state: ban cu kiem tra
    # sau khi da ghi ban_da_phat/hash vao state nen het o la mat luon
    # ban/pattern do (khong bao gio phat duoc ma da tinh la da phat).
    try:
        # da-mux bi xoa mat (don may nham tay): tao lai ngay. Khong tao
        # thi ffmpeg loi sau khi state da ghi ban_da_phat/hash -> dot
        # ban/pattern moi vong ma khong phat duoc gi.
        os.makedirs(thu_muc_mux, exist_ok=True)
    except Exception as e:
        ghi_log_tron("Khong tao duoc thu muc da-mux '%s': %s — chua chuan "
                     "bi duoc ban phat." % (thu_muc_mux, e))
        ghi_loi_test_bug("chuan bi ban phat - khong tao duoc da-mux", e,
                         tiet_che_giay=1800)
        ghi_state_tron(state)
        return False
    try:
        o_trong = shutil.disk_usage(thu_muc_mux).free
        can_thieu = os.path.getsize(video_goc) + 500 * 1024 * 1024 \
            + int(thoi_luong * 48000)
        if o_trong < can_thieu:
            ghi_log_tron("O dia chi con %.1f GB, khong du de chuan bi ban phat "
                         "(can ~%.1f GB) — don file thua roi live lai."
                         % (o_trong / (1024 ** 3), can_thieu / (1024 ** 3)))
            ghi_loi_test_bug("chuan bi ban phat - het o dia",
                             "o trong %.1f GB < can %.1f GB"
                             % (o_trong / (1024 ** 3),
                                can_thieu / (1024 ** 3)),
                             tiet_che_giay=1800)
            ghi_state_tron(state)
            return False
    except Exception:
        pass
    cau_hinh = doc_cau_hinh_phat()
    nhan = doc_nhan_giong(nhom)
    chon = chon_giong_va_che_do(state, nhom, nhan, cau_hinh)
    if chon is None:
        ghi_state_tron(state)
        return False
    mau_chon, che_do = chon
    engine = nhan.get(mau_chon, "chua-ro")
    ghi_log_tron("Vong nay: giong %s (engine %s) -> che do %s (cau hinh %s)."
                 % (mau_chon, engine, che_do, cau_hinh))
    if che_do == "nguyen-ban":
        return _bat_dau_chuan_bi_nguyen_ban(state, nhom, thoi_luong, video_goc,
                                            mau_chon=mau_chon, engine=engine)
    ket_qua = chon_ban_tron(state, nhom, so_doan, mau_chon=mau_chon)
    if ket_qua is None:
        # Phao cuu sinh (v1.3.6): het pattern thi reset de live chay tiep
        # bang pattern cu thay vi dung hinh mai (dung hinh chac chan bi
        # tinh la phat lap). Ghi state ngay sau khi chon duoc ban moi.
        _reset_pattern_khi_het(state)
        ket_qua = chon_ban_tron(state, nhom, so_doan, mau_chon=mau_chon)
        if ket_qua is None:
            # Pool chi co dung 1 pattern kha thi (vd 1 ban duy nhat o che
            # do tron doan): reset giu lai hash vua dung thi pattern do
            # van bi cam -> ket hinh vinh vien. Xoa sach hash, chap nhan
            # lap pattern do con hon dung hinh (dung hinh chac chan bi
            # tinh phat lap).
            state["hash_pattern"] = []
            ket_qua = chon_ban_tron(state, nhom, so_doan, mau_chon=mau_chon)
        if ket_qua is None:
            ghi_log_tron("Khong chon duoc ban tron moi ca sau khi reset — se thu lai sau.")
            ghi_state_tron(state)
            return False
    cao_do, lua_chon, hash_pattern = ket_qua
    so_tron = state.get("so_tron_tiep") or 1
    # Ghi hash pattern vao state NGAY, truoc khi chay ffmpeg (de phong
    # crash giua chung cung khong dung lai pattern nay mu).
    state["hash_pattern"].append(hash_pattern)
    state["so_tron_tiep"] = so_tron + 1
    ghi_state_tron(state)
    ds_duong_dan = {khoa: _duong_nguon(khoa) for khoa in set(lua_chon)}
    tam_wav = os.path.join(thu_muc_mux, "video-cam-mix-%03d.tam.wav" % so_tron)
    tam_mux = os.path.join(thu_muc_mux, "video-cam-mix-%03d.tam.mp4" % so_tron)
    dich_mux = os.path.join(thu_muc_mux, "video-cam-mix-%03d.mp4" % so_tron)
    # (O trong da kiem tra o bat_dau_chuan_bi_tron TRUOC khi ghi state.)
    for tam in (tam_wav, tam_mux):
        try:
            if os.path.exists(tam):
                os.remove(tam)
        except Exception:
            pass
    stderr_duong, stderr_file = _mo_stderr_ffmpeg(so_tron)
    try:
        cmd = _lenh_ffmpeg_tron(ds_duong_dan, lua_chon, DOAN_GIAY, thoi_luong,
                                tam_wav, dung_crossfade=True, cao_do=cao_do)
        tien_trinh = subprocess.Popen(
            cmd, stdout=subprocess.DEVNULL,
            stderr=stderr_file if stderr_file is not None
            else subprocess.DEVNULL, **_kw_khong_cua_so())
    except Exception as e:
        if stderr_file is not None:
            try:
                stderr_file.close()
                os.remove(stderr_duong)
            except Exception:
                pass
        ghi_log_tron("Khong chay duoc ffmpeg de tron ban #%d: %s" % (so_tron, e))
        return False
    tron_dang_chay = {"giai_doan": "tron", "tien_trinh": tien_trinh,
                      "stderr_duong": stderr_duong,
                      "stderr_file": stderr_file,
                      "tam_wav": tam_wav, "tam_mux": tam_mux, "dich_mux": dich_mux,
                      "so_tron": so_tron, "cao_do": cao_do, "pattern": list(lua_chon),
                      "hash": hash_pattern, "thoi_luong": thoi_luong,
                      "ds_duong_dan": ds_duong_dan, "bat_dau": time.time(),
                      "da_thu_concat": False, "che_do": "tron-doan",
                      "engine": engine}
    ghi_log_tron("Dang tron ban #%d (giong %s, engine %s, %d doan) o nen — se san sang truoc khi het vong nay."
                 % (so_tron, cao_do, engine, so_doan))
    return True

def _bat_dau_mux_tron():
    """Bat dau ghep mux cho ban tron vua tron xong (giai doan 2 cua
    chuan bi). Tra ve True neu da khoi dong tien trinh mux."""
    global tron_dang_chay
    video_goc = duong_video_goc()
    tam_wav = tron_dang_chay["tam_wav"]
    tam_mux = tron_dang_chay["tam_mux"]
    if not os.path.exists(video_goc) or not os.path.exists(tam_wav):
        return False
    try:
        tien_trinh = subprocess.Popen(
            [_ffmpeg(), "-nostdin", "-hide_banner", "-loglevel", "error",
             "-y", "-i", video_goc, "-i", tam_wav,
             "-map", "0:v:0", "-map", "1:a:0",
             "-c:v", "copy", "-c:a", "aac", "-b:a", "128k",
             "-movflags", "+faststart", tam_mux],
            stdout=subprocess.DEVNULL, stderr=_stderr_cho_popen(),
            **_kw_khong_cua_so())
    except Exception as e:
        ghi_log_tron("Khong chay duoc ffmpeg de mux ban #%d: %s"
                     % (tron_dang_chay["so_tron"], e))
        return False
    tron_dang_chay["giai_doan"] = "mux"
    tron_dang_chay["tien_trinh"] = tien_trinh
    tron_dang_chay["bat_dau"] = time.time()
    return True

def _ket_thuc_tron_that_bai(ly_do):
    """Don file tam + huy ban tron dang chuan bi sau khi that bai.
    Hash pattern da ghi vao state van giu (khong dung lai mu)."""
    global tron_dang_chay
    if tron_dang_chay is None:
        return
    so = tron_dang_chay["so_tron"]
    for khoa in ("tam_wav", "tam_mux"):
        tam = tron_dang_chay.get(khoa)
        if tam:
            try:
                if os.path.exists(tam):
                    os.remove(tam)
            except Exception:
                pass
    chi_tiet = tron_dang_chay.get("stderr_cuoi") or _doc_stderr_ffmpeg()
    che_do = tron_dang_chay.get("che_do", "?")
    engine = tron_dang_chay.get("engine", "?")
    _dong_stderr_ffmpeg()
    tron_dang_chay = None
    ghi_log_tron("Bo ban tron #%d: %s — se chuan bi ban khac o vong sau." % (so, ly_do))
    # Tiet che: pool hong toan bo thi loi lap moi vai giay, khong tiet
    # che se de hang tram file trong 'test bug' sau 1 dem live.
    # Khoa tiet che KHONG chua so ban: chua so thi moi vong 1 khoa khac
    # nhau, tiet che khong bao gio cham.
    ghi_loi_test_bug("chuan bi ban phat that bai (%s, engine %s)"
                     % (che_do, engine),
                     ly_do, chi_tiet or "(ffmpeg khong in loi)",
                     tiet_che_giay=600)

def _dung_tien_trinh_tron():
    """Dung tien trinh tron/mux dang chay (terminate, khong xong thi kill)."""
    global tron_dang_chay
    if tron_dang_chay is None:
        return
    try:
        tron_dang_chay["tien_trinh"].terminate()
        try:
            tron_dang_chay["tien_trinh"].wait(timeout=5)
        except Exception:
            tron_dang_chay["tien_trinh"].kill()
    except Exception:
        pass

def kiem_tra_tron_nen():
    """Poll tien trinh chuan bi ban tron o nen (khong block): tron xong
    thi kiem tra thoi luong roi chuyen sang mux; mux xong thi doi ten
    .tam -> file mix that, xoa file audio tron ngay, danh dau san sang.
    Tron crossfade that bai (loi ffmpeg hoac lech thoi luong) thi thu
    lai 1 lan bang concat thuong; van loi thi bo ban do."""
    global tron_dang_chay, mix_da_chuan_bi
    if tron_dang_chay is None:
        return
    tt = tron_dang_chay["tien_trinh"].poll()
    if tt is None:
        if tron_dang_chay["giai_doan"] == "mux":
            gioi_han = THOI_GIAN_MUX_TOI_DA
        else:
            gioi_han = max(THOI_GIAN_TRON_TOI_DA_CO_SO,
                           2 * tron_dang_chay["thoi_luong"])
        if time.time() - tron_dang_chay["bat_dau"] > gioi_han:
            ten = "mux" if tron_dang_chay["giai_doan"] == "mux" else "tron"
            _dung_tien_trinh_tron()
            _ket_thuc_tron_that_bai("%s qua %d giay khong xong (timeout)" % (ten, int(gioi_han)))
        return  # van dang chay
    so = tron_dang_chay["so_tron"]
    # Doc stderr ffmpeg tu file tam de ghi vao test bug khi that bai
    # (ban cu DEVNULL nen mux loi khong biet ly do; PIPE thi ket khi
    # ffmpeg in loi >64KB — xem _mo_stderr_ffmpeg).
    tron_dang_chay["stderr_cuoi"] = _doc_stderr_ffmpeg()
    if tron_dang_chay["giai_doan"] == "tron":
        tam_wav = tron_dang_chay["tam_wav"]
        ok = (tt == 0 and os.path.exists(tam_wav))
        if ok:
            d = _lay_thoi_luong(tam_wav)
            if d is None or abs(d - tron_dang_chay["thoi_luong"]) > 0.1:
                ghi_log_tron("File tron #%d lech thoi luong (%.2f giay so voi %.2f) — coi nhu tron loi."
                             % (so, d if d is not None else -1, tron_dang_chay["thoi_luong"]))
                ok = False
        if not ok and not tron_dang_chay["da_thu_concat"]:
            # Fallback: thu lai bang concat thuong (nhu tool noi ghep).
            ghi_log_tron("Tron crossfade ban #%d that bai — thu lai bang concat thuong." % so)
            try:
                if os.path.exists(tam_wav):
                    os.remove(tam_wav)
            except Exception:
                pass
            try:
                cmd = _lenh_ffmpeg_tron(tron_dang_chay["ds_duong_dan"],
                                        tron_dang_chay["pattern"], DOAN_GIAY,
                                        tron_dang_chay["thoi_luong"], tam_wav,
                                        dung_crossfade=False,
                                        cao_do=tron_dang_chay["cao_do"])
                tien_trinh = subprocess.Popen(
                    cmd, stdout=subprocess.DEVNULL,
                    stderr=_stderr_cho_popen(), **_kw_khong_cua_so())
            except Exception as e:
                _ket_thuc_tron_that_bai("khong chay duoc ffmpeg concat (%s)" % e)
                return
            tron_dang_chay["tien_trinh"] = tien_trinh
            tron_dang_chay["bat_dau"] = time.time()
            tron_dang_chay["da_thu_concat"] = True
            return
        if not ok:
            _ket_thuc_tron_that_bai("tron loi ca 2 cach (crossfade + concat)")
            return
        # Tron xong, dung thoi luong -> chuyen sang mux.
        if not _bat_dau_mux_tron():
            _ket_thuc_tron_that_bai("khong khoi dong duoc tien trinh mux")
        return
    # Giai doan mux.
    tam_mux = tron_dang_chay["tam_mux"]
    dich_mux = tron_dang_chay["dich_mux"]
    tam_wav = tron_dang_chay["tam_wav"]
    if tt == 0 and os.path.exists(tam_mux):
        if not _doi_ten_thu_lai(tam_mux, dich_mux):
            _ket_thuc_tron_that_bai("khong doi ten file mux (doi ten that bai)")
            return
        # Xoa file audio tron NGAY sau khi mux xong (dung 1 lan).
        # Che do nguyen ban khong co file wav tam (tam_wav=None).
        try:
            if tam_wav and os.path.exists(tam_wav):
                os.remove(tam_wav)
        except Exception as e:
            ghi_log_tron("Khong xoa duoc file audio tron #%d: %s — se thu lai sau." % (so, e))
        mix_da_chuan_bi = {"so": so, "cao_do": tron_dang_chay["cao_do"],
                           "pattern": list(tron_dang_chay["pattern"]),
                           "hash": tron_dang_chay["hash"],
                           "che_do": tron_dang_chay.get("che_do", "tron-doan"),
                           "duong_mux": dich_mux}
        state = doc_state_tron()
        state["da_tron_xong"] = state.get("da_tron_xong", 0) + 1
        ghi_state_tron(state)
        ghi_log_tron("Da chuan bi xong ban %s #%d (giong %s) -> %s, san sang phat o vong sau."
                     % ("nguyen ban" if tron_dang_chay.get("che_do") == "nguyen-ban"
                        else "tron",
                        so, tron_dang_chay["cao_do"], os.path.basename(dich_mux)))
        _dong_stderr_ffmpeg()
        tron_dang_chay = None
        return
    _ket_thuc_tron_that_bai("mux loi (ma %s)" % tt)

def _dung_tron_nen():
    """Dung tien trinh chuan bi tron dang chay (neu co) — goi khi doi
    cai dat hoac go script. Xoa file tam cua ban dang chuan bi."""
    global tron_dang_chay
    if tron_dang_chay is None:
        return
    _dung_tien_trinh_tron()
    for khoa in ("tam_wav", "tam_mux"):
        tam = tron_dang_chay.get(khoa)
        if tam:
            try:
                if os.path.exists(tam):
                    os.remove(tam)
            except Exception:
                pass
    _dong_stderr_ffmpeg()
    tron_dang_chay = None

# ------------------------------------------------------------------ mo dan diem noi vong (v1.3.6)
_fade = {"dang_chay": False, "gia_tri": 0.0, "buoc": 0.05, "huong": 1, "xong": None}

def _dat_fade_black(gia_tri):
    """Dat uniform Fade_Black cua filter shader 'Chong Phat Lap' (0..1).
    Tra ve True neu dat duoc, False neu khong thay filter (se doi thang)."""
    video = None
    loc = None
    try:
        video = lay_nguon(ten_nguon_video)
        if video is None:
            return False
        loc = obs.obs_source_get_filter_by_name(video, "Chong Phat Lap")
        if loc is None:
            return False
        s = obs.obs_source_get_settings(loc)
        obs.obs_data_set_double(s, "Fade_Black", max(0.0, min(1.0, float(gia_tri))))
        obs.obs_source_update(loc, s)
        obs.obs_data_release(s)
        return True
    except Exception:
        return False
    finally:
        # Loi giua chung cung khong ro ri ref (ro ref tich luy lam scene/
        # nguon khong bao gio duoc giai phong — lop loi v1.3.17).
        if loc is not None:
            obs.obs_source_release(loc)
        if video is not None:
            obs.obs_source_release(video)

def _buoc_fade():
    """1 buoc tang/giam mo dan (chay moi FADE_BUOC_MS qua timer OBS).
    Dem buoc con lai thay vi so sanh float de dung dung so buoc."""
    global _fade
    try:
        _fade["con_lai"] = _fade.get("con_lai", 1) - 1
        _fade["gia_tri"] += _fade["buoc"] * _fade["huong"]
        het = False
        if _fade["con_lai"] <= 0:
            _fade["gia_tri"] = 1.0 if _fade["huong"] > 0 else 0.0
            het = True
        else:
            _fade["gia_tri"] = max(0.0, min(1.0, _fade["gia_tri"]))
        _dat_fade_black(_fade["gia_tri"])
        if het:
            try:
                obs.timer_remove(_buoc_fade)
            except Exception:
                pass
            _fade["dang_chay"] = False
            xong = _fade.get("xong")
            _fade["xong"] = None
            if xong is not None:
                xong()
    except Exception:
        # Loi giua chung: tat mo dan ngay de khong ket man den.
        try:
            obs.timer_remove(_buoc_fade)
        except Exception:
            pass
        _fade["dang_chay"] = False
        _fade["xong"] = None
        _dat_fade_black(0.0)

def _bat_dau_fade(huong, thoi_gian, xong=None):
    """Bat dau mo (huong=+1: toi dan) hoac sang (huong=-1) trong thoi_gian
    giay; goi xong() khi ve dich. Tra ve False neu khong khoi dong duoc."""
    global _fade
    try:
        try:
            obs.timer_remove(_buoc_fade)
        except Exception:
            pass
        so_buoc = max(1, int(thoi_gian * 1000 / FADE_BUOC_MS))
        _fade.update({"dang_chay": True, "huong": 1 if huong > 0 else -1,
                      "buoc": 1.0 / so_buoc, "con_lai": so_buoc, "xong": xong})
        _fade["gia_tri"] = 0.0 if huong > 0 else 1.0
        obs.timer_add(_buoc_fade, FADE_BUOC_MS)
        return True
    except Exception:
        _fade["dang_chay"] = False
        _fade["xong"] = None
        return False

def _dung_fade():
    """Dung mo dan giua chung + tra man hinh ve sang (goi khi go script)."""
    global _fade
    try:
        obs.timer_remove(_buoc_fade)
    except Exception:
        pass
    _fade["dang_chay"] = False
    _fade["xong"] = None
    _dat_fade_black(0.0)

def _doi_ban_thuc_hien(duong_moi, so, cao_do):
    """Doi Video Cam sang file mix moi + phat lai tu 0:00 (khong fade).
    Tra ve True neu doi xong."""
    global thoi_gian_doi_cuoi
    video = None
    try:
        video = lay_nguon(ten_nguon_video)
        if video is None:
            return False
        dat_file_video(video, duong_moi)
        _dat_khung_hinh_moi()
        khoi_dong_lai(video)
        da_phat.append(duong_moi)
        da_phat[:] = da_phat[-10:]
        thoi_gian_doi_cuoi = time.time()
        ghi_log("Het vong video -> doi sang BAN #%d (giong %s) %s, phat lai tu 0:00."
                % (so, cao_do, os.path.basename(duong_moi)))
        obs.obs_source_release(video)
        video = None
        don_file_da_phat(duong_moi)
        return True
    except Exception as e:
        ghi_log("Doi ban tron loi: %s" % e)
        return False
    finally:
        if video is not None:
            obs.obs_source_release(video)

def _doi_ban_co_fade(duong_moi, so, cao_do):
    """Doi ban tron co mo dan (v1.3.6): toi dan -> doi file -> sang dan.
    Thoi gian mo dan random 0,4-0,7 giay moi vong (khong de fade giong
    het nhau moi vong thanh moc lap moi). Neu khong mo dan duoc
    (thieu filter) thi doi thang nhu cu."""
    tong = random.uniform(FADE_NHO_NHAT, FADE_LON_NHAT)
    nua = tong / 2.0
    # Thu dat 0 truoc de biet filter co ton tai khong.
    if not _dat_fade_black(0.0):
        ghi_log("Khong thay filter shader 'Chong Phat Lap' — doi ban thang (khong mo dan).")
        _doi_ban_thuc_hien(duong_moi, so, cao_do)
        return
    def _sau_toi():
        try:
            _doi_ban_thuc_hien(duong_moi, so, cao_do)
        finally:
            _bat_dau_fade(-1, nua)
    if not _bat_dau_fade(1, nua, _sau_toi):
        _dat_fade_black(0.0)
        _doi_ban_thuc_hien(duong_moi, so, cao_do)

# ------------------------------------------------------------------ khung hinh ngau nhien moi vong (v1.3.6, sua bounds + align v1.6.2)
_khung_goc = {}  # scene_name -> {"scale", "pos", "bounds", "bounds_type", "align"}

def _dat_khung_hinh_moi():
    """Random khung hinh Video Cam moi vong: zoom 1,01-1,06x + lech vi tri
    trong phan du do zoom tao ra (khong lo vien den). Ho tro ca bounds_type!=0
    (scene-mau dung OBS_BOUNDS_SCALE_OUTER=3, 1080x1920) lan scale thuong, va
    tinh lech theo align (align=5 top-left chi dich am) de khong ho vien den.
    CHU Y (v1.3.17): obs_scene_from_source chi tra ve con tro MUON cua
    scene (khong tang ref) — chi duoc obs_source_release(scene_src),
    KHONG duoc obs_scene_release(scene)."""
    scene_src = None
    try:
        scene_src = obs.obs_frontend_get_current_scene()
        if scene_src is None:
            return False
        ten_scene = obs.obs_source_get_name(scene_src) or "default"
        # Con tro muon tu scene_src — khong tang ref, khong release rieng.
        scene = obs.obs_scene_from_source(scene_src)
        if scene is None:
            return False
        item = obs.obs_scene_find_source(scene, ten_nguon_video)
        if item is None:
            return False
        scale = obs.vec2()
        pos = obs.vec2()
        bounds = obs.vec2()
        obs.obs_sceneitem_get_scale(item, scale)
        obs.obs_sceneitem_get_pos(item, pos)
        obs.obs_sceneitem_get_bounds(item, bounds)
        btype = obs.obs_sceneitem_get_bounds_type(item)
        align = obs.obs_sceneitem_get_alignment(item)
        if ten_scene not in _khung_goc:
            _khung_goc[ten_scene] = {
                "scale": (scale.x, scale.y),
                "pos": (pos.x, pos.y),
                "bounds": (bounds.x, bounds.y),
                "bounds_type": btype,
                "align": align,
            }
        goc = _khung_goc[ten_scene]
        s = random.uniform(1.01, 1.06)
        if goc["bounds_type"] != 0 and goc["bounds"][0] > 0 and goc["bounds"][1] > 0:
            bw, bh = goc["bounds"]
            bounds.x = bw * s
            bounds.y = bh * s
            obs.obs_sceneitem_set_bounds(item, bounds)
            du_w = bw * (s - 1.0)
            du_h = bh * (s - 1.0)
        else:
            sx, sy = goc["scale"]
            scale.x = sx * s
            scale.y = sy * s
            obs.obs_sceneitem_set_scale(item, scale)
            du_w = 1080.0 * (s - 1.0)
            du_h = 1920.0 * (s - 1.0)
        # OBS align bitmask: LEFT=1, RIGHT=2, TOP=4, BOTTOM=8 (5 = TOP|LEFT, 0 = CENTER)
        if goc["align"] & 1:
            dx = random.uniform(-du_w, 0.0)
        elif goc["align"] & 2:
            dx = random.uniform(0.0, du_w)
        else:
            dx = random.uniform(-du_w * 0.5, du_w * 0.5)
        if goc["align"] & 4:
            dy = random.uniform(-du_h, 0.0)
        elif goc["align"] & 8:
            dy = random.uniform(0.0, du_h)
        else:
            dy = random.uniform(-du_h * 0.5, du_h * 0.5)
        pos.x = goc["pos"][0] + dx
        pos.y = goc["pos"][1] + dy
        obs.obs_sceneitem_set_pos(item, pos)
        ghi_log("Khung hinh vong moi (%s): zoom %.3fx, lech (%.0f, %.0f) px." % (ten_scene, s, dx, dy))
        return True
    except Exception as e:
        ghi_log("Khong doi duoc khung hinh (%s) — giu khung cu." % e)
        return False
    finally:
        # Chi release scene_src (duy nhat 1 ref da lay o get_current_scene),
        # ke ca khi loi giua chung — ro ref moi vong lam scene khong bao
        # gio duoc giai phong (lop loi v1.3.17).
        if scene_src is not None:
            obs.obs_source_release(scene_src)

def _khoi_phuc_khung_hinh():
    """Tra Video Cam ve khung hinh goc o MOI scene da doi khung (goi khi
    go script). Ban cu chi restore scene dang hien: live chuyen scene
    A -> B thi khung scene A o lai zoom/lech vinh vien sau khi go script.
    Giong _dat_khung_hinh_moi (v1.3.17): scene lay tu from_source chi la
    con tro muon — chi release scene_src, khong obs_scene_release."""
    if not _khung_goc:
        return
    for ten_scene, goc in list(_khung_goc.items()):
        scene_src = None
        try:
            scene_src = lay_nguon(ten_scene)
            if scene_src is None:
                continue
            scene = obs.obs_scene_from_source(scene_src)
            if scene is None:
                continue
            item = obs.obs_scene_find_source(scene, ten_nguon_video)
            if item is not None:
                scale = obs.vec2()
                pos = obs.vec2()
                scale.x, scale.y = goc["scale"]
                pos.x, pos.y = goc["pos"]
                obs.obs_sceneitem_set_scale(item, scale)
                obs.obs_sceneitem_set_pos(item, pos)
                if goc["bounds_type"] != 0:
                    bounds = obs.vec2()
                    bounds.x, bounds.y = goc["bounds"]
                    obs.obs_sceneitem_set_bounds(item, bounds)
        except Exception:
            pass
        finally:
            if scene_src is not None:
                obs.obs_source_release(scene_src)
    _khung_goc.clear()

# ------------------------------------------------------------------ doi ban
def doi_ban_va_phat_lai():
    global dang_doi, thoi_gian_doi_cuoi, mix_da_chuan_bi
    if dang_doi or _fade.get("dang_chay"):
        return
    if time.time() - thoi_gian_doi_cuoi < THOI_GIAN_CHO_GIAY:
        return
    dang_doi = True
    video = None
    try:
        video = lay_nguon(ten_nguon_video)
        if video is None:
            return
        s = obs.obs_source_get_settings(video)
        duong_dan_cu = obs.obs_data_get_string(s, "local_file")
        obs.obs_data_release(s)
        # Nhanh chinh: ban tron da chuan bi san -> doi sang, phat tu 0:00.
        if mix_da_chuan_bi is not None:
            duong_moi = mix_da_chuan_bi["duong_mux"]
            so = mix_da_chuan_bi["so"]
            cao_do = mix_da_chuan_bi["cao_do"]
            if os.path.exists(duong_moi):
                # Lay thong tin ra truoc roi xoa mix_da_chuan_bi ngay de
                # khong doi trung 2 lan; _doi_ban_co_fade giu thong tin
                # trong closure vi doi file xay ra sau khi mo dan xong.
                mix_da_chuan_bi = None
                obs.obs_source_release(video)
                video = None
                _doi_ban_co_fade(duong_moi, so, cao_do)
                return
            ghi_log("Ban tron #%d da chuan bi nhung file %s khong con — se chuan bi lai."
                    % (mix_da_chuan_bi["so"], os.path.basename(duong_moi)))
            mix_da_chuan_bi = None
        # Khong co ban tron san sang: GIU NGUYEN video hien tai, KHONG
        # phat lai ban cu (phat lai la phat lap) va KHONG fallback sang
        # ban thuan. Tiep tuc chuan bi ban tron o nen; timer se doi ngay
        # khi ban tron xong.
        _thu_bat_dau_chuan_bi_tron()
        ghi_log("Chua co ban tron san sang — giu nguyen %s (khong phat lai ban cu), dang chuan bi ban tron, se doi ngay khi xong."
                % os.path.basename(duong_dan_cu))
    finally:
        if video is not None:
            obs.obs_source_release(video)
        dang_doi = False

# ------------------------------------------------------------------ su kien
def on_media_ended(calldata):
    # v1.3.15 (09/12/2026) — CHI DAT CO, KHONG DOI BAN O DAY.
    # Tin hieu media_ended chay tren LUONG MEDIA cua nguon video (luong
    # giai ma ffmpeg), khong phai luong chinh cua OBS. Ban cu goi thang
    # doi_ban_va_phat_lai() o day nen doi file (obs_source_update) + sua
    # filter shader + doi khung hinh scene chay ngay tren luong media,
    # dua voi luong audio dang duyet cay nguon dang hoat dong
    # (obs_source_enum_active_tree) -> OBS crash c0000005, audio thread,
    # 09/12/2026 18:12 (OBS 32.2.2). Timer 2 giay kiem_tra_dinh_ky
    # (luong chinh) doc co nay roi moi doi ban.
    global yeu_cau_doi_ban
    yeu_cau_doi_ban = True

def kiem_tra_dinh_ky():
    # Boc toan bo: loi bat ngo o day khong duoc lam chet timer (chet
    # timer = video khong bao gio doi vong nua). Loi ghi vao test bug
    # co tiet che, live van chay tiep vong sau.
    try:
        _kiem_tra_dinh_ky()
    except Exception as e:
        ghi_log_tron("Loi kiem tra dinh ky: %s" % e)
        ghi_loi_test_bug("kiem tra dinh ky OBS", e,
                         traceback.format_exc(), tiet_che_giay=600)


def _kiem_tra_dinh_ky():
    """Phong tin hieu media_ended bi lo: kiem tra trang thai video moi 2 giay.
    Dong thoi noi lai tin hieu / chuan bi vong dau neu luc nap script cac
    nguon chua duoc tao xong (OBS nap script truoc khi tao nguon).
    Trong luc video dang phat: chuan bi ban tron tiep theo o nen."""
    global da_noi_tin_hieu, trang_thai_video_truoc, yeu_cau_doi_ban, _cho_phat_mix_dau, _ten_nguon_da_noi
    # Poll tien trinh tron/mux nen truoc (khong block) — chay ca khi nguon
    # video tam mat, de file .tam duoc doi ten kip sau khi ghep xong.
    kiem_tra_tron_nen()
    # v1.3.15: media_ended chi dat co (chay tren luong media) — doi ban
    # that su o day, tren luong chinh (timer), moi an toan. Co duoc xoa
    # truoc khi doi; neu doi chua duoc (chua co ban tron), may kiem tra
    # trang thai ben duoi van tu kich hoat lai khi ban tron san sang.
    if yeu_cau_doi_ban:
        yeu_cau_doi_ban = False
        doi_ban_va_phat_lai()
    if not da_noi_tin_hieu:
        video = lay_nguon(ten_nguon_video)
        if video is not None:
            handler = obs.obs_source_get_signal_handler(video)
            obs.signal_handler_connect(handler, "media_ended", on_media_ended)
            da_noi_tin_hieu = True
            _ten_nguon_da_noi = ten_nguon_video
            obs.obs_source_release(video)
            ghi_log("Da noi tin hieu media_ended cua nguon video (noi muon).")
    # (07/12): chuan bi vong dau + don file thua 1 lan khi nap script
    # (xoa mux thuan, bat dau tron ban #1, tro Video Cam ve ban tron #1).
    if not _da_chuan_bi_vong_dau:
        _chuan_bi_vong_dau_khi_nap()
    video = lay_nguon(ten_nguon_video)
    if video is None:
        return
    try:
        trang_thai = obs.obs_source_media_get_state(video)
        if trang_thai != trang_thai_video_truoc:
            if trang_thai in (TT_PLAYING, TT_ENDED, TT_STOPPED, TT_ERRORED):
                ghi_log("Video chuyen trang thai: %s -> %s."
                        % (TEN_TRANG_THAI.get(trang_thai_video_truoc, "?"),
                           TEN_TRANG_THAI.get(trang_thai, "?")))
            truoc = trang_thai_video_truoc
            trang_thai_video_truoc = trang_thai
            if truoc in (TT_PLAYING, TT_BUFFERING, TT_OPENING, TT_PAUSED) and \
                    trang_thai in (TT_ENDED, TT_STOPPED):
                doi_ban_va_phat_lai()
        # Ban tron da san sang ma video chua phat mix dau hoac KHONG dang phat
        # (vong dau den cho mix #1, hoac video het ma tin hieu lo) -> doi ngay.
        s_cam = obs.obs_source_get_settings(video)
        file_hien_tai = obs.obs_data_get_string(s_cam, "local_file") or ""
        obs.obs_data_release(s_cam)
        thieu_file_hien_tai = (not file_hien_tai) or (not os.path.exists(file_hien_tai))
        if (mix_da_chuan_bi is not None and tron_dang_chay is None
                and (_cho_phat_mix_dau or thieu_file_hien_tai
                     or trang_thai in (TT_ENDED, TT_STOPPED, TT_NONE, TT_ERRORED))):
            _cho_phat_mix_dau = False
            doi_ban_va_phat_lai()
        # Chuan bi ban tron tiep theo — chay khi video dang phat, khi
        # video het ma chua co ban tron (giu nguyen, doi ban tron xong),
        # va khi Video Cam chua co file (den cho mix #1).
        if trang_thai in (TT_PLAYING, TT_ENDED, TT_STOPPED, TT_NONE, TT_ERRORED):
            _thu_bat_dau_chuan_bi_tron()
    finally:
        obs.obs_source_release(video)

# ------------------------------------------------------------------ OBS API
def script_description():
    return ("APP HOP NHAT v1.7.1 (12/12/2026): 1 NGUON DUY NHAT, Video Cam "
            "chay file video DA GHEP TIENG (video-cam-mix-NNN.mp4 trong thu muc "
            "da-mux). Het 1 vong thi tu doi sang ban tiep theo roi phat lai "
            "tu 0:00 - hinh va tieng trong cung 1 file nen khong lech nhau.\n"
            "HAI CHE DO PHAT (doi o tab Phat live cua app, hieu luc vong ke tiep, "
            "khong can dung OBS): NGUYEN BAN cho OmniVoice + DSP — moi vong mux "
            "nguyen 1 ban bien tau chua phat (giong it luot phat nhat truoc), "
            "khong tron doan; TRON DOAN 60s chi cho OpenVoice pool mau nho — tron "
            "just-in-time pattern chua tung dung. Mac dinh Tu dong (v1.2): "
            "script doc nhan bien-tau/<giong>/nguon.json de NHAN RA giong nao "
            "OmniVoice (phat nguyen ban), giong nao OpenVoice (tron doan), "
            "chua co nhan thi theo nguong pool >= 30 ban/giong. Pool la cac "
            "ban DSP trong "
            "bien-tau/<giong>/*_ban<N>.wav (81 ban/giong). File video da phat xoa "
            "ngay sau khi doi vong. State rieng tron-mux-state.json.\n"
            "SCRIPT CHI ADD 1 LAN: app cap nhat file script tai cho cung duong "
            "dan thi OBS tu nap ban moi khi khoi dong lai, hoac bam nut Reload "
            "trong hop Scripts — khong phai add lai, cai dat duoc giu nguyen. "
            "Chi add lai khi doi thu muc app.\n"
            "Vong dau tien la ban #1: script chuan bi ngay khi nap, Video Cam den "
            "toi khi ban #1 xong roi tu tro vao do — mo OBS truoc vai phut.\n"
            "NHO: XOA/AN nguon Audio Giong, TAT Loop o Video Cam, "
            "TRA VE 0 Render Delay tren Video Cam. Pool du-lieu/bien-tau, "
            "ban phat du-lieu/da-mux (doi duoc o thu_muc_mux).")

def script_properties():
    props = obs.obs_properties_create()
    obs.obs_properties_add_text(props, "ten_nguon_video", "Ten nguon VIDEO (video da ghep tieng)", obs.OBS_TEXT_DEFAULT)
    obs.obs_properties_add_path(props, "thu_muc_mux", "Thu muc file mux (da-mux)",
                                obs.OBS_PATH_DIRECTORY, "", "")
    return props

def script_defaults(settings):
    obs.obs_data_set_default_string(settings, "ten_nguon_video", "Video Cam")
    obs.obs_data_set_default_string(settings, "thu_muc_mux", _thu_muc_mux_mac_dinh())

def script_update(settings):
    global ten_nguon_video, thu_muc_mux, mix_da_chuan_bi
    global da_noi_tin_hieu, _ten_nguon_da_noi, _da_chuan_bi_vong_dau
    ten_moi = obs.obs_data_get_string(settings, "ten_nguon_video") \
        or "Video Cam"
    mux_moi = obs.obs_data_get_string(settings, "thu_muc_mux") \
        or _thu_muc_mux_mac_dinh()
    if ten_moi != ten_nguon_video and da_noi_tin_hieu:
        # Doi ten nguon trong settings giua phien: ngat handler khoi nguon
        # cu (nguon cu het video se kich doi ban som oan) va noi lai nguon
        # moi o tick kiem tra sau.
        cu = lay_nguon(_ten_nguon_da_noi or ten_nguon_video)
        if cu is not None:
            handler = obs.obs_source_get_signal_handler(cu)
            obs.signal_handler_disconnect(handler, "media_ended",
                                          on_media_ended)
            obs.obs_source_release(cu)
        da_noi_tin_hieu = False
        _ten_nguon_da_noi = ""
    if mux_moi != thu_muc_mux:
        # Doi thu muc mux giua phien: chay lai chuan bi vong dau cho thu
        # muc moi (don file thua + hoi phuc Video Cam) o tick sau.
        _da_chuan_bi_vong_dau = False
    ten_nguon_video = ten_moi
    thu_muc_mux = mux_moi
    # Doi thu muc/cai dat: dung tien trinh tron cu, dung mo dan (tra man
    # hinh ve sang), xoa ban tron da chuan bi (file cua no thuoc boi canh
    # cu, khong dung nua).
    _dung_tron_nen()
    _dung_fade()
    if mix_da_chuan_bi is not None:
        try:
            if os.path.exists(mix_da_chuan_bi["duong_mux"]):
                os.remove(mix_da_chuan_bi["duong_mux"])
        except Exception:
            pass
        mix_da_chuan_bi = None
    ghi_log("Da nap: video='%s', thu muc mux='%s'."
            % (ten_nguon_video, thu_muc_mux))
    _kiem_tra_duong_dan_obs()

def script_load(settings):
    global da_noi_tin_hieu, _ten_nguon_da_noi
    if settings is not None:
        script_update(settings)
    video = lay_nguon(ten_nguon_video)
    if video is not None:
        handler = obs.obs_source_get_signal_handler(video)
        obs.signal_handler_connect(handler, "media_ended", on_media_ended)
        da_noi_tin_hieu = True
        _ten_nguon_da_noi = ten_nguon_video
        obs.obs_source_release(video)
        ghi_log("Da noi tin hieu media_ended cua nguon video.")
    else:
        ghi_log("Chua thay nguon video luc nap script, se noi tin hieu lai sau.")
    obs.timer_add(kiem_tra_dinh_ky, 2000)
    # Thu chuan bi vong dau ngay (neu nguon da co) — timer se thu lai
    # neu luc nay nguon chua duoc tao xong.
    _chuan_bi_vong_dau_khi_nap()
    ghi_log("Script app hop nhat v%s da chay (che do phat: %s). Nho TAT Loop o Video Cam."
            % (PHIEN_BAN, doc_cau_hinh_phat()))

def script_unload():
    global da_noi_tin_hieu
    obs.timer_remove(kiem_tra_dinh_ky)
    _khoi_phuc_khung_hinh()
    _dung_fade()
    _dung_tron_nen()
    if da_noi_tin_hieu:
        video = lay_nguon(ten_nguon_video)
        if video is not None:
            handler = obs.obs_source_get_signal_handler(video)
            obs.signal_handler_disconnect(handler, "media_ended", on_media_ended)
            obs.obs_source_release(video)
        da_noi_tin_hieu = False
    ghi_log("Script app hop nhat da dung.")
