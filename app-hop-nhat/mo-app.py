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
import ctypes
import json
import os
import shutil
import socket
import subprocess
import sys
import urllib.request
for _luong in (sys.stdout, sys.stderr):
    try:
        if _luong is not None:
            _luong.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
import traceback
from datetime import datetime

os.environ.setdefault("TORCH_COMPILE_DISABLE", "1")
os.environ.setdefault("USE_HUB_KERNELS", "NO")

CONG = os.environ.get("APP_HOP_NHAT_CONG", "8765")
GOI_THU_VIEN = [
    ["certifi", "faster-whisper", "soundfile", "numpy", "omnivoice"],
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


def kw_khong_cua_so():
    """An cua so CMD con tren Windows khi chay tu giao dien GUI."""
    if os.name == "nt" and hasattr(subprocess, "CREATE_NO_WINDOW"):
        return {"creationflags": subprocess.CREATE_NO_WINDOW}
    return {}


def python_gui(python):
    """Uu tien pythonw.exe (subsystem GUI, khong hien CMD) canh python.exe nhung."""
    if os.name == "nt" and python:
        goc_py = python[0]
        if os.path.basename(goc_py).lower() == "python.exe":
            pyw = os.path.join(os.path.dirname(os.path.abspath(goc_py)), "pythonw.exe")
            if os.path.isfile(pyw):
                return [pyw] + list(python[1:])
    return list(python or [])


def _doc_vcpp_x64():
    """Tra ve (da_cai: bool, mo_ta: str) cho Microsoft VC++ Redistributable x64."""
    if os.name != "nt":
        return True, "Khong can VC++ tren he dieu hanh nay"
    ver = ""
    reg_ok = False
    try:
        import winreg
        for root, path in (
            (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\VisualStudio\14.0\VC\Runtimes\x64"),
            (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Microsoft\VisualStudio\14.0\VC\Runtimes\x64"),
        ):
            try:
                with winreg.OpenKey(root, path) as k:
                    inst, _ = winreg.QueryValueEx(k, "Installed")
                    if int(inst) == 1:
                        reg_ok = True
                        try:
                            ver, _ = winreg.QueryValueEx(k, "Version")
                        except OSError:
                            pass
                        break
            except OSError:
                continue
    except Exception:
        pass
    dll_ok = False
    try:
        ctypes.WinDLL("vcruntime140_1.dll")
        dll_ok = True
    except OSError:
        sys32 = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32")
        dll_ok = os.path.isfile(os.path.join(sys32, "vcruntime140_1.dll"))
    if reg_ok and dll_ok:
        return True, f"Da cai VC++ 2015-2022 x64 ({ver})" if ver else "Da cai VC++ 2015-2022 x64"
    return False, "Thieu Microsoft VC++ 2015-2022 Redistributable (x64)"


def _chuan_bi_ssl_certifi():
    """Dung CA bundle cua certifi khi Windows moi chua cap nhat chung chi.
    Bo qua duong dan tam _MEI cua PyInstaller de khong truyen sang tien trinh con."""
    for khoa in ("SSL_CERT_FILE", "REQUESTS_CA_BUNDLE", "CURL_CA_BUNDLE"):
        cu = os.environ.get(khoa, "")
        if cu and ("_MEI" in cu or not os.path.isfile(cu)):
            os.environ.pop(khoa, None)
    try:
        import certifi
        ca = certifi.where()
        if ca and os.path.isfile(ca) and not getattr(sys, "frozen", False):
            os.environ["SSL_CERT_FILE"] = ca
            os.environ["REQUESTS_CA_BUNDLE"] = ca
            return ca
        if ca and os.path.isfile(ca):
            return ca
    except Exception:
        pass
    return None


def _tai_file_ssl_an_toan(url, dich, on_dong=None, ua="AppHopNhat/1.8"):
    """Tai file HTTPS voi certifi CA, loi SSL thi fallback curl.exe."""
    import ssl
    ca = _chuan_bi_ssl_certifi()
    ctx = ssl.create_default_context(cafile=ca) if ca else None
    ten = os.path.basename(dich)
    try:
        req = urllib.request.Request(url, headers={"User-Agent": ua})
        with urllib.request.urlopen(req, timeout=180, context=ctx) as resp, open(dich, "wb") as out:
            tong = int(resp.headers.get("Content-Length") or 0)
            da_tai = 0
            moc = 0
            while True:
                buf = resp.read(262144)
                if not buf:
                    break
                out.write(buf)
                da_tai += len(buf)
                if on_dong and tong > 0 and (da_tai * 100 // tong) >= moc + 20:
                    moc = da_tai * 100 // tong
                    on_dong(f"Dang tai {ten}: {moc}% ({da_tai // 1048576}/{tong // 1048576} MB)")
    except Exception as err_ssl:
        curl = shutil.which("curl.exe") or shutil.which("curl")
        if not curl:
            raise err_ssl
        if on_dong:
            on_dong(f"Thu tai {ten} bang curl ({err_ssl})...")
        r = subprocess.run([curl, "-fL", "-o", dich, url],
                           capture_output=True, text=True, timeout=240,
                           **kw_khong_cua_so())
        if r.returncode != 0 or not os.path.isfile(dich):
            raise RuntimeError(f"Tai {ten} loi ({r.returncode}): {err_ssl}") from err_ssl


def _tim_python_day_du_cho_obs():
    """Tra ve thu muc Python day du (co Lib/os.py, khong phai python-nhung) cho OBS."""
    if os.name != "nt":
        return sys.executable
    ung_vien = []
    if not getattr(sys, "frozen", False) and os.path.basename(os.path.dirname(sys.executable)).lower() != "python-nhung":
        ung_vien.append(sys.executable)
    for ten in ("python", "python3"):
        p = shutil.which(ten)
        if p:
            ung_vien.append(p)
    for ver in ("-3.11", "-3.10", "-3.12"):
        try:
            kq = subprocess.run(
                ["py", ver, "-c", "import sys; print(sys.executable)"],
                capture_output=True, text=True, timeout=15, **kw_khong_cua_so())
            if kq.returncode == 0 and (kq.stdout or "").strip():
                ung_vien.append(kq.stdout.strip().splitlines()[-1].strip())
        except Exception:
            pass
    local_py = os.path.join(os.environ.get("LOCALAPPDATA", ""), "Programs", "Python")
    if os.path.isdir(local_py):
        try:
            for e in os.scandir(local_py):
                exe = os.path.join(e.path, "python.exe")
                if os.path.isfile(exe):
                    ung_vien.append(exe)
        except OSError:
            pass
    for p in ung_vien:
        d = os.path.dirname(os.path.abspath(p))
        if os.path.basename(d).lower() == "python-nhung":
            continue
        if os.path.isfile(os.path.join(d, "Lib", "os.py")):
            return d
    return None


def _co_obs_studio():
    if os.name != "nt":
        return False
    for goc in (os.environ.get("ProgramFiles", r"C:\Program Files"),
                os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)"),
                os.environ.get("LOCALAPPDATA", "")):
        if goc and os.path.isfile(os.path.join(goc, "obs-studio", "bin", "64bit", "obs64.exe")):
            return True
    return False


def cai_python_cho_obs(on_dong=None):
    """Cai Python 3.11.9 day du (per-user, khong can Admin) de OBS nap script."""
    if os.name != "nt":
        return True
    if _tim_python_day_du_cho_obs():
        return True
    url = "https://www.python.org/ftp/python/3.11.9/python-3.11.9-amd64.exe"
    tam = os.path.join(os.environ.get("TEMP", GOC), "python-3.11.9-amd64.exe")
    def _log(msg):
        if on_dong is not None:
            on_dong(msg)
        else:
            print(msg)

    _log("Dang tai Python 3.11.9 day du cho OBS (khong can quyen Admin)...")
    try:
        _tai_file_ssl_an_toan(url, tam, on_dong=_log)
        _log("Dang cai Python 3.11.9 (che do an /passive)...")
        ket = subprocess.run(
            [tam, "/passive", "InstallAllUsers=0", "PrependPath=1",
             "Include_test=0", "Include_doc=0", "Include_pip=0"],
            timeout=300, **kw_khong_cua_so())
        d = _tim_python_day_du_cho_obs()
        if d:
            _log(f"[OK] Da cai Python cho OBS: {d}")
            return True
        if ket.returncode != 0:
            raise RuntimeError(f"Cai Python 3.11.9 loi (ma {ket.returncode}).")
        return bool(_tim_python_day_du_cho_obs())
    finally:
        try:
            if os.path.isfile(tam):
                os.remove(tam)
        except OSError:
            pass


def cai_vcpp_x64(on_dong=None):
    """Tai va cai Microsoft VC++ Redistributable x64 khi may moi chua co."""
    if os.name != "nt":
        return True
    da_co, _ = _doc_vcpp_x64()
    if da_co:
        return True
    url = "https://aka.ms/vs/17/release/vc_redist.x64.exe"
    tam = os.path.join(os.environ.get("TEMP", GOC), "vc_redist.x64.exe")
    def _log(msg):
        if on_dong is not None:
            on_dong(msg)
        else:
            print(msg)

    _log("Dang tai Microsoft VC++ 2015-2022 Redistributable (x64)...")
    try:
        _tai_file_ssl_an_toan(url, tam, on_dong=_log)
        _log("Dang cai VC++ 2015-2022 x64 (vui long xac nhan UAC neu Windows hoi)...")
        ket = subprocess.run(
            [tam, "/install", "/passive", "/norestart"],
            timeout=300,
            **kw_khong_cua_so(),
        )
        if ket.returncode not in (0, 3010, 1638):
            raise RuntimeError(f"Cai VC++ x64 that bai (ma {ket.returncode}).")
        da_co, mo_ta = _doc_vcpp_x64()
        if not da_co and ket.returncode == 3010:
            _log("VC++ x64 da cai xong (Windows de nghi khoi dong lai sau).")
        elif da_co:
            _log(f"[OK] {mo_ta}")
        return da_co or ket.returncode in (0, 3010, 1638)
    finally:
        try:
            if os.path.isfile(tam):
                os.remove(tam)
        except OSError:
            pass


def kiem_tra_long_paths():
    """Kiem tra Windows LongPathsEnabled (giup pip giai nen duong dan torch dai)."""
    if os.name != "nt":
        return True, "OK"
    try:
        import winreg
        with winreg.OpenKey(
            winreg.HKEY_LOCAL_MACHINE,
            r"SYSTEM\CurrentControlSet\Control\FileSystem",
        ) as k:
            val, _ = winreg.QueryValueEx(k, "LongPathsEnabled")
            if int(val) == 1:
                return True, "Da bat LongPathsEnabled"
    except OSError:
        pass
    return False, "Chua bat Windows LongPaths (co the gay loi neu thu muc qua dai)"


def don_flet_client_hong():
    """Xoa cache flet-desktop bi hong (thieu flet.exe) de Flet tai lai sach."""
    goc_client = os.path.join(os.path.expanduser("~"), ".flet", "client")
    if not os.path.isdir(goc_client):
        return 0
    da_don = 0
    try:
        for entry in os.scandir(goc_client):
            if not entry.is_dir():
                continue
            exe = os.path.join(entry.path, "flet", "flet.exe")
            try:
                hop_le = os.path.isfile(exe) and os.path.getsize(exe) > 100 * 1024
            except OSError:
                hop_le = False
            if not hop_le:
                shutil.rmtree(entry.path, ignore_errors=True)
                da_don += 1
    except OSError:
        pass
    return da_don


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
            capture_output=True, text=True, timeout=30,
            **kw_khong_cua_so())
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
                                 capture_output=True, text=True, timeout=30,
                                 **kw_khong_cua_so())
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
                                 capture_output=True, text=True, timeout=30,
                                 **kw_khong_cua_so())
            if ket.returncode == 0 and "Python 3" in (
                    ket.stdout + ket.stderr):
                # Tranh nham chinh exe nay neu no ten python.exe
                if os.path.abspath(duong) != os.path.abspath(sys.executable):
                    return lenh, "he-thong"
        except Exception:
            continue
    return None, None


