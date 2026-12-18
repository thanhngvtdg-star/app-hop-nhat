#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Launcher app hop nhat v1.7.1 — cai thu vien vao Python nhung
roi mo cua so app desktop Flet (app/app-desktop.py).

Cach hoat dong (giong mo-app.bat, ban thu muc van dung .bat duoc):
1. Uu tien Python nhung 3.11 trong thu muc python-nhung/ canh exe
   (ban exe tu GitHub Actions kem san, may khong can cai Python
   truoc); khong co python-nhung moi tim Python he thong
   (python / py -3). Exe khong kem torch/model/thu vien nang:
   thu vien cai vao Python da chon luc chay lan dau nhu panel cu.
2. Cai thu vien: faster-whisper, omnivoice, DSP (pyworld,
   praat-parselmouth), goi nho OpenVoice, triton-windows.
3. Kiem tra GPU: chua nhan thi cai PyTorch CUDA cu128 (~2,5GB, 1 lan).
4. Chay app/giao-dien.py bang Python do -> server 127.0.0.1:8765,
   trinh duyet tu mo. Giu cua so console mo trong luc dung.

Di dong may moi (v1.5.3): ban exe kem san thu muc ffmpeg/ (ffmpeg.exe
+ ffprobe.exe) canh exe — launcher dua thu muc do len dau PATH cho
server + worker, may moi khong can cai ffmpeg. Luc khoi dong launcher
kiem tra: thu muc app ghi duoc khong, driver NVIDIA (nvidia-smi) co
khong (khong co GPU/driver thi bao ro app van chay CPU cham hon,
khong sap), cong 8765 co ban khong. Loi ghi thu muc "test bug".

