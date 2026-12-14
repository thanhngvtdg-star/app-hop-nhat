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
WORKER_MAC_DINH = 4          # so nhan CPU dung song song (toi da)
HE_SO_GIAM_THO = 0.7         # engine world: nhan aperiodicity voi he so nay de bot tho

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


def cua_so_bo_qua(x, sr, cua_so_giay=0.5):
    """Tim cac cua so thoi gian khong phai tieng noi (hieu ung/nhac/khoang lang).

    Chia file thanh cua so 0.5 giay, doan nao co ti le frame co tieng
    < NGUONG_CO_TIENG thi tra ve (start, end) theo mau de ghep audio goc
    vao lai (khong bien doi), tranh bi re.
    """
    f0, _ = pw.dio(x, sr, frame_period=KHUNG_HINH_MS)
    f0 = pw.stonemask(x, f0, _, sr)
    frame_moi_cua_so = max(1, int(cua_so_giay * 1000 / KHUNG_HINH_MS))
    ket_qua = []
    for i in range(0, len(f0), frame_moi_cua_so):
        doan_f0 = f0[i:i + frame_moi_cua_so]
        if len(doan_f0) == 0:
            continue
        ty_le = np.sum(doan_f0 > 0) / len(doan_f0)
        if ty_le < NGUONG_CO_TIENG:
            a = int(i * KHUNG_HINH_MS / 1000 * sr)
            b = int(min(len(x), (i + len(doan_f0)) * KHUNG_HINH_MS / 1000 * sr))
            if b > a:
                ket_qua.append((a, b))
    # Gop cac cua so lien nhau thanh 1 vung: neu khong gop, moi moi noi 0.5s
    # deu mo dan ve audio da bien doi (o vung hieu ung thi do la rac PSOLA/
    # vocoder) roi mo dan lai, tao tieng glitch lap lai moi 0.5 giay trong
    # doan hieu ung. Sau khi gop chi mo dan o 2 dau ngoai cua ca vung.
    da_gop = []
    for (a, b) in ket_qua:
        if da_gop and a <= da_gop[-1][1]:
            da_gop[-1] = (da_gop[-1][0], max(da_gop[-1][1], b))
        else:
            da_gop.append((a, b))
    return da_gop


def ghep_doan_goc(y_moi, y_goc, cua_so_list, sr, mo_giay=0.015):
    """Ghep audio goc vao cac cua so bo qua (da nhan gain truoc), mo dan 2 dau
    de khong co tieng click. Tra ve array moi (khong sua y_moi goc)."""
    y = y_moi.copy()
    mo = int(mo_giay * sr)
    for (a, b) in cua_so_list:
        if b - a <= 2 * mo:
            y[a:b] = y_goc[a:b]
            continue
        # Mo dan vao: tu y_moi sang y_goc.
        ramp = 0.5 - 0.5 * np.cos(np.linspace(0, np.pi, mo))
        y[a:a + mo] = y_moi[a:a + mo] * (1 - ramp) + y_goc[a:a + mo] * ramp
        # Giua: hoan toan audio goc.
        y[a + mo:b - mo] = y_goc[a + mo:b - mo]
        # Mo dan ra: tu y_goc ve y_moi.
        y[b - mo:b] = y_goc[b - mo:b] * (1 - ramp) + y_moi[b - mo:b] * ramp
    return y


def chong_vo_tieng(y):
    """Ha xuong neu dinh vuot 0.99. Tra ve (y, co_ha)."""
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
    for (a, b), (f0, sp, ap, t), ty_le in zip(doan_list, ds_phan_tich, ds_ty_le):
        doan_goc = b - a
        if ty_le < NGUONG_CO_TIENG:
            ket_qua[a:b] = y_goc[a:b]
            continue
        f0_moi = f0.copy()
        if semitone != 0:
            f0_moi = np.where(f0_moi > 0, f0_moi * (2.0 ** (semitone / 12.0)), 0.0)
        if he_so_lech != 1.0 and f0_mean:
            f0_moi = np.where(f0_moi > 0, f0_mean + (f0_moi - f0_mean) * he_so_lech, 0.0)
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
    script = PRAAT_TEMPLATE.format(
        duong_vao=duong_vao.replace("\\", "/"),
        duong_ra=duong_ra.replace("\\", "/"),
        semitone=semitone, range_scale=range_scale, f0_mean=f0_mean)
    duong_script = os.path.join(thu_muc_tam, "_doi_nhan_nha.praat")
    with open(duong_script, "w", encoding="utf-8") as f:
        f.write(script)
    try:
        parselmouth.praat.run_file(duong_script)
    except Exception as e:
        print(f"  (canh bao: Praat loi o 1 doan, giu nguyen doan goc: {e})")
        return False
    return os.path.isfile(duong_ra)