def chay_stream(lenh, viec, on_dong=None, dung_event=None, dang_ky_proc=None):
    """Chay lenh khong hien cua so CMD, stream output ve UI (hoac stdout CLI)."""
    def _emit(msg):
        if on_dong is not None:
            on_dong(msg)
        else:
            print(msg)

    _emit("+ " + " ".join(str(x) for x in lenh))
    proc = subprocess.Popen(
        lenh,
        cwd=GOC,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        bufsize=0,
        **kw_khong_cua_so(),
    )
    if dang_ky_proc is not None:
        dang_ky_proc(proc)
    duoi = []
    dem = bytearray()
    try:
        while True:
            if dung_event is not None and dung_event.is_set():
                try:
                    proc.terminate()
                except Exception:
                    pass
                raise InterruptedError(f"Da dung {viec} theo yeu cau nguoi dung.")
            ch = proc.stdout.read(1) if proc.stdout else b""
            if not ch:
                break
            if ch in (b"\r", b"\n"):
                if dem:
                    dong = dem.decode("utf-8", errors="replace").strip()
                    dem.clear()
                    if dong:
                        _emit(dong)
                        duoi.append(dong)
                        duoi = duoi[-20:]
            else:
                dem.extend(ch)
        if dem:
            dong = dem.decode("utf-8", errors="replace").strip()
            if dong:
                _emit(dong)
                duoi.append(dong)
                duoi = duoi[-20:]
        proc.wait()
    finally:
        if dang_ky_proc is not None:
            dang_ky_proc(None)
        if proc.stdout:
            try:
                proc.stdout.close()
            except Exception:
                pass
    if proc.returncode == 3221225786:
        raise RuntimeError(
            f"{viec} bi ngat ngang (Ctrl+C hoac cua so bi dong "
            f"luc dang tai, ma {proc.returncode}) — hay bam Tu cai lai trong app.")
    if proc.returncode != 0:
        cuoi = (" | ".join(duoi[-4:])) if duoi else ""
        chi_tiet = f" ({cuoi})" if cuoi else ""
        raise RuntimeError(f"{viec} loi (ma {proc.returncode}): "
                           + " ".join(str(x) for x in lenh) + chi_tiet)
    return proc.returncode


