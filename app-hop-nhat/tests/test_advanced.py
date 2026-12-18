# -*- coding: utf-8 -*-
"""Bo test nang cao (pytest + Hypothesis + DSP + OBS anti-replay + Flet UI callbacks)."""
import importlib.util
import os
import sys
import tempfile
import types
import wave

import numpy as np
import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

APP_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _load(ten, rel_path):
    duong = os.path.join(APP_ROOT, rel_path)
    spec = importlib.util.spec_from_file_location(ten, duong)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# ---------------- 1. Hypothesis property-based fuzz tests ----------------
_doc_mod = _load("doc_omnivoice_hyp", "app/doc-omnivoice.py")
_chep_mod = _load("chep_loi_hyp", "app/chep-loi.py")
_be_mod = _load("giao_dien_hyp", "app/giao-dien.py")


@settings(max_examples=80, deadline=None)
@given(text=st.text(min_size=0, max_size=120))
def test_fuzz_chuan_hoa_text_never_crashes(text):
    out = _doc_mod.chuan_hoa_text(text)
    assert isinstance(out, str)


@settings(max_examples=60, deadline=None)
@given(n=st.integers(min_value=0, max_value=10**15))
def test_fuzz_so_thanh_chu_valid_vietnamese(n):
    out = _doc_mod.so_thanh_chu(n)
    assert isinstance(out, str)
    assert len(out) > 0


@settings(max_examples=60, deadline=None)
@given(raw_name=st.text(min_size=0, max_size=100))
def test_fuzz_ten_an_toan_blocks_traversal(raw_name):
    safe = _be_mod.ten_an_toan(raw_name)
    assert isinstance(safe, str)
    assert len(safe) > 0
    assert "/" not in safe and "\\" not in safe
    assert ".." not in safe
    assert not safe.startswith(".")


@settings(max_examples=50, deadline=None)
@given(
    segments=st.lists(
        st.tuples(
            st.floats(min_value=-5.0, max_value=100.0, allow_nan=False, allow_infinity=False),
            st.floats(min_value=-5.0, max_value=105.0, allow_nan=False, allow_infinity=False),
            st.text(min_size=0, max_size=30),
        ),
        min_size=0,
        max_size=12,
    )
)
def test_fuzz_chia_cum_always_monotonic_and_valid(segments):
    asr = [{"start": a, "end": b, "text": t, "words": []} for (a, b, t) in segments]
    cum = _chep_mod.chia_cum(asr)
    for d in cum:
        assert 0.0 <= d["start"] < d["end"]
        assert d["text"].strip() != ""
    for prev, nxt in zip(cum, cum[1:], strict=False):
        assert prev["start"] <= nxt["start"]


# ---------------- 2. DSP synthesis real test (doi_nhan_nha) ----------------
def test_dsp_tao_danh_sach_ban_unique_and_bounds():
    dsp = _load("doi_nhan_nha_t", "app/doi_nhan_nha.py")
    grid = dsp.tao_danh_sach_ban(81, engine="praat")
    assert len(grid) == 81
    assert len({(st_v, rg_v) for st_v, rg_v, _fm, _gn in grid}) == 81
    with pytest.raises(ValueError):
        dsp.tao_danh_sach_ban(0, engine="praat")
    with pytest.raises(ValueError):
        dsp.tao_danh_sach_ban(82, engine="praat")


def test_dsp_praat_and_world_synthesize_valid_wav():
    dsp = _load("doi_nhan_nha_synth", "app/doi_nhan_nha.py")
    import soundfile as sf

    sr = 16000
    t = np.linspace(0, 1.2, int(sr * 1.2), endpoint=False)
    # Voiced pseudo-speech harmonic signal (F0 ~ 180 Hz)
    y = (
        0.35 * np.sin(2 * np.pi * 180 * t)
        + 0.15 * np.sin(2 * np.pi * 360 * t)
        + 0.08 * np.sin(2 * np.pi * 540 * t)
    ).astype(np.float64)

    with tempfile.TemporaryDirectory() as tmp:
        src_wav = os.path.join(tmp, "voice.wav")
        sf.write(src_wav, y, sr, subtype="PCM_16")
        outdir = os.path.join(tmp, "out")
        os.makedirs(outdir)
        pt = dsp.phan_tich_chung(y, sr)
        nhom = {
            "input": src_wav,
            "outdir": outdir,
            "ten_goc": "testvoice",
            "engine": "praat",
            "ds_ban": [(1, -1.0, 0.9, 0, 1.0), (2, 1.5, 1.1, 0, 1.0)],
            "kiem_tra": False,
            "fp_goc": None,
            "so_worker": 1,
            "phan_tich": pt,
            "chi_so_nhom": 0,
        }
        _idx, bao_cao, loi = dsp.lam_nhom_ban(nhom)
        assert loi == []
        assert len(bao_cao) == 2
        for n in (1, 2):
            out_file = os.path.join(outdir, f"testvoice_ban{n}.wav")
            assert os.path.isfile(out_file)
            assert os.path.getsize(out_file) > 1000
            with wave.open(out_file, "rb") as w:
                assert w.getnframes() == len(y)