def praat_bien_doi_file(y, sr, semitone, he_so_lech, f0_mean, thu_muc_tam):
    """Bien doi ca file (1 kenh) bang Praat PSOLA. Tra ve array cung do dai."""
    doan_list = tim_diem_cat(y, sr)
    ket_qua = np.zeros_like(y, dtype=np.float64)
    duong_vao = os.path.join(thu_muc_tam, "_doan_vao.wav")
    duong_ra = os.path.join(thu_muc_tam, "_doan_ra.wav")
    for (a, b) in doan_list:
        doan = y[a:b]
        ty_le, _ = ty_le_co_tieng(doan, sr)
        if ty_le < NGUONG_CO_TIENG:
            ket_qua[a:b] = doan
            continue
        sf.write(duong_vao, doan, sr, subtype="PCM_16")
        ok = praat_bien_doi_doan(duong_vao, duong_ra, semitone, he_so_lech,
                                 f0_mean, thu_muc_tam)
        if not ok:
            ket_qua[a:b] = doan
            continue
        y_doan, _ = sf.read(duong_ra, always_2d=True)
        y_doan = y_doan[:, 0].astype(np.float64)
        if len(y_doan) > len(doan):
            y_doan = y_doan[: len(doan)]
        elif len(y_doan) < len(doan):
            y_doan = np.concatenate([y_doan, np.zeros(len(doan) - len(y_doan))])
        ket_qua[a:b] = y_doan
    return ket_qua


# ---------------------------------------------------------------- ffmpeg / fingerprint
def tim_ffmpeg():
    """Tim ffmpeg: tren PATH truoc, roi thu cac cho hay cai tren Windows."""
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
        print("    - Mo panel OpenVoice, bam nut \"Cai ffmpeg\" (cai bang winget),")
        print("    - Hoac mo PowerShell chay: winget install Gyan.FFmpeg")
        print("  Roi chay lai script.")
        return False
    lenh = [ffmpeg, "-y", "-v", "error", "-i", duong_vao,
            "-map", "0:a:0", "-vn", "-ac", "1", "-ar", "16000",
            "-c:a", "pcm_s16le", duong_ra]
    r = subprocess.run(lenh, capture_output=True, text=True, timeout=1800)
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
        r = subprocess.run(["fpcalc", path], capture_output=True, text=True,
                           timeout=120)
        for dong in r.stdout.splitlines():
            if dong.startswith("FINGERPRINT="):
                return dong.split("=", 1)[1].strip()
    except Exception:
        return None
    return None