def chay(lenh, viec, on_dong=None, dung_event=None, dang_ky_proc=None):
    if on_dong is not None or dung_event is not None or dang_ky_proc is not None:
        return chay_stream(lenh, viec, on_dong=on_dong, dung_event=dung_event,
                           dang_ky_proc=dang_ky_proc)
    print("+", " ".join(lenh))
    ket = subprocess.run(lenh, cwd=GOC, **kw_khong_cua_so())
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
            capture_output=True, text=True, timeout=15, **kw_khong_cua_so())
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


_NHOM_KIEM_TRA_IMPORT = [
    (["certifi", "faster-whisper", "soundfile", "numpy", "omnivoice"],
     ["certifi", "faster_whisper", "soundfile", "numpy", "omnivoice"]),
    (["flet==1.1.2"], ["flet"]),
    (["setuptools<81", "pyworld", "praat-parselmouth"],
     ["setuptools", "pyworld", "parselmouth"]),
    (["librosa", "eng_to_ipa", "inflect", "unidecode", "pypinyin", "cn2an", "jieba"],
     ["librosa", "eng_to_ipa", "inflect", "unidecode", "pypinyin", "cn2an", "jieba"]),
    (["triton-windows"], []),
]


def kiem_tra_nhom_thu_vien_thieu(python):
    """Kiem tra ca metadata lan import that cho tung nhom trong GOI_THU_VIEN.
    Tra ve (nhom_thieu: list[list[str]], chi_tiet_loi: list[str])."""
    script = r"""
import importlib, importlib.metadata as m, json, sys
nhom = json.loads(sys.argv[1])
thieu = []
loi = []
for idx, (pkgs, mods) in enumerate(nhom):
    ok = True
    ly_do = []
    for raw in pkgs:
        ten = raw.split("==")[0].split("<")[0].replace("_", "-")
        try:
            ver = m.version(ten)
            if "==" in raw and ver != raw.split("==")[1]:
                ok = False
                ly_do.append(f"{ten}={ver} (can {raw})")
            if ten == "setuptools" and int(ver.split(".")[0]) >= 81:
                ok = False
                ly_do.append(f"setuptools={ver} (can <81)")
        except Exception:
            ok = False
            ly_do.append(f"thieu {ten}")
    if ok:
        for mod in mods:
            try:
                importlib.import_module(mod)
            except Exception as e:
                ok = False
                ly_do.append(f"import {mod} loi: {e}")
    if not ok:
        thieu.append(idx)
        loi.extend(ly_do)
print(json.dumps({"thieu": thieu, "loi": loi}, ensure_ascii=False))
"""
    try:
        ket = subprocess.run(
            python + ["-c", script, json.dumps(_NHOM_KIEM_TRA_IMPORT)],
            capture_output=True, text=True, timeout=60,
            **kw_khong_cua_so(),
        )
        if ket.returncode == 0 and (ket.stdout or "").strip():
            kq = json.loads(ket.stdout.strip().splitlines()[-1])
            cac_nhom = [GOI_THU_VIEN[i] for i in kq.get("thieu", []) if i < len(GOI_THU_VIEN)]
            return cac_nhom, list(kq.get("loi", []))
    except Exception as e:
        return list(GOI_THU_VIEN), [f"Khong kiem tra duoc import: {e}"]
    return list(GOI_THU_VIEN), ["Kiem tra thu vien khong tra ket qua"]


