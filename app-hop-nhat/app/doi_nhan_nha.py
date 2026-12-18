# -*- coding: utf-8 -*-
"""
doi_nhan_nha.py — BAN THU v4.4: doi nhan nha / van tay am thanh, giu nguyen thoi luong.

Dung sau buoc doi giong (Seed-VC / RVC / OpenVoice) de them 1 lop thay doi
o phan nhan nha / ngu dieu, van dung chinh audio goc lam dau vao.

Mac dinh tao 30 ban khac nhau cho 1 video (toi thieu theo yeu cau 10/12/2026),
moi ban la 1 to hop tham so khac nhau. Nhan ca file video (tu tach audio).
Tu v4.1, gain khong nam trong luoi (gain khong lam doi van tay — do that
ngay 10/12/2026: cac cap chi khac gain co van tay giong nhau 100%).
Tu v4.2, luoi dung buoc nua semitone (0.5) va buoc range 0.10, moi ban co
(semitone, range) rieng nen ca 30 ban deu co van tay khac nhau (do that tren
file that cua Dat: v4 chi co 15 van tay rieng trong 30 ban).
Tu v4.3, cac cua so bo qua lien nhau duoc gop thanh 1 vung truoc khi ghep
audio goc (tranh glitch moi 0.5s o moi noi cua so trong doan hieu ung).
Tu v4.4, luoi praat noi rong thanh 9x9 = 81 to hop (range them buoc 0.05:
0.80..1.20) de dung cho ban hybrid OpenVoice+DSP (11/12/2026) — luoi rong
81 ban da do that tren file that cua Dat ngay 10/12: 110/111 van tay rieng
o Jaccard 0.5. Mac dinh van la 30 ban; lay du 81 bang --lam-nhieu-ban 81.

HAI ENGINE (chon bang --engine):
  praat (mac dinh) — Parselmouth/Praat PSOLA: sua truc tiep song goc, KHONG
    qua vocoder nen khong bi tho (breathy) va khong lam re doan hieu ung/nhac.
    Doi duoc: cao do (semitone), do lech f0 (range), gain. KHONG doi formant.
  world — pyWORLD vocoder: doi duoc them formant, nhung am tong hop lai co
    the hoi tho; da giam bot bang cach ha aperiodicity x0.7.

CA HAI ENGINE DEU:
  - Giu nguyen thoi luong tuyet doi (so mau ra = dung so mau vao) nen van
    khop moi voi video goc.
  - Bo qua (giu nguyen 100% audio goc) cac doan khong phai tieng noi
    (hieu ung, nhac, khoang lang): nhan biet bang ti le frame co tieng < 30%.
  - Cat file dai o khoang lang (doan toi da 120 giay) de tranh tran RAM.
  - Phan tich 1 lan roi dung lai cho ca 30 ban; chay song song nhieu nhan CPU.

GIOI HAN AN TOAN CHO TIENG VIET (theo nghien cuu 10/12/2026):
  - Transpose toi da +-2 semitone.
  - Khong lam phang f0, khong ve lai duong cong ngau nhien theo tung tu.
  - Formant warp (chi engine world) nhe: +-3..8%.

Cai dat (Windows):
  pip install "setuptools<81" pyworld soundfile numpy praat-parselmouth
  (can setuptools<81 vi pyworld dung pkg_resources; ban setuptools moi da bo no)
  Can them ffmpeg tren may neu muon dua file video vao (panel OpenVoice
  da co nut "Cai ffmpeg" bang winget).

Cach dung:
  python doi_nhan_nha.py video-goc.mp4
      -> tu tach audio ra .wav 16kHz mono roi tao 30 ban.
  python doi_nhan_nha.py giong-v01.wav
      -> tao 30 ban trong thu muc giong-v01_ban-thu/ cung cho voi file goc.
  python doi_nhan_nha.py giong-v01.wav --lam-nhieu-ban 6
      -> chi tao 6 ban (de nghe thu nhanh).
  python doi_nhan_nha.py giong-v01.wav --engine world
      -> dung engine WORLD (co doi formant).
  python doi_nhan_nha.py giong-v01.wav --semitone 1 --range 1.15
      -> chi tao 1 ban voi tham so tu chon.
  python doi_nhan_nha.py giong-v01.wav --kiem-tra
      -> them buoc do lai f0 trung binh tung ban de kiem chung.
"""

import argparse
import os
import random
import re
import shutil
import subprocess
import sys
import tempfile
import time

import numpy as np

try:
    import pyworld as pw
except ImportError:
    print("LOI: chua cai pyworld. Chay lenh nay roi chay lai script:")
    print('  pip install "setuptools<81" pyworld soundfile numpy praat-parselmouth')
    sys.exit(1)

try:
    import soundfile as sf
except ImportError:
    print("LOI: chua cai soundfile. Chay lenh nay roi chay lai script:")
    print('  pip install "setuptools<81" pyworld soundfile numpy praat-parselmouth')
    sys.exit(1)

KHUNG_HINH_MS = 5.0          # frame period cua WORLD (ms)
DOAN_TOI_DA_GIAY = 120       # doan dai nhat xu ly 1 lan (tranh tran RAM)
NGUONG_IM_DB = -45.0         # muc xem la khoang lang (dBFS)
IM_TOI_THIEU_GIAY = 0.3      # khoang lang it nhat bao nhieu giay moi cat
NGUONG_CO_TIENG = 0.30       # doan co <30% frame co tieng -> xem la hieu ung/nhac, giu nguyen
SO_BAN_MAC_DINH = 30
WORKER_MAC_DINH = 8          # so nhan CPU dung song song (toi da)
HE_SO_GIAM_THO = 0.7         # engine world: nhan aperiodicity voi he so nay de bot tho

# Ngan sach RAM cho worker (do that tren Linux 12/12/2026, audio 16kHz):
# cache Manipulation Praat ton ~28 byte/mau (300 giay -> RSS +136MB);
# WORLD sp+ap ton ~103 byte/mau (60 giay -> 92MB). Cong y + y_ra float64
# (16 byte/mau) thi 1 worker praat 30 phut da ~1,3GB, 8 worker >10GB —
# nguong cache cu "chi can <=1 gio" khong tinh so worker nen audio dai
# de tran RAM. Gio: cache tinh theo tong cac worker, va che do tu dong
# (--song-song 0) giam so worker theo do dai file de tong RAM worker
# nam trong ngan sach. Audio >1 gio khong cache Manipulation nua
# (tao lai theo doan <=120 giay cho tung ban, cham hon nhung khong sap).
BYTE_MANIP_MOI_MAU = 32
NGAN_SACH_CACHE_MANIP = 6 * 1024 ** 3
BYTE_WORKER_MOI_MAU = {"praat": 48, "world": 120}
NGAN_SACH_RAM_WORKER = 8 * 1024 ** 3
GIAY_KIEM_TRA_TOI_DA = 20    # kiem-tra chi do f0 tren doan trich dai toi da nay

# Dinh dang nhan: .wav doc truc tiep; video/audio khac tach qua ffmpeg.
VIDEO_EXT = {".mp4", ".mov", ".mkv", ".avi", ".webm", ".flv", ".m4v"}
AUDIO_EXT = {".mp3", ".m4a", ".flac", ".ogg", ".aac", ".wma"}

_SEMITONE = [-2, -1, 0, 1, 2]
_RANGE = [0.85, 1.0, 1.15]
_FORMANT = [-8, -5, -3, 0, 3, 5, 8]