# ---------------- 3. OBS anti-replay logic test (mocked obspython) ----------------
def test_obs_anti_replay_no_repeat_until_exhausted():
    fake_obs = types.SimpleNamespace(
        OBS_SOURCE_TYPE_INPUT=0,
        LOG_INFO=0,
        LOG_WARNING=1,
        LOG_ERROR=2,
        script_log=lambda *_a: None,
        obs_get_source_by_name=lambda _n: None,
        obs_source_release=lambda _s: None,
    )
    sys.modules["obspython"] = fake_obs
    try:
        obs_mod = _load("obs_tron_t", "obs/obs-tron-app.py")
        with tempfile.TemporaryDirectory() as tmp:
            bt_dir = os.path.join(tmp, "du-lieu", "bien-tau", "giong1")
            os.makedirs(bt_dir)
            obs_mod.thu_muc_mux = os.path.join(tmp, "du-lieu", "da-mux")
            os.makedirs(obs_mod.thu_muc_mux, exist_ok=True)
            for k in range(1, 5):
                with open(os.path.join(bt_dir, f"giong1_ban{k}.wav"), "wb") as f:
                    f.write(b"WAV")
            state = obs_mod._mac_dinh_state_tron()
            nhom = obs_mod.phan_nhom_mau_giong(state)
            assert "giong1" in nhom and len(nhom["giong1"]) == 4

            # 4 rounds must pick 4 distinct variants before resetting
            picked = []
            for _ in range(4):
                res = obs_mod.chon_ban_nguyen_ban(state, nhom, mau_chon="giong1")
                assert res is not None
                picked.append(res[1])
            assert len(set(picked)) == 4

            # 5th round starts cycle #2 cleanly without failing
            res5 = obs_mod.chon_ban_nguyen_ban(state, nhom, mau_chon="giong1")
            assert res5 is not None
            assert state["so_chu_ky_nguyen_ban"] == 1

            # Greedy mixed selector must produce exact length and non-repeating adjacent sources
            seq = obs_mod._chon_greedy_theo_vi_tri(
                nhom["giong1"], so_doan=6, da_dung_vi_tri={}, cap_cam_nguon=set()
            )
            assert len(seq) == 6
            for a, b in zip(seq, seq[1:], strict=False):
                assert a != b
    finally:
        sys.modules.pop("obspython", None)