def _da_cai_du_thu_vien(python):
    """Kiem tra nhanh cac goi trong GOI_THU_VIEN da co san & import duoc chua."""
    nhom_thieu, _ = kiem_tra_nhom_thu_vien_thieu(python)
    return len(nhom_thieu) == 0


def cai_thu_vien(python, ep_cai=False, on_dong=None, dung_event=None, dang_ky_proc=None):
    def _log(msg):
        if on_dong is not None:
            on_dong(msg)
        else:
            print(msg)

    nhom_can_cai = list(GOI_THU_VIEN) if ep_cai else kiem_tra_nhom_thu_vien_thieu(python)[0]
    if not nhom_can_cai:
        _log("Thu vien da cai du & import sach — bo qua pip install.")
        return
    _log("Dang cai dat plugin/thu vien con thieu (co the mat vai phut lan dau)...")
    _don_tam_site_packages(python)
    chay(python + ["-m", "pip", "install", "--quiet",
                   "--no-warn-script-location", "--upgrade", "pip"],
         "nang cap pip", on_dong=on_dong, dung_event=dung_event,
         dang_ky_proc=dang_ky_proc)
    for goi in nhom_can_cai:
        chay(python + ["-m", "pip", "install", "--prefer-binary",
                       "--no-warn-script-location"] + goi,
             "cai thu vien " + " ".join(goi),
             on_dong=on_dong, dung_event=dung_event,
             dang_ky_proc=dang_ky_proc)
    _log("Goi nho OpenVoice da san (tai model OpenVoice khi bam nut Cai trong app).")


