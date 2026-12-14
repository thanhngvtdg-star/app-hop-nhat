# -*- coding: utf-8 -*-
"""
Script OBS: 1 NGUON DUY NHAT - Video Cam chay file video DA GHEP TIENG
(video-cam-mix-NNN.mp4: video goc + audio TRON just-in-time).
File worker (giong-vXX.wav) CHI LAM MAU de tron — KHONG BAO GIO duoc
mux thang hay phat thang: chi ban tron (pattern khong lap) moi duoc phat.

TRON JUST-IN-TIME + MUX (07/12/2026, v1.3.3 — sua loi lap 12h 08/12/2026):
  * Trong luc OBS phat vong N, script tu tron 1 ban audio moi cho vong
    N+1: cac doan 60 giay lay ngau nhien tu cac file nguon trong CUNG 1
    nhom cao do ([-1], [0] hoac [+1]), 2 doan ke nhau khong trung nguon,
    VA moi doan duoc bien doi cao do/khau do rieng bang rubberband
    (sua 08/12/2026 — truoc day chi doi giong + nhom cao do nen cung vi
    tri timeline chi co 3*N ban am thanh, sau ~24 vong ~30% doan trung
    y het vong cu voi N=10).
    File giong-v01.wav (giong goc) KHONG nam trong pool tron.
  * (v1.3.18) Them quy tac nguon-theo-vi-tri: tranh dung lai cung
    nguon o dung vi tri timeline qua cac vong (cap doan cam lap
    nhung nguon van lap — sau ~24 vong ~30% doan trung y het vong cu
    o dung cho do); suy tu cap_da_dung san co, khong them truong state.
    Shader hat nhieu cung duoc quan thoi gian theo 1 gio de float32
    khong mat chinh xac sau ~12 gio live.
  * Thu khong bao gio lap lai la PATTERN (cao do + day nguon tung doan):
    moi ban tron ghi hash pattern vao tron-mux-state.json, trung thi
    random lai. Khong gian pattern moi nhom (10 nguon, 30 doan) la
    10 x 9^29 ~ 4,7x10^28 — thuc te vo han. File nguon DUOC DUNG LAI
    qua cac ban tron (pool co dinh); chi file audio tron va file video
    da mux la dung 1 lan roi xoa.
  * Moi noi doan crossfade 20ms (atrim mo rong + acrossfade) nen tong
    thoi luong file tron CHINH XAC bang video goc, noi dung khop timeline
    (khong lech khau hinh). Crossfade loi thi thu lai bang concat thuong.
  * Mux audio tron + video-cam.mp4 -> da-mux/video-cam-mix-NNN.mp4
    (video copy, AAC 128k, +faststart). File audio tron xoa ngay sau khi
    mux xong. Het vong video, OBS doi sang file mix da chuan bi, file
    video vua phat xong tu xoa ngay sau khi doi.
  * Vong dau tien (khi nap script): ban tron so 1 duoc chuan bi o nen
    NGAY khi nap; Video Cam tro ngay ve duong dan dich cua ban tron so 1
    (file chua co -> OBS den, khong bao gio phat ban thuan); khi ban
    tron so 1 xong, script tu tro Video Cam vao do va phat. Mo OBS
    truoc vai phut de ban tron so 1 san sang.

Dat trong OBS: Tools (Cong cu) -> Scripts -> + -> chon file nay.
TRUOC DO: go script cu ra, XOA hoac AN nguon "Audio Giong" (neu de lai
no se phat chong tieng voi tieng trong file mux), dat file dau tien cua
Video Cam la 1 file mix (video-cam-mix-NNN.mp4) hoac de trong — script
tu tro lai ban tron moi khi nap, TAT Loop.

Cach no hoat dong:
  * Nghe tin hieu "media_ended" cua nguon VIDEO (libobs:
    "void media_ended(ptr source)") — NHUNG tin hieu nay chay tren
    LUONG MEDIA cua nguon, khong phai luong chinh cua OBS, nen handler
    CHI DAT CO (v1.3.15): doi file truc tiep tu handler lam OBS crash
    c0000005 o obs_source_enum_active_tree tren luong audio (09/12/2026
    18:12, OBS 32.2.2). Timer kiem tra trang thai moi 2 giay (luong
    chinh) moi thuc hien doi ban.
  * Khi video het: doi sang file mix da chuan bi san (neu co), phat lai
    tu 0:00; file video vua phat xong tu xoa. Neu ban tron chua san sang
    (dang tron/mux chua kip): GIU NGUYEN video hien tai, KHONG phat lai
    ban cu (phat lai la phat lap), tiep tuc chuan bi o nen va doi ngay
    khi ban tron xong. Khong bao gio fallback sang ban thuan.
  * Chuan bi vong tiep theo o nen (khong block OBS): tron audio (ffmpeg
    atrim + acrossfade) roi mux voi video (ffmpeg video copy + AAC 128k).
    Chi chay 1 tien trinh chuan bi tai 1 thoi diem; timer 2 giay poll
    tien do. Qua timeout thi dung tien trinh, bo ban do, chuan bi ban
    khac o vong sau.

DIEU KIEN BAT BUOC trong OBS:
  * VIDEO la Media Source duy nhat, file .mp4 DA GHEP TIENG.
  * TAT tick "Loop" (Lap lai). Neu de Loop thi khong bao gio co tin
    hieu het video, script se khong bao gio doi ban.
  * Ten nguon va thu muc mux dien dung o bang Properties cua script.
"""

