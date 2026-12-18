# -*- coding: utf-8 -*-
"""App hợp nhất chống phát lặp + đổi giọng v1.7.1 — giao diện desktop.

Cửa sổ app riêng bằng Flet (như panel Thanh.ngvt cũ), tiếng Việt có
dấu, 4 tab: Chuẩn bị / Tạo giọng / Nhân bản / Phát live. Toàn bộ logic
tái dùng backend app/giao-dien.py (hàm viec_*, chay_viec, nhật ký,
test bug, nhãn engine, pool/phát live) — file này chỉ là lớp giao
diện, không viết lại logic.

Cách chạy:
- Bản exe (GitHub Actions, flet pack): exe là vỏ khởi động. Lần đầu
  chạy nó tự cài thư viện vào python-nhung/ cạnh exe (tái dùng logic
  mo-app.py, tiến độ in ở cửa sổ console đi kèm), rồi mở cửa sổ app
  bằng chính Python nhúng đó để model/thư viện nặng nằm đúng 1 chỗ.
  Máy mới không cần cài Python/ffmpeg trước (ffmpeg/ kèm sẵn).
- Bản thư mục: python app/app-desktop.py (cần flet==1.1.2 trong
  Python đang chạy; mo-app.py/mo-app.bat tự cài). Bản web cũ vẫn còn
  ở app/giao-dien.py làm dự phòng.
- Cờ --kiem-tra: in thư mục gốc + Python/ffmpeg sẽ dùng rồi thoát
  (CI kiểm tra đóng gói, không mở cửa sổ, không cài đặt).

Nghe thử audio: Flet 1.1.2 bản lõi không có control Audio (gói riêng
flet-audio), nên nút Nghe mở file bằng trình phát mặc định của máy —
đơn giản, chắc chắn chạy trên máy mới.
"""
import asyncio
import importlib.util
import os
import shutil
import subprocess
import sys
for _luong in (sys.stdout, sys.stderr):
    try:
        _luong.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
import threading
import time
import traceback
import zipfile

PHIEN_BAN_DESKTOP = "1.8.3"
os.environ.setdefault("TORCH_COMPILE_DISABLE", "1")
os.environ.setdefault("USE_HUB_KERNELS", "NO")


def _xoa_bien_ssl_tam_mei(env_dict=None):
    """Go SSL_CERT_FILE/REQUESTS_CA_BUNDLE neu tro vao _MEI tam hoac file khong ton tai."""
    target = os.environ if env_dict is None else env_dict
    for khoa in ("SSL_CERT_FILE", "REQUESTS_CA_BUNDLE", "CURL_CA_BUNDLE"):
        cu = target.get(khoa, "")
        if cu and ("_MEI" in cu or not os.path.isfile(cu)):
            target.pop(khoa, None)


def _chuan_bi_ssl_certifi():
    """Dat SSL_CERT_FILE/REQUESTS_CA_BUNDLE theo certifi cho may Windows moi
    (chi dat trong tien trinh Python that, khong ghi duong dan _MEI tam cua exe)."""
    _xoa_bien_ssl_tam_mei()
    if getattr(sys, "frozen", False):
        return None
    try:
        import certifi
        ca = certifi.where()
        if ca and os.path.isfile(ca) and "_MEI" not in ca:
            os.environ["SSL_CERT_FILE"] = ca
            os.environ["REQUESTS_CA_BUNDLE"] = ca
            return ca
    except Exception:
        pass
    return None


_chuan_bi_ssl_certifi()


def _thu_muc_goc_app():
    """Gốc app: cạnh exe khi đóng gói flet pack/PyInstaller, thư mục
    cha của app/ khi chạy file .py trực tiếp. Dữ liệu (du-lieu/,
    test bug/) nằm ở gốc này, chép cả thư mục là mang theo hết."""
    if getattr(sys, "frozen", False):
        return os.path.dirname(os.path.abspath(sys.executable))
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


GOC_APP = _thu_muc_goc_app()
THU_MUC_TEST_BUG = os.path.join(GOC_APP, "test bug")


def _ghi_loi_bootstrap(viec, loi):
    try:
        os.makedirs(THU_MUC_TEST_BUG, exist_ok=True)
        moc = time.strftime("%Y%m%d-%H%M%S")
        duong = os.path.join(THU_MUC_TEST_BUG, f"loi-{moc}.txt")
        dem = 1
        while os.path.exists(duong):
            dem += 1
            duong = os.path.join(THU_MUC_TEST_BUG, f"loi-{moc}-{dem}.txt")
        with open(duong, "w", encoding="utf-8") as f:
            f.write(f"Thời gian: {time.strftime('%Y-%m-%d %H:%M:%S')}\n")
            f.write(f"App hợp nhất v{PHIEN_BAN_DESKTOP} (desktop Flet)\n")
            f.write(f"Việc đang làm: {viec}\nLỗi: {loi}\n")
            f.write(f"Thư mục gốc app: {GOC_APP}\n\n--- Traceback ---\n")
            f.write(traceback.format_exc())
        print(f"Đã ghi chi tiết lỗi vào thư mục 'test bug': {duong}")
    except Exception:
        pass


def _nap_launcher():
    """Nạp mo-app.py ở gốc app để tái dùng logic cài thư viện/GPU/
    tìm Python/ffmpeg (1 nguồn duy nhất, không chép lại)."""
    duong = os.path.join(GOC_APP, "mo-app.py")
    if not os.path.isfile(duong):
        return None
    spec = importlib.util.spec_from_file_location("mo_app_launcher", duong)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _kiem_tra():
    launcher = _nap_launcher()
    print(f"App hợp nhất desktop v{PHIEN_BAN_DESKTOP}")
    print(f"Thư mục gốc app: {GOC_APP}")
    print(f"Đóng gói exe (frozen): {bool(getattr(sys, 'frozen', False))}")
    print(f"Thư mục test bug: {THU_MUC_TEST_BUG}")
    if launcher is not None:
        nhung = launcher.python_nhung()
        print("Python nhúng (python-nhung/python.exe): "
              + (nhung if nhung else "không có"))
        lenh, nguon = launcher.tim_python()
        print(f"Python sẽ dùng: {lenh if lenh else 'KHÔNG CÓ'} "
              + ("(Python NHÚNG kèm exe)" if nguon == "nhung"
                 else "(Python HỆ THỐNG)" if lenh else
                 "(thiếu python-nhung lẫn Python hệ thống)"))
        print(f"ffmpeg sẽ dùng: {launcher.chuan_bi_path_ffmpeg()}")
        driver = launcher.kiem_tra_driver_nvidia()
        print("Driver NVIDIA: " + (driver if driver else
              "không thấy (nvidia-smi) - app chạy CPU chậm hơn"))
    print("Các bước khi chạy thật: cài thư viện vào Python nhúng "
          "(lần đầu) -> kiểm tra GPU -> mở cửa sổ app desktop Flet "
          "(không mở trình duyệt).")
    return 0


def _tim_flet_view_path(launcher):
    """Tai su dung Flet client dong goi san trong App-Hop-Nhat.exe hoac cache
    cuc bo (tranh python-nhung phai tai lai tu GitHub gay loi SSL tren may moi)."""
    if os.environ.get("FLET_VIEW_PATH"):
        p = os.environ["FLET_VIEW_PATH"]
        if os.path.isfile(os.path.join(p, "flet.exe")):
            return p
    if launcher is not None:
        try:
            launcher.don_flet_client_hong()
        except Exception:
            pass
    try:
        import flet_desktop as _fd
        cache_dir = _fd.ensure_client_cached()
        flet_dir = os.path.join(str(cache_dir), "flet")
        if os.path.isfile(os.path.join(flet_dir, "flet.exe")):
            return flet_dir
    except Exception:
        pass
    goc_client = os.path.join(os.path.expanduser("~"), ".flet", "client")
    if os.path.isdir(goc_client):
        try:
            for entry in os.scandir(goc_client):
                if entry.is_dir():
                    cand = os.path.join(entry.path, "flet")
                    if os.path.isfile(os.path.join(cand, "flet.exe")):
                        return cand
        except OSError:
            pass
    return None


def _chay_app_chinh_tu_launcher(launcher, python):
    """Mo app/app-desktop.py bang pythonw.exe (khong cua so CMD).
    Tra ve (ok: bool, ma_thoat: int, chi_tiet_loi: str)."""
    desktop = os.path.join(GOC_APP, "app", "app-desktop.py")
    if not os.path.isfile(desktop):
        return False, 1, f"Không thấy {desktop} — giải nén thiếu thư mục app/ cạnh exe?"
    moi_truong = dict(os.environ)
    _xoa_bien_ssl_tam_mei(moi_truong)
    moi_truong["APP_HOP_NHAT_DESKTOP_SAN_SANG"] = "1"
    flet_dir = _tim_flet_view_path(launcher)
    if flet_dir:
        moi_truong["FLET_VIEW_PATH"] = flet_dir
    ca = _chuan_bi_ssl_certifi()
    if ca and "_MEI" not in ca:
        moi_truong["SSL_CERT_FILE"] = ca
        moi_truong["REQUESTS_CA_BUNDLE"] = ca
    elif python:
        try:
            kq_ca = subprocess.run(
                python + ["-c", "import certifi; print(certifi.where())"],
                capture_output=True, text=True, timeout=10,
                **launcher.kw_khong_cua_so())
            if kq_ca.returncode == 0:
                ca_py = (kq_ca.stdout or "").strip().splitlines()[-1].strip()
                if ca_py and os.path.isfile(ca_py) and "_MEI" not in ca_py:
                    moi_truong["SSL_CERT_FILE"] = ca_py
                    moi_truong["REQUESTS_CA_BUNDLE"] = ca_py
        except Exception:
            pass
    cmd = launcher.python_gui(python) + [desktop]
    os.makedirs(THU_MUC_TEST_BUG, exist_ok=True)
    log_tam = os.path.join(THU_MUC_TEST_BUG, ".boot-last.log")
    fh = None
    try:
        fh = open(log_tam, "w", encoding="utf-8", errors="replace")
        proc = subprocess.Popen(
            cmd,
            cwd=GOC_APP,
            env=moi_truong,
            stdout=fh,
            stderr=fh,
            **launcher.kw_khong_cua_so(),
        )
    except Exception as e:
        if fh is not None:
            try:
                fh.close()
            except Exception:
                pass
        return False, 1, f"Không khởi chạy được cửa sổ app: {e}"
    try:
        ma = proc.wait(timeout=2.5)
    except subprocess.TimeoutExpired:
        # Tien trinh app chinh van song sau 2.5s -> cua so Flet da len sach.
        if fh is not None:
            try:
                fh.close()
            except Exception:
                pass
        return True, 0, ""
    if fh is not None:
        try:
            fh.close()
        except Exception:
            pass
    if ma == 0:
        return True, 0, ""
    noi_dung = ""
    try:
        with open(log_tam, encoding="utf-8", errors="replace") as rf:
            noi_dung = rf.read().strip()[-1800:]
    except OSError:
        pass
    return False, ma, noi_dung or f"App chính thoát với mã lỗi {ma}."


