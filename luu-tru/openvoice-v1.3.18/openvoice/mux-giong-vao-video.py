# -*- coding: utf-8 -*-
"""Ghep tieng vao video truoc — chay nen trong luc live dang chay.

Moi file giong-vXX.wav trong da-doi ma chua co file mux tuong ung se
duoc ghep voi video goc (video-cam.mp4, CAM) thanh video-cam-vXX.mp4
trong thu muc da-mux, de script OBS ban mux chi viec doi file video.

Lenh ghep (da kiem chung): video copy nguyen (-c:v copy, KHONG encode
lai), chi encode tieng sang AAC 128k — 1 ban ~1-2 phut, CPU gan nhu 0.

Cach dung (tren may live, Windows):
  1. Sua 3 duong dan o muc CAU HINH ben duoi neu thu muc cua ban khac.
  2. Chay:  python mux-giong-vao-video.py
     (de cua so chay nen suot buoi live; no tu quet moi 30 giay)
     Hoac ghep 1 luot roi thoat:  python mux-giong-vao-video.py --mot-lan
  3. File mux xong nam trong da-mux. Script OBS tu xoa file mux cu sau
     khi phat xong (chi giu 2 file moi nhat, ~4GB) — script nay KHONG xoa
     gi ca, chi ghep them.

Luu y:
  * Ghep ra file .tam.mp4 roi doi ten — neu dang ghep ma mat dien /
    tat giua chung thi file .tam do se duoc ghep lai o luot quet sau,
    khong bao gio co file mux nua voi.
  * File .wav goc trong da-doi khong bi dong vao — muon ghep lai ban
    nao thi xoa file mux cua ban do trong da-mux roi de script chay.
  * ffmpeg phai co trong PATH (bo chong-phat-lap doi-giong da bat
    buoc ffmpeg tu dau). Neu ffmpeg o cho khac, sua FFMPEG ben duoi.
"""
import argparse
import os
import shutil
import subprocess
import sys
import time

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

# ------------------------------------------------------------------ CAU HINH
# Sua 3 duong dan nay neu thu muc tren may ban khac.
THU_MUC_GOC = r"C:\OBS-AntiReplay\audio-doi-giong"
VIDEO_GOC = os.path.join(THU_MUC_GOC, "video-cam.mp4")   # video cam
THU_MUC_WAV = os.path.join(THU_MUC_GOC, "da-doi")        # giong-vXX.wav
THU_MUC_MUX = os.path.join(THU_MUC_GOC, "da-mux")        # video-cam-vXX.mp4
FFMPEG = "ffmpeg"  # neu ffmpeg khong co trong PATH, ghi duong dan day du, vd: r"C:\ffmpeg\bin\ffmpeg.exe"
CHU_KY_QUET_GIAY = 30


def log(msg):
    dong = "[%s] %s" % (time.strftime("%H:%M:%S"), msg)
    print(dong, flush=True)
    try:
        with open(os.path.join(THU_MUC_GOC, "mux.log"), "a", encoding="utf-8") as f:
            f.write(dong + "\n")
    except Exception:
        pass


def la_file_giong(ten_file):
    t = ten_file.lower()
    return (t.startswith("giong-v") and t.endswith(".wav")
            and ".tam." not in t)


def quet_wav():
    try:
        return sorted(f for f in os.listdir(THU_MUC_WAV) if la_file_giong(f))
    except Exception as e:
        log("Không đọc được thư mục wav %s: %s" % (THU_MUC_WAV, e))
        return []


def ten_mux_cua(ten_wav):
    # giong-v02.wav -> video-cam-v02.mp4
    so = ten_wav[len("giong-"):-len(".wav")]
    return "video-cam-%s.mp4" % so


def mux_con_han(duong_mux, duong_wav):
    """File mux con han khong: ton tai VA moi hon (hoac bang) ca file wav
    goc VA video goc (v1.2.4 — video goc doi thi file mux cu phai ghep
    lai, khong duoc giu)."""
    try:
        if not os.path.exists(duong_mux):
            return False
        m_mux = os.path.getmtime(duong_mux)
        if not os.path.exists(duong_wav):
            return False
        if m_mux < os.path.getmtime(duong_wav):
            return False
        if os.path.exists(VIDEO_GOC) and m_mux < os.path.getmtime(VIDEO_GOC):
            return False
        return True
    except Exception:
        return False