# ---------------------------------------------------------------- worker
def lam_nhom_ban(nhom):
    """Worker: doc file 1 lan, lam cac ban trong nhom.

    nhom = dict(input, outdir, ten_goc, engine, ds_ban (list (so_ban, st, rg, fm, gn)),
                kiem_tra, fp_goc).
    Tra ve list dong bao cao (str) cho tung ban.
    """
    engine = nhom["engine"]
    duong_vao = nhom["input"]
    y, sr = sf.read(duong_vao, always_2d=True)
    n_mau = len(y)
    ket_qua_bao_cao = []

    # f0 trung binh toan cuc (dung cho range scale): do truc tiep tren ca file
    # (trung binh theo frame, khong phai trung binh cua trung binh tung doan).
    f0_toan_cuc = f0_trung_binh(y[:, 0].astype(np.float64), sr)
    du_lieu_kenh = []  # moi kenh: (doan_list, ds_ty_le, ds_phan_tich, ds_cua_so_bo_qua)
    for kenh in range(y.shape[1]):
        y_kenh = y[:, kenh].astype(np.float64)
        doan_list = tim_diem_cat(y_kenh, sr)
        ds_ty_le = []
        ds_phan_tich = []
        for (a, b) in doan_list:
            doan = y_kenh[a:b]
            ty_le, _ = ty_le_co_tieng(doan, sr)
            ds_ty_le.append(ty_le)
            if engine == "world":
                ds_phan_tich.append(phan_tich_doan(doan, sr))
        # Cua so 0.5s khong phai tieng noi -> ghep audio goc vao lai sau bien doi.
        ds_cua_so = cua_so_bo_qua(y_kenh, sr)
        du_lieu_kenh.append((doan_list, ds_ty_le, ds_phan_tich, ds_cua_so))
    if f0_toan_cuc is None:
        print("  (canh bao: khong tim thay frame co tieng noi nao — "
              "cac ban se giu nguyen audio goc, chi khac gain)")

    with tempfile.TemporaryDirectory(prefix="doi-nhan-nha-") as thu_muc_tam:
        for (so_ban, st, rg, fm, gn) in nhom["ds_ban"]:
            bat_dau = time.time()
            ten_ra = f"{nhom['ten_goc']}_ban{so_ban}.wav"
            duong_ra = os.path.join(nhom["outdir"], ten_ra)
            y_ra = np.zeros_like(y, dtype=np.float64)
            f0_mean = f0_toan_cuc
            for kenh in range(y.shape[1]):
                doan_list, ds_ty_le, ds_phan_tich, ds_cua_so = du_lieu_kenh[kenh]
                y_kenh = y[:, kenh].astype(np.float64)
                if f0_mean is None:
                    y_ra[:, kenh] = y_kenh
                elif engine == "praat":
                    y_ra[:, kenh] = praat_bien_doi_file(
                        y_kenh, sr, st, rg, f0_mean, thu_muc_tam)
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
                print("  (luu y: dinh vuot 0.99 nen da ha xuong de khong vo tieng)")
            sf.write(duong_ra, y_ra, sr, subtype="PCM_16")
            # Kiem tra bat buoc: so mau ra phai dung so mau vao.
            y_kiem, sr_kiem = sf.read(duong_ra, always_2d=True)
            ok = (len(y_kiem) == n_mau and sr_kiem == sr)
            giay = time.time() - bat_dau
            dong = (f"Ban {so_ban}: semitone {st:+g}, range x{rg:g}, "
                    f"formant {fm:+g}%, gain {gn:g} "
                    f"-> {ten_ra} ({giay:.1f}s) — "
                    f"{'KHOP, giu nguyen thoi luong' if ok else 'LECH! KHONG DUNG DUOC'}")
            if not ok:
                print(f"  {dong}", flush=True)
                raise RuntimeError(dong)
            if nhom["kiem_tra"] and f0_mean is not None:
                f0_sau = f0_trung_binh(y_kiem[:, 0].astype(np.float64), sr)
                if f0_sau:
                    dong += (f" | f0 sau {f0_sau:.1f} Hz (goc {f0_mean:.1f} Hz, "
                             f"ti le {f0_sau / f0_mean:.3f}, ly thuyet "
                             f"{2 ** (st / 12.0):.3f})")
                fp = in_fingerprint(duong_ra)
                if fp:
                    giong = "GIONG NHAU" if fp == nhom["fp_goc"] else "khac goc"
                    dong += f" | fingerprint {giong}"
            print(f"  {dong}", flush=True)
            ket_qua_bao_cao.append(dong)
    return ket_qua_bao_cao