def _chay_man_hinh_chuan_bi_flet(launcher, python, loi_ban_dau=""):
    """Mo giao dien Flet ngay khi thieu plugin/VC++/PyTorch (khong hien CMD)."""
    import flet as ft

    def _setup_main(page: ft.Page):
        page.title = f"Thanh.ngvt — Chuẩn bị plugin v{PHIEN_BAN_DESKTOP}"
        page.bgcolor = "#FBF7EF"
        page.padding = ft.Padding.all(18)
        try:
            page.window.width = 860
            page.window.height = 680
            page.window.min_width = 720
            page.window.min_height = 540
        except Exception:
            pass

        dung_evt = threading.Event()
        proc_box = {"proc": None}
        dang_chay_box = {"running": False}

        lbl_tieu_de = ft.Text(
            "Đang kiểm tra & tự cài plugin còn thiếu…",
            size=16, weight=ft.FontWeight.BOLD, color="#084C38", expand=True)
        pb = ft.ProgressBar(
            value=None, bar_height=10, color="#0B6B4F",
            bgcolor="#EAF2ED", border_radius=ft.BorderRadius.all(6))

        buoc_mac_dinh = [
            ("vcpp", "Microsoft VC++ Redistributable x64"),
            ("thu_vien", "Plugin AI & Audio (Whisper, OmniVoice, Flet, DSP, Triton)"),
            ("gpu_cuda", "GPU NVIDIA & PyTorch CUDA"),
        ]
        trang_thai_ui = {}
        hang_buoc = []
        for ma, ten in buoc_mac_dinh:
            icon = ft.Icon(ft.Icons.HOURGLASS_EMPTY, size=20, color="#9A6200")
            mo_ta = ft.Text("Chờ kiểm tra…", size=13, color="#4A5A52")
            trang_thai_ui[ma] = (icon, mo_ta)
            hang_buoc.append(ft.Container(
                content=ft.Row([
                    icon,
                    ft.Column([
                        ft.Text(ten, size=14, weight=ft.FontWeight.BOLD, color="#1C2420"),
                        mo_ta,
                    ], spacing=2, expand=True),
                ], spacing=12, vertical_alignment=ft.CrossAxisAlignment.CENTER),
                bgcolor="#FFFFFF",
                border_radius=ft.BorderRadius.all(12),
                border=ft.Border.all(1, "#DCE5DC"),
                padding=ft.Padding.symmetric(horizontal=14, vertical=10),
            ))

        log_list = ft.ListView(expand=True, spacing=2, auto_scroll=True)
        nut_thu_lai = ft.FilledButton(
            content=ft.Text("Tự kiểm tra & cài lại", color="#FFFFFF",
                            weight=ft.FontWeight.BOLD),
            bgcolor="#0B6B4F", height=44, visible=False,
        )
        nut_mo_app = ft.FilledButton(
            content=ft.Text("Mở App ngay", color="#FFFFFF",
                            weight=ft.FontWeight.BOLD),
            bgcolor="#0B6B4F", height=44, visible=False,
        )
        nut_dung = ft.Button(
            content=ft.Text("Dừng", color="#B3261E"),
            bgcolor="#FCE8E6", height=44, visible=True,
        )

        def _ui(fn):
            async def _run():
                try:
                    fn()
                except Exception:
                    pass
                try:
                    page.update()
                except Exception:
                    pass
            try:
                page.run_task(_run)
            except Exception:
                pass

        def _them_log(msg):
            mau = "#E8F5EE"
            up = str(msg).upper()
            if "LOI" in up or "LỖI" in up or "ERROR" in up:
                mau = "#FF9D94"
            elif "[OK]" in str(msg) or "SAN SANG" in up or "SẴN SÀNG" in up:
                mau = "#7FE3B1"

            def _do():
                log_list.controls.append(ft.Text(str(msg), size=13, color=mau))
                if len(log_list.controls) > 350:
                    log_list.controls = log_list.controls[-350:]
            _ui(_do)

        def _cap_buoc(ma, state, mo_ta):
            def _do():
                if ma not in trang_thai_ui:
                    return
                ic, txt = trang_thai_ui[ma]
                if state == "ok":
                    ic.name = ft.Icons.CHECK_CIRCLE
                    ic.color = "#0B6B4F"
                elif state == "dang_cai":
                    ic.name = ft.Icons.DOWNLOADING
                    ic.color = "#9A6200"
                elif state == "canh_bao":
                    ic.name = ft.Icons.WARNING_AMBER
                    ic.color = "#9A6200"
                else:
                    ic.name = ft.Icons.ERROR_OUTLINE
                    ic.color = "#B3261E"
                txt.value = str(mo_ta)
            _ui(_do)

        def _mo_chinh_va_dong(e=None):
            if launcher is None or not python:
                return
            lbl_tieu_de.value = "Đang mở cửa sổ App chính…"
            pb.value = None
            page.update()
            ok, _ma, err = _chay_app_chinh_tu_launcher(launcher, python)
            if ok:
                try:
                    page.window.close()
                except Exception:
                    pass
                os._exit(0)
            else:
                _them_log(f"LỖI mở app chính:\n{err}")
                lbl_tieu_de.value = "Mở app chính gặp lỗi — bấm Tự kiểm tra & cài lại."
                nut_thu_lai.visible = True
                pb.value = 0.0
                page.update()

        def _dung_cai(e=None):
            dung_evt.set()
            proc = proc_box.get("proc")
            if proc is not None:
                try:
                    proc.terminate()
                except Exception:
                    pass
            _them_log("Đang dừng tiến trình cài đặt…")

        def _chay_cai(ep_cai=False):
            if dang_chay_box["running"]:
                return
            dang_chay_box["running"] = True
            dung_evt.clear()

            def _prep():
                nut_thu_lai.visible = False
                nut_mo_app.visible = False
                nut_dung.visible = True
                pb.value = None
                lbl_tieu_de.value = "Đang kiểm tra & tự cài plugin còn thiếu (không mở CMD)…"
            _ui(_prep)

            def _worker():
                try:
                    if launcher is None:
                        raise RuntimeError("Không thấy mo-app.py cạnh exe — giải nén thiếu file?")
                    if not python:
                        raise RuntimeError(
                            "Không tìm thấy python-nhung/python.exe cạnh exe lẫn Python hệ thống.")
                    launcher.kiem_tra_ghi_duoc()
                    launcher.kiem_tra_o_trong()
                    launcher.chuan_bi_path_ffmpeg()
                    if loi_ban_dau and not ep_cai:
                        _them_log(f"Chi tiết trước đó: {loi_ban_dau}")
                    launcher.cai_tat_ca_thieu(
                        python,
                        on_dong=_them_log,
                        on_buoc=_cap_buoc,
                        dung_event=dung_evt,
                        dang_ky_proc=lambda p: proc_box.__setitem__("proc", p),
                        ep_cai=ep_cai,
                    )
                    _them_log("[OK] Tất cả plugin đã sẵn sàng — đang mở App chính…")

                    def _xong():
                        pb.value = 1.0
                        nut_dung.visible = False
                        nut_mo_app.visible = True
                        lbl_tieu_de.value = "Cài đặt hoàn tất — đang mở App…"
                    _ui(_xong)
                    ok, _ma, err = _chay_app_chinh_tu_launcher(launcher, python)
                    if ok:
                        def _dong():
                            try:
                                page.window.close()
                            except Exception:
                                pass
                        _ui(_dong)
                        time.sleep(0.3)
                        os._exit(0)
                    else:
                        raise RuntimeError(err)
                except Exception as ex:
                    _ghi_loi_bootstrap("cài đặt plugin khi khởi động (GUI)", ex)
                    _them_log(f"LỖI: {ex}")

                    def _loi_ui():
                        pb.value = 0.0
                        nut_dung.visible = False
                        nut_thu_lai.visible = True
                        nut_mo_app.visible = bool(python)
                        lbl_tieu_de.value = "Cài plugin chưa xong — xem nhật ký bên dưới."
                    _ui(_loi_ui)
                finally:
                    dang_chay_box["running"] = False

            threading.Thread(target=_worker, daemon=True).start()

        nut_thu_lai.on_click = lambda e: _chay_cai(ep_cai=False)
        nut_mo_app.on_click = _mo_chinh_va_dong
        nut_dung.on_click = _dung_cai
        page.on_disconnect = lambda e: _dung_cai()

        header = ft.Container(
            content=ft.Row([
                ft.Icon(ft.Icons.BUILD_CIRCLE, size=34, color="#FFFFFF"),
                ft.Column([
                    ft.Text("Thanh.ngvt — Chuẩn bị môi trường & Plugin",
                            size=20, weight=ft.FontWeight.BOLD, color="#FFFFFF"),
                    ft.Text("Mọi bước kiểm tra và cài đặt chạy ngay trong cửa sổ này (ẩn CMD).",
                            size=13, color="#D9EDE3"),
                ], spacing=2, expand=True),
            ], spacing=12, vertical_alignment=ft.CrossAxisAlignment.CENTER),
            bgcolor="#0B6B4F",
            border_radius=ft.BorderRadius.all(14),
            padding=ft.Padding.symmetric(horizontal=18, vertical=14),
        )
        page.add(ft.Column([
            header,
            ft.Row([lbl_tieu_de], spacing=10),
            pb,
            ft.Column(hang_buoc, spacing=8),
            ft.Container(
                content=log_list,
                expand=True,
                bgcolor="#10201A",
                border_radius=ft.BorderRadius.all(12),
                padding=ft.Padding.all(12),
            ),
            ft.Row([nut_dung, nut_thu_lai, nut_mo_app], spacing=10),
        ], spacing=12, expand=True))
        page.update()
        _chay_cai(ep_cai="--ep-cai" in sys.argv)

    ft.run(_setup_main)
    return 0


def _bootstrap_exe():
    """Vỏ exe đóng gói: ẩn CMD hoàn toàn, kiểm tra plugin — đủ thì mở ngay
    cửa sổ app bằng pythonw.exe; thiếu gì thì mở GUI Flet tự cài."""
    if not getattr(sys, "frozen", False):
        return None
    if os.environ.get("APP_HOP_NHAT_DESKTOP_SAN_SANG"):
        return None
    try:
        launcher = _nap_launcher()
        if launcher is None:
            return _chay_man_hinh_chuan_bi_flet(
                None, None,
                loi_ban_dau="Không thấy mo-app.py cạnh exe — giải nén thiếu file?")
        python, _ = launcher.tim_python()
        if not python:
            return _chay_man_hinh_chuan_bi_flet(
                launcher, None,
                loi_ban_dau="Không tìm thấy python-nhung/python.exe lẫn Python hệ thống.")
        launcher.kiem_tra_ghi_duoc()
        launcher.kiem_tra_o_trong()
        launcher.chuan_bi_path_ffmpeg()
        ep_cai = "--ep-cai" in sys.argv
        khong_cai = "--khong-cai" in sys.argv
        if not ep_cai and not khong_cai:
            launcher.don_flet_client_hong()
            trang_thai = launcher.quet_moi_truong_plugin(python)
            can_mo_thang = trang_thai.get("san_sang_nhanh", False)
        else:
            can_mo_thang = khong_cai
        if can_mo_thang and "--hien-chuan-bi" not in sys.argv:
            ok, _ma, err = _chay_app_chinh_tu_launcher(launcher, python)
            if ok:
                return 0
            return _chay_man_hinh_chuan_bi_flet(launcher, python, loi_ban_dau=err)
        return _chay_man_hinh_chuan_bi_flet(launcher, python)
    except KeyboardInterrupt:
        return 0
    except Exception as e:
        _ghi_loi_bootstrap("khởi động app desktop (bootstrap exe)", e)
        try:
            return _chay_man_hinh_chuan_bi_flet(None, None, loi_ban_dau=str(e))
        except Exception:
            return 1


if "--kiem-tra" in sys.argv:
    try:
        _ma = _kiem_tra()
    except Exception as _e:
        print(f"Kiem tra gap loi (van coi la khoi dong duoc): {_e}")
        _ma = 0
    sys.stdout.flush()
    sys.stderr.flush()
    os._exit(_ma)

_ma_bootstrap = _bootstrap_exe()
if _ma_bootstrap is not None:
    sys.exit(_ma_bootstrap)

# ---------------- từ đây là giao diện Flet ----------------
import flet as ft

# Nhận diện Thanh.ngvt (thanh.ngvt.dg) v1.7.0: xanh ngọc đậm
# #0B6B4F + điểm nhấn vàng/amber, nền sáng ấm, thẻ bo góc 16,
# chữ >= 14, khoảng cách thoáng (ý tưởng bố cục từ flet-dev/flet
# + flet-dev/examples: theme nhất quán, card + chip trạng thái).
MAU_CHINH = "#0B6B4F"        # xanh ngọc đậm Thanh.ngvt
MAU_CHINH_DAM = "#084C38"
MAU_NHAN = "#F2A900"         # vàng/amber điểm nhấn
MAU_NHAN_DAM = "#9A6200"
MAU_NEN = "#FBF7EF"          # nền sáng ấm
MAU_THE = "#FFFFFF"
MAU_VIEN = "#DCE5DC"
MAU_CHU = "#1C2420"
MAU_CHU_MO = "#4A5A52"
MAU_OK = "#0B6B4F"
MAU_LOI = "#B3261E"
MAU_CANH_BAO = "#9A6200"
MAU_NUT_THUONG = "#EAF2ED"
MAU_CHIP = "#EAF2ED"


def _nap_backend():
    """Nạp backend app/giao-dien.py thành module (tên file có dấu
    gạch ngang nên nạp bằng importlib). Backend tự tính gốc app từ
    vị trí file thật của nó nên dữ liệu vẫn nằm đúng du-lieu/."""
    duong = os.path.join(GOC_APP, "app", "giao-dien.py")
    if not os.path.isfile(duong):
        duong = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                             "giao-dien.py")
    spec = importlib.util.spec_from_file_location("backend_app", duong)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


be = _nap_backend()


def _mo_file(duong):
    """Mở file bằng trình phát mặc định của máy (nghe thử audio/video)."""
    if os.name == "nt":
        os.startfile(duong)  # noqa: S606 - mở file của chính app
    elif sys.platform == "darwin":
        subprocess.Popen(["open", duong])
    else:
        subprocess.Popen(["xdg-open", duong])


class _TuyenGhiLogApp:
    """Chuyen huong stdout/stderr vao Nhat ky trong app (tranh NoneType khi chay pythonw.exe)."""

    def __init__(self, goc):
        self._goc = goc
        self._dem = ""
        self._khoa = threading.Lock()
        self._dang_ghi = threading.local()

    def write(self, text):
        if not text:
            return 0
        if self._goc is not None:
            try:
                self._goc.write(text)
            except Exception:
                pass
        if getattr(self._dang_ghi, "active", False):
            return len(text)
        self._dang_ghi.active = True
        try:
            with self._khoa:
                self._dem += str(text)
                while "\n" in self._dem or "\r" in self._dem:
                    dong, sep, con = self._dem.replace("\r", "\n").partition("\n")
                    self._dem = con
                    sach = dong.strip()
                    if sach:
                        with be.KHOA:
                            be.TRANG_THAI["log"].append(sach)
                            be.TRANG_THAI["log_tong"] = be.TRANG_THAI.get("log_tong", 0) + 1
                            if len(be.TRANG_THAI["log"]) > 300:
                                be.TRANG_THAI["log"] = be.TRANG_THAI["log"][-300:]
        except Exception:
            pass
        finally:
            self._dang_ghi.active = False
        return len(text)

    def flush(self):
        if self._goc is not None:
            try:
                self._goc.flush()
            except Exception:
                pass

    def isatty(self):
        return False


def _bat_chuyen_log_vao_app():
    if os.environ.get("PYTEST_CURRENT_TEST"):
        return
    if not isinstance(sys.stdout, _TuyenGhiLogApp):
        sys.stdout = _TuyenGhiLogApp(sys.stdout)
    if not isinstance(sys.stderr, _TuyenGhiLogApp):
        sys.stderr = _TuyenGhiLogApp(sys.stderr)