def _compute_cap_nvidia():
    """Doc compute capability tu nvidia-smi (vd (6, 1) cho GTX 1060,
    (7, 5) cho GTX 1660/RTX 2060). Tra ve tuple (major, minor) hoac None."""
    smi = shutil.which("nvidia-smi")
    if not smi:
        return None
    try:
        ket = subprocess.run(
            [smi, "--query-gpu=compute_cap", "--format=csv,noheader"],
            capture_output=True, text=True, timeout=15, **kw_khong_cua_so())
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


def _probe_torch_cuda(python):
    """Kiem tra torch + CUDA kernel. Tra ve (ok: bool, ten_gpu_hoac_ly_do: str)."""
    probe = (
        "import torch, sys; "
        "assert torch.cuda.is_available(); "
        "x = torch.ones((2, 2), device='cuda'); "
        "assert (x @ x).sum().item() == 8.0; "
        "print(torch.cuda.get_device_name(0)); "
        "sys.exit(0)"
    )
    ket = subprocess.run(
        python + ["-c", probe],
        capture_output=True, text=True, timeout=45, **kw_khong_cua_so())
    if ket.returncode == 0:
        ten = (ket.stdout or "").strip().splitlines()
        return True, (ten[-1].strip() if ten else "GPU CUDA")
    return False, (ket.stderr or ket.stdout or "").strip()[-200:]