def ghep_mot(ten_wav):
    """Ghep 1 file wav voi video goc. Tra ve True neu xong."""
    duong_wav = os.path.join(THU_MUC_WAV, ten_wav)
    ten_mux = ten_mux_cua(ten_wav)
    duong_mux = os.path.join(THU_MUC_MUX, ten_mux)
    duong_tam = duong_mux + ".tam.mp4"
    if os.path.exists(duong_mux):
        if mux_con_han(duong_mux, duong_wav):
            return True  # da co san, con han, khong ghep lai
        # File mux cu (video goc hoac wav da doi) — xoa de ghep lai.
        try:
            os.remove(duong_mux)
        except Exception:
            pass
        log("Mux %s cu (video goc hoac wav da doi) — ghep lai." % ten_mux)
    if os.path.exists(duong_tam):
        try:
            os.remove(duong_tam)
        except Exception:
            pass
    # v1.2.6 (07/12): kiem tra o trong truoc khi ghep — file mux ~ bang
    # video goc. Thieu thi bo qua ban nay, bao ro (dung nhu worker).
    try:
        o_trong = shutil.disk_usage(THU_MUC_MUX).free
        can_thieu = os.path.getsize(VIDEO_GOC) + 500 * 1024 * 1024
        if o_trong < can_thieu:
            log("Ổ đĩa chỉ còn %.1f GB, không đủ để ghép %s (cần ~%.1f GB) — "
                "dọn file mux cũ rồi chạy lại."
                % (o_trong / (1024 ** 3), ten_wav, can_thieu / (1024 ** 3)))
            return False
    except Exception:
        pass
    lenh = [FFMPEG, "-y", "-i", VIDEO_GOC, "-i", duong_wav,
            "-map", "0:v:0", "-map", "1:a:0",
            "-c:v", "copy", "-c:a", "aac", "-b:a", "128k",
            "-movflags", "+faststart", duong_tam]
    bat_dau = time.time()
    # v1.2.6 (07/12): timeout 1800 giay — truoc day khong co timeout,
    # ffmpeg treo thi ca tien trinh muxer treo theo.
    try:
        kq = subprocess.run(lenh, stdout=subprocess.DEVNULL,
                            stderr=subprocess.PIPE, text=True, errors="replace",
                            timeout=1800)
    except subprocess.TimeoutExpired:
        log("GHÉP LỖI %s: ffmpeg quá 30 phút không xong (timeout) — đã dừng." % ten_wav)
        try:
            if os.path.exists(duong_tam):
                os.remove(duong_tam)
        except Exception:
            pass
        return False
    if kq.returncode != 0:
        log("GHÉP LỖI %s: %s" % (ten_wav, (kq.stderr or "")[-300:]))
        try:
            if os.path.exists(duong_tam):
                os.remove(duong_tam)
        except Exception:
            pass
        return False
    try:
        os.replace(duong_tam, duong_mux)
    except Exception as e:
        log("Không đổi tên %s: %s" % (duong_tam, e))
        return False
    mb = os.path.getsize(duong_mux) / (1024 * 1024)
    log("Đã ghép %s -> %s (%.0f MB, %.0f giây)" % (
        ten_wav, ten_mux, mb, time.time() - bat_dau))
    return True


def quet_va_ghep():
    if not os.path.exists(VIDEO_GOC):
        log("KHÔNG THẤY video gốc: %s" % VIDEO_GOC)
        return 0
    os.makedirs(THU_MUC_MUX, exist_ok=True)
    dem = 0
    for ten_wav in quet_wav():
        if ghep_mot(ten_wav):
            dem += 1
    return dem


def main():
    ap = argparse.ArgumentParser(description="Ghép giọng vào video (mux) cho OBS bản 1 nguồn.")
    ap.add_argument("--mot-lan", action="store_true",
                    help="Ghép 1 lượt các file đang có rồi thoát (không canh chừng).")
    ap.add_argument("--ffmpeg", default=None, help="Đường dẫn ffmpeg nếu không có trong PATH.")
    args = ap.parse_args()
    global FFMPEG
    if args.ffmpeg:
        FFMPEG = args.ffmpeg
    log("Muxer bắt đầu. Video gốc: %s" % VIDEO_GOC)
    log("Thư mục wav: %s | Thư mục mux: %s" % (THU_MUC_WAV, THU_MUC_MUX))
    if args.mot_lan:
        n = quet_va_ghep()
        log("Xong 1 lượt (%d file mux sẵn sàng)." % n)
        return 0
    while True:
        try:
            quet_va_ghep()
        except Exception as e:
            log("Lỗi vòng quét: %s" % e)
        time.sleep(CHU_KY_QUET_GIAY)
    return 0


if __name__ == "__main__":
    sys.exit(main())
