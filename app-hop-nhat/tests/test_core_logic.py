# -*- coding: utf-8 -*-
"""Bo test logic cot loi cho app-hop-nhat (chay trong CI truoc khi build exe)."""
import ast
import importlib.util
import json
import os
import py_compile
import tempfile
import unittest
import wave

import numpy as np

APP_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _load(ten, rel_path):
    duong = os.path.join(APP_ROOT, rel_path)
    spec = importlib.util.spec_from_file_location(ten, duong)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class TestCoreLogic(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc_mod = _load("doc_omnivoice_t", "app/doc-omnivoice.py")
        cls.chep_mod = _load("chep_loi_t", "app/chep-loi.py")
        cls.ghep_mod = _load("ghep_khop_t", "app/ghep-khop.py")
        cls.mo_mod = _load("mo_app_t", "mo-app.py")

    def test_all_python_files_compile(self):
        checked = 0
        for root, dirs, files in os.walk(APP_ROOT):
            dirs[:] = [d for d in dirs if d not in (
                "__pycache__", "du-lieu", "python-nhung", "ffmpeg", "build", "dist")]
            for fn in files:
                if fn.endswith(".py"):
                    py_compile.compile(os.path.join(root, fn), doraise=True)
                    checked += 1
        self.assertGreaterEqual(checked, 9)

    def test_chuan_hoa_text_vietnamese(self):
        f = self.doc_mod.chuan_hoa_text
        self.assertIn("một phẩy năm phần trăm", f("Giảm 1,5% hôm nay"))
        self.assertIn("một trăm bốn mươi chín nghìn", f("Giá chỉ 149kđ"))
        self.assertIn("hai phẩy năm nghìn", f("Chỉ 2k5 thôi"))
        self.assertIn("ba đến bốn", f("Cho bé 3-4 tuổi"))
        self.assertIn("MK7", f("Vitamin MK7 và D3"))
        # Large numeric ID must not crash or overflow
        lon = self.doc_mod.so_thanh_chu(1234567890123)
        self.assertTrue(lon.startswith("một hai ba"))

    def test_chia_cum_bounds_and_order(self):
        doan = [
            {"start": -1.0, "end": 1.0, "text": "invalid neg"},
            {"start": 2.0, "end": 1.5, "text": "invalid order"},
            {"start": 0.0, "end": 0.8, "text": "Xin chào"},
            {"start": 1.0, "end": 2.5, "text": "các mẹ"},
            {"start": 4.0, "end": 6.0, "text": ""},
            {"start": 5.0, "end": 7.5, "text": "hôm nay"},
        ]
        cum = self.chep_mod.chia_cum(doan)
        self.assertEqual(len(cum), 2)
        self.assertEqual(cum[0]["text"], "Xin chào các mẹ")
        self.assertAlmostEqual(cum[0]["start"], 0.0)
        self.assertAlmostEqual(cum[0]["end"], 2.5)
        self.assertEqual(cum[1]["text"], "hôm nay")

    def test_ghep_khop_align_and_missing_segment(self):
        with tempfile.TemporaryDirectory() as tmp:
            tts = os.path.join(tmp, "doan-tts")
            os.makedirs(tts)
            sr = 24000
            samples = np.sin(np.linspace(0, 50, sr)).astype(np.float32) * 0.5
            p1 = os.path.join(tts, "doan-001.wav")
            pcm = (samples * 32767).astype(np.int16)
            with wave.open(p1, "wb") as w:
                w.setnchannels(1)
                w.setsampwidth(2)
                w.setframerate(sr)
                w.writeframes(pcm.tobytes())
            cum = [
                {"start": 0.5, "end": 1.5, "text": "ok"},
                {"start": 2.0, "end": 3.0, "text": "thieu"},
                {"start": 3.0, "end": 2.5, "text": "loi moc"},
            ]
            audio, bao_cao = self.ghep_mod.ghep(cum, 4.0, tts)
            self.assertEqual(len(audio), 4 * sr)
            self.assertLessEqual(float(np.max(np.abs(audio))), 0.991)
            self.assertNotIn("loi", bao_cao[0])
            self.assertIn("thieu file", bao_cao[1]["loi"])
            self.assertIn("loi", bao_cao[2])

    def test_cuda_index_selection(self):
        self.assertEqual(self.mo_mod._chon_index_cuda((6, 1))[0], "cu126")
        self.assertEqual(self.mo_mod._chon_index_cuda((7, 5))[0], "cu128")
        self.assertEqual(self.mo_mod._chon_index_cuda(None)[0], "cu128")

    def test_new_video_clears_old_voices_preserves_samples(self):
        with tempfile.TemporaryDirectory() as tmp:
            be = _load("giao_dien_t", "app/giao-dien.py")
            # Redirect data dirs into isolated temp dir
            be.THU_MUC_DU_LIEU = os.path.join(tmp, "du-lieu")
            be.LAM_VIEC = os.path.join(be.THU_MUC_DU_LIEU, "video-goc")
            be.THU_MUC_GIONG_NEN = os.path.join(be.THU_MUC_DU_LIEU, "giong")
            be.THU_MUC_GIONG = os.path.join(be.THU_MUC_GIONG_NEN, "giong-mau")
            be.THU_MUC_BIEN_TAU = os.path.join(be.THU_MUC_DU_LIEU, "bien-tau")
            be.THU_MUC_MUX = os.path.join(be.THU_MUC_DU_LIEU, "da-mux")
            be.THU_MUC_MAU_OV = os.path.join(be.THU_MUC_DU_LIEU, "mau-openvoice")
            be.THU_MUC_REN_OV = os.path.join(be.THU_MUC_DU_LIEU, "openvoice-ren")
            be.FILE_STATE_TRON = os.path.join(be.THU_MUC_DU_LIEU, "tron-mux-state.json")
            be.FILE_VIDEO_CAM = os.path.join(be.THU_MUC_DU_LIEU, "video-cam.mp4")
            be.FILE_LUU_DOAN = os.path.join(be.LAM_VIEC, "doan-da-chep.json")
            be._co_luong_video = lambda _p: True

            for d in (be.LAM_VIEC, be.THU_MUC_GIONG, be.THU_MUC_BIEN_TAU,
                      be.THU_MUC_MUX, be.THU_MUC_MAU_OV, be.THU_MUC_REN_OV):
                os.makedirs(d, exist_ok=True)

            vid1 = os.path.join(be.LAM_VIEC, "video1.mp4")
            vid2 = os.path.join(be.LAM_VIEC, "video2.mp4")
            with open(vid1, "wb") as f:
                f.write(b"VIDEO_ONE_DATA" * 100)
            with open(vid2, "wb") as f:
                f.write(b"VIDEO_TWO_DIFFERENT" * 120)

            be.DU_LIEU.update({
                "file_goc": vid1,
                "file_sig": be._chu_ky_file(vid1),
                "tong_thoi_luong": 10.0,
                "cum": [{"start": 0.0, "end": 2.0, "text": "cu"}],
            })
            # Video-specific stale outputs from video1
            old_voice = os.path.join(be.THU_MUC_GIONG_NEN, "giong-01-omnivoice.wav")
            old_ren = os.path.join(be.THU_MUC_REN_OV, "openvoice-mau.wav")
            old_bt_dir = os.path.join(be.THU_MUC_BIEN_TAU, "giong-01-omnivoice")
            os.makedirs(old_bt_dir, exist_ok=True)
            old_bt_file = os.path.join(old_bt_dir, "giong-01-omnivoice_ban1.wav")
            old_mux = os.path.join(be.THU_MUC_MUX, "video-cam-mix-001.mp4")
            # Shared voice sample banks that MUST survive video change
            sample_omni = os.path.join(be.THU_MUC_GIONG, "giong-01.wav")
            sample_ov = os.path.join(be.THU_MUC_MAU_OV, "mau1.wav")
            for p in (old_voice, old_ren, old_bt_file, old_mux,
                      be.FILE_STATE_TRON, sample_omni, sample_ov):
                with open(p, "wb") as f:
                    f.write(b"DATA")

            res = be.dat_video_goc_moi(vid2)
            self.assertTrue(res["da_doi_video"])
            self.assertEqual(be.DU_LIEU["file_goc"], vid2)
            self.assertEqual(be.DU_LIEU["cum"], [])
            # Old video outputs MUST be deleted
            self.assertFalse(os.path.exists(old_voice))
            self.assertFalse(os.path.exists(old_ren))
            self.assertFalse(os.path.exists(old_bt_dir))
            self.assertFalse(os.path.exists(old_mux))
            self.assertFalse(os.path.exists(be.FILE_STATE_TRON))
            self.assertFalse(os.path.exists(vid1))
            # Video2 synced to video-cam.mp4
            with open(be.FILE_VIDEO_CAM, "rb") as f:
                self.assertTrue(f.read().startswith(b"VIDEO_TWO_DIFFERENT"))
            # Reusable voice banks MUST remain intact
            self.assertTrue(os.path.exists(sample_omni))
            self.assertTrue(os.path.exists(sample_ov))

    def test_no_expand_inside_wrapped_row_in_desktop_ui(self):
        desktop_path = os.path.join(APP_ROOT, "app", "app-desktop.py")
        with open(desktop_path, encoding="utf-8") as f:
            tree = ast.parse(f.read(), filename=desktop_path)
        bad = []
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "Row":
                has_wrap = any(
                    k.arg == "wrap" and isinstance(k.value, ast.Constant) and k.value.value is True
                    for k in node.keywords
                )
                if has_wrap:
                    for sub in ast.walk(node):
                        if (isinstance(sub, ast.keyword) and sub.arg == "expand"
                                and isinstance(sub.value, ast.Constant) and sub.value.value is True):
                            bad.append((node.lineno, sub.lineno))
        self.assertEqual(bad, [], f"Flutter RenderError: expand=True inside Row(wrap=True) at {bad}")

    def test_cuda_probe_math_consistent(self):
        mo_path = os.path.join(APP_ROOT, "mo-app.py")
        with open(mo_path, encoding="utf-8") as f:
            src = f.read()
        self.assertIn("(x @ x).sum().item() == 8.0", src)
        self.assertNotIn("(x @ x).sum().item() == 4.0", src)

    def test_no_attr_method_collision_in_desktop_ui(self):
        desktop_path = os.path.join(APP_ROOT, "app", "app-desktop.py")
        with open(desktop_path, encoding="utf-8") as f:
            tree = ast.parse(f.read(), filename=desktop_path)
        collisions = []
        for cls in [n for n in tree.body if isinstance(n, ast.ClassDef)]:
            methods = {
                n.name: n.lineno
                for n in cls.body
                if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))
            }
            for node in ast.walk(cls):
                if isinstance(node, ast.Assign):
                    for t in node.targets:
                        if (isinstance(t, ast.Attribute)
                                and isinstance(t.value, ast.Name)
                                and t.value.id == "self"
                                and t.attr in methods):
                            collisions.append((cls.name, t.attr, node.lineno, methods[t.attr]))
        self.assertEqual(collisions, [], f"Attribute/method collisions: {collisions}")

    def test_num_step_and_cooperative_stop(self):
        be = _load("giao_dien_stop_t", "app/giao-dien.py")
        self.assertEqual(be._chuan_hoa_num_step("16"), 16)
        self.assertEqual(be._chuan_hoa_num_step(24), 24)
        self.assertEqual(be._chuan_hoa_num_step(32), 32)
        with self.assertRaises(ValueError):
            be._chuan_hoa_num_step(200)
        with be.KHOA:
            be.TRANG_THAI["dang_chay"] = True
            be.TRANG_THAI["viec"] = "doc-nhieu-giong"
        be.TIEN_TRINH["proc"] = None
        be.TIEN_TRINH["dung_theo_yeu_cau"] = False
        res = be.dung_viec_hien_tai()
        self.assertTrue(res["da_dung"])
        self.assertTrue(be.TIEN_TRINH["dung_theo_yeu_cau"])
        with self.assertRaises(be._DungViec):
            be._kiem_tra_dung("doc giong")

    def test_export_and_import_transfer_zip(self):
        import zipfile
        with tempfile.TemporaryDirectory() as src_root, \
                tempfile.TemporaryDirectory() as dst_root:
            be = _load("giao_dien_zip_t", "app/giao-dien.py")

            def _point_root(root):
                be.GOC_APP = root
                be.THU_MUC_DU_LIEU = os.path.join(root, "du-lieu")
                be.LAM_VIEC = os.path.join(be.THU_MUC_DU_LIEU, "video-goc")
                be.THU_MUC_GIONG_NEN = os.path.join(be.THU_MUC_DU_LIEU, "giong")
                be.THU_MUC_GIONG = os.path.join(be.THU_MUC_GIONG_NEN, "giong-mau")
                be.THU_MUC_BIEN_TAU = os.path.join(be.THU_MUC_DU_LIEU, "bien-tau")
                be.THU_MUC_MUX = os.path.join(be.THU_MUC_DU_LIEU, "da-mux")
                be.THU_MUC_MAU_OV = os.path.join(be.THU_MUC_DU_LIEU, "mau-openvoice")
                be.THU_MUC_REN_OV = os.path.join(be.THU_MUC_DU_LIEU, "openvoice-ren")
                be.FILE_STATE_TRON = os.path.join(be.THU_MUC_DU_LIEU, "tron-mux-state.json")
                be.FILE_VIDEO_CAM = os.path.join(be.THU_MUC_DU_LIEU, "video-cam.mp4")
                be.FILE_LUU_DOAN = os.path.join(be.LAM_VIEC, "doan-da-chep.json")
                for d in (be.LAM_VIEC, be.THU_MUC_GIONG, be.THU_MUC_BIEN_TAU,
                          be.THU_MUC_MUX, be.THU_MUC_MAU_OV, be.THU_MUC_REN_OV):
                    os.makedirs(d, exist_ok=True)

            _point_root(src_root)
            with open(os.path.join(be.THU_MUC_GIONG_NEN, "giong-01-omnivoice.wav"), "wb") as f:
                f.write(b"VOICE1")
            with open(os.path.join(be.THU_MUC_GIONG_NEN, "giong-01-omnivoice.json"), "w", encoding="utf-8") as f:
                json.dump({"engine": "omnivoice"}, f)
            with open(os.path.join(be.THU_MUC_REN_OV, "openvoice-m1.wav"), "wb") as f:
                f.write(b"OV1")
            with open(be.FILE_VIDEO_CAM, "wb") as f:
                f.write(b"VIDCAM")
            with open(os.path.join(be.THU_MUC_GIONG, "giong-01.wav"), "wb") as f:
                f.write(b"SAMPLE")
            # Temporary doan-tts MUST be skipped
            os.makedirs(os.path.join(be.LAM_VIEC, "doan-tts"), exist_ok=True)
            with open(os.path.join(be.LAM_VIEC, "doan-tts", "doan-001.wav"), "wb") as f:
                f.write(b"TMP_SEG")
            with open(be.FILE_LUU_DOAN, "w", encoding="utf-8") as f:
                json.dump({"file_goc": None, "tong_thoi_luong": 5.0,
                           "cum": [{"start": 0.0, "end": 2.0, "text": "xin chao"}]}, f)

            out_zip = os.path.join(src_root, "transfer.zip")
            pkg = be.dong_goi_chuyen_may(out_zip, gom_giong_mau=True, gom_bien_tau=False)
            self.assertEqual(pkg["so_giong_nen"], 1)
            self.assertEqual(pkg["so_openvoice_ren"], 1)
            self.assertTrue(pkg["co_video_cam"])
            with zipfile.ZipFile(out_zip, "r") as z:
                names = set(z.namelist())
            self.assertIn("du-lieu/giong/giong-01-omnivoice.wav", names)
            self.assertIn("du-lieu/openvoice-ren/openvoice-m1.wav", names)
            self.assertIn("du-lieu/video-cam.mp4", names)
            self.assertFalse(any("doan-tts" in n for n in names))

            # Add an evil traversal entry and verify nhap_goi_chuyen_may ignores it
            with zipfile.ZipFile(out_zip, "a") as z:
                z.writestr("../evil.txt", "bad")

            _point_root(dst_root)
            imp = be.nhap_goi_chuyen_may(out_zip)
            self.assertGreaterEqual(imp["so_file"], 5)
            self.assertTrue(os.path.isfile(os.path.join(dst_root, "du-lieu", "giong", "giong-01-omnivoice.wav")))
            self.assertTrue(os.path.isfile(os.path.join(dst_root, "du-lieu", "video-cam.mp4")))
            self.assertFalse(os.path.exists(os.path.join(os.path.dirname(dst_root), "evil.txt")))

    def test_mo_obs_command_and_running_guard(self):
        be = _load("giao_dien_obs_t", "app/giao-dien.py")
        be._tim_obs_exe = lambda: r"C:\Program Files\obs-studio\bin\64bit\obs64.exe"
        # Case 1: OBS already running -> do not spawn duplicate OBS
        be._obs_dang_chay = lambda: True
        res1 = be.mo_obs()
        self.assertFalse(res1["da_mo"])
        self.assertTrue(res1["dang_chay"])
        # Case 2: OBS closed -> auto install scene + launch with --collection
        be._obs_dang_chay = lambda: False
        called = {}
        be.cai_vao_obs = lambda goc_app=None, bo_qua_kiem_tra_chay=False: {"obs_scene_installed": "ok"}
        orig_popen = be.subprocess.Popen
        try:
            def _fake_popen(cmd, **kw):
                called["cmd"] = cmd
                called["cwd"] = kw.get("cwd")
                return object()
            be.subprocess.Popen = _fake_popen
            if os.name == "nt":
                res2 = be.mo_obs()
                self.assertTrue(res2["da_mo"])
                self.assertEqual(called["cmd"][1:], ["--collection", "App Hop Nhat Chong Phat Lap"])
        finally:
            be.subprocess.Popen = orig_popen

    def test_python_gui_and_don_flet_client_hong(self):
        with tempfile.TemporaryDirectory() as tmp:
            py_dir = os.path.join(tmp, "python-nhung")
            os.makedirs(py_dir, exist_ok=True)
            py_exe = os.path.join(py_dir, "python.exe")
            pyw_exe = os.path.join(py_dir, "pythonw.exe")
            with open(py_exe, "wb") as f:
                f.write(b"MZ")
            with open(pyw_exe, "wb") as f:
                f.write(b"MZ")
            gui_cmd = self.mo_mod.python_gui([py_exe])
            if os.name == "nt":
                self.assertEqual(gui_cmd, [pyw_exe])
                self.assertIn("creationflags", self.mo_mod.kw_khong_cua_so())
            else:
                self.assertEqual(gui_cmd, [py_exe])

            # Test cleanup of broken .flet client directories without touching valid ones
            orig_expand = os.path.expanduser
            try:
                self.mo_mod.os.path.expanduser = lambda _p: tmp
                client_root = os.path.join(tmp, ".flet", "client")
                bad_dir = os.path.join(client_root, "flet-desktop-full-1.1.2", "flet")
                good_dir = os.path.join(client_root, "flet-desktop-full-ok", "flet")
                os.makedirs(bad_dir, exist_ok=True)
                os.makedirs(good_dir, exist_ok=True)
                with open(os.path.join(bad_dir, "flet.exe"), "wb") as f:
                    f.write(b"tiny")
                with open(os.path.join(good_dir, "flet.exe"), "wb") as f:
                    f.write(b"X" * (120 * 1024))
                removed = self.mo_mod.don_flet_client_hong()
                self.assertEqual(removed, 1)
                self.assertFalse(os.path.exists(os.path.join(client_root, "flet-desktop-full-1.1.2")))
                self.assertTrue(os.path.exists(os.path.join(client_root, "flet-desktop-full-ok")))
            finally:
                self.mo_mod.os.path.expanduser = orig_expand

    def test_ssl_env_never_keeps_deleted_or_mei_path(self):
        orig_ssl = os.environ.get("SSL_CERT_FILE")
        orig_req = os.environ.get("REQUESTS_CA_BUNDLE")
        try:
            os.environ["SSL_CERT_FILE"] = r"C:\Temp\_MEI12345\certifi\cacert.pem"
            os.environ["REQUESTS_CA_BUNDLE"] = r"C:\does\not\exist\cacert.pem"
            ca = self.mo_mod._chuan_bi_ssl_certifi()
            self.assertNotIn("_MEI", os.environ.get("SSL_CERT_FILE", ""))
            self.assertNotIn("does\\not\\exist", os.environ.get("REQUESTS_CA_BUNDLE", ""))
            if ca:
                self.assertTrue(os.path.isfile(ca))
        finally:
            for k, old in (("SSL_CERT_FILE", orig_ssl), ("REQUESTS_CA_BUNDLE", orig_req)):
                if old is None:
                    os.environ.pop(k, None)
                else:
                    os.environ[k] = old

    def test_overlay_control_panel_bundled(self):
        html_path = os.path.join(APP_ROOT, "obs", "bang-dieu-khien.html")
        self.assertTrue(os.path.isfile(html_path))
        with open(html_path, encoding="utf-8") as f:
            txt = f.read()
        self.assertIn("OVERLAY_TEMPLATE", txt)
        self.assertIn("overlay.html", txt)


if __name__ == "__main__":
    unittest.main()