def kiem_tra_gpu(python, on_dong=None, dung_event=None, dang_ky_proc=None):
    def _log(msg):
        if on_dong is not None:
            on_dong(msg)
        else:
            print(msg)

    _log("Kiem tra GPU...")
    driver = kiem_tra_driver_nvidia()
    cap = _compute_cap_nvidia() if driver else None
    if driver:
        cap_txt = f" (compute {cap[0]}.{cap[1]})" if cap else ""
        _log(f"Driver NVIDIA: {driver}{cap_txt}")
    else:
        _log("CANH BAO: khong thay card/driver NVIDIA (nvidia-smi). "
             "App van chay duoc bang CPU nhung cham hon nhieu.")
    cuda_ok, chi_tiet = _probe_torch_cuda(python)
    if not cuda_ok and driver:
        nhan_cuda, index_url = _chon_index_cuda(cap)
        _log(f"PyTorch CUDA chua chay duoc kernel tren GPU — dang cai ban "
             f"{nhan_cuda} (~2,5GB, chi 1 lan)...")
        _don_tam_site_packages(python)
        chay(python + ["-m", "pip", "install", "--force-reinstall",
                       "--prefer-binary", "--no-warn-script-location",
                       "torch", "torchaudio", "--index-url", index_url],
             f"cai PyTorch CUDA ({nhan_cuda})",
             on_dong=on_dong, dung_event=dung_event, dang_ky_proc=dang_ky_proc)
        cuda_ok, chi_tiet = _probe_torch_cuda(python)
    _log(f"GPU: {chi_tiet if cuda_ok else 'chua nhan GPU - chay CPU'}")
    return cuda_ok


def quet_moi_truong_plugin(python=None):
    """Quet toan bo thanh phan & plugin cua app tren may hien tai."""
    if python is None:
        python, _ = tim_python()
    vc_ok, vc_desc = _doc_vcpp_x64()
    lp_ok, lp_desc = kiem_tra_long_paths()
    py_obs = _tim_python_day_du_cho_obs()
    co_obs = _co_obs_studio()
    ffmpeg_ok = thu_muc_ffmpeg_kem() is not None or bool(shutil.which("ffmpeg"))
    ffmpeg_desc = chuan_bi_path_ffmpeg()
    driver = kiem_tra_driver_nvidia()
    cap = _compute_cap_nvidia() if driver else None
    if python:
        nhom_thieu, loi_lib = kiem_tra_nhom_thu_vien_thieu(python)
        lib_ok = len(nhom_thieu) == 0
        lib_desc = "Du tat ca thu vien AI & Audio loi" if lib_ok else (
            f"Thieu/loi {len(nhom_thieu)} nhom: " + "; ".join(loi_lib[:3]))
        cuda_ok, cuda_desc = _probe_torch_cuda(python)
        if not driver:
            gpu_state = "ok"
            gpu_msg = "Khong co GPU NVIDIA (app chay che do CPU)"
        elif cuda_ok:
            gpu_state = "ok"
            gpu_msg = f"San sang: {cuda_desc}"
        else:
            nhan, _ = _chon_index_cuda(cap)
            gpu_state = "thieu"
            gpu_msg = f"Co {driver} nhung PyTorch CUDA ({nhan}) chua san sang"
    else:
        nhom_thieu = list(GOI_THU_VIEN)
        lib_ok = False
        lib_desc = "Khong tim thay Python nhung hay Python he thong"
        gpu_state = "thieu"
        gpu_msg = "Chua kiem tra duoc GPU vi thieu Python"

    muc = [
        {"ma": "vcpp", "ten": "Microsoft VC++ Redistributable x64",
         "trang_thai": "ok" if vc_ok else "thieu", "mo_ta": vc_desc, "bat_buoc": True},
        {"ma": "ffmpeg", "ten": "FFmpeg + FFprobe (tach/ghep video)",
         "trang_thai": "ok" if ffmpeg_ok else "thieu", "mo_ta": ffmpeg_desc, "bat_buoc": True},
        {"ma": "thu_vien", "ten": "Plugin AI & Audio (Whisper, OmniVoice, Flet, DSP, Triton)",
         "trang_thai": "ok" if lib_ok else "thieu", "mo_ta": lib_desc, "bat_buoc": True},
        {"ma": "gpu_cuda", "ten": "GPU NVIDIA & PyTorch CUDA",
         "trang_thai": gpu_state, "mo_ta": gpu_msg, "bat_buoc": False},
        {"ma": "long_paths", "ten": "Windows LongPathsEnabled",
         "trang_thai": "ok" if lp_ok else "canh_bao", "mo_ta": lp_desc, "bat_buoc": False},
        {"ma": "python_obs", "ten": "Python 3.11 đầy đủ cho OBS",
         "trang_thai": "ok" if py_obs else ("thieu" if co_obs else "tuy_chon"),
         "mo_ta": (f"Đã sẵn sàng: {py_obs}" if py_obs
                   else ("Đã cài OBS nhưng thiếu Python đầy đủ để chạy script"
                         if co_obs else "Chỉ cần khi cài OBS Studio phát live")),
         "bat_buoc": False},
    ]
    can_cai = []
    if not vc_ok:
        can_cai.append("vcpp")
    if not lib_ok:
        can_cai.append("thu_vien")
    if gpu_state == "thieu" and driver and python:
        can_cai.append("gpu_cuda")
    if co_obs and not py_obs:
        can_cai.append("python_obs")
    san_sang_nhanh = bool(python) and vc_ok and lib_ok and (gpu_state == "ok")
    return {
        "python": python,
        "muc": muc,
        "can_cai": can_cai,
        "san_sang_nhanh": san_sang_nhanh,
        "driver": driver,
        "ffmpeg_ok": ffmpeg_ok,
    }