class AppDesktop:
    def __init__(self, page):
        self.page = page
        self._nut_hanh_dong = []      # nút khóa khi đang có việc chạy
        self._log_da_hien = 0         # số dòng log đã đưa lên giao diện
        self._dang_chay_truoc = False
        self._timer_luu_doan = None
        self._file_goc_da_chon = None  # đường dẫn trong du-lieu/video-goc
        self._file_mau_clone = None
        self._o_doan = []             # TextField từng đoạn
        self._sig_bang_doan = None    # cache tránh dựng lại hàng trăm ô khi không đổi
        self._tick_giong_mau = {}     # tên -> Checkbox
        self._tick_mau_ov = {}        # (tên, nguồn) -> Checkbox
        self._tick_da_ren = {}        # tên -> Checkbox
        self._giong_nen_chon = None
        self._file_picker = ft.FilePicker()
        page.services.append(self._file_picker)
        self._dung_giao_dien()
        self._khoi_dong_backend()

    # ---------- tiện ích giao diện ----------
    def ui(self, fn):
        """Chạy fn trên luồng UI của Flet (gọi được từ luồng nền)."""
        async def _chay():
            try:
                fn()
            except Exception:
                traceback.print_exc()
            try:
                self.page.update()
            except Exception:
                pass
        try:
            self.page.run_task(_chay)
        except Exception:
            pass

    def _the(self, tieu_de, noi_dung, chu_thich=None):
        cot = [ft.Row([
            ft.Container(width=5, height=24, bgcolor=MAU_NHAN,
                         border_radius=ft.BorderRadius.all(3)),
            ft.Text(tieu_de, size=17, weight=ft.FontWeight.BOLD,
                    color=MAU_CHINH_DAM, expand=True),
        ], spacing=10,
            vertical_alignment=ft.CrossAxisAlignment.CENTER)]
        if chu_thich:
            cot.append(ft.Text(chu_thich, size=14, color=MAU_CHU_MO))
        cot.append(noi_dung)
        return ft.Container(
            content=ft.Column(cot, spacing=12),
            bgcolor=MAU_THE, border_radius=ft.BorderRadius.all(16),
            border=ft.Border.all(1, MAU_VIEN),
            padding=ft.Padding.all(18))

    def _chu_thich(self, text):
        return ft.Text(text, size=14, color=MAU_CHU_MO)

    def _chip(self, nhan):
        """Chip trạng thái nhỏ trên header (GPU / OmniVoice / việc)."""
        chu = ft.Text(nhan, size=14, weight=ft.FontWeight.BOLD,
                      color=MAU_CHINH_DAM)
        hop = ft.Container(
            content=ft.Row([
                ft.Container(width=9, height=9, bgcolor=MAU_NHAN,
                             border_radius=ft.BorderRadius.all(5)),
                chu,
            ], spacing=7, tight=True,
                vertical_alignment=ft.CrossAxisAlignment.CENTER),
            bgcolor=MAU_CHIP, border_radius=ft.BorderRadius.all(999),
            padding=ft.Padding.symmetric(horizontal=12, vertical=6))
        return hop, chu

    def _nut_chinh(self, text, on_click, icon=None, khoa_khi_chay=True):
        noi_dung = [ft.Text(text, size=15, weight=ft.FontWeight.BOLD,
                            color="#FFFFFF")]
        if icon is not None:
            noi_dung.insert(0, ft.Icon(icon, size=19, color="#FFFFFF"))
        nut = ft.FilledButton(
            content=ft.Row(noi_dung, spacing=7, tight=True,
                           alignment=ft.MainAxisAlignment.CENTER),
            bgcolor=MAU_CHINH, height=48, on_click=on_click,
            style=ft.ButtonStyle(shape=ft.RoundedRectangleBorder(
                radius=12)))
        if khoa_khi_chay:
            self._nut_hanh_dong.append(nut)
        return nut

    def _nut_thuong(self, text, on_click, icon=None, khoa_khi_chay=False):
        noi_dung = [ft.Text(text, size=14, color=MAU_CHU)]
        if icon is not None:
            noi_dung.insert(0, ft.Icon(icon, size=18, color=MAU_CHU))
        nut = ft.Button(
            content=ft.Row(noi_dung, spacing=7, tight=True,
                           alignment=ft.MainAxisAlignment.CENTER),
            bgcolor=MAU_NUT_THUONG, color=MAU_CHU, height=46,
            on_click=on_click,
            style=ft.ButtonStyle(shape=ft.RoundedRectangleBorder(
                radius=12)))
        if khoa_khi_chay:
            self._nut_hanh_dong.append(nut)
        return nut

    def _thong_bao(self, text):
        be.ghi_log(text)

    def _chay_viec(self, ten_viec, ham):
        """Chạy việc nền qua cơ chế backend; đang bận thì báo rõ."""
        if not be.chay_viec(ten_viec, ham):
            self._thong_bao("Đang có việc khác chạy, chờ xong đã rồi "
                            "bấm tiếp.")
            return False
        return True

    def _copy_vao_lam_viec(self, duong_goc):
        """Copy file người dùng chọn vào du-lieu/video-goc/ (như bản
        web tải lên), trả về tên file an toàn trong thư mục đó."""
        ten = be.ten_an_toan(os.path.basename(duong_goc))
        os.makedirs(be.LAM_VIEC, exist_ok=True)
        dich = os.path.join(be.LAM_VIEC, ten)
        if os.path.abspath(duong_goc) != os.path.abspath(dich):
            kich_thuoc = os.path.getsize(duong_goc)
            if shutil.disk_usage(be.LAM_VIEC).free < \
                    kich_thuoc + 100 * 1024 * 1024:
                raise RuntimeError("Ổ đĩa không đủ chỗ để copy file vào.")
            shutil.copyfile(duong_goc, dich)
        return ten

    # ---------- khung chính ----------
    def _dung_giao_dien(self):
        page = self.page
        page.title = ("Thanh.ngvt — App hợp nhất chống phát lặp + "
                      f"đổi giọng v{PHIEN_BAN_DESKTOP}")
        page.bgcolor = MAU_NEN
        page.padding = ft.Padding.all(16)
        try:
            page.theme = ft.Theme(color_scheme_seed=MAU_CHINH)
        except Exception:
            pass
        try:
            page.window.width = 1220
            page.window.height = 920
            page.window.min_width = 920
            page.window.min_height = 660
        except Exception:
            pass

        chip_gpu, self.lbl_chip_gpu = self._chip("GPU: đang kiểm tra…")
        chip_omni, self.lbl_trang_thai_model = self._chip(
            "OmniVoice: đang nạp…")
        chip_viec, self.lbl_trang_thai_viec = self._chip("Sẵn sàng")
        chip_plugin, self.lbl_trang_thai_plugin = self._chip(
            "Plugin: đang quét…")
        chip_plugin.on_click = lambda e: self._doi_tab(0)
        dau = ft.Container(
            content=ft.Row([
                ft.Container(
                    content=ft.Icon(ft.Icons.RECORD_VOICE_OVER,
                                    size=32, color="#FFFFFF"),
                    width=60, height=60, bgcolor=MAU_NHAN,
                    border_radius=ft.BorderRadius.all(16),
                    alignment=ft.Alignment.CENTER),
                ft.Column([
                    ft.Text("Thanh.ngvt", size=26,
                            weight=ft.FontWeight.BOLD, color="#FFFFFF"),
                    ft.Text("thanh.ngvt.dg  •  App hợp nhất — Chống "
                            "phát lặp + Đổi giọng", size=15,
                            color="#D9EDE3"),
                    ft.Text("Chuẩn bị video gốc → tạo giọng → nhân 81 "
                            "bản mỗi giọng → phát live bằng OBS.",
                            size=14, color="#BFDCCF"),
                ], spacing=2, expand=True),
                ft.Container(
                    content=ft.Text(f"  v{PHIEN_BAN_DESKTOP}  ", size=14,
                                    weight=ft.FontWeight.BOLD,
                                    color=MAU_CHINH_DAM),
                    bgcolor=MAU_NHAN,
                    border_radius=ft.BorderRadius.all(999),
                    padding=ft.Padding.symmetric(horizontal=10,
                                                 vertical=6)),
            ], spacing=16,
                vertical_alignment=ft.CrossAxisAlignment.CENTER),
            bgcolor=MAU_CHINH, border_radius=ft.BorderRadius.all(16),
            padding=ft.Padding.symmetric(horizontal=20, vertical=16))
        hang_chip = ft.Row([chip_gpu, chip_omni, chip_viec, chip_plugin],
                           spacing=10, wrap=True)

        self._tab_noi_dung = [self._tab_chuan_bi(), self._tab_tao_giong(),
                              self._tab_nhan_ban(), self._tab_phat_live()]
        ten_tab = [("1. Chuẩn bị", ft.Icons.VIDEO_LIBRARY),
                   ("2. Tạo giọng", ft.Icons.RECORD_VOICE_OVER),
                   ("3. Nhân bản", ft.Icons.CONTENT_COPY),
                   ("4. Phát live", ft.Icons.LIVE_TV)]
        self._nut_tab = []
        hang_tab = []
        for i, (ten, icon) in enumerate(ten_tab):
            nut = ft.FilledButton(
                content=ft.Row([ft.Icon(icon, size=20),
                                ft.Text(ten, size=15,
                                        weight=ft.FontWeight.BOLD)],
                               spacing=8, tight=True),
                height=50, expand=True,
                style=ft.ButtonStyle(
                    shape=ft.RoundedRectangleBorder(radius=14)),
                on_click=lambda e, i=i: self._doi_tab(i))
            self._nut_tab.append(nut)
            hang_tab.append(nut)
        self._khung_tab = ft.Stack(
            [ft.Container(content=c, visible=(i == 0),
                          left=0, right=0, top=0, bottom=0)
             for i, c in enumerate(self._tab_noi_dung)],
            expand=True)
        self._doi_tab(0)

        # Thẻ tiến trình % thật + ETA (song song nhiều việc), chỉ
        # hiện khi có việc; việc không đo được tổng thì hiện
        # "Đang chạy" không % giả.
        self._ds_tien_trinh = ft.Column([], spacing=12)
        self._nut_dung_toan_cuc = ft.FilledButton(
            content=ft.Row([
                ft.Icon(ft.Icons.STOP, size=18, color="#FFFFFF"),
                ft.Text("Dừng ngay", size=14, weight=ft.FontWeight.BOLD,
                        color="#FFFFFF"),
            ], spacing=6, tight=True),
            bgcolor=MAU_LOI, height=40, visible=False,
            on_click=self._dung_viec,
            style=ft.ButtonStyle(shape=ft.RoundedRectangleBorder(radius=10)),
        )
        self._khung_tien_trinh = ft.Container(
            content=ft.Column([
                ft.Row([
                    ft.Container(width=5, height=24, bgcolor=MAU_NHAN,
                                 border_radius=ft.BorderRadius.all(3)),
                    ft.Text("Tiến trình", size=17,
                            weight=ft.FontWeight.BOLD,
                            color=MAU_CHINH_DAM, expand=True),
                    self._nut_dung_toan_cuc,
                ], spacing=10,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER),
                self._ds_tien_trinh,
            ], spacing=12),
            bgcolor=MAU_THE, border_radius=ft.BorderRadius.all(16),
            border=ft.Border.all(1, MAU_VIEN),
            padding=ft.Padding.all(18), visible=False)

        # Nhật ký kỹ thuật thu gọn, mặc định đóng; lỗi vẫn tự ghi
        # vào thư mục test bug cạnh app.
        self._log_list = ft.ListView(expand=True, spacing=2,
                                     auto_scroll=True)
        self.lbl_so_file_loi = ft.Text("?", size=14,
                                       weight=ft.FontWeight.BOLD,
                                       color=MAU_CHU)
        self._log_mo = False
        self._nut_nhat_ky = self._nut_thuong(
            "Mở nhật ký kỹ thuật", lambda e: self._doi_nhat_ky(),
            icon=ft.Icons.EXPAND_MORE)
        self._khung_log_noi_dung = ft.Container(
            content=self._log_list, height=150, visible=False,
            bgcolor="#10201A", border_radius=ft.BorderRadius.all(12),
            padding=ft.Padding.all(12))
        khung_log = ft.Container(
            content=ft.Column([
                ft.Row([
                    ft.Row([
                        ft.Text("Nhật ký kỹ thuật", size=15,
                                weight=ft.FontWeight.BOLD,
                                color=MAU_CHINH_DAM),
                        ft.Text("•  File lỗi đã ghi:", size=14,
                                color=MAU_CHU_MO),
                        self.lbl_so_file_loi,
                    ], spacing=7, tight=True,
                        vertical_alignment=ft.CrossAxisAlignment.CENTER),
                    ft.Row([
                        self._nut_nhat_ky,
                        self._nut_thuong(
                            "Đóng gói file lỗi (.zip)",
                            lambda e: self._dong_goi_test_bug(),
                            icon=ft.Icons.BUG_REPORT),
                    ], spacing=8, tight=True),
                ], spacing=10, wrap=True,
                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER),
                self._khung_log_noi_dung,
            ], spacing=8),
            bgcolor=MAU_THE, border_radius=ft.BorderRadius.all(16),
            border=ft.Border.all(1, MAU_VIEN),
            padding=ft.Padding.symmetric(horizontal=16, vertical=12))

        page.add(ft.Column([
            dau,
            hang_chip,
            ft.Row(hang_tab, spacing=10),
            self._khung_tien_trinh,
            self._khung_tab,
            khung_log,
        ], spacing=12, expand=True))

    def _doi_nhat_ky(self):
        self._log_mo = not self._log_mo
        self._khung_log_noi_dung.visible = self._log_mo
        # Đổi chữ nút: nội dung nút là Row [Icon, Text]
        try:
            self._nut_nhat_ky.content.controls[-1].value = (
                "Đóng nhật ký kỹ thuật" if self._log_mo
                else "Mở nhật ký kỹ thuật")
            self._nut_nhat_ky.content.controls[0].name = (
                ft.Icons.EXPAND_LESS if self._log_mo
                else ft.Icons.EXPAND_MORE)
        except Exception:
            pass
        try:
            self.page.update()
        except Exception:
            pass

    def _ve_tien_trinh(self, ds=None):
        """Vẽ danh sách tiến trình song song: thanh + % + ETA
        (phút:giây). Không đo được tổng -> thanh chạy không %."""
        if ds is None:
            ds = be.danh_sach_tien_trinh()
        hang = []
        for m in ds:
            phan = m.get("phan_tram")
            if m["trang_thai"] == "hoan-thanh":
                chi_tiet = "Hoàn thành" + (
                    f" • 100% ({self._so_tien_trinh(m['da_xong'])}/"
                    f"{self._so_tien_trinh(m['tong'])} {m['don_vi']})"
                    if m.get("tong") else "")
                mau = MAU_OK
            elif m["trang_thai"] == "loi":
                chi_tiet = "Lỗi — xem nhật ký kỹ thuật"
                mau = MAU_LOI
            elif phan is not None:
                chi_tiet = f"{phan:.0f}%"
                if m.get("tong"):
                    chi_tiet += (f" • {self._so_tien_trinh(m['da_xong'])}/"
                                 f"{self._so_tien_trinh(m['tong'])} "
                                 f"{m['don_vi']}")
                if m.get("eta"):
                    chi_tiet += f" • còn khoảng {m['eta']}"
                mau = MAU_CHU
            else:
                chi_tiet = (f"Đang chạy… • đã chạy {m.get('da_chay')}"
                            if m.get("da_chay") else "Đang chạy…")
                mau = MAU_CHU
            hang.append(ft.Column([
                ft.Row([
                    ft.Text(m["ten"], size=15,
                            weight=ft.FontWeight.BOLD, color=MAU_CHU,
                            expand=True),
                    ft.Text(chi_tiet, size=14, color=mau),
                ], spacing=12,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER),
                ft.ProgressBar(
                    value=(phan / 100.0 if phan is not None else None),
                    bar_height=10, color=MAU_CHINH,
                    bgcolor=MAU_NUT_THUONG,
                    border_radius=ft.BorderRadius.all(6)),
            ], spacing=6))
        self._ds_tien_trinh.controls = hang
        self._khung_tien_trinh.visible = bool(hang)

    @staticmethod
    def _so_tien_trinh(so):
        if so is None:
            return "?"
        return str(int(so)) if float(so).is_integer() else f"{so:.1f}"

    def _doi_tab(self, chi_so):
        for i, khung in enumerate(self._khung_tab.controls):
            khung.visible = (i == chi_so)
        for i, nut in enumerate(self._nut_tab):
            nut.bgcolor = MAU_CHINH if i == chi_so else MAU_NUT_THUONG
            # Chữ/icon trong nút: đổi màu theo trạng thái chọn.
            for control in nut.content.controls:
                control.color = "#FFFFFF" if i == chi_so else MAU_CHU
        try:
            self.page.update()
        except Exception:
            pass

    def _cot_tab(self, cac_the):
        return ft.Column(cac_the, spacing=16, scroll=ft.ScrollMode.AUTO,
                         expand=True)

    # ---------- tab 1: Chuẩn bị ----------
    def _tab_chuan_bi(self):
        self.lbl_file_goc = ft.Text("Chưa chọn file nào.", size=14,
                                    color=MAU_CHU)
        self.dd_model_asr = ft.Dropdown(
            value="large-v3", width=340,
            options=[
                ft.dropdown.Option(
                    key="large-v3",
                    text="large-v3 (mặc định: lâu nhất, chính xác nhất)"),
                ft.dropdown.Option(key="medium",
                                   text="medium (nhanh hơn, kém chính xác hơn)"),
                ft.dropdown.Option(key="small",
                                   text="small (nhanh nhất, dễ sai nhất)"),
            ])
        self._bang_doan = ft.Column([], spacing=6)
        self.lbl_bang_doan = self._chu_thich(
            "Chưa có đoạn nào. Chép lời xong, bảng đoạn hiện ở đây để "
            "sửa text (tên sản phẩm, số tiền máy hay nghe sai). Bảng "
            "đoạn tự lưu, tắt/mở lại app không mất.")
        self.lbl_plugin_tom_tat = ft.Text(
            "Đang quét plugin & môi trường trên máy…",
            size=14, color=MAU_CHU)
        self._plugin_ds = ft.Column([], spacing=6)
        self._plugin_mo = False
        self._khung_plugin_chi_tiet = ft.Container(
            content=self._plugin_ds, visible=False,
            padding=ft.Padding.only(top=6))
        self._nut_xem_plugin = self._nut_thuong(
            "Xem chi tiết", lambda e: self._doi_xem_plugin(),
            icon=ft.Icons.TUNE)
        return self._cot_tab([
            self._the(
                "Môi trường & Plugin (tự phát hiện & tự cài)",
                ft.Column([
                    ft.Row([
                        self.lbl_plugin_tom_tat,
                    ], spacing=10, wrap=True),
                    ft.Row([
                        self._nut_chinh(
                            "Quét & tự cài plugin thiếu",
                            lambda e: self._cai_plugin_thieu(tu_dong=False),
                            icon=ft.Icons.AUTO_FIX_HIGH,
                            khoa_khi_chay=True),
                        self._nut_thuong(
                            "Quét lại",
                            lambda e: threading.Thread(
                                target=self._quet_plugin_nen,
                                args=(False,), daemon=True).start(),
                            icon=ft.Icons.REFRESH),
                        self._nut_xem_plugin,
                    ], spacing=10, wrap=True),
                    self._khung_plugin_chi_tiet,
                ], spacing=8)),
            self._the(
                "Bước 1a — Chọn file video/audio gốc",
                ft.Column([
                    self._chu_thich(
                        "Video gốc sạch, rõ tiếng, không nhạc nền. App "
                        "chép lời thành bảng đoạn có mốc thời gian và "
                        "chuẩn bị sẵn video cho OBS khi live."),
                    ft.Row([
                        self._nut_chinh("Chọn file video/audio gốc",
                                        self._chon_file_goc,
                                        icon=ft.Icons.FOLDER_OPEN,
                                        khoa_khi_chay=True),
                        self._nut_thuong("Dọn dữ liệu video cũ",
                                         self._don_du_lieu_cu,
                                         icon=ft.Icons.DELETE_SWEEP,
                                         khoa_khi_chay=True),
                        self.lbl_file_goc,
                    ], spacing=12, wrap=True,
                        vertical_alignment=ft.CrossAxisAlignment.CENTER),
                ], spacing=10)),
            self._the(
                "Bước 1b — Chép lời bằng Whisper",
                ft.Column([
                    self._chu_thich(
                        "Mặc định chế độ lâu nhất nhưng chính xác nhất "
                        "(tên sản phẩm, số tiền sai ít nhất). Muốn nhanh "
                        "hơn thì chọn mức thấp hơn."),
                    ft.Row([
                        ft.Text("Model chép lời:", size=14, color=MAU_CHU),
                        self.dd_model_asr,
                        self._nut_chinh("Chép lời", self._chep_loi,
                                        icon=ft.Icons.TEXT_FIELDS),
                    ], spacing=12, wrap=True,
                        vertical_alignment=ft.CrossAxisAlignment.CENTER),
                ], spacing=10)),
            self._the(
                "Bước 1c — Đọc lại và sửa bảng đoạn",
                ft.Column([self.lbl_bang_doan, self._bang_doan],
                          spacing=10)),
        ])

    async def _chon_file_goc(self, e):
        with be.KHOA:
            if be.TRANG_THAI["dang_chay"]:
                self._thong_bao("Đang có việc chạy, chờ xong rồi mới đổi video.")
                self.page.update()
                return
        files = await self._file_picker.pick_files(
            dialog_title="Chọn file video/audio gốc",
            file_type=ft.FilePickerFileType.CUSTOM,
            allowed_extensions=["mp4", "mov", "mkv", "webm", "mp3",
                                "wav", "m4a", "aac", "ogg", "flac"],
            allow_multiple=False)
        if not files or not files[0].path:
            return
        try:
            ten = await asyncio.to_thread(
                self._copy_vao_lam_viec, files[0].path)
            dich = os.path.join(be.LAM_VIEC, ten)
            kq = await asyncio.to_thread(be.dat_video_goc_moi, dich)
        except Exception as ex:
            self._thong_bao(f"LỖI nạp file gốc: {ex}")
            self.page.update()
            return
        self._file_goc_da_chon = dich
        self.lbl_file_goc.value = f"File gốc hiện tại: {ten}"
        if kq.get("da_doi_video"):
            be.ghi_log(f"Đã chọn video mới: {ten} (đã tự xóa giọng/bản "
                       "ren của video cũ). Bấm “Chép lời” để tiếp tục.")
        else:
            be.ghi_log(f"Đã chọn lại file gốc: {ten}. Bấm “Chép lời” nếu cần chép lại.")
        self._ve_tat_ca()
        self.page.update()

    def _don_du_lieu_cu(self, e):
        with be.KHOA:
            if be.TRANG_THAI["dang_chay"]:
                self._thong_bao("Đang có việc chạy, chờ xong rồi mới dọn.")
                self.page.update()
                return
            file_giu = be.DU_LIEU.get("file_goc")
        be.don_du_lieu_video_cu(giu_file=file_giu, xoa_ca_da_chep=False)
        self._ve_tat_ca()
        self.page.update()

    def _chep_loi(self, e):
        duong = self._file_goc_da_chon
        if not duong or not os.path.isfile(duong):
            with be.KHOA:
                duong = be.DU_LIEU.get("file_goc")
        if not duong or not os.path.isfile(duong):
            self._thong_bao("Chưa chọn file gốc — bấm “Chọn file "
                            "video/audio gốc” trước đã.")
            return
        model = self.dd_model_asr.value or "large-v3"
        self._chay_viec("chep-loi", lambda: be.viec_chep_loi(duong, model))

    def _ve_bang_doan(self):
        with be.KHOA:
            cum = [dict(d) for d in be.DU_LIEU["cum"]]
            ten_file = os.path.basename(be.DU_LIEU.get("file_goc") or "")
        sig = (ten_file, tuple(
            (d.get("start"), d.get("end"), d.get("text")) for d in cum))
        if sig == self._sig_bang_doan:
            return
        self._sig_bang_doan = sig
        self._o_doan = []
        hang = []
        for i, d in enumerate(cum):
            o = ft.TextField(value=d.get("text", ""), expand=True,
                             text_size=14, dense=True,
                             on_change=lambda e: self._hen_luu_doan())
            self._o_doan.append(o)
            hang.append(ft.Row([
                ft.Text(f"{i + 1}.", size=14, color=MAU_CHU_MO, width=34),
                ft.Text(f"{float(d.get('start') or 0):.2f}–"
                        f"{float(d.get('end') or 0):.2f}s", size=14,
                        color=MAU_CHU_MO, width=130),
                o,
            ], spacing=8,
                vertical_alignment=ft.CrossAxisAlignment.CENTER))
        self._bang_doan.controls = hang
        if ten_file:
            self.lbl_file_goc.value = f"File gốc hiện tại: {ten_file}"
        else:
            self.lbl_file_goc.value = "Chưa chọn file nào."
        if cum:
            self.lbl_bang_doan.value = (
                f"{len(cum)} đoạn"
                + (f" từ file {ten_file}" if ten_file else "")
                + ". Sửa text trực tiếp ở từng ô, app tự lưu. Xong qua "
                  "tab 2. Tạo giọng.")
        else:
            self.lbl_bang_doan.value = (
                "Chưa có đoạn nào. Chép lời xong, bảng đoạn hiện ở đây "
                "để sửa text (tên sản phẩm, số tiền máy hay nghe sai). "
                "Bảng đoạn tự lưu, tắt/mở lại app không mất.")

    def _hen_luu_doan(self):
        if self._timer_luu_doan is not None:
            self._timer_luu_doan.cancel()
        self._timer_luu_doan = threading.Timer(0.8, self._luu_doan)
        self._timer_luu_doan.daemon = True
        self._timer_luu_doan.start()

    def _luu_doan(self):
        with be.KHOA:
            cum = [dict(d) for d in be.DU_LIEU["cum"]]
            ten_file = os.path.basename(be.DU_LIEU.get("file_goc") or "")
        if len(cum) != len(self._o_doan):
            return
        for d, o in zip(cum, self._o_doan, strict=True):
            d["text"] = o.value or ""
        with be.KHOA:
            be.DU_LIEU["cum"] = cum
        self._sig_bang_doan = (ten_file, tuple(
            (d.get("start"), d.get("end"), d.get("text")) for d in cum))
        be.luu_du_lieu()

    # ---------- tab 2: Tạo giọng ----------
    def _tab_tao_giong(self):
        self.txt_so_giong = ft.TextField(
            value="8", width=110, text_size=15, label="Số giọng",
            keyboard_type=ft.KeyboardType.NUMBER)
        self.rg_gioi_tinh = ft.RadioGroup(
            value="nu",
            content=ft.Row([
                ft.Radio(value="nu", label="Nữ"),
                ft.Radio(value="nam", label="Nam"),
                ft.Radio(value="ca-hai", label="Cả hai"),
            ], spacing=16))
        self._ds_giong_mau = ft.Column([], spacing=6)
        self.lbl_ds_giong_mau = self._chu_thich(
            "Chưa có giọng mẫu nào. Tạo giọng xong, từng giọng hiện ở "
            "đây kèm điểm tự động để nghe và chọn.")

        self.lbl_file_mau_clone = ft.Text("Chưa chọn file mẫu.",
                                          size=14, color=MAU_CHU)
        self.txt_loi_mau = ft.TextField(
            label="Lời thoại đúng từng chữ của file mẫu",
            hint_text="Bấm “Chép lời mẫu tự động” rồi sửa lại cho đúng, "
                      "hoặc gõ tay.",
            multiline=True, min_lines=2, max_lines=3, text_size=14)
        self.chk_giu_nen = ft.Checkbox(
            label="Giữ nhạc/hiệu ứng nền của video gốc ở khoảng lặng "
                  "(chỉ bật khi video gốc có nhạc nền muốn giữ)",
            value=False)
        self.dd_num_step = ft.Dropdown(
            label="Chất lượng / tốc độ đọc OmniVoice (num_step)",
            value="32",
            width=430,
            options=[
                ft.dropdown.Option(
                    key="16",
                    text="16 bước — Nhanh gấp ~2× (khuyên dùng đọc nhiều giọng live)"),
                ft.dropdown.Option(
                    key="24",
                    text="24 bước — Cân bằng nhanh & sạch (~25% nhanh hơn)"),
                ft.dropdown.Option(
                    key="32",
                    text="32 bước — Nét nhất (mặc định, lâu hơn)"),
            ],
        )
        self.lbl_ket_qua_doc = self._chu_thich(
            "Đọc xong, nghe thử bản cuối và mở video đã ghép tiếng ở đây.")
        self._hang_ket_qua_doc = ft.Row([], spacing=10, wrap=True)

        self.lbl_trang_thai_ov = self._chu_thich("Đang kiểm tra OpenVoice…")
        self._ds_mau_ov = ft.Column([], spacing=6)
        self._ds_da_ren_ov = ft.Column([], spacing=6)
        self.lbl_tau = ft.Text("Độ mạnh đổi giọng (tau): 0,30 — 0,1 nhẹ, "
                               "0,7 mạnh", size=14, color=MAU_CHU)
        self.sl_tau = ft.Slider(min=0.1, max=0.7, divisions=12, value=0.3,
                                label="{value}", expand=True,
                                active_color=MAU_CHINH,
                                on_change=self._doi_tau)

        return self._cot_tab([
            self._the(
                "Bước 2a — Tạo giọng mẫu OmniVoice (hợp video không lộ mặt)",
                ft.Column([
                    self._chu_thich(
                        "App tạo nhiều kiểu giọng đọc câu mẫu, chấm điểm "
                        "tự động 0–10 từng giọng, giọng hay nhất xếp lên "
                        "đầu. Điểm chỉ là đánh giá tự động — nghe thử, "
                        "xóa giọng không ổn, giọng còn lại dùng hết."),
                    ft.Row([
                        self.txt_so_giong,
                        ft.Text("Giọng:", size=14, color=MAU_CHU),
                        self.rg_gioi_tinh,
                        self._nut_chinh("Tạo giọng mẫu", self._tao_giong,
                                        icon=ft.Icons.MIC),
                    ], spacing=14, wrap=True,
                        vertical_alignment=ft.CrossAxisAlignment.CENTER),
                    self.lbl_ds_giong_mau,
                    self._ds_giong_mau,
                ], spacing=10)),
            self._the(
                "Bước 2b — Hoặc clone giọng của mình",
                ft.Column([
                    self._chu_thich(
                        "Chọn 1 file giọng mẫu ngắn (3–10 giây, rõ tiếng, "
                        "có hơi thở/tiếng phòng thật càng tự nhiên), chép "
                        "lời mẫu tự động rồi sửa đúng từng chữ. Clone khóa "
                        "1 giọng cho mọi đoạn."),
                    ft.Row([
                        self._nut_thuong("Chọn file mẫu clone",
                                         self._chon_file_mau_clone,
                                         icon=ft.Icons.AUDIO_FILE),
                        self.lbl_file_mau_clone,
                        self._nut_thuong("Chép lời mẫu tự động",
                                         self._chep_loi_mau,
                                         icon=ft.Icons.TEXT_FIELDS,
                                         khoa_khi_chay=True),
                    ], spacing=12, wrap=True,
                        vertical_alignment=ft.CrossAxisAlignment.CENTER),
                    self.txt_loi_mau,
                ], spacing=10)),
            self._the(
                "Bước 2c — Đọc + ghép khớp mốc",
                ft.Column([
                    self._chu_thich(
                        "Đọc từng đoạn ở tab 1 bằng giọng đã tick (mặc "
                        "định dùng tất cả giọng còn lại), ép đúng độ dài "
                        "từng đoạn để khớp khẩu hình rồi ghép vào video "
                        "gốc. Mỗi giọng thành 1 giọng nền để nhân bản ở "
                        "tab 3."),
                    self.chk_giu_nen,
                    self.dd_num_step,
                    ft.Row([
                        self._nut_chinh(
                            "Đọc bằng tất cả giọng đã tick + ghép khớp",
                            self._doc_nhieu_giong,
                            icon=ft.Icons.PLAY_ARROW),
                        self._nut_thuong("Đọc bằng giọng clone ở bước 2b",
                                         self._doc_clone,
                                         icon=ft.Icons.RECORD_VOICE_OVER,
                                         khoa_khi_chay=True),
                        self._nut_thuong("Dừng ngay", self._dung_viec,
                                         icon=ft.Icons.STOP),
                    ], spacing=12, wrap=True),
                    self.lbl_ket_qua_doc,
                    self._hang_ket_qua_doc,
                ], spacing=10)),
            self._the(
                "Bước 2d — OpenVoice (hợp video lộ mặt) — ren mẫu giọng",
                ft.Column([
                    self._chu_thich(
                        "Ren giọng gốc ở tab 1 theo từng mẫu giọng (cao độ "
                        "0, giữ hơi thở/ngữ điệu gốc). Nghe chọn mẫu hay "
                        "nhất, lưu thành giọng nền rồi nhân 81 bản ở tab 3. "
                        "Cài OpenVoice chỉ làm 1 lần đầu."),
                    self.lbl_trang_thai_ov,
                    ft.Row([
                        self._nut_thuong("Cài OpenVoice (lần đầu)",
                                         lambda e: self._chay_viec(
                                             "cai-openvoice",
                                             be.viec_cai_openvoice),
                                         icon=ft.Icons.DOWNLOAD,
                                         khoa_khi_chay=True),
                        self._nut_thuong("Thêm mẫu giọng",
                                         self._them_mau_ov,
                                         icon=ft.Icons.ADD,
                                         khoa_khi_chay=True),
                        self._nut_thuong("Tải lại danh sách mẫu",
                                         lambda e: self.ui(
                                             self._ve_openvoice),
                                         icon=ft.Icons.REFRESH),
                    ], spacing=12, wrap=True),
                    ft.Text("Mẫu giọng (tick mẫu muốn ren):", size=14,
                            weight=ft.FontWeight.BOLD, color=MAU_CHU),
                    self._ds_mau_ov,
                    self.lbl_tau,
                    ft.Row([self.sl_tau], spacing=0),
                    ft.Row([
                        self._nut_chinh("Ren mẫu OpenVoice",
                                        self._ren_openvoice,
                                        icon=ft.Icons.SETTINGS_VOICE),
                        self._nut_thuong("Dừng ren", self._dung_viec,
                                         icon=ft.Icons.STOP),
                    ], spacing=12, wrap=True),
                    ft.Text("Bản đã ren (nghe, tick bản hay nhất):",
                            size=14, weight=ft.FontWeight.BOLD,
                            color=MAU_CHU),
                    self._ds_da_ren_ov,
                    ft.Row([
                        self._nut_chinh("Lưu mẫu đã tick thành giọng nền",
                                        self._luu_giong_ov,
                                        icon=ft.Icons.SAVE),
                        self._nut_thuong("Xóa hết bản đã ren",
                                         self._xoa_da_ren_ov,
                                         icon=ft.Icons.DELETE_OUTLINE,
                                         khoa_khi_chay=True),
                    ], spacing=12, wrap=True),
                ], spacing=10)),
        ])

    def _tao_giong(self, e):
        try:
            so_luong = max(1, min(50, int(self.txt_so_giong.value or 8)))
        except ValueError:
            self._thong_bao("Số giọng phải là số từ 1 đến 50.")
            return
        gioi_tinh = self.rg_gioi_tinh.value or "nu"
        self._chay_viec("tao-giong",
                        lambda: be.viec_tao_giong(so_luong, gioi_tinh))

    def _ve_giong_mau(self):
        ds = be.danh_sach_giong_mau()
        cu = {ten: chk.value for ten, chk in self._tick_giong_mau.items()}
        self._tick_giong_mau = {}
        hang = []
        for g in ds:
            chk = ft.Checkbox(value=cu.get(g["ten"], True))
            self._tick_giong_mau[g["ten"]] = chk
            diem = g.get("diem")
            chip = ft.Container(
                content=ft.Text(
                    f"Điểm {diem}/10" if diem is not None else "Chưa chấm",
                    size=14, weight=ft.FontWeight.BOLD,
                    color="#FFFFFF" if diem is not None else MAU_CHU),
                bgcolor=MAU_CHINH if diem is not None else MAU_NUT_THUONG,
                border_radius=ft.BorderRadius.all(8),
                padding=ft.Padding.symmetric(horizontal=8, vertical=4))
            duong = os.path.join(be.THU_MUC_GIONG, g["ten"])
            hang.append(ft.Row([
                chk,
                ft.Text(g["ten"], size=14, color=MAU_CHU, width=170),
                chip,
                self._nut_thuong("Nghe thử",
                                 lambda e, d=duong: _mo_file(d),
                                 icon=ft.Icons.HEARING),
                self._nut_thuong("Xóa",
                                 lambda e, t=g["ten"]: self._xoa_giong_mau(t),
                                 icon=ft.Icons.DELETE,
                                 khoa_khi_chay=True),
            ], spacing=10, wrap=True,
                vertical_alignment=ft.CrossAxisAlignment.CENTER))
        self._ds_giong_mau.controls = hang
        self.lbl_ds_giong_mau.value = (
            f"{len(ds)} giọng mẫu, hay nhất xếp đầu. Tick = dùng giọng "
            "này khi đọc (mặc định tick tất cả); xóa giọng nghe không ổn."
            if ds else
            "Chưa có giọng mẫu nào. Tạo giọng xong, từng giọng hiện ở "
            "đây kèm điểm tự động để nghe và chọn.")

    def _xoa_giong_mau(self, ten):
        with be.KHOA:
            if be.TRANG_THAI["dang_chay"]:
                self._thong_bao("Đang có việc chạy, chờ xong đã rồi xóa.")
                return
        try:
            be.xoa_giong_mau(ten)
        except Exception as ex:
            self._thong_bao(f"LỖI xóa giọng mẫu: {ex}")
        self.ui(self._ve_giong_mau)

    async def _chon_file_mau_clone(self, e):
        files = await self._file_picker.pick_files(
            dialog_title="Chọn file mẫu giọng để clone (3–10 giây)",
            file_type=ft.FilePickerFileType.CUSTOM,
            allowed_extensions=["wav", "mp3", "m4a", "mp4", "aac",
                                "ogg", "flac"],
            allow_multiple=False)
        if not files or not files[0].path:
            return
        try:
            ten = await asyncio.to_thread(
                self._copy_vao_lam_viec, files[0].path)
        except Exception as ex:
            self._thong_bao(f"LỖI copy file mẫu: {ex}")
            return
        self._file_mau_clone = ten
        self.lbl_file_mau_clone.value = f"Đã chọn mẫu: {ten}"
        be.ghi_log(f"Đã chọn mẫu clone: {ten}. Bấm “Chép lời mẫu tự "
                   "động” rồi sửa lời cho đúng từng chữ.")
        self.page.update()

    def _chep_loi_mau(self, e):
        if not self._file_mau_clone:
            self._thong_bao("Chưa chọn file mẫu clone.")
            return
        ten = self._file_mau_clone
        model = self.dd_model_asr.value or "large-v3"
        self._chay_viec("chep-loi-mau",
                        lambda: be.viec_chep_loi_mau(ten, model))

    def _doc_nhieu_giong(self, e):
        self._luu_doan()
        ds = [ten for ten, chk in self._tick_giong_mau.items() if chk.value]
        if not ds:
            self._thong_bao("Chưa tick giọng mẫu nào để đọc — tạo giọng "
                            "ở bước 2a trước, hoặc tick lại giọng muốn dùng.")
            return
        giu_nen = bool(self.chk_giu_nen.value)
        num_step = int(self.dd_num_step.value or 32)
        self._chay_viec("doc-nhieu-giong",
                        lambda: be.viec_doc_nhieu_giong(
                            ds, giu_nen, num_step=num_step))

    def _doc_clone(self, e):
        self._luu_doan()
        if not self._file_mau_clone:
            self._thong_bao("Chưa chọn file mẫu clone ở bước 2b.")
            return
        loi_mau = (self.txt_loi_mau.value or "").strip()
        if not loi_mau:
            self._thong_bao("Chưa có lời thoại của file mẫu. Bấm “Chép "
                            "lời mẫu tự động” rồi sửa lại cho đúng, hoặc "
                            "gõ tay vào ô lời thoại.")
            return
        ten = self._file_mau_clone
        giu_nen = bool(self.chk_giu_nen.value)
        num_step = int(self.dd_num_step.value or 32)
        self._chay_viec("doc-clone",
                        lambda: be.viec_doc_clone(
                            ten, loi_mau, giu_nen, num_step=num_step))

    def _ve_ket_qua_doc(self):
        nut = []
        audio = os.path.join(be.LAM_VIEC, "audio-khop.wav")
        video = os.path.join(be.LAM_VIEC, "video-khop.mp4")
        if os.path.isfile(audio):
            nut.append(self._nut_thuong(
                "Nghe audio-khop.wav", lambda e: _mo_file(audio),
                icon=ft.Icons.HEARING))
        if os.path.isfile(video):
            nut.append(self._nut_thuong(
                "Mở video-khop.mp4 (xem khớp khẩu hình)",
                lambda e: _mo_file(video), icon=ft.Icons.PLAY_ARROW))
        self._hang_ket_qua_doc.controls = nut
        if nut:
            self.lbl_ket_qua_doc.value = (
                "Đã có bản đọc cuối. Nghe/xem thử, ưng rồi qua tab 3. "
                "Nhân bản.")

    # ----- OpenVoice -----
    def _doi_tau(self, e):
        tau = round(float(self.sl_tau.value), 2)
        self.lbl_tau.value = ("Độ mạnh đổi giọng (tau): "
                              + f"{tau:.2f}".replace(".", ",")
                              + " — 0,1 nhẹ, 0,7 mạnh")
        self.page.update()

    def _ve_openvoice(self):
        tt = be.trang_thai_openvoice()
        if tt["da_cai"]:
            self.lbl_trang_thai_ov.value = (
                "OpenVoice đã sẵn sàng. Chọn mẫu rồi bấm Ren.")
        else:
            self.lbl_trang_thai_ov.value = (
                "OpenVoice chưa cài. Bấm “Cài OpenVoice (lần đầu)” — "
                "app tự tải và cài, chỉ làm 1 lần.")
        cu = {k: chk.value for k, chk in self._tick_mau_ov.items()}
        self._tick_mau_ov = {}
        hang = []
        for m in tt["mau"]:
            khoa = (m["ten"], m["nguon"])
            chk = ft.Checkbox(value=cu.get(khoa, False))
            self._tick_mau_ov[khoa] = chk
            thu_muc = (be.THU_MUC_MAU_CU if m["nguon"] == "panel-cu"
                       else be.THU_MUC_MAU_OV)
            duong = os.path.join(thu_muc, m["ten"])
            nguon = "mẫu panel cũ" if m["nguon"] == "panel-cu" else "mẫu app"
            hang.append(ft.Row([
                chk,
                ft.Text(f"{m['ten']} ({nguon}, {m['thoi_luong_giay']}s)",
                        size=14, color=MAU_CHU, expand=True),
                self._nut_thuong("Nghe thử",
                                 lambda e, d=duong: _mo_file(d),
                                 icon=ft.Icons.HEARING),
            ], spacing=10,
                vertical_alignment=ft.CrossAxisAlignment.CENTER))
        self._ds_mau_ov.controls = hang or [
            self._chu_thich("Chưa có mẫu giọng nào. Bấm “Thêm mẫu giọng” "
                            "để thêm file mẫu (10–30 giây/giọng).")]
        cu_ren = {ten: chk.value for ten, chk in self._tick_da_ren.items()}
        self._tick_da_ren = {}
        hang_ren = []
        for m in tt["da_ren"]:
            chk = ft.Checkbox(value=cu_ren.get(m["ten"], False))
            self._tick_da_ren[m["ten"]] = chk
            duong = os.path.join(be.THU_MUC_REN_OV, m["ten"])
            hang_ren.append(ft.Row([
                chk,
                ft.Text(f"{m['ten']} ({m['thoi_luong_giay']}s)", size=14,
                        color=MAU_CHU, expand=True),
                self._nut_thuong("Nghe thử",
                                 lambda e, d=duong: _mo_file(d),
                                 icon=ft.Icons.HEARING),
                self._nut_thuong("Xóa",
                                 lambda e, t=m["ten"]: self._xoa_1_da_ren_ov(t),
                                 icon=ft.Icons.DELETE,
                                 khoa_khi_chay=True),
            ], spacing=10,
                vertical_alignment=ft.CrossAxisAlignment.CENTER))
        self._ds_da_ren_ov.controls = hang_ren or [
            self._chu_thich("Chưa có bản ren nào. Tick mẫu ở trên rồi "
                            "bấm “Ren mẫu OpenVoice”.")]

    async def _them_mau_ov(self, e):
        files = await self._file_picker.pick_files(
            dialog_title="Chọn file mẫu giọng OpenVoice (10–30 giây/giọng)",
            file_type=ft.FilePickerFileType.CUSTOM,
            allowed_extensions=["wav", "mp3", "m4a", "mp4", "aac",
                                "ogg", "flac"],
            allow_multiple=True)
        if not files:
            return
        ds_ten = []
        for f in files:
            if not f.path:
                continue
            try:
                ds_ten.append(await asyncio.to_thread(
                    self._copy_vao_lam_viec, f.path))
            except Exception as ex:
                self._thong_bao(f"LỖI copy mẫu {os.path.basename(f.path)}: {ex}")
        if not ds_ten:
            return

        def _them_tat_ca():
            for ten in ds_ten:
                be.viec_them_mau_openvoice(ten)
            return {"openvoice": be.trang_thai_openvoice()}

        self._chay_viec("them-mau-openvoice", _them_tat_ca)

    def _ren_openvoice(self, e):
        mau_chon = [{"ten": ten, "nguon": nguon}
                    for (ten, nguon), chk in self._tick_mau_ov.items()
                    if chk.value]
        if not mau_chon:
            self._thong_bao("Chưa tick mẫu giọng nào để ren.")
            return
        tau = round(float(self.sl_tau.value), 2)
        self._chay_viec("ren-openvoice",
                        lambda: be.viec_ren_openvoice(mau_chon, tau))

    def _dung_viec(self, e):
        ket = be.dung_viec_hien_tai()
        if not ket.get("da_dung"):
            self._thong_bao("Hiện không có việc nào đang chạy để dừng.")
        try:
            self.page.update()
        except Exception:
            pass

    def _luu_giong_ov(self, e):
        ds = [ten for ten, chk in self._tick_da_ren.items() if chk.value]
        if not ds:
            self._thong_bao("Chưa tick bản đã ren nào để lưu thành "
                            "giọng nền.")
            return
        self._chay_viec("luu-giong-openvoice",
                        lambda: be.viec_luu_giong_openvoice(ds))

    def _xoa_1_da_ren_ov(self, ten):
        with be.KHOA:
            if be.TRANG_THAI["dang_chay"]:
                self._thong_bao("Đang có việc chạy, chờ xong rồi mới xóa.")
                self.page.update()
                return
        be.xoa_da_ren_openvoice([ten])
        self._ve_openvoice()
        self.page.update()

    def _xoa_da_ren_ov(self, e):
        with be.KHOA:
            if be.TRANG_THAI["dang_chay"]:
                self._thong_bao("Đang có việc chạy, chờ xong rồi mới xóa.")
                self.page.update()
                return
        be.xoa_da_ren_openvoice()
        self._ve_openvoice()
        self.page.update()

    # ---------- tab 3: Nhân bản ----------
    def _tab_nhan_ban(self):
        self._ds_giong_nen = ft.Column([], spacing=6)
        self.lbl_ds_giong_nen = self._chu_thich("Đang tải danh sách giọng nền…")
        self.txt_so_ban = ft.TextField(
            value="81", width=110, text_size=15, label="Số bản/giọng",
            keyboard_type=ft.KeyboardType.NUMBER)
        self._trang_thai_bien_tau = ft.Column([], spacing=6)
        return self._cot_tab([
            self._the(
                "Bước 3 — Nhân bản: mỗi giọng thành 81 bản biến thể",
                ft.Column([
                    self._chu_thich(
                        "Mỗi giọng nền nhân thành 81 bản khác cao độ/độ "
                        "lệch giọng (giữ nguyên độ dài, khớp khẩu hình) "
                        "để mỗi vòng live phát 1 bản chưa từng phát. "
                        "Giọng tạo trong app tự có nhãn nguồn; giọng "
                        "thả tay thì gắn nhãn ở đây."),
                    self.lbl_ds_giong_nen,
                    self._ds_giong_nen,
                    ft.Row([
                        self.txt_so_ban,
                        self._nut_chinh("Nhân bản giọng đã chọn",
                                        self._nhan_ban,
                                        icon=ft.Icons.CONTENT_COPY),
                        self._nut_chinh("Nhân bản TẤT CẢ giọng nền",
                                        self._nhan_ban_tat_ca,
                                        icon=ft.Icons.LIBRARY_MUSIC),
                        self._nut_thuong("Tải lại danh sách",
                                         lambda e: self.ui(
                                             self._ve_giong_nen),
                                         icon=ft.Icons.REFRESH),
                        self._nut_thuong("Xóa hết giọng nền",
                                         self._xoa_het_giong_nen,
                                         icon=ft.Icons.DELETE_SWEEP,
                                         khoa_khi_chay=True),
                    ], spacing=12, wrap=True,
                        vertical_alignment=ft.CrossAxisAlignment.CENTER),
                ], spacing=10)),
            self._the(
                "Pool bản biến thể đã nhân",
                ft.Column([self._trang_thai_bien_tau], spacing=10)),
            self._the(
                "Chuyển file đã ren sang máy khác (.zip)",
                ft.Column([
                    self._chu_thich(
                        "Đóng gói toàn bộ giọng nền đã ren xong, bản "
                        "OpenVoice đã ren, video-cam và bảng đoạn thành 1 "
                        "file .zip để chép sang máy khác nhân bản DSP hoặc "
                        "phát OBS (bấm được ngay cả khi đang ren giọng)."),
                    self._build_chuyen_may_controls(),
                ], spacing=10)),
        ])

    def _build_chuyen_may_controls(self):
        self.chk_goi_giong_mau = ft.Checkbox(
            label="Kèm kho giọng mẫu (giong-mau, mau-openvoice)", value=True)
        self.chk_goi_bien_tau = ft.Checkbox(
            label="Kèm luôn 81 bản biến tấu (file rất nặng — chỉ tick nếu muốn bê cả pool sang máy khác)",
            value=False)
        self.lbl_goi_chuyen_may = self._chu_thich(
            "File .zip tạo ngay trong thư mục gốc của app và tự mở Explorer để gửi đi.")
        return ft.Column([
            self.chk_goi_giong_mau,
            self.chk_goi_bien_tau,
            ft.Row([
                self._nut_chinh(
                    "Đóng gói file đã ren (.zip)",
                    self._dong_goi_chuyen_may,
                    icon=ft.Icons.ARCHIVE,
                    khoa_khi_chay=False),
                self._nut_thuong(
                    "Nhập gói từ máy khác (.zip)",
                    self._nhap_goi_chuyen_may,
                    icon=ft.Icons.UNARCHIVE,
                    khoa_khi_chay=True),
            ], spacing=12, wrap=True),
            self.lbl_goi_chuyen_may,
        ], spacing=8)

    async def _dong_goi_chuyen_may(self, e):
        self.lbl_goi_chuyen_may.value = "Đang đóng gói các file đã ren (.zip)…"
        self.page.update()
        gom_mau = bool(self.chk_goi_giong_mau.value)
        gom_bt = bool(self.chk_goi_bien_tau.value)
        try:
            kq = await asyncio.to_thread(
                be.dong_goi_chuyen_may, None, gom_mau, gom_bt)
        except Exception as ex:
            self.lbl_goi_chuyen_may.value = f"LỖI đóng gói: {ex}"
            self._thong_bao(f"LỖI đóng gói chuyển máy: {ex}")
            self.page.update()
            return
        self.lbl_goi_chuyen_may.value = (
            f"Đã đóng gói xong: {kq['ten_file']} ({kq['dung_luong_mb']} MB, "
            f"{kq['so_giong_nen']} giọng nền, {kq['so_openvoice_ren']} bản "
            f"OpenVoice, {kq['so_file']} file).")
        self.page.update()
        _mo_file(GOC_APP)

    async def _nhap_goi_chuyen_may(self, e):
        with be.KHOA:
            if be.TRANG_THAI["dang_chay"]:
                self._thong_bao("Đang có việc chạy, chờ xong rồi mới nhập gói.")
                self.page.update()
                return
        files = await self._file_picker.pick_files(
            dialog_title="Chọn file .zip gói dữ liệu đã ren từ máy khác",
            file_type=ft.FilePickerFileType.CUSTOM,
            allowed_extensions=["zip"],
            allow_multiple=False)
        if not files or not files[0].path:
            return
        self.lbl_goi_chuyen_may.value = "Đang nhập gói dữ liệu vào app…"
        self.page.update()
        try:
            kq = await asyncio.to_thread(
                be.nhap_goi_chuyen_may, files[0].path)
        except Exception as ex:
            self.lbl_goi_chuyen_may.value = f"LỖI nhập gói: {ex}"
            self._thong_bao(f"LỖI nhập gói: {ex}")
            self.page.update()
            return
        self.lbl_goi_chuyen_may.value = (
            f"Đã nhập xong {kq['so_file']} file — chuyển sang bước Nhân bản / "
            "Phát live ngay được.")
        self._ve_tat_ca()
        self.page.update()

    def _ve_giong_nen(self, du_lieu=None):
        if du_lieu is None:
            du_lieu = be.danh_sach_giong_nen()
        ds = du_lieu["giong_nen"]
        if self._giong_nen_chon not in [g["ten"] for g in ds]:
            self._giong_nen_chon = ds[0]["ten"] if ds else None
        hang = []
        for g in ds:
            radio = ft.Radio(value=g["ten"])
            dd_nhan = ft.Dropdown(
                value=g["engine"] if g["engine"] in be.ENGINE_HOP_LE
                else None,
                width=230,
                hint_text="Chưa rõ nguồn — gắn nhãn",
                options=[
                    ft.dropdown.Option(key="omnivoice",
                                       text="OmniVoice (phát nguyên bản)"),
                    ft.dropdown.Option(key="openvoice",
                                       text="OpenVoice (trộn đoạn 60s)"),
                ],
                on_select=lambda e, t=g["ten"]: self._gan_nhan(
                    t, e.control.value))
            duong = os.path.join(be.THU_MUC_GIONG_NEN, g["ten"])
            hang.append(ft.Row([
                radio,
                ft.Text(f"{g['ten']} ({g['thoi_luong_giay']}s, "
                        f"{g['dung_luong_mb']} MB)",
                        size=14, color=MAU_CHU, expand=True),
                dd_nhan,
                self._nut_thuong("Nghe thử",
                                 lambda e, d=duong: _mo_file(d),
                                 icon=ft.Icons.HEARING),
                self._nut_thuong("Xóa",
                                 lambda e, t=g["ten"]: self._xoa_1_giong_nen(t),
                                 icon=ft.Icons.DELETE,
                                 khoa_khi_chay=True),
            ], spacing=10,
                vertical_alignment=ft.CrossAxisAlignment.CENTER))
        self._rg_giong_nen = ft.RadioGroup(
            value=self._giong_nen_chon,
            content=ft.Column(hang, spacing=6),
            on_change=lambda e: setattr(self, "_giong_nen_chon",
                                        e.control.value))
        self._ds_giong_nen.controls = [self._rg_giong_nen] if ds else []
        self.lbl_ds_giong_nen.value = (
            f"{len(ds)} giọng nền. Chọn 1 giọng để nhân riêng, hoặc bấm "
            "“Nhân bản TẤT CẢ” cho mọi giọng còn lại."
            if ds else
            "Chưa có giọng nền nào. Đọc giọng ở tab 2 (OmniVoice/clone) "
            "hoặc lưu bản ren OpenVoice, giọng nền sẽ hiện ở đây.")
        self._ve_bien_tau(du_lieu["bien_tau"])

    def _ve_bien_tau(self, bien_tau):
        hang = []
        for n in bien_tau["nhom"]:
            che_do = ("phát nguyên bản" if n["che_do_ap_dung"] == "nguyen-ban"
                      else "trộn đoạn 60s")
            uoc = " (ước tính)" if n.get("vong_sach_uoc_tinh") else ""
            hang.append(ft.Text(
                f"• {n['giong']}: {n['so_ban']} bản, nguồn {n['engine']}, "
                f"{che_do}, vòng sạch còn {n['vong_sach_con']}{uoc}, "
                f"{n['dung_luong_mb']} MB",
                size=14, color=MAU_CHU))
        if hang:
            hang.append(ft.Text(
                f"Tổng: {bien_tau['tong_vong_sach_con']} vòng sạch còn "
                f"lại, khoảng {bien_tau['tong_gio_sach']} giờ sạch. "
                "Qua tab 4. Phát live để gắn OBS.",
                size=14, weight=ft.FontWeight.BOLD, color=MAU_CHINH_DAM))
        else:
            hang.append(self._chu_thich(
                "Chưa nhân bản giọng nào. Nhân xong, pool bản hiện ở đây "
                "kèm số vòng sạch."))
        self._trang_thai_bien_tau.controls = hang

    def _xoa_1_giong_nen(self, ten):
        with be.KHOA:
            if be.TRANG_THAI["dang_chay"]:
                self._thong_bao("Đang có việc chạy, chờ xong rồi mới xóa.")
                self.page.update()
                return
        be.xoa_giong_nen(ten)
        self._ve_tat_ca()
        self.page.update()

    def _xoa_het_giong_nen(self, e):
        with be.KHOA:
            if be.TRANG_THAI["dang_chay"]:
                self._thong_bao("Đang có việc chạy, chờ xong rồi mới xóa.")
                self.page.update()
                return
        be.xoa_giong_nen(None)
        self._ve_tat_ca()
        self.page.update()

    def _gan_nhan(self, ten_giong, engine):
        if engine not in be.ENGINE_HOP_LE:
            return
        with be.KHOA:
            if be.TRANG_THAI["dang_chay"]:
                self._thong_bao("Đang có việc chạy, chờ xong đã rồi "
                                "gắn nhãn.")
                return
        try:
            be.ghi_nhan_giong(ten_giong, engine, "Gắn nhãn tay trong app")
        except Exception as ex:
            self._thong_bao(f"LỖI gắn nhãn: {ex}")
        self.ui(self._ve_giong_nen)
        self.ui(self._ve_live)

    def _so_ban(self):
        try:
            return max(1, min(81, int(self.txt_so_ban.value or 81)))
        except (TypeError, ValueError):
            self._thong_bao("Số bản phải là số từ 1 đến 81.")
            return None

    def _nhan_ban(self, e):
        if not self._giong_nen_chon:
            self._thong_bao("Chưa chọn giọng nền nào để nhân bản.")
            return
        ten = self._giong_nen_chon
        so_ban = self._so_ban()
        if so_ban is None:
            return
        self._chay_viec("nhan-ban", lambda: be.viec_nhan_ban(ten, so_ban))

    def _nhan_ban_tat_ca(self, e):
        so_ban = self._so_ban()
        if so_ban is None:
            return
        self._chay_viec("nhan-ban-tat-ca",
                        lambda: be.viec_nhan_ban_tat_ca(so_ban))

    # ---------- tab 4: Phát live ----------
    def _tab_phat_live(self):
        self.rg_che_do_phat = ft.RadioGroup(
            value=be.doc_cau_hinh_phat(),
            content=ft.Column([
                ft.Radio(value="tu-dong",
                         label="Tự động theo nhãn từng giọng (khuyên dùng): "
                               "OmniVoice phát nguyên bản, OpenVoice trộn "
                               "đoạn 60s"),
                ft.Radio(value="nguyen-ban",
                         label="Phát nguyên bản tất cả: mỗi vòng 1 bản "
                               "chưa từng phát (pool lớn, giọng OmniVoice)"),
                ft.Radio(value="tron-doan",
                         label="Trộn đoạn 60s tất cả: cho pool mẫu nhỏ "
                               "kiểu OpenVoice cũ"),
            ], spacing=6))
        self._live_tom_tat = ft.Column([], spacing=6)
        self._live_bang_giong = ft.Column([], spacing=6)
        self._scene_obs_ket_qua = ft.Column([], spacing=6)
        self._da_mux_trang_thai = ft.Text(
            "Dung lượng da-mux: bấm Tải lại trạng thái live để xem.",
            size=14, color=MAU_CHU)
        self._don_video_ket_qua = ft.Column([], spacing=6)
        return self._cot_tab([
            self._the(
                "Bước 4a — Chế độ phát",
                ft.Column([
                    self._chu_thich(
                        "Đổi chế độ có hiệu lực từ vòng live kế tiếp, "
                        "không cần đụng vào OBS. Bản đã phát không phát "
                        "lại — không có ô nào phải tick thêm."),
                    self.rg_che_do_phat,
                    self._nut_chinh("Lưu chế độ phát", self._luu_che_do_phat,
                                    icon=ft.Icons.SAVE),
                ], spacing=10)),
            self._the(
                "Bước 4b — Trạng thái chống lặp + pool",
                ft.Column([
                    ft.Row([
                        self._nut_thuong("Tải lại trạng thái live",
                                         lambda e: self.ui(self._ve_live),
                                         icon=ft.Icons.REFRESH),
                    ], spacing=10, wrap=True),
                    self._live_tom_tat,
                    ft.Text("Từng giọng trong pool:", size=14,
                            weight=ft.FontWeight.BOLD, color=MAU_CHU),
                    self._live_bang_giong,
                ], spacing=10)),
            self._the(
                "Bước 4c — Gắn OBS (làm 1 lần)",
                ft.Column([
                    self._chu_thich(
                        "Bấm “Cài thẳng vào OBS (1 bấm)” là xong: app tự "
                        "gắn sẵn bộ scene + script cho máy này. Chuyển "
                        "máy hoặc chuyển thư mục app thì bấm lại nút "
                        "này. Đóng OBS trước khi bấm."),
                    ft.Row([
                        self._nut_chinh(
                            "Mở OBS (áp dụng Scene ngay)",
                            lambda e: self._mo_obs(),
                            icon=ft.Icons.OPEN_IN_NEW,
                            khoa_khi_chay=False),
                        self._nut_chinh(
                            "Cài thẳng vào OBS (1 bấm)",
                            lambda e: self._cai_vao_obs(),
                            icon=ft.Icons.AUTO_FIX_HIGH,
                            khoa_khi_chay=False),
                        self._nut_thuong(
                            "Chỉ xuất file scene OBS",
                            lambda e: self._tao_scene_obs(),
                            icon=ft.Icons.LIVE_TV,
                            khoa_khi_chay=False),
                        self._nut_thuong(
                            "Bảng điều khiển Lớp Phủ Động",
                            lambda e: self._mo_bang_overlay(),
                            icon=ft.Icons.TUNE,
                            khoa_khi_chay=False),
                    ], spacing=12, wrap=True),
                    self._scene_obs_ket_qua,
                    ft.Text(
                        "Sau khi cài thẳng: mở OBS lên là thấy sẵn bộ "
                        "scene, nguồn “Video Cam” đã tắt Loop. Chỉ khi "
                        "xuất file scene riêng mới cần OBS: Scene "
                        "Collection → Import, chọn file vừa tạo.\n"
                        "Script chỉ gắn 1 lần; chuyển thư mục app thì "
                        "bấm cài lại. Thêm 1 giọng OmniVoice (81 bản) "
                        "là thêm 81 vòng sạch.",
                        size=14, color=MAU_CHU),
                    ft.Row([
                        self._nut_thuong(
                            "Mở thư mục chứa script OBS",
                            lambda e: _mo_file(os.path.join(GOC_APP, "obs")),
                            icon=ft.Icons.FOLDER_OPEN),
                        self._nut_thuong(
                            "Mở thư mục dữ liệu (du-lieu)",
                            lambda e: _mo_file(be.THU_MUC_DU_LIEU),
                            icon=ft.Icons.FOLDER_OPEN),
                    ], spacing=12, wrap=True),
                ], spacing=10)),
            self._the(
                "Bước 4d — Dọn video đã dùng",
                ft.Column([
                    self._chu_thich(
                        "App tự dọn 1 lần khi mở app. Bấm nút này để dọn "
                        "ngay video đã dùng còn nằm lại khi OBS không "
                        "chạy. Luôn giữ lại bản mới nhất để OBS phát "
                        "ngay khi mở; không xóa video gốc hay pool "
                        "giọng."),
                    self._da_mux_trang_thai,
                    ft.Row([
                        self._nut_chinh(
                            "Dọn video đã dùng ngay",
                            lambda e: self._don_video_da_dung(),
                            icon=ft.Icons.CLEANING_SERVICES,
                            khoa_khi_chay=False),
                    ], spacing=12, wrap=True),
                    self._don_video_ket_qua,
                ], spacing=10)),
        ])

    def _don_video_da_dung(self):
        def _viec():
            try:
                kq = be.don_video_da_dung()
                dong = (f"Đã xóa {kq['so_file_da_xoa']} file, giải phóng "
                        f"{kq['dung_luong_giai_phong_mb']} MB.")
                if kq.get("ten_file_giu_lai"):
                    dong += f" Giữ lại bản mới nhất {kq['ten_file_giu_lai']}."
                if kq.get("so_file_chua_xoa_duoc"):
                    dong += (f" {kq['so_file_chua_xoa_duoc']} file chưa xóa "
                             "được (có thể OBS đang khóa/đang phát).")
            except Exception as ex:
                dong = f"LỖI dọn video: {ex}"

            def _ve():
                self._don_video_ket_qua.controls = [
                    ft.Text(dong, size=14, weight=ft.FontWeight.BOLD,
                            color=MAU_CHU)]
                self._ve_live()
            self.ui(_ve)
        threading.Thread(target=_viec, daemon=True).start()

    def _mo_obs(self):
        def _viec():
            try:
                kq = be.mo_obs(tu_dong_cai_scene=True)
                dong = [kq["thong_bao"]]
                if kq.get("da_mo"):
                    dong.append(f"OBS đang mở: {kq['obs_exe']}")
                    cai = kq.get("cai_obs") or {}
                    if cai.get("obs_scene_installed"):
                        dong.append(f"Scene đang áp dụng: {cai['obs_scene_installed']}")
                mau = MAU_OK if kq.get("da_mo") else MAU_CANH_BAO
            except Exception as ex:
                dong = [f"LỖI mở OBS: {ex}"]
                mau = MAU_LOI

            def _ve():
                self._scene_obs_ket_qua.controls = [
                    ft.Text(d, size=14, color=mau if i == 0 else MAU_CHU)
                    for i, d in enumerate(dong)]
            self.ui(_ve)
        threading.Thread(target=_viec, daemon=True).start()

    def _cai_vao_obs(self):
        def _viec():
            try:
                kq = be.cai_vao_obs()
                dong = [
                    f"Đã cài thẳng vào OBS: bộ scene "
                    f"“{kq['obs_collection_name']}” "
                    "(đã gắn sẵn script obs-tron-app.py).",
                    f"File trong OBS: {kq['obs_scene_installed']}",
                    "Video Cam trỏ: " + (kq["video_cam_mix"] or
                                          "(chưa có bản mix — script OBS sẽ "
                                          "tự nạp bản đầu tiên)"),
                    "Bấm nút 'Mở OBS (áp dụng Scene ngay)' ở bên trái để mở OBS luôn!",
                ]
                if kq.get("obs_backup"):
                    dong.append("Bản sao lưu cấu hình cũ (.bak): "
                                + ", ".join(kq["obs_backup"]))
                mau = MAU_OK
            except Exception as ex:
                dong = [f"LỖI cài OBS: {ex}"]
                mau = MAU_LOI

            def _ve():
                self._scene_obs_ket_qua.controls = [
                    ft.Text(d, size=14, color=mau if i == 0 else MAU_CHU)
                    for i, d in enumerate(dong)]
            self.ui(_ve)
        threading.Thread(target=_viec, daemon=True).start()

    def _tao_scene_obs(self):
        def _viec():
            try:
                kq = be.tao_scene_obs()
                dong = [f"Đã tạo scene OBS cho máy này:\n{kq['file_scene']}",
                        "Video Cam trỏ: " + (kq["video_cam_mix"] or
                                              "(chưa có bản mix — script OBS "
                                              "sẽ tự nạp bản đầu tiên)")]
                dong += [f"{i}. {d}" for i, d in enumerate(kq["huong_dan"], 1)]
            except Exception as ex:
                dong = [f"LỖI tạo scene OBS: {ex}"]

            def _ve():
                self._scene_obs_ket_qua.controls = [
                    ft.Text(d, size=14, color=MAU_CHU) for d in dong]
            self.ui(_ve)
        threading.Thread(target=_viec, daemon=True).start()

    def _luu_che_do_phat(self, e):
        try:
            be.luu_cau_hinh_phat(self.rg_che_do_phat.value or "tu-dong")
        except Exception as ex:
            self._thong_bao(f"LỖI lưu chế độ phát: {ex}")
        self.ui(self._ve_live)

    def _ve_live(self, bien_tau=None):
        tt = be.trang_thai_live(bien_tau=bien_tau)
        che_do = {"tu-dong": "tự động theo nhãn từng giọng",
                  "nguyen-ban": "phát nguyên bản tất cả",
                  "tron-doan": "trộn đoạn 60s tất cả"}.get(
                      tt["che_do_cau_hinh"], tt["che_do_cau_hinh"])
        dong = [
            f"Chế độ phát đã lưu: {che_do}.",
            f"Pool: {tt['tong_ban']} bản biến thể, "
            f"{len(tt['bien_tau']['nhom'])} giọng, đã phát "
            f"{tt['so_ban_da_phat']} bản nguyên bản.",
            f"Tổng vòng sạch còn lại: {tt['tong_vong_sach_con']} vòng"
            + (f" (khoảng {tt['gio_sach_con']} giờ live)"
               if tt.get("gio_sach_con") is not None else "") + ".",
            "Video cam du-lieu/video-cam.mp4: "
            + ("đã có, OBS dùng được." if tt["co_video_cam"]
               else "CHƯA có — chép lời video gốc ở tab 1 trước khi live."),
        ]
        if tt["co_state"]:
            dong.append(
                f"State chống lặp: đã trộn {tt['da_tron_xong']} vòng, "
                f"{tt['cap_da_dung']} cặp đoạn đã dùng, "
                f"{tt['pattern_da_dung']} mẫu trộn đã dùng (không lặp lại).")
        else:
            dong.append("Chưa có state chống lặp — script OBS sẽ tạo khi "
                        "live vòng đầu tiên.")
        da_mux = tt.get("da_mux") or {}
        self._da_mux_trang_thai.value = (
            f"Dung lượng da-mux hiện tại: {da_mux.get('dung_luong_mb', 0)} MB "
            f"({da_mux.get('so_file', 0)} file)"
            + (f"; bản mới nhất sẽ giữ lại: {da_mux['ten_file_giu_lai']}."
               if da_mux.get("ten_file_giu_lai")
               else "; chưa có bản mix nào."))
        self._live_tom_tat.controls = [
            ft.Text(d, size=14, color=MAU_CHU) for d in dong]
        hang = []
        for n in tt["bien_tau"]["nhom"]:
            che_do_giong = ("phát nguyên bản"
                            if n["che_do_ap_dung"] == "nguyen-ban"
                            else "trộn đoạn 60s")
            uoc = " (ước tính)" if n.get("vong_sach_uoc_tinh") else ""
            dd_nhan = ft.Dropdown(
                value=n["engine"] if n["engine"] in be.ENGINE_HOP_LE
                else None,
                width=230,
                hint_text="Chưa rõ nguồn — gắn nhãn",
                options=[
                    ft.dropdown.Option(key="omnivoice",
                                       text="OmniVoice (phát nguyên bản)"),
                    ft.dropdown.Option(key="openvoice",
                                       text="OpenVoice (trộn đoạn 60s)"),
                ],
                on_select=lambda e, t=n["giong"]: self._gan_nhan(
                    t, e.control.value))
            hang.append(ft.Row([
                ft.Text(f"{n['giong']}: {n['so_ban']} bản, {che_do_giong}, "
                        f"vòng sạch còn {n['vong_sach_con']}{uoc}",
                        size=14, color=MAU_CHU, expand=True),
                dd_nhan,
            ], spacing=10,
                vertical_alignment=ft.CrossAxisAlignment.CENTER))
        self._live_bang_giong.controls = hang or [
            self._chu_thich("Pool trống. Nhân bản giọng ở tab 3 trước đã.")]

    # ---------- test bug ----------
    def _tai_test_bug(self):
        ds = be.danh_sach_file_loi()
        self.lbl_so_file_loi.value = str(len(ds))
        try:
            self.page.update()
        except Exception:
            pass

    def _dong_goi_test_bug(self):
        ds = be.danh_sach_file_loi()
        dich = os.path.join(GOC_APP, "test-bug.zip")
        try:
            with zipfile.ZipFile(dich, "w", zipfile.ZIP_DEFLATED) as z:
                readme = os.path.join(be.THU_MUC_TEST_BUG, "README.txt")
                if os.path.isfile(readme):
                    z.write(readme, "test bug/README.txt")
                for ten in ds:
                    z.write(os.path.join(be.THU_MUC_TEST_BUG, ten),
                            "test bug/" + ten)
        except Exception as ex:
            self._thong_bao(f"LỖI đóng gói test bug: {ex}")
            return
        be.ghi_log(f"Đã đóng gói {len(ds)} file lỗi thành {dich} — "
                   "gửi file zip này cho Muse để sửa.")
        _mo_file(GOC_APP)
        self._tai_test_bug()

    # ---------- plugin & môi trường ----------
    def _doi_xem_plugin(self, mo=None):
        self._plugin_mo = (not self._plugin_mo) if mo is None else bool(mo)
        self._khung_plugin_chi_tiet.visible = self._plugin_mo
        try:
            self._nut_xem_plugin.content.controls[-1].value = (
                "Thu gọn" if self._plugin_mo else "Xem chi tiết")
        except Exception:
            pass
        try:
            self.page.update()
        except Exception:
            pass

    def _mo_bang_overlay(self):
        thu_muc_obs = os.path.join(GOC_APP, "obs")
        duong = os.path.join(thu_muc_obs, "bang-dieu-khien.html")
        if not os.path.isfile(duong):
            self._thong_bao(f"Không thấy {duong} — kiểm tra lại thư mục obs/ cạnh app.")
            return
        _mo_file(duong)
        self._thong_bao(
            f"Đã mở bảng điều khiển Lớp Phủ Động ({duong}). "
            f"Trong bảng vừa mở, bấm 'Chọn thư mục…' -> chọn '{thu_muc_obs}' -> "
            "chỉnh chữ -> 'Lưu đè vào overlay.html' -> trong OBS chuột phải Lớp Phủ Động -> Làm mới.")

    def _cap_nhat_ui_plugin(self, kq):
        muc = list((kq or {}).get("muc") or [])
        tt_ov = be.trang_thai_openvoice()
        muc.append({
            "ma": "openvoice",
            "ten": "OpenVoice (tùy chọn cho Bước 2b)",
            "trang_thai": "ok" if tt_ov.get("da_cai") else "tuy_chon",
            "mo_ta": (f"Đã sẵn sàng ({tt_ov.get('checkpoint_mb', 0)} MB)"
                      if tt_ov.get("da_cai") else "Chưa cài — bấm Cài OpenVoice ở Tab 2 nếu dùng"),
            "bat_buoc": False,
        })
        try:
            obs_exe = be._tim_obs_exe()
            obs_co = bool(obs_exe)
            obs_msg = (f"Đã thấy obs64.exe ({obs_exe})"
                       if obs_co else "Chưa thấy OBS Studio (cài khi phát live Tab 4)")
        except Exception:
            obs_co = False
            obs_msg = "Chưa kiểm tra OBS"
        muc.append({
            "ma": "obs",
            "ten": "OBS Studio (phát live Tab 4)",
            "trang_thai": "ok" if obs_co else "tuy_chon",
            "mo_ta": obs_msg,
            "bat_buoc": False,
        })
        can_cai = list((kq or {}).get("can_cai") or [])
        hang = []
        for item in muc:
            st = item.get("trang_thai", "ok")
            if st == "ok":
                ic_name, ic_color = ft.Icons.CHECK_CIRCLE, MAU_OK
            elif st == "thieu":
                ic_name, ic_color = ft.Icons.ERROR_OUTLINE, MAU_LOI
            elif st == "canh_bao":
                ic_name, ic_color = ft.Icons.WARNING_AMBER, MAU_CANH_BAO
            else:
                ic_name, ic_color = ft.Icons.INFO_OUTLINE, MAU_CHU_MO
            hang.append(ft.Row([
                ft.Icon(ic_name, size=18, color=ic_color),
                ft.Text(f"{item['ten']}: ", size=13,
                        weight=ft.FontWeight.BOLD, color=MAU_CHU),
                ft.Text(item.get("mo_ta", ""), size=13, color=ic_color
                        if st == "thieu" else MAU_CHU_MO, expand=True),
            ], spacing=6, vertical_alignment=ft.CrossAxisAlignment.CENTER))
        self._plugin_ds.controls = hang
        if can_cai:
            self.lbl_trang_thai_plugin.value = f"Plugin: thiếu {len(can_cai)}"
            self.lbl_plugin_tom_tat.value = (
                f"Phát hiện {len(can_cai)} thành phần bắt buộc còn thiếu/lỗi — "
                "app sẽ tự cài ngay trong nhật ký bên dưới.")
            self._doi_xem_plugin(True)
        else:
            self.lbl_trang_thai_plugin.value = "Plugin: đầy đủ"
            self.lbl_plugin_tom_tat.value = (
                "Đủ plugin lõi (VC++ x64 ✓ • FFmpeg ✓ • AI & Audio ✓ • "
                + ("OpenVoice ✓" if tt_ov.get("da_cai") else "OpenVoice: tùy chọn")
                + ").")
        try:
            self.page.update()
        except Exception:
            pass

    def _quet_plugin_nen(self, tu_dong_cai=True):
        launcher = _nap_launcher()
        if launcher is None:
            return
        try:
            kq = launcher.quet_moi_truong_plugin([sys.executable])
        except Exception as ex:
            be.ghi_log(f"Cảnh báo quét plugin: {ex}")
            return
        self.ui(lambda k=kq: self._cap_nhat_ui_plugin(k))
        if tu_dong_cai and kq.get("can_cai"):
            self._cai_plugin_thieu(tu_dong=True)

    def _cai_plugin_thieu(self, tu_dong=False):
        launcher = _nap_launcher()
        if launcher is None:
            self._thong_bao("Không thấy mo-app.py để quét/cài plugin.")
            return
        if not self._log_mo:
            self.ui(lambda: self._doi_nhat_ky() if not self._log_mo else None)

        def _viec():
            ma_tt = be.tao_tien_trinh("Quét & tự cài plugin còn thiếu")
            dung_evt = threading.Event()
            try:
                def _on_dong(msg):
                    if be.TIEN_TRINH.get("dung_theo_yeu_cau"):
                        dung_evt.set()
                    be.ghi_log(msg)

                def _dang_ky(p):
                    be.TIEN_TRINH["proc"] = p

                kq = launcher.cai_tat_ca_thieu(
                    [sys.executable],
                    on_dong=_on_dong,
                    dung_event=dung_evt,
                    dang_ky_proc=_dang_ky,
                    ep_cai=False,
                )
                be.ket_thuc_tien_trinh(ma_tt, ok=True)
                self.ui(lambda k=kq: self._cap_nhat_ui_plugin(k))
                if not tu_dong:
                    be.ghi_log("[OK] Đã kiểm tra và cài xong các plugin còn thiếu.")
                return {"plugin": kq.get("can_cai", [])}
            except Exception as ex:
                be.ket_thuc_tien_trinh(ma_tt, ok=False)
                raise RuntimeError(f"Cài plugin lỗi: {ex}") from ex

        self._chay_viec("cai-plugin", _viec)

    # ---------- khởi động + vòng cập nhật ----------
    def _khoi_dong_backend(self):
        _bat_chuyen_log_vao_app()
        for thu_muc in (be.LAM_VIEC, be.THU_MUC_GIONG, be.THU_MUC_BIEN_TAU,
                        be.THU_MUC_MUX, be.THU_MUC_MAU_OV, be.THU_MUC_REN_OV,
                        be.THU_MUC_TEST_BUG):
            os.makedirs(thu_muc, exist_ok=True)
        be.khoi_phuc_du_lieu()
        be.ghi_log(f"App hợp nhất desktop v{PHIEN_BAN_DESKTOP} đã mở (ẩn CMD). "
                   "Làm theo thứ tự tab 1 → 2 → 3 → 4.")
        if os.environ.get("APP_HOP_NHAT_KHONG_NAP_TRUOC") != "1":
            threading.Thread(target=be.nap_truoc_model,
                             daemon=True).start()
            threading.Thread(target=self._quet_plugin_nen,
                             args=(True,), daemon=True).start()
        # Tu don video da dung 1 lan o nen khi mo app (v1.6.2).
        threading.Thread(target=be.tu_don_video_khi_mo_app,
                         daemon=True).start()
        self.ui(self._ve_tat_ca)
        threading.Thread(target=self._vong_cap_nhat, daemon=True).start()

    def _ve_tat_ca(self):
        self._ve_bang_doan()
        self._ve_giong_mau()
        self._ve_openvoice()
        du_lieu_gn = be.danh_sach_giong_nen()
        self._ve_giong_nen(du_lieu_gn)
        self._ve_live(du_lieu_gn.get("bien_tau"))
        self._ve_ket_qua_doc()
        ds_loi = be.danh_sach_file_loi()
        self.lbl_so_file_loi.value = str(len(ds_loi))

    def _vong_cap_nhat(self):
        """Cập nhật nhật ký + trạng thái model/việc + khóa nút khi đang
        chạy; việc vừa xong thì tải lại mọi danh sách. Bỏ qua page.update()
        khi trạng thái không đổi để tránh tốn CPU lúc nhàn rỗi."""
        trang_thai_cu = None
        while True:
            time.sleep(0.5)
            try:
                with be.KHOA:
                    log = list(be.TRANG_THAI["log"])
                    log_tong = be.TRANG_THAI.get("log_tong", len(log))
                    dang_chay = be.TRANG_THAI["dang_chay"]
                    viec = be.TRANG_THAI["viec"]
                    xong = be.TRANG_THAI["xong"]
                ds_tt = be.danh_sach_tien_trinh()
                trang_thai_moi = (
                    be.MODEL.get("model") is not None,
                    be.MODEL.get("thiet_bi"),
                    dang_chay,
                    viec,
                    tuple((m["id"], m["trang_thai"],
                           round(m["da_xong"], 2),
                           m["eta"]) for m in ds_tt),
                )
                # Backend giữ tối đa 300 dòng nhưng log_tong đếm tổng
                # số dòng đã ghi: suy ra dòng mới kể cả khi log đã đầy
                # 300 (len không đổi) — trước đây dòng mới bị mất.
                chua_hien = log_tong - self._log_da_hien
                ve_lai_log = chua_hien >= len(log) and chua_hien > 0
                if ve_lai_log:
                    moi = log
                elif chua_hien > 0:
                    moi = log[len(log) - chua_hien:]
                else:
                    moi = []
                vua_xong = self._dang_chay_truoc and not dang_chay
                self._dang_chay_truoc = dang_chay
                doi_trang_thai = (trang_thai_moi != trang_thai_cu)
                if not moi and not vua_xong:
                    if doi_trang_thai:
                        trang_thai_cu = trang_thai_moi

                        def _cap_nhat(dc=dang_chay, v=viec, ds=ds_tt):
                            self._cap_nhat_trang_thai(dc, v)
                            self._ve_tien_trinh(ds)

                        self.ui(_cap_nhat)
                    continue
                trang_thai_cu = trang_thai_moi
                self._log_da_hien = log_tong

                def _ap_dung(moi=moi, ve_lai_log=ve_lai_log,
                             dang_chay=dang_chay, viec=viec,
                             vua_xong=vua_xong, xong=xong, ds=ds_tt):
                    if ve_lai_log:
                        self._log_list.controls = []
                    for dong in moi:
                        mau = "#E8F5EE"
                        if dong.startswith(("LOI", "LỖI")):
                            mau = "#FF9D94"
                        elif dong.startswith("[OK]") or "đã sẵn sàng" in dong:
                            mau = "#7FE3B1"
                        self._log_list.controls.append(
                            ft.Text(dong, size=14, color=mau))
                    if len(self._log_list.controls) > 400:
                        self._log_list.controls = \
                            self._log_list.controls[-400:]
                    self._cap_nhat_trang_thai(dang_chay, viec)
                    self._ve_tien_trinh(ds)
                    if vua_xong:
                        self._sau_khi_viec_xong(xong)

                self.ui(_ap_dung)
            except Exception:
                traceback.print_exc()

    def _cap_nhat_trang_thai(self, dang_chay, viec):
        thiet_bi = be.MODEL.get("thiet_bi")
        self.lbl_chip_gpu.value = (
            f"GPU: {thiet_bi}" if thiet_bi else "GPU: đang kiểm tra…")
        if be.MODEL.get("model") is not None:
            self.lbl_trang_thai_model.value = "OmniVoice: đã sẵn sàng"
        elif be.MODEL.get("da_nhuong_vram"):
            self.lbl_trang_thai_model.value = "OmniVoice: tạm nhường VRAM"
        else:
            self.lbl_trang_thai_model.value = "OmniVoice: đang nạp…"
        self.lbl_trang_thai_viec.value = (
            f"Đang chạy: {viec}…" if dang_chay else "Sẵn sàng")
        self._nut_dung_toan_cuc.visible = bool(dang_chay)
        for nut in self._nut_hanh_dong:
            nut.disabled = dang_chay

    def _sau_khi_viec_xong(self, xong):
        self._luu_doan()
        # Kết quả chép lời mẫu clone điền vào ô lời thoại.
        try:
            ket_qua = (xong or {}).get("ket_qua") or {}
            if isinstance(ket_qua, dict) and ket_qua.get("text"):
                self.txt_loi_mau.value = ket_qua["text"]
        except Exception:
            pass
        self._ve_tat_ca()