import hashlib
import json
import math
import os
import random
import re
import shutil
import subprocess
import time
from collections import Counter

import obspython as obs

# ------------------------------------------------------------------ cau hinh
ten_nguon_video = "Video Cam"
thu_muc_mux = r"C:\OBS-AntiReplay\audio-doi-giong\da-mux"

# ------------------------------------------------------------------ tron just-in-time
DICH_CAO_DO = [0, 1, -1]       # 3 muc cao do cua worker (v1.2.6+)
DOAN_GIAY = 60                 # do dai moi doan tron (giay)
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
TRON_STATE_TEN = "tron-mux-state.json"   # state tron, dat canh thu muc da-doi
tron_dang_chay = None          # tien trinh chuan bi dang chay (tron/mux)
mix_da_chuan_bi = None         # ban tron da san sang: {"so","cao_do","pattern","hash","duong_mux"}

# ------------------------------------------------------------------ state phat
da_phat = []           # lich su file da phat (moi nhat cuoi danh sach)
dang_doi = False       # khoa chong goi chong cheo khi het video
da_noi_tin_hieu = False
yeu_cau_doi_ban = False  # v1.3.15: media_ended chi dat co nay (xem on_media_ended)
_da_chuan_bi_vong_dau = False  # chuan bi ban tron #1 + don file thua 1 lan khi nap script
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
    """Thu muc audio-doi-giong = thu muc cha cua da-mux (suy ra tu
    thu_muc_mux, khong hardcode duong dan C:\\)."""
    return os.path.dirname(thu_muc_mux.rstrip("\\/"))