Loi ghi vao thu muc "test bug" canh exe (hoac canh file .py nay).
Co --kiem-tra: in thu muc goc + cac buoc se lam roi thoat, khong cai
dat, khong mo server (de test dong goi).
"""
import os
import shutil
import socket
import subprocess
import sys
for _luong in (sys.stdout, sys.stderr):
    try:
        _luong.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
import traceback
from datetime import datetime

os.environ.setdefault("TORCH_COMPILE_DISABLE", "1")
os.environ.setdefault("USE_HUB_KERNELS", "NO")

CONG = os.environ.get("APP_HOP_NHAT_CONG", "8765")
GOI_THU_VIEN = [
    ["faster-whisper", "soundfile", "numpy", "omnivoice"],
    # Giao dien desktop Flet (v1.6.0): cung ban voi panel Thanh.ngvt cu.
    ["flet==1.1.2"],
    ["setuptools<81", "pyworld", "praat-parselmouth"],
    ["librosa", "eng_to_ipa", "inflect", "unidecode", "pypinyin",
     "cn2an", "jieba"],
    ["triton-windows"],
]


def thu_muc_goc():
    """Goc app: canh exe khi dong goi PyInstaller, canh file .py khi
    chay truc tiep. Du lieu (du-lieu/, test bug/) nam o goc nay."""
    if getattr(sys, "frozen", False):
        return os.path.dirname(os.path.abspath(sys.executable))
    return os.path.dirname(os.path.abspath(__file__))


GOC = thu_muc_goc()
THU_MUC_TEST_BUG = os.path.join(GOC, "test bug")


def ghi_loi_test_bug(viec, loi):
    try:
        os.makedirs(THU_MUC_TEST_BUG, exist_ok=True)
        moc = datetime.now().strftime("%Y%m%d-%H%M%S")
        duong = os.path.join(THU_MUC_TEST_BUG, f"loi-{moc}.txt")
        dem = 1
        while os.path.exists(duong):
            dem += 1
            duong = os.path.join(THU_MUC_TEST_BUG, f"loi-{moc}-{dem}.txt")
        with open(duong, "w", encoding="utf-8") as f:
            f.write(f"Thoi gian: {datetime.now().isoformat()}\n")
            f.write(f"Viec dang lam: {viec}\n")
            f.write(f"Thu muc goc app: {GOC}\n")
            f.write(f"Dong goi exe: {bool(getattr(sys, 'frozen', False))}\n")
            f.write(f"Loi: {loi}\n\n")
            f.write(traceback.format_exc())
        print(f"Da ghi chi tiet loi vao thu muc 'test bug': {duong}")
        return duong
    except Exception:
        return None


def python_nhung():
    """Python nhung kem ban exe: python-nhung/python.exe canh goc app.
    Tra ve duong dan neu co, khong thi None."""
    duong = os.path.join(GOC, "python-nhung", "python.exe")
    return duong if os.path.isfile(duong) else None


def thu_muc_ffmpeg_kem():
    """Thu muc ffmpeg/ kem ban exe (ffmpeg.exe + ffprobe.exe) canh
    goc app. Tra ve duong dan neu co ffmpeg.exe, khong thi None."""
    duong = os.path.join(GOC, "ffmpeg")
    if os.path.isfile(os.path.join(duong, "ffmpeg.exe")) and \
            os.path.isfile(os.path.join(duong, "ffprobe.exe")):
        return duong
    return None


def chuan_bi_path_ffmpeg():
    """Dua ffmpeg/ kem app len dau PATH de server + worker + script
    con deu nhan ffmpeg/ffprobe kem theo, khong phu thuoc ffmpeg he
    thong (may moi thuong khong co). Tra ve mo ta nguon ffmpeg."""
    kem = thu_muc_ffmpeg_kem()
    thieu_ffprobe = os.path.isfile(
        os.path.join(GOC, "ffmpeg", "ffmpeg.exe")) and not os.path.isfile(
        os.path.join(GOC, "ffmpeg", "ffprobe.exe"))
    if thieu_ffprobe:
        print("CANH BAO: thu muc ffmpeg/ kem app thieu ffprobe.exe - "
              "giai nen lai tron goi exe.")
    if kem:
        path_cu = os.environ.get("PATH", "")
        if kem not in path_cu.split(os.pathsep):
            os.environ["PATH"] = kem + os.pathsep + path_cu
        return f"ffmpeg KEM app ({kem})"
    he_thong = shutil.which("ffmpeg")
    if he_thong:
        return f"ffmpeg HE THONG ({he_thong})"
    return ("KHONG co ffmpeg (khong co thu muc ffmpeg/ kem app lan "
            "ffmpeg tren PATH) — cac khau tach/ghep tieng se loi; "
            "giai nen lai tron goi exe hoac cai ffmpeg vao PATH")


def kiem_tra_ghi_duoc():
    """Thu ghi file tam o goc app. Khong ghi duoc (vd de app trong
    Program Files, thu muc bi khoa) thi nem loi huong dan chuyen app
    sang cho ghi duoc — du-lieu/ + test bug/ nam trong thu muc app
    nen app bat buoc ghi duoc vao chinh thu muc cua no."""
    tam = os.path.join(GOC, ".kiem-tra-ghi.tmp")
    try:
        with open(tam, "w", encoding="utf-8") as f:
            f.write("kiem tra ghi duoc")
        os.remove(tam)
    except OSError as e:
        raise RuntimeError(
            f"Thu muc app khong ghi duoc ({GOC}: {e}). App can ghi "
            "du-lieu/ va 'test bug/' ngay trong thu muc cua no — "
            "chuyen ca thu muc app ra cho ghi duoc (vd D:\\app-hop-nhat "
            "hoac Desktop), dung de trong Program Files, roi chay lai.") from e


def kiem_tra_driver_nvidia():
    """Doc driver NVIDIA qua nvidia-smi. Tra ve mo ta (ten card +
    driver) hoac None neu may khong co card/driver NVIDIA — app van
    chay duoc bang CPU, chi cham hon, khong sap."""
    smi = shutil.which("nvidia-smi")
    if not smi:
        return None
    try:
        ket = subprocess.run(
            [smi, "--query-gpu=name,driver_version",
             "--format=csv,noheader"],
            capture_output=True, text=True, timeout=30)
        dong = (ket.stdout or "").strip().splitlines()
        if ket.returncode == 0 and dong and dong[0].strip():
            return dong[0].strip()
    except Exception:
        pass
    return None


def kiem_tra_cong():
    """True neu cong giao dien dang trong, False neu dang ban/khong
    hop le (app cu con chay o cua so khac)."""
    try:
        cong = int(CONG)
        if not 1 <= cong <= 65535:
            raise ValueError(cong)
    except (TypeError, ValueError):
        print(f"CANH BAO: APP_HOP_NHAT_CONG={CONG!r} khong hop le "
              "(1-65535) - giao dien web se dung cong 8765.")
        return False
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        try:
            s.bind(("127.0.0.1", cong))
            return True
        except OSError:
            return False


def kiem_tra_o_trong():
    """O trong o chua app (GB). Lan dau cai thu vien + PyTorch CUDA +
    model can vai GB; o gan day thi bao ro truoc thay vi pip loi giua
    chung. Tra ve so GB trong (None neu khong doc duoc)."""
    try:
        trong_gb = shutil.disk_usage(GOC).free / 1073741824.0
    except OSError:
        return None
    if trong_gb < 1.0:
        raise RuntimeError(
            f"O chua app chi con {trong_gb:.1f} GB trong - khong du cai "
            "thu vien/model lan dau. Don o hoac chuyen thu muc app sang "
            "o con trong roi chay lai.")
    if trong_gb < 8.0:
        print(f"CANH BAO: o chua app con {trong_gb:.1f} GB trong - lan "
              "dau cai thu vien + PyTorch CUDA + model can vai GB, "
              "nen don them cho trong.")
    return trong_gb


def tim_python():
    """Chon Python de cai thu vien + chay giao dien.
    Uu tien Python nhung canh exe; khong co moi tim Python he thong.
    Tra ve (list lenh, nguon) — nguon 'nhung' hoac 'he-thong' —
    hoac (None, None). Khi chay .py truc tiep ma khong co Python
    nhung thi dung chinh Python dang chay."""
    nhung = python_nhung()
    if nhung:
        try:
            ket = subprocess.run([nhung, "--version"],
                                 capture_output=True, text=True, timeout=30)
            if ket.returncode == 0 and "Python 3" in (
                    ket.stdout + ket.stderr):
                return [nhung], "nhung"
            print("CANH BAO: python-nhung/python.exe khong chay duoc - "
                  "thu Python he thong.")
        except Exception:
            print("CANH BAO: python-nhung/python.exe khong chay duoc - "
                  "thu Python he thong.")
    if not getattr(sys, "frozen", False):
        return [sys.executable], "he-thong"
    for lenh in (["python"], ["py", "-3"]):
        duong = shutil.which(lenh[0])
        if not duong:
            continue
        try:
            ket = subprocess.run(lenh + ["--version"],
                                 capture_output=True, text=True, timeout=30)
            if ket.returncode == 0 and "Python 3" in (
                    ket.stdout + ket.stderr):
                # Tranh nham chinh exe nay neu no ten python.exe
                if os.path.abspath(duong) != os.path.abspath(sys.executable):
                    return lenh, "he-thong"
        except Exception:
            continue
    return None, None


def chay(lenh, viec):
    print("+", " ".join(lenh))
    ket = subprocess.run(lenh, cwd=GOC)
    if ket.returncode == 3221225786:
        raise RuntimeError(
            f"{viec} bi ngat ngang (Ctrl+C hoac cua so terminal bi dong "
            f"luc dang tai, ma {ket.returncode}) — hay mo lai app va giu "
            "cua so den mo den khi tai xong: " + " ".join(lenh))
    if ket.returncode != 0:
        raise RuntimeError(f"{viec} loi (ma {ket.returncode}): "
                           + " ".join(lenh))
    return ket


def _don_tam_site_packages(python):
    """Xoa cac thu muc tam ~* con sot lai trong site-packages sau lan pip bi ngat."""
    sp = None
    try:
        ket = subprocess.run(
            python + ["-c", "import sysconfig; print(sysconfig.get_path('purelib'))"],
            capture_output=True, text=True, timeout=15)
        if ket.returncode == 0 and (ket.stdout or "").strip():
            sp = ket.stdout.strip().splitlines()[-1].strip()
    except Exception:
        sp = None
    if not sp and python and os.path.isfile(python[0]):
        sp = os.path.join(os.path.dirname(os.path.abspath(python[0])),
                          "Lib", "site-packages")
    if not sp or not os.path.isdir(sp):
        return 0
    da_xoa = 0
    try:
        for entry in os.scandir(sp):
            if entry.name.startswith("~"):
                try:
                    if entry.is_dir(follow_symlinks=False):
                        shutil.rmtree(entry.path, ignore_errors=True)
                    else:
                        os.remove(entry.path)
                    da_xoa += 1
                except OSError:
                    pass
    except OSError:
        pass
    if da_xoa:
        print(f"Da don {da_xoa} thu muc/file tam (~*) con sot lai trong site-packages.")
    return da_xoa


def _da_cai_du_thu_vien(python):
    """Kiem tra nhanh cac goi trong GOI_THU_VIEN da co san chua (tranh goi
    pip install qua mang moi lan mo app)."""
    kiem_tra = (
        "import importlib.metadata as m, sys, setuptools; "
        "setuptools_ver = getattr(setuptools, '__version__', m.version('setuptools')); "
        "pkgs=['faster-whisper','soundfile','numpy','omnivoice','flet',"
        "'pyworld','praat-parselmouth','librosa','eng-to-ipa','inflect',"
        "'unidecode','pypinyin','cn2an','jieba','triton-windows',"
        "'setuptools']\n"
        "def _co(p):\n"
        "    try:\n"
        "        return bool(m.version(p))\n"
        "    except Exception:\n"
        "        return False\n"
        "missing=[p for p in pkgs if not _co(p)]; "
        "assert not missing, missing; "
        "assert m.version('flet')=='1.1.2'; "
        "assert int(setuptools_ver.split('.')[0])<81"
    )
    try:
        ket = subprocess.run(
            python + ["-c", kiem_tra],
            capture_output=True, text=True, timeout=30)
        return ket.returncode == 0
    except Exception:
        return False


def cai_thu_vien(python, ep_cai=False):
    if not ep_cai and _da_cai_du_thu_vien(python):
        print("Thu vien da cai du — bo qua pip install (khoi dong nhanh).")
        return
    print("Cai dat thu vien (lan dau se lau, can mang — vui long giu cua so nay mo)...")
    _don_tam_site_packages(python)
    chay(python + ["-m", "pip", "install", "--quiet",
                   "--no-warn-script-location", "--upgrade", "pip"],
         "nang cap pip")
    for goi in GOI_THU_VIEN:
        chay(python + ["-m", "pip", "install", "--prefer-binary",
                       "--no-warn-script-location"] + goi,
             "cai thu vien " + " ".join(goi))
    print("Goi nho OpenVoice da san (repo + checkpoint chi tai khi "
          "bam nut Cai OpenVoice trong app).")


def _compute_cap_nvidia():
    """Doc compute capability tu nvidia-smi (vd (6, 1) cho GTX 1060,
    (7, 5) cho GTX 1660/RTX 2060). Tra ve tuple (major, minor) hoac None."""
    smi = shutil.which("nvidia-smi")
    if not smi:
        return None
    try:
        ket = subprocess.run(
            [smi, "--query-gpu=compute_cap", "--format=csv,noheader"],
            capture_output=True, text=True, timeout=15)
        dong = (ket.stdout or "").strip().splitlines()
        if ket.returncode == 0 and dong and "." in dong[0]:
            a, b = dong[0].strip().split(".", 1)
            return int(a), int(b)
    except Exception:
        pass
    return None


def _chon_index_cuda(cap):
    """Pascal/Maxwell (< 7.0, vd GTX 1060 sm_61) can cu126; cu128 bo sm_61."""
    if cap is not None and cap < (7, 0):
        return "cu126", "https://download.pytorch.org/whl/cu126"
    return "cu128", "https://download.pytorch.org/whl/cu128"


def kiem_tra_gpu(python):
    print("Kiem tra GPU...")
    driver = kiem_tra_driver_nvidia()
    cap = _compute_cap_nvidia() if driver else None
    if driver:
        cap_txt = f" (compute {cap[0]}.{cap[1]})" if cap else ""
        print(f"Driver NVIDIA: {driver}{cap_txt}")
    else:
        print("CANH BAO: khong thay card/driver NVIDIA (nvidia-smi). "
              "App van chay duoc bang CPU nhung cham hon nhieu (chep "
              "loi + doc giong lau). Co card NVIDIA thi cai driver "
              "moi nhat tu nvidia.com roi chay lai de dung GPU.")
    probe = (
        "import torch, sys; "
        "assert torch.cuda.is_available(); "
        "x = torch.ones((2, 2), device='cuda'); "
        "assert (x @ x).sum().item() == 8.0; "
        "sys.exit(0)"
    )
    ket = subprocess.run(python + ["-c", probe], capture_output=True)
    if ket.returncode != 0 and driver:
        nhan_cuda, index_url = _chon_index_cuda(cap)
        print(f"PyTorch CUDA chua chay duoc kernel tren GPU — dang cai ban "
              f"{nhan_cuda} (~2,5GB, chi 1 lan)...")
        _don_tam_site_packages(python)
        chay(python + ["-m", "pip", "install", "--force-reinstall",
                       "--prefer-binary", "--no-warn-script-location",
                       "torch", "torchaudio", "--index-url", index_url],
             f"cai PyTorch CUDA ({nhan_cuda})")
    subprocess.run(python + ["-c",
                             "import torch; print('GPU:', "
                             "torch.cuda.get_device_name(0) "
                             "if torch.cuda.is_available() "
                             "else 'chua nhan GPU - chay CPU cham hon')"])


def main():
    if "--kiem-tra" in sys.argv:
        print(f"Thu muc goc app: {GOC}")
        print(f"Dong goi exe (frozen): {bool(getattr(sys, 'frozen', False))}")
        print(f"Thu muc test bug: {THU_MUC_TEST_BUG}")
        nhung = python_nhung()
        print(f"Python nhung (python-nhung/python.exe): "
              f"{nhung if nhung else 'khong co'}")
        lenh, nguon = tim_python()
        print(f"Python se dung: {lenh if lenh else 'KHONG CO'} "
              f"({'Python NHUNG kem exe' if nguon == 'nhung' else 'Python HE THONG' if lenh else 'thieu python-nhung lan Python he thong'})")
        try:
            trong = kiem_tra_o_trong()
            print("O trong o chua app: "
                  + (f"{trong:.1f} GB" if trong is not None else "?"))
        except RuntimeError as e:
            print(f"O trong o chua app: KHONG DU - {e}")
        print(f"ffmpeg se dung: {chuan_bi_path_ffmpeg()}")
        driver = kiem_tra_driver_nvidia()
        print("Driver NVIDIA: "
              + (driver if driver else
                 "khong thay (nvidia-smi) - app chay CPU cham hon"))
        try:
            kiem_tra_ghi_duoc()
            print("Thu muc app ghi duoc: co")
        except RuntimeError as e:
            print(f"Thu muc app ghi duoc: KHONG - {e}")
        print(f"Cong {CONG}: "
              + ("dang trong" if kiem_tra_cong()
                 else "DANG BAN (app cu con chay?)"))
        print("Cac buoc khi chay that: cai thu vien (gom Flet) -> "
              "kiem tra GPU (chua nhan thi cai PyTorch CUDA cu128) -> "
              "mo cua so app desktop app/app-desktop.py (co --web thi "
              f"mo ban web cu http://127.0.0.1:{CONG})")
        return 0

    print("=== App hop nhat - chong phat lap + doi giong ===")
    print(f"Thu muc goc: {GOC}")
    try:
        python, nguon = tim_python()
        if not python:
            raise RuntimeError(
                "Khong tim thay Python nhung (python-nhung/python.exe "
                "canh exe) lan Python he thong. Giai nen lai tron goi "
                "exe (dung de thieu thu muc python-nhung), hoac cai "
                "Python 3.10-3.12 tu python.org va nho tick o "
                "'Add python.exe to PATH' khi cai, roi chay lai.")
        kiem_tra_ghi_duoc()
        kiem_tra_o_trong()
        print(f"ffmpeg se dung: {chuan_bi_path_ffmpeg()}")
        dung_web = "--web" in sys.argv
        if dung_web and not kiem_tra_cong():
            print(f"CANH BAO: cong {CONG} dang ban — co the app dang "
                  "chay o cua so khac. Dong cua so app cu roi chay "
                  f"lai, hoac mo thang http://127.0.0.1:{CONG} tren "
                  "trinh duyet.")
            ghi_loi_test_bug(
                "kiem tra may moi luc khoi dong",
                RuntimeError(f"Cong {CONG} dang ban khi khoi dong"))
        print("Python se dung: "
              + ("Python NHUNG kem exe" if nguon == "nhung"
                 else "Python HE THONG")
              + f" ({' '.join(python)})")
        subprocess.run(python + ["--version"])
        if "--khong-cai" in sys.argv and "--ep-cai" in sys.argv:
            print("CANH BAO: --khong-cai va --ep-cai mau thuan - "
                  "uu tien --khong-cai (khong cai gi).")
        if "--khong-cai" not in sys.argv:
            cai_thu_vien(python, ep_cai="--ep-cai" in sys.argv)
            kiem_tra_gpu(python)
        # v1.6.0: mo cua so app desktop Flet mac dinh; co --web mo
        # ban web cu (du phong). Du lieu dung chung du-lieu/.
        ten_giao_dien = "giao-dien.py" if dung_web else "app-desktop.py"
        giao_dien = os.path.join(GOC, "app", ten_giao_dien)
        if not os.path.isfile(giao_dien):
            raise RuntimeError(f"Khong thay {giao_dien} - giai nen "
                               "thieu thu muc app/ canh exe?")
        if dung_web:
            print(f"\nMo giao dien web tai http://127.0.0.1:{CONG} "
                  "(trinh duyet se tu mo)")
        else:
            print("\nDang mo cua so app desktop...")
        print("Giu cua so nay mo trong luc dung. Dong cua so app = "
              "tat giao dien.")
        print("Du lieu nam trong thu muc du-lieu\\ canh exe.")
        print('Loi tu dong ghi vao thu muc "test bug" - bao loi thi '
              "dong goi test bug o cuoi giao dien gui Muse.\n")
        moi_truong = dict(os.environ)
        moi_truong["APP_HOP_NHAT_DESKTOP_SAN_SANG"] = "1"
        ket = subprocess.run(python + [giao_dien], cwd=GOC,
                             env=moi_truong)
        return ket.returncode
    except KeyboardInterrupt:
        print("Da dung.")
        return 0
    except Exception as e:
        print(f"\nLOI: {e}")
        ghi_loi_test_bug("khoi dong app (mo-app)", e)
        if getattr(sys, "frozen", False):
            try:
                input("Nhan Enter de dong...")
            except EOFError:
                pass
        return 1


if __name__ == "__main__":
    sys.exit(main())