# Script Praat (khong dung form; gia tri nhung san tu Python). PSOLA sua
# truc tiep song goc nen doan hieu ung/nhac khong bi vocoder lam re.
PRAAT_TEMPLATE = '''
sound = Read from file: "{duong_vao}"
selectObject: sound
manipulation = To Manipulation: 0.01, 75, 600
pitchTier = Extract pitch tier
xmin = Get start time
xmax = Get end time
n = Get number of points
ti_le = 2 ^ ({semitone} / 12)
f0_dich = {f0_mean} * ti_le
pitchTierMoi = Create PitchTier: "moi", xmin, xmax
for i from 1 to n
    selectObject: pitchTier
    t = Get time from index: i
    f = Get value at index: i
    if f > 0
        f_moi = f * ti_le
        f_moi = f0_dich + (f_moi - f0_dich) * {range_scale}
    else
        f_moi = f
    endif
    selectObject: pitchTierMoi
    Add point: t, f_moi
endfor
selectObject: manipulation
plusObject: pitchTierMoi
Replace pitch tier
selectObject: manipulation
moi = Get resynthesis (overlap-add)
Save as WAV file: "{duong_ra}"
'''


def tao_danh_sach_ban(so_ban, engine="praat"):
    """Tao so_ban to hop tham so khac nhau, co dinh (seed) de lan nao cung giong nhau.

    Moi ban tra ve (semitone, range, formant, gain).
    - Gain KHONG nam trong luoi: gain khong lam doi van tay (do that tren file
      that cua Dat ngay 10/12/2026: cac cap chi khac gain co van tay giong nhau
      100%), nen de gain co dinh 1.0.
    - Buoc nua semitone (0.5): do that cho thay 2 ban cach nhau 0.5 semitone
      chi giong nhau 0-4% van tay — du khac biet. Buoc range 0.05 (v4.4):
      luoi rong 81 ban do that tren file that cua Dat ngay 10/12/2026 cho
      110/111 van tay rieng o Jaccard 0.5 (Praat 80/81, WORLD 30/30).
    - Moi ban co (semitone, range) RIENG: engine praat 9x9 = 81 to hop, lay
      toi da 81; engine world 81 cap (semitone, range) x 7 formant, lay
      toi da 81 cap rieng. Mac dinh lay 30.
    - Luoi 9x9 bao gom ca to hop (0, 1.0) — ban "goc" chi qua PSOLA, van
      tay van khac goc (do that 10/12/2026: giong goc 21,8%, duoi nguong
      cum 50%); trong ban hybrid moi doan con duoc dich cao do/khau do
      rieng bang rubberband nen khong co doan nao giong het goc.
    - Mau xen ke theo doan da bo (v4.1): do that cho thay ban xen ke giong ban
      deu ke no toi 72% vi nua so doan trung cao do.
    """
    if engine not in ("praat", "world"):
        raise ValueError(f"Engine khong hop le: {engine!r} (chi praat/world).")
    if so_ban < 1:
        # Truoc day so_ban am lot qua kiem tra roi cat list [:-1] ra 80 ban.
        raise ValueError(f"So ban phai >= 1, ban xin {so_ban} ban.")
    st_list = [-2, -1.5, -1, -0.5, 0, 0.5, 1, 1.5, 2]
    rg_list = [0.80, 0.85, 0.90, 0.95, 1.0, 1.05, 1.10, 1.15, 1.20]
    cap_st_rg = [(st, rg) for st in st_list for rg in rg_list]
    random.Random(20261210).shuffle(cap_st_rg)
    if so_ban > len(cap_st_rg):
        raise ValueError(f"Toi da {len(cap_st_rg)} ban co (semitone, range) rieng, "
                         f"ban xin {so_ban} ban.")
    if engine == "praat":
        return [(st, rg, 0, 1.0) for (st, rg) in cap_st_rg[:so_ban]]
    fm_list = list(_FORMANT)
    random.Random(20261211).shuffle(fm_list)
    return [(st, rg, fm_list[i % len(fm_list)], 1.0)
            for i, (st, rg) in enumerate(cap_st_rg[:so_ban])]


def dbfs(x, sr):
    """RMS theo cua so 20ms, tra ve dBFS."""
    hop = max(1, int(0.02 * sr))
    n = len(x) // hop
    if n == 0:
        return np.array([])
    y = x[: n * hop].reshape(n, hop)
    rms = np.sqrt(np.mean(y ** 2, axis=1) + 1e-12)
    return 20 * np.log10(rms + 1e-12)


def tim_diem_cat(x, sr):
    """Tim cac diem cat o khoang lang; doan nao >120s thi cat them o cho em nhat.

    Tra ve list (start, end) theo mau. Dam bao phu het file, khong mat mau nao.
    """
    n = len(x)
    gioi_han = int(DOAN_TOI_DA_GIAY * sr)
    if n <= gioi_han:
        return _cat_theo_khoang_lang(x, sr, 0, n)
    doan = _cat_theo_khoang_lang(x, sr, 0, n)
    ket_qua = []
    for (a, b) in doan:
        while b - a > gioi_han:
            nua = a + (b - a) // 2
            diem = _cho_em_nhat(x, sr, a + int(0.5 * sr), nua)
            ket_qua.append((a, diem))
            a = diem
        ket_qua.append((a, b))
    return ket_qua


def _cat_theo_khoang_lang(x, sr, a, b):
    """Cat doan [a, b) tai giua cac khoang lang du dai."""
    doan = x[a:b]
    if len(doan) == 0:
        return []
    muc = dbfs(doan, sr)
    if len(muc) == 0:
        return [(a, b)]
    hop_giay = 0.02
    im = muc < NGUONG_IM_DB
    can = max(1, int(IM_TOI_THIEU_GIAY / hop_giay))
    diem_cat = []
    chay = 0
    for i, la_im in enumerate(im):
        if la_im:
            chay += 1
        else:
            if chay >= can:
                giua = i - chay // 2
                diem_cat.append(a + int(giua * hop_giay * sr))
            chay = 0
    if chay >= can:
        giua = len(im) - chay // 2
        diem_cat.append(a + int(giua * hop_giay * sr))
    diem_cat = [d for d in diem_cat if a + int(0.5 * sr) < d < b - int(0.5 * sr)]
    bien = [a] + diem_cat + [b]
    return [(bien[i], bien[i + 1]) for i in range(len(bien) - 1)]