def duong_video_goc():
    """File video cam goc (video-cam.mp4) — nam cung thu muc cha da-mux."""
    return os.path.join(duong_dan_audio(), "video-cam.mp4")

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
    ban tron da mux san co thay vi de man den). Chay 1 lan moi lan nap:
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
    global _da_chuan_bi_vong_dau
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
                        or t.endswith(".tam.wav") or t.endswith(".tam.mp4"):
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
                ghi_log_tron("Chua chuan bi duoc ban tron dau tien — se thu lai sau (kiem tra file nguon trong da-doi).")
        # Tro Video Cam ve duong dan dich cua ban tron tiep theo — CHI
        # khi file hien tai khong phat duoc (da mat / ban thuan) va
        # khong co ban tron san de hoi phuc. Neu Video Cam dang tro toi
        # ban tron con ton tai thi GIU NGUYEN, doi het vong thi doi nhu
        # thuong (tranh den man hinh vo co khi nap lai script giua live).
        ten_hien = os.path.basename(duong_dan_cu or "").lower()
        dang_phat_tron = (ten_hien.startswith("video-cam-mix-") and ten_hien.endswith(".mp4")
                          and ".tam." not in ten_hien and os.path.exists(duong_dan_cu))
        if not dang_phat_tron:
            if tron_dang_chay is not None:
                dich = tron_dang_chay["dich_mux"]
            elif mix_da_chuan_bi is not None:
                dich = mix_da_chuan_bi["duong_mux"]
            else:
                dich = _duong_mix_tiep_theo()
            if dich != duong_dan_cu:
                dat_file_video(video, dich)
                khoi_dong_lai(video)
                if os.path.exists(dich):
                    ghi_log("Video Cam dang tro toi file cu — da chuyen sang ban tron %s."
                            % os.path.basename(dich))
                else:
                    ghi_log("Video Cam da tro sang ban tron %s (chua co file — OBS den toi khi tron xong, khong phat ban thuan)."
                            % os.path.basename(dich))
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
    .wav trong da-doi (pool nguon giu nguyen)."""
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
# State tron-mux-state.json (dat canh thu muc da-doi, cung cap voi
# trang-thai.json cua worker): chi nho hash pattern da dung + so thu tu
# ban tron + anh xa cao do. File NGUON trong da-doi KHONG bi xoa trong
# luc live — pool co dinh, dung lai qua cac ban tron; chi pattern la
# khong bao gio lap lai.
def _duong_state_tron():
    return os.path.join(duong_dan_audio(), TRON_STATE_TEN)

def _mac_dinh_state_tron():
    return {"phien_ban": 1, "so_tron_tiep": 1, "so_doan": 0, "thoi_luong": 0.0,
            "video_ky": "", "cap_danh_sach": None, "cap_loi": [],
            "anh_xa_cao_do": {}, "hash_pattern": [], "da_tron_xong": 0,
            "so_lan_reset_pattern": 0, "cap_da_dung": []}

def doc_state_tron():
    """Doc tron-mux-state.json, validate kieu tung truong. File thieu /
    hong / sai kieu thi tra ve mac dinh (khong dung script)."""
    duong = _duong_state_tron()
    mac_dinh = _mac_dinh_state_tron()
    try:
        with open(duong, "r", encoding="utf-8") as f:
            du_lieu = json.load(f)
    except Exception:
        return mac_dinh
    if not isinstance(du_lieu, dict):
        ghi_log_tron("CANH BAO: %s khong phai dict — dung trang thai mac dinh." % TRON_STATE_TEN)
        return mac_dinh
    for truong in ("so_tron_tiep", "so_doan", "da_tron_xong", "so_lan_reset_pattern"):
        if not isinstance(du_lieu.get(truong), int) or isinstance(du_lieu.get(truong), bool):
            ghi_log_tron("CANH BAO: %s: %s sai kieu — dat lai %s."
                         % (TRON_STATE_TEN, truong, mac_dinh[truong]))
            du_lieu[truong] = mac_dinh[truong]
    if not isinstance(du_lieu.get("thoi_luong"), (int, float)):
        du_lieu["thoi_luong"] = 0.0
    if not isinstance(du_lieu.get("video_ky"), str):
        du_lieu["video_ky"] = ""
    if not isinstance(du_lieu.get("anh_xa_cao_do"), dict):
        du_lieu["anh_xa_cao_do"] = {}
    if not isinstance(du_lieu.get("hash_pattern"), list):
        du_lieu["hash_pattern"] = []
    if du_lieu.get("cap_danh_sach") is not None and not isinstance(du_lieu.get("cap_danh_sach"), list):
        du_lieu["cap_danh_sach"] = None
    if not isinstance(du_lieu.get("cap_loi"), list):
        du_lieu["cap_loi"] = []
    if not isinstance(du_lieu.get("cap_da_dung"), list):
        du_lieu["cap_da_dung"] = []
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
    except Exception as e:
        ghi_log_tron("CANH BAO: khong ghi duoc %s: %s" % (TRON_STATE_TEN, e))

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
            ["ffprobe", "-v", "error", "-show_entries", "format=duration",
             "-of", "default=noprint_wrappers=1:nokey=1", duong],
            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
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
    return "%d-%.3f-%s" % (kich_thuoc, thoi_luong if thoi_luong else -1, sha)

def _so_ban_cua_file(ten):
    """Lay so ban tu ten file giong-vNN.wav (khong co thi lon)."""
    m = re.search(r"giong-v(\d+)\.wav$", ten.lower())
    return int(m.group(1)) if m else 10 ** 9

def _doc_trang_thai_worker():
    """Doc trang-thai.json cua worker (chi doc). Tra ve dict hoac None."""
    duong = os.path.join(duong_dan_audio(), "trang-thai.json")
    try:
        with open(duong, "r", encoding="utf-8") as f:
            du_lieu = json.load(f)
        return du_lieu if isinstance(du_lieu, dict) else None
    except Exception:
        return None

def _chuan_hoa_cap(cap):
    """Chuan hoa cap_danh_sach / cap_loi thanh [[ten mau, cao do int], ...]
    hoac None neu sai dinh dang."""
    if not isinstance(cap, list) or not cap:
        return None
    ket_qua = []
    for muc in cap:
        try:
            ket_qua.append([str(muc[0]), int(muc[1])])
        except Exception:
            return None
    return ket_qua if ket_qua else None

def _dem_mau_giong():
    """Dem so mau giong (goc ten rieng biet) trong mau-giong/."""
    thu_muc = os.path.join(duong_dan_audio(), "mau-giong")
    try:
        goc = set()
        for f in os.listdir(thu_muc):
            t = f.lower()
            if t.endswith((".wav", ".mp3", ".mp4", ".m4a", ".aac", ".ogg")) \
                    and ".tam." not in t:
                goc.add(os.path.splitext(f)[0].lower())
        return len(goc)
    except Exception:
        return 0

def _suy_anh_xa_cao_do(files, state):
    """Suy anh xa ten file -> cao do cho cac file nguon dang co.
    1) cap_danh_sach (da dong bo tu worker): so ban vNN gan chat voi
       vi tri cap (v02+i <-> cap[i]) — worker danh so tuan tu theo
       thu tu cap, so bi bo qua khi loi chi lam thieu file chu khong
       lam lech anh xa.
    2) Cong thuc theo so mau trong mau-giong:
       cao do = DICH_CAO_DO[(v-2)//N].
    3) Uoc luong N tu so file (chi khi chia het cho 3).
    Tra ve dict {ten file: cao do} (co the rong neu khong suy ra duoc)."""
    cap = state.get("cap_danh_sach")
    if isinstance(cap, list) and cap:
        anh_xa = {}
        for ten in files:
            so = _so_ban_cua_file(ten)
            idx = so - 2
            if 0 <= idx < len(cap):
                try:
                    anh_xa[ten] = int(cap[idx][1])
                except Exception:
                    pass
        if anh_xa:
            return anh_xa
    so_mau = _dem_mau_giong()
    if so_mau > 0:
        return {f: DICH_CAO_DO[(max(0, _so_ban_cua_file(f) - 2) // so_mau) % len(DICH_CAO_DO)]
                for f in files}
    if len(files) > 0 and len(files) % 3 == 0:
        so_mau = len(files) // 3
        return {f: DICH_CAO_DO[(max(0, _so_ban_cua_file(f) - 2) // so_mau) % len(DICH_CAO_DO)]
                for f in files}
    return {}

def phan_nhom_cao_do(state):
    """Tra ve {cao_do: [ten file]} cho cac file nguon con ton tai trong
    da-doi (tru v01 — giong goc khong nam trong pool tron). Anh xa cao
    do lay tu state (da luu lan truoc); file moi xuat hien thi suy ra
    them roi luu lai. File nao khong biet cao do thi bo qua va log
    canh bao (khong tron lon nhom)."""
    thu_muc_doi = os.path.join(duong_dan_audio(), "da-doi")
    try:
        files = sorted(f for f in os.listdir(thu_muc_doi)
                       if f.lower().startswith("giong-v") and f.lower().endswith(".wav")
                       and ".tam." not in f.lower() and ".pcm." not in f.lower()
                       and f.lower() != "giong-v01.wav")
    except Exception as e:
        ghi_log_tron("Khong doc duoc thu muc da-doi: %s" % e)
        return {}
    if not files:
        return {}
    anh_xa = dict(state.get("anh_xa_cao_do") or {})
    thieu = [f for f in files if f not in anh_xa]
    if thieu:
        moi = _suy_anh_xa_cao_do(files, state)
        if moi:
            anh_xa.update(moi)
            state["anh_xa_cao_do"] = anh_xa
            ghi_state_tron(state)
    nhom = {}
    for f in files:
        if f in anh_xa:
            nhom.setdefault(anh_xa[f], []).append(f)
        else:
            ghi_log_tron("Khong biet cao do cua %s — bo qua file nay khi tron." % f)
    return {c: sorted(v) for c, v in nhom.items() if v}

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
    for i in range(so_doan):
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

        def _diem(s):
            c = (truoc, s)
            if c in cap_cam_nguon:
                return (1, 0, dem_nguon_i.get(s, 0))
            # (a) cap (truoc, s) da dung o vi tri nay -> tranh truoc
            #     (quy tac cu, giu uu tien cao nhat);
            # (b) trong so cap chua dung, uu tien cap it dung nhat;
            # (c) roi moi den nguon it dung nhat o vi tri sap chon.
            return (0, cam_i.get(c, 0), dem_nguon_i.get(s, 0))
        ung.sort(key=_diem)
        tot_nhat = _diem(ung[0])
        ung = [s for s in ung if _diem(s) == tot_nhat]
        lua_chon.append(random.choice(ung))
    return lua_chon


def chon_ban_tron(state, nhom, so_doan):
    """Chon 1 ban tron: nhom cao do ngau nhien, moi doan chon ngau nhien
    1 nguon trong nhom khac doan ke truoc; pattern hash chua tung dung.
    Quy tac cap doan (v1.3.9): moi file am thanh (20 giong x 3 cao do =
    60 file) cat thanh doan 60 giay, dat ten theo vi tri + so file
    (file 1: A1, B1, C1...; file 2: A2, B2, C2...). Cap ke A1-B2, B1-C2...
    chi duoc ghep lien nhau DUNG 1 LAN trong toan bo tien trinh ghep —
    cung cap nguon (X, Y) o vi tri khac la doan am thanh khac (noi dung
    khac) nen duoc phep. Cac cap doan da dung luu trong
    state["cap_da_dung"] dang [X, Y, i] (ghi ngay khi chon xong pattern,
    cung luc voi hash pattern). Het cap moi o 1 vi tri thi dung lai cap
    it dung nhat o vi tri do va log CANH BAO.
    Suc chua: moi nhom k file co (so_doan-1)*k*(k-1) cap doan; 20 mau
    (nhom 20/20/20), video 30 phut, doan 60 giay: 3*29*20*19 = 33.060
    cap doan, du ~1.140 vong sach (~570 tieng live). File nguon DUOC
    DUNG LAI qua cac ban tron — chi pattern la khong bao gio lap.
    Tra ve (cao_do, lua_chon, hash) hoac None."""
    hash_da_dung = set(state.get("hash_pattern") or [])
    cap_da_dung = state.get("cap_da_dung") or []
    # da_dung_vi_tri[i] = Counter cap (X, Y) da dung o vi tri i.
    # Muc 2 phan tu [X, Y] (ban cu v1.3.8) hieu la cam o MOI vi tri.
    da_dung_vi_tri = {}
    cap_cam_nguon = set()
    # (v1.3.18) nguon_da_dung_vi_tri[i] = Counter nguon da dung o vi
    # tri i — suy RA TU cap_da_dung san co, khong them truong state
    # moi (tuong thich file tron-mux-state.json cu): cap [X, Y, i]
    # nghia la X dung o vi tri i va Y dung o vi tri i+1.
    nguon_da_dung_vi_tri = {}
    for c in cap_da_dung:
        if isinstance(c, (list, tuple)) and len(c) == 3:
            try:
                da_dung_vi_tri.setdefault(int(c[2]), Counter())[(c[0], c[1])] += 1
                nguon_da_dung_vi_tri.setdefault(int(c[2]), Counter())[c[0]] += 1
                nguon_da_dung_vi_tri.setdefault(int(c[2]) + 1, Counter())[c[1]] += 1
            except Exception:
                pass
        elif isinstance(c, (list, tuple)) and len(c) == 2:
            cap_cam_nguon.add((c[0], c[1]))
    cac_nhom = [c for c in nhom if nhom[c]]
    if not cac_nhom:
        return None
    random.shuffle(cac_nhom)
    for cao_do in cac_nhom:
        nguon = nhom[cao_do]
        for _ in range(100):
            lua_chon = _chon_greedy_theo_vi_tri(
                nguon, so_doan, da_dung_vi_tri, cap_cam_nguon,
                nguon_da_dung_vi_tri)
            h = _hash_pattern(cao_do, lua_chon)
            if h not in hash_da_dung:
                # Ghi cac cap doan vua dung vao state (nguoi goi ghi state
                # ngay sau) de cac vong sau khong dung lai cap doan nay nua.
                moi = _cap_doan_cua_pattern(lua_chon)
                state["cap_da_dung"] = cap_da_dung + [[a, b, i] for a, b, i in moi]
                lap_lai = sum(
                    1 for a, b, i in moi
                    if da_dung_vi_tri.get(i, {}).get((a, b), 0) > 0
                    or (a, b) in cap_cam_nguon)
                if lap_lai:
                    ghi_log_tron("CANH BAO: vong nay phai lap lai %d cap doan da dung (pool cap gan het — them mau giong de het lap)." % lap_lai)
                return cao_do, lua_chon, h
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
    Xac dinh boi (cao_do, lua_chon, i) — cung 1 pattern thi luon ra cung
    1 bo thong so, nen hash pattern van dinh danh duy nhat ban tron (ke
    ca khi tron lai bang concat thuong sau khi crossfade loi), va 2 ban
    tron khac pattern/nhom thi thong so cung khac nhau."""
    rng = random.Random("tron|%d|%s|%d" % (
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


def _cap_thay_doi_that_su(cap_cu, cap_moi):
    """Cap worker co thay doi THAT SU khong (doi ten/cao do mau cu, bot
    mau)? Tra ve False neu cap moi chi NOI DUOI them mau (worker render
    xong them 1 mau trong luc live) — truong hop do KHONG duoc reset
    hash pattern da dung (loi lap 12h, sua 08/12/2026)."""
    if cap_cu is None:
        return False
    if len(cap_moi) < len(cap_cu):
        return True
    for cu, moi in zip(cap_cu, cap_moi):
        if cu[0] != moi[0] or int(cu[1]) != int(moi[1]):
            return True
    return False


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
    cmd = ["ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error", "-y"]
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
        # Du phong: lay thoi luong tu file wav nguon dau tien.
        try:
            thu_muc_doi = os.path.join(duong_dan_audio(), "da-doi")
            wavs = sorted(f for f in os.listdir(thu_muc_doi)
                          if f.lower().startswith("giong-v") and f.lower().endswith(".wav"))
            for f in wavs:
                thoi_luong = _lay_thoi_luong(os.path.join(thu_muc_doi, f))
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
        ghi_log_tron("Video goc da doi — reset pattern + anh xa cao do da dung, danh so ban tron lai tu #1.")
        state["anh_xa_cao_do"] = {}
        state["hash_pattern"] = []
        state["cap_da_dung"] = []
        state["cap_danh_sach"] = None
        state["cap_loi"] = []
        state["so_tron_tiep"] = 1
    state["video_ky"] = ky
    state["thoi_luong"] = round(thoi_luong, 3)
    # Cung video nhung so_doan doi (nguoi dung doi DOAN_GIAY): vi tri
    # doan gio la am thanh khac nen cap doan cu khong con y nghia.
    if not video_doi:
        _reset_neu_so_doan_doi(state, so_doan)
    state["so_doan"] = so_doan
    # Worker chay lai voi mau giong khac? So cap_danh_sach voi ban da luu.
    worker_state = _doc_trang_thai_worker()
    cap_moi = _chuan_hoa_cap((worker_state or {}).get("cap_danh_sach"))
    cap_loi_moi = _chuan_hoa_cap((worker_state or {}).get("cap_loi")) or []
    if cap_moi is not None and state.get("cap_danh_sach") != cap_moi:
        if _cap_thay_doi_that_su(state.get("cap_danh_sach"), cap_moi):
            if state.get("cap_danh_sach") is not None:
                ghi_log_tron("Worker da chay lai voi mau giong khac — reset anh xa cao do + pattern da dung, danh so ban tron lai tu #1.")
            state["cap_danh_sach"] = cap_moi
            state["cap_loi"] = cap_loi_moi
            state["anh_xa_cao_do"] = {}
            state["hash_pattern"] = []
            state["cap_da_dung"] = []
            state["so_tron_tiep"] = 1
        else:
            # Chi noi duoi them mau moi (worker render xong them 1 mau
            # trong luc live): cap nhat cap, GIU NGUYEN hash pattern da
            # dung — reset o day la loi lap 12h (sua 08/12/2026).
            ghi_log_tron("Worker them mau giong moi — cap nhat cap, giu nguyen pattern da dung.")
            state["cap_danh_sach"] = cap_moi
            state["cap_loi"] = cap_loi_moi
            state["anh_xa_cao_do"] = {}
    # Phan nhom cao do tu file nguon dang co.
    nhom = phan_nhom_cao_do(state)
    if not nhom:
        ghi_log_tron("Khong phan duoc nhom cao do (thieu file nguon / chua co trang-thai worker) — chua tron duoc.")
        ghi_state_tron(state)
        return False
    ket_qua = chon_ban_tron(state, nhom, so_doan)
    if ket_qua is None:
        # Phao cuu sinh (v1.3.6): het pattern thi reset de live chay tiep
        # bang pattern cu thay vi dung hinh mai (dung hinh chac chan bi
        # tinh la phat lap). Ghi state ngay sau khi chon duoc ban moi.
        _reset_pattern_khi_het(state)
        ket_qua = chon_ban_tron(state, nhom, so_doan)
        if ket_qua is None:
            ghi_log_tron("Khong chon duoc ban tron moi ca sau khi reset — se thu lai sau.")
            return False
    cao_do, lua_chon, hash_pattern = ket_qua
    so_tron = state.get("so_tron_tiep") or 1
    # Ghi hash pattern vao state NGAY, truoc khi chay ffmpeg (de phong
    # crash giua chung cung khong dung lai pattern nay mu).
    state["hash_pattern"].append(hash_pattern)
    state["so_tron_tiep"] = so_tron + 1
    ghi_state_tron(state)
    ds_duong_dan = {ten: os.path.join(duong_dan_audio(), "da-doi", ten)
                    for ten in set(lua_chon)}
    tam_wav = os.path.join(thu_muc_mux, "video-cam-mix-%03d.tam.wav" % so_tron)
    tam_mux = os.path.join(thu_muc_mux, "video-cam-mix-%03d.tam.mp4" % so_tron)
    dich_mux = os.path.join(thu_muc_mux, "video-cam-mix-%03d.mp4" % so_tron)
    # Kiem tra o trong truoc khi tron+mux: file mux ~ bang video goc
    # (+500MB du phong, nhu worker) + file wav tron (~48KB/giay).
    try:
        o_trong = shutil.disk_usage(thu_muc_mux).free
        can_thieu = os.path.getsize(video_goc) + 500 * 1024 * 1024 \
            + int(thoi_luong * 48000)
        if o_trong < can_thieu:
            ghi_log_tron("O dia chi con %.1f GB, khong du de tron+mux ban #%d (can ~%.1f GB) — "
                         "don file thua roi live lai."
                         % (o_trong / (1024 ** 3), so_tron, can_thieu / (1024 ** 3)))
            return False
    except Exception:
        pass
    for tam in (tam_wav, tam_mux):
        try:
            if os.path.exists(tam):
                os.remove(tam)
        except Exception:
            pass
    try:
        cmd = _lenh_ffmpeg_tron(ds_duong_dan, lua_chon, DOAN_GIAY, thoi_luong,
                                tam_wav, dung_crossfade=True, cao_do=cao_do)
        tien_trinh = subprocess.Popen(cmd, stdout=subprocess.DEVNULL,
                                      stderr=subprocess.DEVNULL, **_kw_khong_cua_so())
    except Exception as e:
        ghi_log_tron("Khong chay duoc ffmpeg de tron ban #%d: %s" % (so_tron, e))
        return False
    tron_dang_chay = {"giai_doan": "tron", "tien_trinh": tien_trinh,
                      "tam_wav": tam_wav, "tam_mux": tam_mux, "dich_mux": dich_mux,
                      "so_tron": so_tron, "cao_do": cao_do, "pattern": list(lua_chon),
                      "hash": hash_pattern, "thoi_luong": thoi_luong,
                      "ds_duong_dan": ds_duong_dan, "bat_dau": time.time(),
                      "da_thu_concat": False}
    ghi_log_tron("Dang tron ban #%d (cao do %+d, %d doan) o nen — se san sang truoc khi het vong nay."
                 % (so_tron, cao_do, so_doan))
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
            ["ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error",
             "-y", "-i", video_goc, "-i", tam_wav,
             "-map", "0:v:0", "-map", "1:a:0",
             "-c:v", "copy", "-c:a", "aac", "-b:a", "128k",
             "-movflags", "+faststart", tam_mux],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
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
    tron_dang_chay = None
    ghi_log_tron("Bo ban tron #%d: %s — se chuan bi ban khac o vong sau." % (so, ly_do))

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
                tien_trinh = subprocess.Popen(cmd, stdout=subprocess.DEVNULL,
                                              stderr=subprocess.DEVNULL,
                                              **_kw_khong_cua_so())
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
        try:
            if os.path.exists(tam_wav):
                os.remove(tam_wav)
        except Exception as e:
            ghi_log_tron("Khong xoa duoc file audio tron #%d: %s — se thu lai sau." % (so, e))
        mix_da_chuan_bi = {"so": so, "cao_do": tron_dang_chay["cao_do"],
                           "pattern": list(tron_dang_chay["pattern"]),
                           "hash": tron_dang_chay["hash"],
                           "duong_mux": dich_mux}
        state = doc_state_tron()
        state["da_tron_xong"] = state.get("da_tron_xong", 0) + 1
        ghi_state_tron(state)
        ghi_log_tron("Da chuan bi xong ban tron #%d (cao do %+d) -> %s, san sang phat o vong sau."
                     % (so, tron_dang_chay["cao_do"], os.path.basename(dich_mux)))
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
    tron_dang_chay = None

# ------------------------------------------------------------------ mo dan diem noi vong (v1.3.6)
_fade = {"dang_chay": False, "gia_tri": 0.0, "buoc": 0.05, "huong": 1, "xong": None}

def _dat_fade_black(gia_tri):
    """Dat uniform Fade_Black cua filter shader 'Chong Phat Lap' (0..1).
    Tra ve True neu dat duoc, False neu khong thay filter (se doi thang)."""
    try:
        video = lay_nguon(ten_nguon_video)
        if video is None:
            return False
        loc = obs.obs_source_get_filter_by_name(video, "Chong Phat Lap")
        obs.obs_source_release(video)
        if loc is None:
            return False
        s = obs.obs_source_get_settings(loc)
        obs.obs_data_set_double(s, "Fade_Black", max(0.0, min(1.0, float(gia_tri))))
        obs.obs_source_update(loc, s)
        obs.obs_data_release(s)
        obs.obs_source_release(loc)
        return True
    except Exception:
        return False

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
        ghi_log("Het vong video -> doi sang BAN TRON #%d (cao do %+d) %s, phat lai tu 0:00."
                % (so, cao_do, os.path.basename(duong_moi)))
        obs.obs_source_release(video)
        don_file_da_phat(duong_moi)
        return True
    except Exception as e:
        ghi_log("Doi ban tron loi: %s" % e)
        return False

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

# ------------------------------------------------------------------ khung hinh ngau nhien moi vong (v1.3.6, muc 3)
_khung_goc = None  # {"scale": (x, y), "pos": (x, y)} — khung goc truoc vong dau

def _dat_khung_hinh_moi():
    """Random khung hinh Video Cam moi vong: scale 1,00-1,06 + lech vi tri
    trong phan du do zoom tao ra (khong lo vien den). Chi doi item Video
    Cam trong scene dang hien. Tra ve True neu dat duoc.
    CHU Y (v1.3.17): obs_scene_from_source chi tra ve con tro MUON cua
    scene (khong tang ref) — chi duoc obs_source_release(scene_src),
    KHONG duoc obs_scene_release(scene) vi ham do tru them 1 ref cua
    chinh scene source do. Ban cu goi release thua o day nen moi vong
    tru 1 ref cua scene Live Chinh; sau ~4 vong (~2 gio live) ref ve 0
    thi OBS huy luon scene — dung nhu loi gap 10/12/2026."""
    global _khung_goc
    try:
        scene_src = obs.obs_frontend_get_current_scene()
        if scene_src is None:
            return False
        # Con tro muon tu scene_src — khong tang ref, khong release rieng.
        scene = obs.obs_scene_from_source(scene_src)
        if scene is None:
            obs.obs_source_release(scene_src)
            return False
        item = obs.obs_scene_find_source(scene, ten_nguon_video)
        if item is None:
            obs.obs_source_release(scene_src)
            return False
        scale = obs.vec2()
        pos = obs.vec2()
        obs.obs_sceneitem_get_scale(item, scale)
        obs.obs_sceneitem_get_pos(item, pos)
        if _khung_goc is None:
            _khung_goc = {"scale": (scale.x, scale.y), "pos": (pos.x, pos.y)}
        s = random.uniform(1.00, 1.06)
        # Lech toi da = nua phan du do zoom tao ra (khong lo vien den).
        dx_max = 1080.0 * (s - 1.0) * 0.5
        dy_max = 1920.0 * (s - 1.0) * 0.5
        dx = random.uniform(-dx_max, dx_max)
        dy = random.uniform(-dy_max, dy_max)
        scale.x = s
        scale.y = s
        pos.x = _khung_goc["pos"][0] + dx
        pos.y = _khung_goc["pos"][1] + dy
        obs.obs_sceneitem_set_scale(item, scale)
        obs.obs_sceneitem_set_pos(item, pos)
        # Chi release scene_src (duy nhat 1 ref da lay o get_current_scene).
        obs.obs_source_release(scene_src)
        ghi_log("Khung hinh vong moi: scale %.3f, lech (%.0f, %.0f) px." % (s, dx, dy))
        return True
    except Exception as e:
        ghi_log("Khong doi duoc khung hinh (%s) — giu khung cu." % e)
        return False

def _khoi_phuc_khung_hinh():
    """Tra Video Cam ve khung hinh goc (goi khi go script).
    Giong _dat_khung_hinh_moi (v1.3.17): scene lay tu from_source chi la
    con tro muon — chi release scene_src, khong obs_scene_release."""
    global _khung_goc
    if _khung_goc is None:
        return
    try:
        scene_src = obs.obs_frontend_get_current_scene()
        if scene_src is None:
            return
        scene = obs.obs_scene_from_source(scene_src)
        if scene is None:
            obs.obs_source_release(scene_src)
            return
        item = obs.obs_scene_find_source(scene, ten_nguon_video)
        if item is not None:
            scale = obs.vec2()
            pos = obs.vec2()
            scale.x, scale.y = _khung_goc["scale"]
            pos.x, pos.y = _khung_goc["pos"]
            obs.obs_sceneitem_set_scale(item, scale)
            obs.obs_sceneitem_set_pos(item, pos)
        obs.obs_source_release(scene_src)
    except Exception:
        pass
    _khung_goc = None

# ------------------------------------------------------------------ doi ban
def doi_ban_va_phat_lai():
    global dang_doi, thoi_gian_doi_cuoi, mix_da_chuan_bi
    if dang_doi or _fade.get("dang_chay"):
        return
    if time.time() - thoi_gian_doi_cuoi < THOI_GIAN_CHO_GIAY:
        return
    dang_doi = True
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
        obs.obs_source_release(video)
    finally:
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
    """Phong tin hieu media_ended bi lo: kiem tra trang thai video moi 2 giay.
    Dong thoi noi lai tin hieu / chuan bi vong dau neu luc nap script cac
    nguon chua duoc tao xong (OBS nap script truoc khi tao nguon).
    Trong luc video dang phat: chuan bi ban tron tiep theo o nen."""
    global da_noi_tin_hieu, trang_thai_video_truoc, yeu_cau_doi_ban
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
        # Ban tron da san sang ma video KHONG dang phat (vong dau den cho
        # mix #1, hoac video het ma tin hieu lo) -> doi ngay. Ca truong
        # hop Video Cam da tro san ve file mix dich tu luc nap (file
        # chua co luc do): doi_ban se khoi dong lai de phat file vua co.
        if (mix_da_chuan_bi is not None and tron_dang_chay is None
                and trang_thai in (TT_ENDED, TT_STOPPED, TT_NONE, TT_ERRORED)):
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
    return ("1 NGUON DUY NHAT: Video Cam chay file video DA GHEP TIENG "
            "(video-cam-mix-NNN.mp4 trong thu muc da-mux). Het 1 vong thi tu "
            "doi sang ban tron tiep theo roi phat lai tu 0:00 - hinh va "
            "tieng trong cung 1 file nen khong lech nhau.\n"
            "TRON JUST-IN-TIME (07/12/2026): trong luc phat vong N, script "
            "tu tron 1 ban audio moi (60 giay/doan, cung 1 nhom cao do, "
            "pattern chua tung dung) roi mux voi video de phat vong N+1. "
            "File nguon trong da-doi DUOC DUNG LAI qua cac ban tron (pool "
            "co dinh); chi pattern la khong bao gio lap (ghi hash vao "
            "tron-mux-state.json). File audio tron xoa ngay sau khi mux; "
            "file video da phat xoa ngay sau khi doi vong.\n"
            "File worker CHI LAM MAU, khong bao gio phat thang. Vong dau "
            "tien la ban tron #1: script chuan bi ngay khi nap, Video Cam "
            "den toi khi ban tron xong roi tu tro vao do — mo OBS truoc "
            "vai phut de ban tron #1 san sang.\n"
            "v1.3.15 (09/12/2026): media_ended chi dat co, doi ban tren "
            "timer luong chinh — sua crash OBS c0000005 o audio thread "
            "khi het vong video.\n"
            "NHO: go script cu ra, XOA/AN nguon Audio Giong, TAT Loop o "
            "Video Cam, TRA VE 0 Render Delay tren Video Cam.")

def script_properties():
    props = obs.obs_properties_create()
    obs.obs_properties_add_text(props, "ten_nguon_video", "Ten nguon VIDEO (video da ghep tieng)", obs.OBS_TEXT_DEFAULT)
    obs.obs_properties_add_path(props, "thu_muc_mux", "Thu muc file mux (da-mux)",
                                obs.OBS_PATH_DIRECTORY, "", "")
    return props

def script_defaults(settings):
    obs.obs_data_set_default_string(settings, "ten_nguon_video", "Video Cam")
    obs.obs_data_set_default_string(settings, "thu_muc_mux", r"C:\OBS-AntiReplay\audio-doi-giong\da-mux")

def script_update(settings):
    global ten_nguon_video, thu_muc_mux, mix_da_chuan_bi
    ten_nguon_video = obs.obs_data_get_string(settings, "ten_nguon_video")
    thu_muc_mux = obs.obs_data_get_string(settings, "thu_muc_mux")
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

def script_load(settings):
    global da_noi_tin_hieu
    if settings is not None:
        script_update(settings)
    video = lay_nguon(ten_nguon_video)
    if video is not None:
        handler = obs.obs_source_get_signal_handler(video)
        obs.signal_handler_connect(handler, "media_ended", on_media_ended)
        da_noi_tin_hieu = True
        obs.obs_source_release(video)
        ghi_log("Da noi tin hieu media_ended cua nguon video.")
    else:
        ghi_log("Chua thay nguon video luc nap script, se noi tin hieu lai sau.")
    obs.timer_add(kiem_tra_dinh_ky, 2000)
    # Thu chuan bi vong dau ngay (neu nguon da co) — timer se thu lai
    # neu luc nay nguon chua duoc tao xong.
    _chuan_bi_vong_dau_khi_nap()
    ghi_log("Script doi-video-mux (tron just-in-time) da chay. Nho TAT Loop o Video Cam.")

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
    ghi_log("Script doi-video-mux (tron just-in-time) da dung.")