def main():
    ap = argparse.ArgumentParser(
        description="Doi nhan nha / van tay am thanh, giu nguyen thoi luong (ban thu v4.3).")
    ap.add_argument("input", help="file dau vao: .wav, video (.mp4/.mov/.mkv...), hoac audio (.mp3/.m4a/.flac)")
    ap.add_argument("--outdir", help="thu muc chua cac ban (mac dinh: <ten-file>_ban-thu)")
    ap.add_argument("--engine", choices=["praat", "world"], default="praat",
                    help="praat = PSOLA, khong tho, khong re hieu ung (mac dinh); world = vocoder, co doi formant")
    ap.add_argument("--lam-nhieu-ban", type=int, default=0,
                    help=f"so ban thu tao ra (mac dinh {SO_BAN_MAC_DINH} neu khong truyen tham so le)")
    ap.add_argument("--song-song", type=int, default=0,
                    help="so nhan CPU chay song song (0 = tu dong toi da 4; 1 = chay tuan tu)")
    ap.add_argument("--semitone", type=float, default=None, help="dich cao do (VD 1, -2)")
    ap.add_argument("--range", type=float, default=None,
                    help="co/gian do lech f0: 0.85 nhan nha nhat, 1.15 dam hon")
    ap.add_argument("--formant", type=float, default=None,
                    help="doi formant theo % (VD 5, -8) — chi engine world")
    ap.add_argument("--gain", type=float, default=None, help="he so am luong (VD 0.98, chi dung khi tao 1 ban le)")
    ap.add_argument("--kiem-tra", action="store_true",
                    help="do lai f0 trung binh + fingerprint tung ban de kiem chung")
    args = ap.parse_args()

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
    os.makedirs(outdir, exist_ok=True)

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

    y, sr = sf.read(duong_audio, always_2d=True)
    if sr < 16000:
        print(f"CANH BAO: sample rate {sr} Hz thap (<16kHz), chat luong se kem.")
    n_mau = len(y)
    print(f"Dau vao: {duong_audio}")
    print(f"  sample rate {sr} Hz, {y.shape[1]} kenh, {n_mau} mau "
          f"= {n_mau / sr:.2f} giay | engine: {args.engine}")

    # Quyet dinh che do: truyen tham so le -> 1 ban; khong truyen gi -> 30 ban.
    # (v4.3 fix: truoc day dung gia tri mac dinh de doan nen --semitone 0
    #  --range 1.0 bi hieu nham la "khong truyen gi" va chay luon bo 30 ban
    #  mac dinh — ban 1 cua bo do la (-1, 0.85) nen file st0_rg1.0 bi trung
    #  voi st-1_rg0.85. Gio dung None de phan biet "nguoi dung truyen" voi
    #  "khong truyen".)
    truyen_tham_so_le = (args.semitone is not None or args.range is not None
                         or args.formant is not None or args.gain is not None)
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

    fp_goc = in_fingerprint(duong_audio) if args.kiem_tra else None
    if fp_goc:
        print(f"  fingerprint goc: {fp_goc[:40]}...")

    # Chia ban cho cac worker. Moi worker tu doc file + phan tich 1 lan.
    if args.song_song == 1:
        so_worker = 1
    elif args.song_song > 1:
        so_worker = args.song_song
    else:
        so_worker = min(os.cpu_count() or 1, WORKER_MAC_DINH)
    so_worker = min(so_worker, len(ds_ban))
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
    } for nhom in nhom_list if nhom]

    bat_dau = time.time()
    danh_sach = []
    if so_worker == 1:
        for goi in goi_nhom:
            danh_sach.extend(lam_nhom_ban(goi))
    else:
        import multiprocessing as mp
        try:
            with mp.Pool(processes=so_worker) as pool:
                for ket_qua in pool.map(lam_nhom_ban, goi_nhom):
                    danh_sach.extend(ket_qua)
        except Exception as e:
            print(f"Chay song song loi ({e}), chuyen sang chay tuan tu...")
            for goi in goi_nhom:
                danh_sach.extend(lam_nhom_ban(goi))
    # Sap xep lai theo so ban de danh sach de doc.
    danh_sach.sort(key=lambda d: int(d.split(":")[0].replace("Ban ", "")))

    with open(os.path.join(outdir, "danh-sach-ban.txt"), "w", encoding="utf-8") as f:
        f.write("Cac ban thu doi nhan nha (giu nguyen thoi luong)\n")
        f.write(f"Engine: {args.engine}\n")
        if nguon_video:
            f.write(f"Nguon video: {nguon_video}\n")
            f.write(f"Audio tach ra: {duong_audio} (16kHz mono)\n")
        f.write(f"File goc: {duong_audio} ({n_mau / sr:.2f} giay, {sr} Hz)\n\n")
        f.write("\n".join(danh_sach) + "\n")

    tong_giay = time.time() - bat_dau
    print(f"\nXong {len(ds_ban)} ban trong {tong_giay:.1f} giay "
          f"(trung binh {tong_giay / len(ds_ban):.1f} giay/ban): {outdir}")
    print("Nghe thu tung ban: ban nao nghe tu nhien nhat + van giu dung loi thi dung ban do.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