def _cho_em_nhat(x, sr, a, b):
    """Tim diem giua cua so 0.3s em nhat trong [a, b)."""
    if b - a < int(0.3 * sr):
        return (a + b) // 2
    doan = x[a:b]
    muc = dbfs(doan, sr)
    if len(muc) == 0:
        return (a + b) // 2
    cua = max(1, int(0.3 / 0.02))
    tong = np.convolve(muc, np.ones(cua), mode="valid")
    i = int(np.argmin(tong))
    return a + int((i + cua // 2) * 0.02 * sr)


def f0_trung_binh(x, sr):
    """f0 trung binh cua cac frame co tieng (dung de kiem tra sau bien doi)."""
    f0, _ = pw.dio(x, sr, frame_period=KHUNG_HINH_MS)
    f0 = pw.stonemask(x, f0, _, sr)
    co_tieng = f0[f0 > 0]
    if len(co_tieng) == 0:
        return None
    return float(np.mean(co_tieng))


def ty_le_co_tieng(x, sr):
    """Tra ve (ti le frame co tieng, f0 trung binh) cua 1 doan.

    Doan co ti le < NGUONG_CO_TIENG duoc xem la hieu ung/nhac/khoang lang
    va se duoc giu nguyen 100% (khong bien doi) de tranh bi re.
    """
    f0, _ = pw.dio(x, sr, frame_period=KHUNG_HINH_MS)
    f0 = pw.stonemask(x, f0, _, sr)
    co_tieng = f0[f0 > 0]
    ty_le = len(co_tieng) / len(f0) if len(f0) else 0.0
    trung_binh = float(np.mean(co_tieng)) if len(co_tieng) else None
    return ty_le, trung_binh


def cua_so_bo_qua_tu_f0(f0, n_mau, sr, cua_so_giay=0.5):
    """Tim cua so khong phai tieng noi tu mang f0 da tinh san (tranh tinh lai DIO)."""
    frame_moi_cua_so = max(1, int(cua_so_giay * 1000 / KHUNG_HINH_MS))
    ket_qua = []
    for i in range(0, len(f0), frame_moi_cua_so):
        doan_f0 = f0[i:i + frame_moi_cua_so]
        if len(doan_f0) == 0:
            continue
        ty_le = np.sum(doan_f0 > 0) / len(doan_f0)
        if ty_le < NGUONG_CO_TIENG:
            a = int(i * KHUNG_HINH_MS / 1000 * sr)
            b = int(min(n_mau, (i + len(doan_f0)) * KHUNG_HINH_MS / 1000 * sr))
            if b > a:
                ket_qua.append((a, b))
    da_gop = []
    for (a, b) in ket_qua:
        if da_gop and a <= da_gop[-1][1]:
            da_gop[-1] = (da_gop[-1][0], max(da_gop[-1][1], b))
        else:
            da_gop.append((a, b))
    return da_gop


def cua_so_bo_qua(x, sr, cua_so_giay=0.5):
    """Tim cac cua so thoi gian khong phai tieng noi (hieu ung/nhac/khoang lang).

    Chia file thanh cua so 0.5 giay, doan nao co ti le frame co tieng
    < NGUONG_CO_TIENG thi tra ve (start, end) theo mau de ghep audio goc
    vao lai (khong bien doi), tranh bi re.
    """
    f0, t = pw.dio(x, sr, frame_period=KHUNG_HINH_MS)
    f0 = pw.stonemask(x, f0, t, sr)
    return cua_so_bo_qua_tu_f0(f0, len(x), sr, cua_so_giay=cua_so_giay)


def ghep_doan_goc(y_moi, y_goc, cua_so_list, sr, mo_giay=0.015):
    """Ghep audio goc vao cac cua so bo qua (da nhan gain truoc), mo dan 2 dau
    de khong co tieng click. Tra ve array moi (khong sua y_moi goc)."""
    y = y_moi.copy()
    mo = int(mo_giay * sr)
    ramp = 0.5 - 0.5 * np.cos(np.linspace(0, np.pi, mo)) if mo else None
    for (a, b) in cua_so_list:
        if b - a <= 2 * mo:
            y[a:b] = y_goc[a:b]
            continue
        # Cua so cham dau/cuoi file thi khong can mo dan o phia do
        # (khong co audio truoc/sau de click), giu goc nguyen ven toi bien.
        vao = mo if a > 0 else 0
        ra = mo if b < len(y) else 0
        if vao:
            y[a:a + vao] = y_moi[a:a + vao] * (1 - ramp) + y_goc[a:a + vao] * ramp
        y[a + vao:b - ra] = y_goc[a + vao:b - ra]
        if ra:
            y[b - ra:b] = y_goc[b - ra:b] * (1 - ramp) + y_moi[b - ra:b] * ramp
    return y


def chong_vo_tieng(y):
    """Ha xuong neu dinh vuot 0.99. Tra ve (y, co_ha).

    NaN/Inf (file float hong) phai bao loi ro: truoc day dinh=NaN lam
    phep so sanh >0.99 thanh False, ban ra chua mau full-scale ma van
    bao KHOP.
    """
    if len(y) and not np.all(np.isfinite(y)):
        raise ValueError("Audio chua mau NaN/Inf (file float hong?) — "
                         "khong tao ban tu file nay.")
    dinh = np.max(np.abs(y)) if len(y) else 0.0
    if dinh > 0.99:
        return y * (0.99 / dinh), True
    return y, False


# ---------------------------------------------------------------- WORLD engine
def phan_tich_doan(x, sr):
    """Phan tich 1 doan thanh (f0, sp, ap, t). Chi chay 1 lan cho moi doan."""
    x = np.ascontiguousarray(x, dtype=np.float64)
    f0, t = pw.dio(x, sr, frame_period=KHUNG_HINH_MS)
    f0 = pw.stonemask(x, f0, t, sr)
    sp = pw.cheaptrick(x, f0, t, sr)
    ap = pw.d4c(x, f0, t, sr)
    return (f0, sp, ap, t)


def phan_tich_file(y, sr):
    """Phan tich ca file (1 kenh) 1 lan.

    Tra ve (doan_list, f0_mean, ds_phan_tich, ds_ty_le_co_tieng).
    """
    doan_list = tim_diem_cat(y, sr)
    ds_phan_tich = []
    ds_ty_le = []
    tat_ca_f0 = []
    for (a, b) in doan_list:
        pt = phan_tich_doan(y[a:b], sr)
        ds_phan_tich.append(pt)
        f0 = pt[0]
        co_tieng = f0[f0 > 0]
        ds_ty_le.append(len(co_tieng) / len(f0) if len(f0) else 0.0)
        if len(co_tieng):
            tat_ca_f0.append(co_tieng)
    f0_mean = float(np.mean(np.concatenate(tat_ca_f0))) if tat_ca_f0 else None
    return doan_list, f0_mean, ds_phan_tich, ds_ty_le


def _warp_formant(sp, pct):
    """Dich formant len/xuong pct% bang noi suy tuyen tinh tren truc tan so."""
    r = 1.0 + pct / 100.0
    n_bin = sp.shape[1]
    idx = np.arange(n_bin, dtype=np.float64) / r
    i0 = np.clip(np.floor(idx).astype(int), 0, n_bin - 1)
    i1 = np.clip(i0 + 1, 0, n_bin - 1)
    frac = (idx - np.floor(idx))[None, :]
    ket_qua = sp[:, i0] * (1.0 - frac) + sp[:, i1] * frac
    return np.ascontiguousarray(ket_qua)


def tong_hop_tu_phan_tich(doan_list, ds_phan_tich, ds_ty_le, y_goc, sr, n_mau,
                         semitone, he_so_lech, formant_pct, f0_mean):
    """Tu ket qua phan tich (dung chung), tong hop 1 ban. Tra ve array cung do dai file.

    Doan khong phai tieng noi (ty le co tieng < nguong) duoc giu nguyen 100%.
    Aperiodicity duoc nhan HE_SO_GIAM_THO de bot tieng tho.
    """
    ket_qua = np.zeros(n_mau, dtype=np.float64)
    for (a, b), (f0, sp, ap, _t), ty_le in zip(doan_list, ds_phan_tich, ds_ty_le, strict=False):
        doan_goc = b - a
        if ty_le < NGUONG_CO_TIENG:
            ket_qua[a:b] = y_goc[a:b]
            continue
        f0_moi = f0.copy()
        ti_le = 2.0 ** (semitone / 12.0)
        if semitone != 0:
            f0_moi = np.where(f0_moi > 0, f0_moi * ti_le, 0.0)
        if he_so_lech != 1.0 and f0_mean:
            # Tam co/gian phai la f0 trung binh DA dich (f0_mean * ti_le)
            # nhu engine praat; truoc day lay tam chua dich nen range keo
            # cao do trung binh ve phia goc (do that: st +2, range 0.8 cho
            # ti le 1,098 thay vi 1,122).
            f0_dich = f0_mean * ti_le
            f0_moi = np.where(f0_moi > 0,
                              f0_dich + (f0_moi - f0_dich) * he_so_lech, 0.0)
        sp_moi = _warp_formant(sp, formant_pct) if formant_pct != 0 else sp
        ap_moi = np.ascontiguousarray(ap * HE_SO_GIAM_THO)
        y_doan = pw.synthesize(np.ascontiguousarray(f0_moi), sp_moi, ap_moi, sr,
                               frame_period=KHUNG_HINH_MS)
        if len(y_doan) > doan_goc:
            y_doan = y_doan[:doan_goc]
        elif len(y_doan) < doan_goc:
            y_doan = np.concatenate([y_doan, np.zeros(doan_goc - len(y_doan))])
        ket_qua[a:b] = y_doan
    return ket_qua


# ---------------------------------------------------------------- Praat engine
def praat_bien_doi_doan(duong_vao, duong_ra, semitone, range_scale, f0_mean,
                       thu_muc_tam):
    """Bien doi 1 doan bang Praat PSOLA. Tra ve True neu xong, False neu loi.

    Loi thi nguoi goi se giu nguyen doan goc (khong bao gio ra ban hong).
    """
    try:
        import parselmouth
    except ImportError:
        print("LOI: chua cai praat-parselmouth. Chay lenh nay roi chay lai:")
        print('  pip install "setuptools<81" pyworld soundfile numpy praat-parselmouth')
        raise
    def _thoat(duong):
        # Chuoi Praat boc bang dau ngoac kep; ngoac kep trong ten file
        # phai nhan doi, khong thi script hong/chen lenh.
        return duong.replace("\\", "/").replace('"', '""')
    script = PRAAT_TEMPLATE.format(
        duong_vao=_thoat(duong_vao), duong_ra=_thoat(duong_ra),
        semitone=semitone, range_scale=range_scale, f0_mean=f0_mean)
    os.makedirs(thu_muc_tam, exist_ok=True)
    # Ten script tam rieng tung lan goi: ten co dinh truoc day tranh chap
    # nhau neu nhieu worker dung chung thu muc tam.
    fd, duong_script = tempfile.mkstemp(prefix="_doi_nhan_nha_",
                                        suffix=".praat", dir=thu_muc_tam)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(script)
        parselmouth.praat.run_file(duong_script)
    except Exception as e:
        print(f"  (canh bao: Praat loi o 1 doan, giu nguyen doan goc: {e})")
        return False
    finally:
        try:
            os.remove(duong_script)
        except OSError:
            pass
    return os.path.isfile(duong_ra)


def _tao_manipulation_praat(doan, sr):
    """Tao va cache (manipulation, pitch_tier_goc) trong RAM (khong ghi file tam)."""
    import parselmouth
    snd = parselmouth.Sound(np.ascontiguousarray(doan, dtype=np.float64),
                            sampling_frequency=sr)
    manip = parselmouth.praat.call(snd, "To Manipulation", 0.01, 75, 600)
    pt_goc = parselmouth.praat.call(manip, "Extract pitch tier")
    return manip, pt_goc


def _praat_tong_hop_tu_manip(manip, pt_goc, semitone, range_scale, f0_mean):
    """Ap dung cong thuc f0 tren PitchTier trong RAM va resynthesis PSOLA."""
    import parselmouth
    ti_le = 2.0 ** (semitone / 12.0)
    f0_dich = f0_mean * ti_le
    pt_moi = parselmouth.praat.call(pt_goc, "Copy", "moi")
    parselmouth.praat.call(
        pt_moi,
        "Formula",
        f"if self > 0 then {f0_dich} + (self * {ti_le} - {f0_dich}) * {range_scale} else self fi",
    )
    parselmouth.praat.call([manip, pt_moi], "Replace pitch tier")
    res = parselmouth.praat.call(manip, "Get resynthesis (overlap-add)")
    return np.asarray(res.values[0], dtype=np.float64)


def praat_bien_doi_file(y, sr, semitone, he_so_lech, f0_mean, thu_muc_tam=None,
                          doan_list=None, ds_ty_le=None, ds_manip=None):
    """Bien doi ca file (1 kenh) bang Praat PSOLA trong RAM.

    Tra ve (array cung do dai, so doan tieng bi loi, tong so doan tieng).
    Doan loi giu nguyen goc de khong hong ban, nhung nguoi goi phai biet:
    neu MOI doan tieng deu loi thi ban ra giong het goc — truoc day van
    bao KHOP va vao pool phat lap.
    """
    if doan_list is None:
        doan_list = tim_diem_cat(y, sr)
    ket_qua = np.zeros_like(y, dtype=np.float64)
    so_doan_loi = 0
    so_doan_tieng = 0
    for idx, (a, b) in enumerate(doan_list):
        doan = y[a:b]
        if ds_ty_le is not None:
            ty_le = ds_ty_le[idx]
        else:
            ty_le, _ = ty_le_co_tieng(doan, sr)
        if ty_le < NGUONG_CO_TIENG:
            ket_qua[a:b] = doan
            continue
        so_doan_tieng += 1
        try:
            if ds_manip is not None and ds_manip[idx] is not None:
                manip, pt_goc = ds_manip[idx]
            else:
                manip, pt_goc = _tao_manipulation_praat(doan, sr)
            y_doan = _praat_tong_hop_tu_manip(
                manip, pt_goc, semitone, he_so_lech, f0_mean)
        except Exception as e:
            print(f"  (canh bao: Praat loi o 1 doan, giu nguyen doan goc: {e})")
            so_doan_loi += 1
            ket_qua[a:b] = doan
            continue
        if len(y_doan) > len(doan):
            y_doan = y_doan[: len(doan)]
        elif len(y_doan) < len(doan):
            y_doan = np.concatenate([y_doan, np.zeros(len(doan) - len(y_doan))])
        ket_qua[a:b] = y_doan
    return ket_qua, so_doan_loi, so_doan_tieng


# ---------------------------------------------------------------- ffmpeg / fingerprint
def tim_ffmpeg():
    """Tim ffmpeg: kem app truoc (thu muc ffmpeg/ o goc app, v1.5.3 —
    may moi khong can cai), roi tren PATH, roi cac cho hay cai tren
    Windows."""
    kem = os.path.join(os.path.dirname(os.path.dirname(
        os.path.abspath(__file__))), "ffmpeg", "ffmpeg.exe")
    if os.path.isfile(kem):
        return kem
    ffmpeg = shutil.which("ffmpeg")
    if ffmpeg:
        return ffmpeg
    thu = [
        os.path.join(os.environ.get("LOCALAPPDATA", ""), "Microsoft", "WinGet",
                     "Packages", "Gyan.FFmpeg_Microsoft.Winget.Source_8wekyb3d8bbwe",
                     "ffmpeg-*-full_build", "bin", "ffmpeg.exe"),
        r"C:\ffmpeg\bin\ffmpeg.exe",
    ]
    import glob as _glob
    for mau in thu:
        ket_qua = _glob.glob(mau)
        if ket_qua:
            return ket_qua[0]
    return None


def da_chuan_16k_mono(duong):
    """True neu file .wav da la 16kHz mono (khong can chuan hoa lai)."""
    try:
        import soundfile as sf
        info = sf.info(duong)
        return info.samplerate == 16000 and info.channels == 1
    except Exception:
        return False


def tach_audio(duong_vao, duong_ra):
    """Tach audio tu video/file audio ra .wav 16kHz mono bang ffmpeg.

    16kHz mono la du cho giong noi live (Seed-VC/OpenVoice cung xuat
    o muc nay), dong thoi giup chay nhanh va it ton RAM hon 48kHz.
    Tra ve True neu tach duoc.
    """
    ffmpeg = tim_ffmpeg()
    if not ffmpeg:
        print("LOI: khong tim thay ffmpeg tren may.")
        print("  Cai bang 1 trong 2 cach:")
        print("    - Ban exe app hop nhat kem san ffmpeg/ canh exe - giai nen lai tron goi,")
        print("    - Hoac mo PowerShell chay: winget install Gyan.FFmpeg")
        print("  Roi chay lai script.")
        return False
    lenh = [ffmpeg, "-y", "-v", "error", "-i", duong_vao,
            "-map", "0:a:0", "-vn", "-ac", "1", "-ar", "16000",
            "-c:a", "pcm_s16le", duong_ra]
    try:
        kw = ({"creationflags": subprocess.CREATE_NO_WINDOW}
              if os.name == "nt" and hasattr(subprocess, "CREATE_NO_WINDOW")
              else {})
        r = subprocess.run(lenh, capture_output=True, text=True, timeout=1800,
                           **kw)
    except subprocess.TimeoutExpired:
        print("LOI: ffmpeg tach audio qua 30 phut, da dung.")
        print("  Kiem tra lai file dau vao (qua dai/hong?).")
        return False
    except OSError as e:
        print(f"LOI: khong chay duoc ffmpeg ({e}).")
        return False
    if r.returncode != 0:
        print(f"LOI: ffmpeg tach audio that bai (ma {r.returncode}).")
        if r.stderr.strip():
            print("  " + r.stderr.strip().splitlines()[-1])
        print("  Kiem tra lai: file co track audio khong, co mo duoc khong.")
        return False
    return True


def in_fingerprint(path):
    """In Chromaprint fingerprint neu co fpcalc tren may (khong bat buoc)."""
    if shutil.which("fpcalc") is None:
        return None
    try:
        kw = ({"creationflags": subprocess.CREATE_NO_WINDOW}
              if os.name == "nt" and hasattr(subprocess, "CREATE_NO_WINDOW")
              else {})
        r = subprocess.run(["fpcalc", path], capture_output=True, text=True,
                           timeout=120, **kw)
        for dong in r.stdout.splitlines():
            if dong.startswith("FINGERPRINT="):
                return dong.split("=", 1)[1].strip()
    except Exception:
        return None
    return None


# ---------------------------------------------------------------- phan tich chung / RAM / ghi file
def _doan_kiem_tra(doan_list, ds_ty_le, f0, sr, n_mau):
    """Chon doan trich de do f0 kiem-tra: cua so toi da
    GIAY_KIEM_TRA_TOI_DA giay co nhieu frame tieng nhat.
    Tra ve (a, b, f0_goc_doan) hoac None.

    Truoc day --kiem-tra chay dio+stonemask tren CA file cho tung ban
    (81 lan dio file 30 phut) — phan lon thoi gian nhan ban. Do tren
    doan trich van bat duoc loi dich cao do sai huong/khong dich.
    Chon theo mat do tieng (khong phai doan cat dai nhat) de doan trich
    khong lan nhac/hieu ung lam lech f0 trung binh.
    """
    if not len(f0) or not np.any(f0 > 0):
        return None
    cua = min(len(f0), int(GIAY_KIEM_TRA_TOI_DA * 1000 / KHUNG_HINH_MS))
    co_tieng = (f0 > 0).astype(np.int64)
    tong = np.convolve(co_tieng, np.ones(cua, dtype=np.int64), mode="valid")
    fa = int(np.argmax(tong))
    fb = fa + cua
    f0_doan = f0[fa:fb][f0[fa:fb] > 0]
    if not len(f0_doan):
        return None
    a = int(fa * KHUNG_HINH_MS / 1000 * sr)
    b = int(min(n_mau, fb * KHUNG_HINH_MS / 1000 * sr))
    if b <= a:
        return None
    return a, b, float(np.mean(f0_doan))


def phan_tich_chung(y_kenh, sr):
    """DIO+stonemask 1 lan duy nhat cho ca me (main tinh, worker dung lai).

    Truoc day moi worker tu dio ca file (8 lan) roi --kiem-tra dio lai
    tung ban. Tra ve dict nho, pickle duoc sang worker spawn tren Windows.
    """
    n_mau = len(y_kenh)
    f0, t = pw.dio(np.ascontiguousarray(y_kenh, dtype=np.float64), sr,
                   frame_period=KHUNG_HINH_MS)
    f0 = pw.stonemask(y_kenh, f0, t, sr)
    co_tieng = f0[f0 > 0]
    f0_mean = float(np.mean(co_tieng)) if len(co_tieng) else None
    doan_list = tim_diem_cat(y_kenh, sr)
    ds_ty_le = []
    for (a, b) in doan_list:
        fa = int(a * 1000 / (sr * KHUNG_HINH_MS))
        fb = max(fa + 1, int(b * 1000 / (sr * KHUNG_HINH_MS)))
        f0_seg = f0[fa:fb]
        ds_ty_le.append(float(np.sum(f0_seg > 0) / len(f0_seg))
                        if len(f0_seg) else 0.0)
    return {
        "f0_mean": f0_mean,
        "doan_list": doan_list,
        "ds_ty_le": ds_ty_le,
        "ds_cua_so": cua_so_bo_qua_tu_f0(f0, n_mau, sr),
        "doan_kiem_tra": _doan_kiem_tra(doan_list, ds_ty_le, f0, sr, n_mau),
    }


def _nen_cache_manip(n_mau, sr, so_worker, so_ban_nhom):
    """Co cache Manipulation Praat trong RAM khong (xem ngan sach o dau file)."""
    if so_ban_nhom <= 1:
        return False  # dung 1 lan thi cache khong loi gi
    if n_mau > sr * 3600:
        return False  # >1 gio: tao lai theo doan cho tung ban
    return n_mau * BYTE_MANIP_MOI_MAU * max(1, so_worker) <= NGAN_SACH_CACHE_MANIP


def _so_worker_tu_dong(n_mau, engine, so_ban):
    """So worker che do tu dong: toi da WORKER_MAC_DINH, giam theo RAM file dai."""
    so_worker = min(os.cpu_count() or 1, WORKER_MAC_DINH, so_ban)
    byte_moi_worker = max(1, n_mau) * BYTE_WORKER_MOI_MAU.get(engine, 48)
    theo_ram = max(1, NGAN_SACH_RAM_WORKER // byte_moi_worker)
    return max(1, min(so_worker, theo_ram))


def _ghi_wav_atomic(duong_ra, y_ra, sr, n_mau):
    """Ghi WAV qua file tam cung thu muc roi os.replace.

    Ban dang ghi do (mat dien/dung giua chung) khong bao gio nam trong
    pool duoi ten ban that; ban cu chi bi thay khi ban moi da ghi xong
    va kiem tra khop so mau. Ten tam khong khop mau pool *_ban<N>.wav.
    """
    thu_muc = os.path.dirname(os.path.abspath(duong_ra))
    fd, duong_tam = tempfile.mkstemp(
        prefix="." + os.path.basename(duong_ra) + ".",
        suffix=".tam", dir=thu_muc)
    os.close(fd)
    try:
        sf.write(duong_tam, y_ra, sr, subtype="PCM_16", format="WAV")
        info = sf.info(duong_tam)
        if info.frames != n_mau or info.samplerate != sr:
            raise RuntimeError(
                f"lech so mau: ra {info.frames} mau/{info.samplerate}Hz, "
                f"can {n_mau} mau/{sr}Hz")
        os.replace(duong_tam, duong_ra)
    except BaseException:
        try:
            os.remove(duong_tam)
        except OSError:
            pass
        raise


def _don_ban_cu_thua(outdir, ten_goc, so_ban_hop_le):
    """Xoa ban cu cung ten goc nhung so ban khong nam trong me nay.

    Chay 81 ban roi chay lai 30 ban cung thu muc truoc day de lai 51 ban
    cu trong pool (giong/pool lan lon, OBS van phat). Chi dung file dung
    mau <ten_goc>_ban<N>.wav voi N ngoai me nay; file khac giu nguyen.
    Tra ve so file da xoa.
    """
    mau = re.compile(r"^" + re.escape(ten_goc) + r"_ban(\d+)\.wav$")
    da_xoa = 0
    try:
        ten_files = os.listdir(outdir)
    except OSError:
        return 0
    for ten in ten_files:
        m = mau.match(ten)
        if m and int(m.group(1)) not in so_ban_hop_le:
            duong = os.path.join(outdir, ten)
            if os.path.isfile(duong):
                try:
                    os.remove(duong)
                    da_xoa += 1
                except OSError as e:
                    print(f"  (canh bao: khong xoa duoc ban cu thua {ten}: {e})")
    return da_xoa


def _ghi_text_atomic(duong, noi_dung):
    thu_muc = os.path.dirname(os.path.abspath(duong))
    fd, duong_tam = tempfile.mkstemp(prefix=".danh-sach.", suffix=".tam",
                                     dir=thu_muc)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(noi_dung)
        os.replace(duong_tam, duong)
    except BaseException:
        try:
            os.remove(duong_tam)
        except OSError:
            pass
        raise


# ---------------------------------------------------------------- worker
def lam_nhom_ban(nhom):
    """Worker: doc file 1 lan, lam cac ban trong nhom.

    nhom = dict(input, outdir, ten_goc, engine, ds_ban, kiem_tra, fp_goc,
                so_worker, phan_tich, chi_so_nhom).
    Tra ve (chi_so_nhom, danh_sach_bao_cao, danh_sach_loi).

    Mot ban loi (ghi file that bai, Praat loi moi doan tieng...) chi
    danh dau loi ban do roi lam tiep cac ban con lai trong nhom —
    truoc day loi 1 ban lam mat cac ban sau cung nhom, main chay lai
    ca me tuan tu roi sap, khong co danh-sach-ban.txt.
    Dong loi co dang "LOI ban N: ..." (khong khop mau dem tien trinh
    "Ban N:" cua giao-dien, nen % khong bao gio dem ban hong la xong).
    """
    engine = nhom["engine"]
    y, sr = sf.read(nhom["input"], always_2d=True)
    n_mau = len(y)
    bao_cao = []
    loi = []
    phan_tich_san = nhom.get("phan_tich")  # main tinh san cho kenh 0 (mono)
    cache_manip = (engine == "praat"
                   and _nen_cache_manip(n_mau, sr, nhom.get("so_worker", 1),
                                        len(nhom["ds_ban"])))
    du_lieu_kenh = []  # moi kenh: (f0_mean, doan_list, ds_ty_le, ds_phan_tich, ds_cua_so, ds_manip)
    doan_kiem_tra = None
    for kenh in range(y.shape[1]):
        y_kenh = y[:, kenh].astype(np.float64)
        if kenh == 0 and phan_tich_san is not None:
            pt = phan_tich_san
        else:
            pt = phan_tich_chung(y_kenh, sr)
        if kenh == 0:
            doan_kiem_tra = pt.get("doan_kiem_tra")
        ds_phan_tich = []
        ds_manip = [] if cache_manip else None
        for (a, b), ty_le in zip(pt["doan_list"], pt["ds_ty_le"], strict=False):
            doan = y_kenh[a:b]
            if engine == "world":
                ds_phan_tich.append(phan_tich_doan(doan, sr))
            elif cache_manip:
                if ty_le < NGUONG_CO_TIENG or pt["f0_mean"] is None:
                    ds_manip.append(None)
                else:
                    try:
                        ds_manip.append(_tao_manipulation_praat(doan, sr))
                    except Exception:
                        ds_manip.append(None)
        du_lieu_kenh.append((pt["f0_mean"], pt["doan_list"], pt["ds_ty_le"],
                             ds_phan_tich, pt["ds_cua_so"], ds_manip))

    for (so_ban, st, rg, fm, gn) in nhom["ds_ban"]:
        bat_dau = time.time()
        ten_ra = f"{nhom['ten_goc']}_ban{so_ban}.wav"
        duong_ra = os.path.join(nhom["outdir"], ten_ra)
        try:
            y_ra = np.zeros_like(y, dtype=np.float64)
            for kenh in range(y.shape[1]):
                (f0_mean, doan_list, ds_ty_le, ds_phan_tich,
                 ds_cua_so, ds_manip) = du_lieu_kenh[kenh]
                y_kenh = y[:, kenh].astype(np.float64)
                if f0_mean is None:
                    raise RuntimeError(
                        "khong tim thay frame co tieng noi nao trong file — "
                        "ban ra se giong het goc nen khong dua vao pool")
                if engine == "praat":
                    y_bien, so_loi, so_tieng = praat_bien_doi_file(
                        y_kenh, sr, st, rg, f0_mean,
                        doan_list=doan_list, ds_ty_le=ds_ty_le,
                        ds_manip=ds_manip)
                    if so_tieng and so_loi >= so_tieng:
                        raise RuntimeError(
                            f"Praat loi o ca {so_tieng} doan tieng — ban ra "
                            "giong het goc nen khong dua vao pool")
                    if so_loi:
                        print(f"  (canh bao: ban {so_ban} co {so_loi}/"
                              f"{so_tieng} doan tieng giu nguyen goc do "
                              "Praat loi)", flush=True)
                    y_ra[:, kenh] = y_bien
                else:
                    y_ra[:, kenh] = tong_hop_tu_phan_tich(
                        doan_list, ds_phan_tich, ds_ty_le, y_kenh, sr,
                        n_mau, st, rg, fm, f0_mean)
                # Gain + ghep lai audio goc o cac cua so khong phai tieng noi.
                if gn != 1.0:
                    y_ra[:, kenh] = y_ra[:, kenh] * gn
                if ds_cua_so:
                    y_ra[:, kenh] = ghep_doan_goc(
                        y_ra[:, kenh], y_kenh * gn, ds_cua_so, sr)
            y_ra, da_ha = chong_vo_tieng(y_ra)
            if da_ha:
                print("  (luu y: dinh vuot 0.99 nen da ha xuong de khong "
                      "vo tieng)", flush=True)
            _ghi_wav_atomic(duong_ra, y_ra, sr, n_mau)
        except Exception as e:
            dong_loi = f"LOI ban {so_ban}: {e}"
            print(f"  {dong_loi}", flush=True)
            loi.append(dong_loi)
            continue
        giay = time.time() - bat_dau
        dong = (f"Ban {so_ban}: semitone {st:+g}, range x{rg:g}, "
                f"formant {fm:+g}%, gain {gn:g} "
                f"-> {ten_ra} ({giay:.1f}s) — KHOP, giu nguyen thoi luong")
        if nhom["kiem_tra"] and doan_kiem_tra is not None:
            a, b, f0_goc_doan = doan_kiem_tra
            f0_sau = f0_trung_binh(y_ra[a:b, 0], sr)
            if f0_sau:
                dong += (f" | f0 sau {f0_sau:.1f} Hz (goc doan kiem "
                         f"{f0_goc_doan:.1f} Hz, ti le "
                         f"{f0_sau / f0_goc_doan:.3f}, ly thuyet "
                         f"{2 ** (st / 12.0):.3f})")
            fp = in_fingerprint(duong_ra)
            if fp:
                giong = "GIONG NHAU" if fp == nhom["fp_goc"] else "khac goc"
                dong += f" | fingerprint {giong}"
        print(f"  {dong}", flush=True)
        bao_cao.append(dong)
    return nhom.get("chi_so_nhom", 0), bao_cao, loi



def main():
    ap = argparse.ArgumentParser(
        description="Doi nhan nha / van tay am thanh, giu nguyen thoi luong (ban thu v4.4).")
    ap.add_argument("input", help="file dau vao: .wav, video (.mp4/.mov/.mkv...), hoac audio (.mp3/.m4a/.flac)")
    ap.add_argument("--outdir", help="thu muc chua cac ban (mac dinh: <ten-file>_ban-thu)")
    ap.add_argument("--engine", choices=["praat", "world"], default="praat",
                    help="praat = PSOLA, khong tho, khong re hieu ung (mac dinh); world = vocoder, co doi formant")
    ap.add_argument("--lam-nhieu-ban", type=int, default=0,
                    help=f"so ban thu tao ra 1-81 (mac dinh {SO_BAN_MAC_DINH} neu khong truyen tham so le)")
    ap.add_argument("--song-song", type=int, default=0,
                    help=f"so nhan CPU chay song song (0 = tu dong toi da {WORKER_MAC_DINH}, "
                         "giam theo RAM voi file dai; 1 = chay tuan tu)")
    ap.add_argument("--semitone", type=float, default=None, help="dich cao do -12..12 (VD 1, -2)")
    ap.add_argument("--range", type=float, default=None,
                    help="co/gian do lech f0 0.5..2: 0.85 nhan nha nhat, 1.15 dam hon")
    ap.add_argument("--formant", type=float, default=None,
                    help="doi formant theo %% -50..50 (VD 5, -8) — chi engine world")
    ap.add_argument("--gain", type=float, default=None, help="he so am luong >0..4 (VD 0.98, chi dung khi tao 1 ban le)")
    ap.add_argument("--kiem-tra", action="store_true",
                    help="do lai f0 tren doan trich + fingerprint tung ban de kiem chung")
    args = ap.parse_args()

    # Kiem tra tham so TRUOC khi dung toi file/thu muc: truoc day
    # --lam-nhieu-ban -5 lang le chay 30 ban mac dinh, --song-song -3
    # thanh tu dong, --semitone 100/--range 0/--gain 0 van ra ban KHOP.
    truyen_tham_so_le = (args.semitone is not None or args.range is not None
                         or args.formant is not None or args.gain is not None)
    loi_tham_so = None
    if args.lam_nhieu_ban < 0:
        loi_tham_so = f"--lam-nhieu-ban phai >= 0 (0 = mac dinh), nhan {args.lam_nhieu_ban}."
    elif args.lam_nhieu_ban > 0 and truyen_tham_so_le:
        loi_tham_so = ("--lam-nhieu-ban khong dung cung --semitone/--range/"
                       "--formant/--gain (tham so le chi cho 1 ban).")
    elif args.song_song < 0:
        loi_tham_so = f"--song-song phai >= 0 (0 = tu dong), nhan {args.song_song}."
    elif args.semitone is not None and not -12 <= args.semitone <= 12:
        loi_tham_so = f"--semitone phai trong -12..12, nhan {args.semitone:g}."
    elif args.range is not None and not 0.5 <= args.range <= 2.0:
        loi_tham_so = f"--range phai trong 0.5..2, nhan {args.range:g}."
    elif args.formant is not None and not -50 <= args.formant <= 50:
        loi_tham_so = f"--formant phai trong -50..50 (%), nhan {args.formant:g}."
    elif args.gain is not None and not 0 < args.gain <= 4:
        loi_tham_so = f"--gain phai trong (0, 4], nhan {args.gain:g}."
    if loi_tham_so:
        print(f"LOI: {loi_tham_so}")
        return 1

    if not os.path.isfile(args.input):
        print(f"LOI: khong thay file: {args.input}")
        return 1
    ext = os.path.splitext(args.input)[1].lower()
    if ext not in {".wav"} | VIDEO_EXT | AUDIO_EXT:
        print(f"LOI: khong nhan dinh dang {ext}.")
        print("  Nhan: .wav, video (.mp4/.mov/.mkv/.avi/.webm), audio (.mp3/.m4a/.flac).")
        return 1
    if args.engine == "praat":
        try:
            import parselmouth  # noqa: F401
        except ImportError:
            print("LOI: chua cai praat-parselmouth (can cho engine praat).")
            print('  pip install "setuptools<81" pyworld soundfile numpy praat-parselmouth')
            return 1
    if args.formant is not None and args.formant != 0.0 and args.engine == "praat":
        print("LUU Y: engine praat khong doi formant — tham so --formant se bi bo qua.")
        print("  Muon doi formant thi chay them --engine world.")

    ten_goc = os.path.splitext(os.path.basename(args.input))[0]
    outdir = args.outdir or os.path.join(os.path.dirname(os.path.abspath(args.input)),
                                         ten_goc + "_ban-thu")
    try:
        os.makedirs(outdir, exist_ok=True)
    except OSError as e:
        print(f"LOI: khong tao duoc thu muc ra {outdir}: {e}")
        return 1
    if not os.path.isdir(outdir):
        print(f"LOI: thu muc ra khong phai thu muc: {outdir}")
        return 1

    # Moi dinh dang ke ca .wav chua chuan deu qua ffmpeg chuan hoa 16kHz mono:
    # file goc 44,1kHz stereo ma giu nguyen thi 81 ban nang ~25,7GB va ren
    # cham gap ~5,5 lan, trong khi 16kHz mono chi ~4,7GB (giong noi live
    # khong can hon). Thoi luong giu nguyen (ffmpeg -ar khong doi do dai).
    duong_audio = args.input
    nguon_video = None
    if ext != ".wav" or not da_chuan_16k_mono(args.input):
        duong_audio = os.path.join(outdir, ten_goc + "_audio-goc.wav")
        print(f"Dau vao la {ext}, dang tach audio ra .wav 16kHz mono...")
        if not tach_audio(args.input, duong_audio):
            return 1
        print(f"  -> {duong_audio}")
        nguon_video = args.input

    try:
        info = sf.info(duong_audio)
    except Exception as e:
        print(f"LOI: khong doc duoc file audio {duong_audio}: {e}")
        return 1
    sr = info.samplerate
    n_mau = info.frames
    if n_mau == 0:
        print(f"LOI: file audio rong (0 mau): {duong_audio}")
        return 1
    print(f"Dau vao: {duong_audio}")
    print(f"  sample rate {sr} Hz, {info.channels} kenh, {n_mau} mau "
          f"= {n_mau / sr:.2f} giay | engine: {args.engine}")

    # Phan tich DIO+stonemask 1 lan o main, worker dung lai ket qua.
    # File float chua NaN/Inf bi chan o day thay vi ra ban full-scale.
    try:
        y, _ = sf.read(duong_audio, always_2d=True)
    except Exception as e:
        print(f"LOI: khong doc duoc du lieu audio {duong_audio}: {e}")
        return 1
    if len(y) != n_mau:
        n_mau = len(y)
    if not np.all(np.isfinite(y)):
        print("LOI: file audio chua mau NaN/Inf (file float hong?) — "
              "khong tao ban tu file nay.")
        return 1
    phan_tich = phan_tich_chung(y[:, 0].astype(np.float64), sr)
    del y  # giai phong truoc khi spawn worker (moi worker tu doc file)
    if phan_tich["f0_mean"] is None:
        print("LOI: khong tim thay frame co tieng noi nao trong file "
              "(im lang/nhac/hieu ung toan bo?) — cac ban se giong het "
              "goc nen khong tao, tranh dua ban lap vao pool.")
        return 1

    # Quyet dinh che do: truyen tham so le -> 1 ban; khong truyen gi -> 30 ban.
    # (v4.3 fix: dung None phan biet "nguoi dung truyen" voi "khong truyen"
    #  nen --semitone 0 --range 1.0 khong bi hieu nham thanh bo 30 ban.)
    if args.lam_nhieu_ban > 0:
        try:
            ds_ban = tao_danh_sach_ban(args.lam_nhieu_ban, args.engine)
        except ValueError as e:
            print(f"LOI: {e}")
            return 1
    elif truyen_tham_so_le:
        ds_ban = [(args.semitone if args.semitone is not None else 0.0,
                   args.range if args.range is not None else 1.0,
                   args.formant if args.formant is not None else 0.0,
                   args.gain if args.gain is not None else 1.0)]
    else:
        ds_ban = tao_danh_sach_ban(SO_BAN_MAC_DINH, args.engine)
    ds_ban = [(i + 1,) + tup for i, tup in enumerate(ds_ban)]
    print(f"Se tao {len(ds_ban)} ban (tham so khac nhau, co dinh theo so ban).")

    # Don ban cu thua cung ten goc truoc khi ren (pool khong lan ban cu).
    da_don = _don_ban_cu_thua(outdir, ten_goc, {ban[0] for ban in ds_ban})
    if da_don:
        print(f"Da don {da_don} ban cu thua (so ban ngoai me nay) khoi {outdir}.")

    fp_goc = in_fingerprint(duong_audio) if args.kiem_tra else None
    if fp_goc:
        print(f"  fingerprint goc: {fp_goc[:40]}...")

    # Chia ban cho cac worker. --song-song 0: tu dong theo CPU + RAM;
    # truyen thang so > WORKER_MAC_DINH thi kep lai (truoc day 1000 voi
    # 81 ban thanh 81 worker, tran RAM).
    if args.song_song == 0:
        so_worker = _so_worker_tu_dong(n_mau, args.engine, len(ds_ban))
    else:
        so_worker = min(args.song_song, WORKER_MAC_DINH, len(ds_ban))
        if args.song_song > WORKER_MAC_DINH:
            print(f"LUU Y: --song-song {args.song_song} vuot toi da "
                  f"{WORKER_MAC_DINH}, chay voi {so_worker} nhan.")
    print(f"Chay song song tren {so_worker} nhan CPU.")
    nhom_list = [[] for _ in range(so_worker)]
    for i, ban in enumerate(ds_ban):
        nhom_list[i % so_worker].append(ban)
    goi_nhom = [{
        "input": os.path.abspath(duong_audio),
        "outdir": outdir,
        "ten_goc": ten_goc,
        "engine": args.engine,
        "ds_ban": nhom,
        "kiem_tra": args.kiem_tra,
        "fp_goc": fp_goc,
        "so_worker": so_worker,
        "phan_tich": phan_tich,
        "chi_so_nhom": idx,
    } for idx, nhom in enumerate(nhom_list) if nhom]

    bat_dau = time.time()
    danh_sach = []
    ds_loi = []
    nhom_xong = set()

    def _nhan_ket_qua(ket_qua):
        chi_so, bao_cao, loi = ket_qua
        nhom_xong.add(chi_so)
        danh_sach.extend(bao_cao)
        ds_loi.extend(loi)

    if so_worker == 1:
        for goi in goi_nhom:
            try:
                _nhan_ket_qua(lam_nhom_ban(goi))
            except Exception as e:
                ds_loi.append(f"LOI nhom ban {goi['chi_so_nhom']}: {e}")
    else:
        import multiprocessing as mp
        try:
            with mp.Pool(processes=so_worker) as pool:
                for ket_qua in pool.imap_unordered(lam_nhom_ban, goi_nhom):
                    _nhan_ket_qua(ket_qua)
        except Exception as e:
            # Chi chay lai tuan tu cac nhom CHUA xong; truoc day chay lai
            # ca me (ghi de ban da xong, tien trinh dem lai tu dau).
            con_lai = [g for g in goi_nhom
                       if g["chi_so_nhom"] not in nhom_xong]
            print(f"Chay song song loi ({e}), chay tuan tu "
                  f"{len(con_lai)} nhom con lai...")
            for goi in con_lai:
                try:
                    _nhan_ket_qua(lam_nhom_ban(goi))
                except Exception as e2:
                    ds_loi.append(
                        f"LOI nhom ban {goi['chi_so_nhom']}: {e2}")
    # Sap xep lai theo so ban de danh sach de doc.
    danh_sach.sort(key=lambda d: int(d.split(":")[0].replace("Ban ", "")))
    ds_loi.sort()

    noi_dung = ["Cac ban thu doi nhan nha (giu nguyen thoi luong)",
                f"Engine: {args.engine}"]
    if nguon_video:
        noi_dung.append(f"Nguon video: {nguon_video}")
        noi_dung.append(f"Audio tach ra: {duong_audio} (16kHz mono)")
    noi_dung.append(f"File goc: {duong_audio} ({n_mau / sr:.2f} giay, {sr} Hz)")
    noi_dung.append("")
    noi_dung.extend(danh_sach)
    if ds_loi:
        noi_dung.append("")
        noi_dung.append("CAC BAN LOI (khong vao pool):")
        noi_dung.extend(ds_loi)
    try:
        _ghi_text_atomic(os.path.join(outdir, "danh-sach-ban.txt"),
                         "\n".join(noi_dung) + "\n")
    except OSError as e:
        print(f"CANH BAO: khong ghi duoc danh-sach-ban.txt: {e}")

    tong_giay = time.time() - bat_dau
    if ds_loi:
        print(f"\nXong {len(danh_sach)}/{len(ds_ban)} ban trong "
              f"{tong_giay:.1f} giay, {len(ds_loi)} loi (xem danh-sach-ban.txt): "
              f"{outdir}")
        return 1
    print(f"\nXong {len(ds_ban)} ban trong {tong_giay:.1f} giay "
          f"(trung binh {tong_giay / len(ds_ban):.1f} giay/ban): {outdir}")
    print("Nghe thu tung ban: ban nao nghe tu nhien nhat + van giu dung loi thi dung ban do.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