def cai_tat_ca_thieu(python, on_dong=None, on_buoc=None, dung_event=None,
                     dang_ky_proc=None, ep_cai=False):
    """Tu phat hien va cai lan luot moi plugin/thanh phan con thieu (an CMD)."""
    def _log(msg):
        if on_dong is not None:
            on_dong(msg)
        else:
            print(msg)

    def _buoc(ma, trang_thai, mo_ta=""):
        if on_buoc is not None:
            on_buoc(ma, trang_thai, mo_ta)

    da_don = don_flet_client_hong()
    if da_don:
        _log(f"Da don {da_don} cache Flet desktop bi hong de tai lai sach.")

    vc_ok, vc_desc = _doc_vcpp_x64()
    if not vc_ok:
        _buoc("vcpp", "dang_cai", "Dang tai & cai VC++ x64...")
        cai_vcpp_x64(on_dong=_log)
        vc_ok2, vc_desc2 = _doc_vcpp_x64()
        _buoc("vcpp", "ok" if vc_ok2 else "canh_bao", vc_desc2)
    else:
        _buoc("vcpp", "ok", vc_desc)

    if dung_event is not None and dung_event.is_set():
        raise InterruptedError("Da dung theo yeu cau.")

    _buoc("thu_vien", "dang_cai", "Dang kiem tra/cai cac plugin AI & Audio...")
    cai_thu_vien(python, ep_cai=ep_cai, on_dong=_log, dung_event=dung_event,
                 dang_ky_proc=dang_ky_proc)
    _buoc("thu_vien", "ok", "Da cai du & xac minh import")

    if dung_event is not None and dung_event.is_set():
        raise InterruptedError("Da dung theo yeu cau.")

    _buoc("gpu_cuda", "dang_cai", "Dang kiem tra GPU & PyTorch CUDA...")
    cuda_ok = kiem_tra_gpu(python, on_dong=_log, dung_event=dung_event,
                           dang_ky_proc=dang_ky_proc)
    _buoc("gpu_cuda", "ok", "GPU CUDA san sang" if cuda_ok else "Che do CPU")

    if _co_obs_studio() and not _tim_python_day_du_cho_obs():
        _buoc("python_obs", "dang_cai", "Dang cai Python 3.11.9 cho OBS...")
        try:
            cai_python_cho_obs(on_dong=_log)
        except Exception as err_py_obs:
            _log(f"CANH BAO: chua cai duoc Python 3.11 cho OBS ({err_py_obs}) — app van dung duoc.")
    return quet_moi_truong_plugin(python)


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
        subprocess.run(python + ["--version"], **kw_khong_cua_so())
        if "--khong-cai" in sys.argv and "--ep-cai" in sys.argv:
            print("CANH BAO: --khong-cai va --ep-cai mau thuan - "
                  "uu tien --khong-cai (khong cai gi).")
        if "--khong-cai" not in sys.argv:
            cai_tat_ca_thieu(python, ep_cai="--ep-cai" in sys.argv)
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
        cmd_chay = (python if dung_web else python_gui(python)) + [giao_dien]
        kw = {} if dung_web else kw_khong_cua_so()
        ket = subprocess.run(cmd_chay, cwd=GOC, env=moi_truong, **kw)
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