# ---------------- 4. Flet Desktop UI interactive callbacks smoke test ----------------
def test_app_desktop_build_and_edit_callbacks(tmp_path, monkeypatch):
    pytest.importorskip("flet")
    desktop_mod = _load("app_desktop_ui_t", "app/app-desktop.py")
    be = desktop_mod.be

    # Isolate backend directories to tmp_path and prevent background heavy threads
    monkeypatch.setenv("APP_HOP_NHAT_KHONG_NAP_TRUOC", "1")
    monkeypatch.setenv("APP_HOP_NHAT_KHONG_TU_DON", "1")
    be.GOC_APP = str(tmp_path)
    be.THU_MUC_DU_LIEU = str(tmp_path / "du-lieu")
    be.LAM_VIEC = str(tmp_path / "du-lieu" / "video-goc")
    be.THU_MUC_GIONG_NEN = str(tmp_path / "du-lieu" / "giong")
    be.THU_MUC_GIONG = str(tmp_path / "du-lieu" / "giong" / "giong-mau")
    be.THU_MUC_BIEN_TAU = str(tmp_path / "du-lieu" / "bien-tau")
    be.THU_MUC_MUX = str(tmp_path / "du-lieu" / "da-mux")
    be.THU_MUC_MAU_OV = str(tmp_path / "du-lieu" / "mau-openvoice")
    be.THU_MUC_REN_OV = str(tmp_path / "du-lieu" / "openvoice-ren")
    be.FILE_STATE_TRON = str(tmp_path / "du-lieu" / "tron-mux-state.json")
    be.FILE_CAU_HINH_PHAT = str(tmp_path / "du-lieu" / "cau-hinh-phat.json")
    be.FILE_VIDEO_CAM = str(tmp_path / "du-lieu" / "video-cam.mp4")
    be.FILE_LUU_DOAN = str(tmp_path / "du-lieu" / "video-goc" / "doan-da-chep.json")
    be.THU_MUC_TEST_BUG = str(tmp_path / "test bug")
    with be.KHOA:
        be.DU_LIEU = {
            "file_goc": str(tmp_path / "du-lieu" / "video-goc" / "demo.mp4"),
            "file_sig": "demo:10:abc",
            "tong_thoi_luong": 5.0,
            "cum": [{"start": 0.0, "end": 2.5, "text": "Xin chao"}],
        }

    class _FakePage:
        def __init__(self):
            self.controls = []
            self.services = []
            self.window = types.SimpleNamespace()
            self.title = ""
            self.bgcolor = None
            self.padding = None
            self.theme = None

        def add(self, *ctrl):
            self.controls.extend(ctrl)

        def update(self):
            pass

        def run_task(self, coro_fn):
            # Ignore scheduling asyncio loop in sync unit test
            pass

    page = _FakePage()
    app = desktop_mod.AppDesktop(page)
    app._ve_tat_ca()
    assert len(app._o_doan) == 1

    # Simulate user typing inside transcript TextField (regression test for v1.7.4 crash)
    app._o_doan[0].value = "Xin chao ca nha"
    app._o_doan[0].on_change(types.SimpleNamespace(control=app._o_doan[0]))
    if app._timer_luu_doan is not None:
        app._timer_luu_doan.cancel()
    app._luu_doan()
    assert be.DU_LIEU["cum"][0]["text"] == "Xin chao ca nha"

    # Cache optimization: calling _ve_tat_ca again with unchanged cum keeps TextField instances
    prev_field = app._o_doan[0]
    app._ve_tat_ca()
    assert app._o_doan[0] is prev_field

    # Toggle tabs, log drawer, num_step selector, and cooperative Stop button
    for idx in range(4):
        app._doi_tab(idx)
    app._doi_nhat_ky()
    assert app._log_mo is True
    app.dd_num_step.value = "16"
    with be.KHOA:
        be.TRANG_THAI["dang_chay"] = True
        be.TRANG_THAI["viec"] = "doc-nhieu-giong"
    try:
        app._cap_nhat_trang_thai(True, "doc-nhieu-giong")
        assert app._nut_dung_toan_cuc.visible is True
        app._dung_viec(None)
        assert be.TIEN_TRINH["dung_theo_yeu_cau"] is True
    finally:
        with be.KHOA:
            be.TRANG_THAI["dang_chay"] = False
            be.TRANG_THAI["viec"] = ""
    app._cap_nhat_trang_thai(False, "")
    assert app._nut_dung_toan_cuc.visible is False


def test_mo_app_handles_ctrl_c_and_cleans_tilde_dirs(tmp_path, monkeypatch):
    mo = _load("mo_app_pip_t", "mo-app.py")
    sp = tmp_path / "Lib" / "site-packages"
    sp.mkdir(parents=True)
    bad_dir = sp / "~ibrosa"
    bad_dir.mkdir()
    (bad_dir / "junk.txt").write_text("x", encoding="utf-8")
    good_dir = sp / "librosa"
    good_dir.mkdir()

    def _fake_run(cmd, **_kw):
        if "sysconfig" in " ".join(cmd):
            return types.SimpleNamespace(returncode=0, stdout=str(sp) + "\n", stderr="")
        return types.SimpleNamespace(returncode=3221225786, stdout="", stderr="")

    monkeypatch.setattr(mo.subprocess, "run", _fake_run)
    removed = mo._don_tam_site_packages([sys.executable])
    assert removed == 1
    assert not bad_dir.exists()
    assert good_dir.exists()

    with pytest.raises(RuntimeError, match="3221225786"):
        mo.chay([sys.executable, "-m", "pip"], "cai thu vien")