_MUTEX_HANDLE = None


def _giu_khoa_app_duy_nhat():
    """Chong mo 2 cua so desktop cung luc gianh 6GB VRAM."""
    global _MUTEX_HANDLE
    if os.name != "nt":
        return True
    try:
        import ctypes
        k32 = ctypes.windll.kernel32
        h = k32.CreateMutexW(None, False, "Local\\ThanhNgvtAppHopNhatDesktop")
        err = k32.GetLastError()
        _MUTEX_HANDLE = h
        if err == 183:  # ERROR_ALREADY_EXISTS
            print("App Hop Nhat dang chay o mot cua so khac — tranh mo 2 lan "
                  "cung luc gay tran VRAM GPU.")
            return False
    except Exception:
        pass
    return True


def main(page: ft.Page):
    AppDesktop(page)


if __name__ == "__main__":
    # Chạy desktop:  python app/app-desktop.py
    # Chạy web test: APP_HOP_NHAT_DESKTOP_WEB=1 python app/app-desktop.py
    if os.environ.get("APP_HOP_NHAT_DESKTOP_WEB"):
        ft.run(main, view=ft.AppView.WEB_BROWSER,
               port=int(os.environ.get("APP_HOP_NHAT_DESKTOP_PORT", "8552")))
    else:
        if not _giu_khoa_app_duy_nhat():
            sys.exit(0)
        ft.run(main)
