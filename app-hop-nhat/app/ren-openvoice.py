# -*- coding: utf-8 -*-
"""Ren mau OpenVoice cho app hop nhat v1.4 — chay tien trinh con rieng.

Giao dien (giao-dien.py) goi file nay bang subprocess de loi OpenVoice
khong sap server app; stderr/exception duoc giao dien ghi vao thu muc
"test bug". Logic convert tai dung nguyen worker da test
worker-openvoice-goc.py (ban sao worker v1.3.18): nap
ToneColorConverter 1 lan, trich source_se tu 30 giay dau file goc,
moi mau dich convert o CAO DO 0 (phuc vu hybrid/DSP nhan 81 ban),
chia doan 120 giay chong 50ms + noi crossfade + can khop khau hinh,
ra wav 24000 Hz mono dung bang do dai file goc.

Ke hoach ren doc tu file JSON (--ke-hoach):
  {"goc": "<audio goc wav>", "tau": 0.3,
   "openvoice_dir": "C:\\\\openvoice",
   "viec": [{"mau": "<file mau giong>", "ra": "<file wav dich>"}, ...]}
Moi ban ghi ra file .tam.wav truoc, xong moi doi ten thanh file dich
(dung an toan giua chung khong de file do dang). Mau nao loi thi ghi
log + tiep tuc mau sau; cuoi cung ma thoat != 0 neu co mau loi de giao
dien ghi test bug (ban thanh cong van giu nguyen).
"""
import argparse
import importlib.util
import json
import os
import sys
import traceback

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

GOC = os.path.dirname(os.path.abspath(__file__))


def nap_worker():
    spec = importlib.util.spec_from_file_location(
        "worker_openvoice_goc", os.path.join(GOC, "worker-openvoice-goc.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def main():
    parser = argparse.ArgumentParser(
        description="Ren mau OpenVoice cao do 0 cho app hop nhat")
    parser.add_argument("--ke-hoach", required=True,
                        help="File JSON ke hoach ren (giao dien ghi)")
    args = parser.parse_args()
    try:
        with open(args.ke_hoach, encoding="utf-8") as f:
            ke_hoach = json.load(f)
    except Exception as e:
        print(f"LOI: khong doc duoc ke hoach ren ({e}).", flush=True)
        return 2
    if not isinstance(ke_hoach, dict):
        print("LOI: ke hoach ren khong hop le.", flush=True)
        return 2
    goc = ke_hoach.get("goc") or ""
    viec = ke_hoach.get("viec") or []
    if not isinstance(viec, list) or not all(
            isinstance(m, dict) and m.get("mau") and m.get("ra")
            for m in viec):
        print("LOI: ke hoach ren thieu mau/ra hop le.", flush=True)
        return 2
    cac_ra = [os.path.normcase(os.path.abspath(m["ra"])) for m in viec]
    if len(set(cac_ra)) != len(cac_ra):
        print("LOI: ke hoach ren trung file dich.", flush=True)
        return 2
    if any(os.path.normcase(os.path.abspath(m["mau"]))
           == os.path.normcase(os.path.abspath(m["ra"])) for m in viec):
        print("LOI: file mau trung file dich.", flush=True)
        return 2
    if not viec:
        print("LOI: ke hoach ren rong (chua chon mau nao).", flush=True)
        return 2
    if not os.path.isfile(goc):
        print(f"LOI: khong thay audio goc: {goc}", flush=True)
        return 2

    w = nap_worker()
    # Ghi de cau hinh worker theo app (worker goc tro C:\OBS-AntiReplay).
    ov_dir = ke_hoach.get("openvoice_dir") or w.OPENVOICE_DIR
    w.OPENVOICE_DIR = ov_dir
    w.CHECKPOINT_DIR = os.path.join(ov_dir, "checkpoints_v2", "converter")
    thu_muc_ra = os.path.dirname(os.path.abspath(viec[0]["ra"]))
    os.makedirs(thu_muc_ra, exist_ok=True)
    w.OUT_DIR = thu_muc_ra
    w.LOG_FILE = os.path.join(thu_muc_ra, "openvoice-worker.log")
    try:
        tau = float(ke_hoach.get("tau", 0.3))
    except (TypeError, ValueError):
        print("LOI: tau khong hop le (0,1-0,7).", flush=True)
        return 2
    w.TAU = max(0.1, min(0.7, tau))
    ckpt = os.path.join(w.CHECKPOINT_DIR, "checkpoint.pth")
    cfg = os.path.join(w.CHECKPOINT_DIR, "config.json")
    if not (os.path.isfile(cfg) and os.path.getsize(cfg) > 0
            and os.path.isfile(ckpt)
            and os.path.getsize(ckpt) > 100 * 1048576):
        print("LOI: chua cai du OpenVoice (thieu checkpoint V2 o "
              f"{w.CHECKPOINT_DIR}) - bam nut Cai OpenVoice o tab Tao "
              "giong roi ren lai.", flush=True)
        return 1
    print(f"Ren OpenVoice: {len(viec)} mau, tau {w.TAU:.2f}, cao do 0, "
          f"repo {ov_dir}", flush=True)

    conv = w.khoi_dong_openvoice()
    if conv is None:
        print("LOI: khong nap duoc OpenVoice (xem log phia tren) - "
              "bam nut Cai OpenVoice o tab Tao giong roi ren lai.",
              flush=True)
        return 1
    # Luon xoa cache source_se cu truoc khi trich tu file goc moi de
    # khong bao gio dinh am thanh video cu.
    nguon_30s_cu = os.path.join(thu_muc_ra, "_tam", "nguon-30s.wav")
    try:
        if os.path.isfile(nguon_30s_cu):
            os.remove(nguon_30s_cu)
    except OSError:
        pass
    w._SRC_SE = None
    w._SRC_SE_SIG = None
    if w.lay_source_se(conv, goc) is None:
        print("LOI: khong trich duoc dac trung giong goc (source_se).",
              flush=True)
        return 1

    for muc in viec:
        os.makedirs(os.path.dirname(os.path.abspath(muc["ra"])),
                    exist_ok=True)
    thu_muc_tam = os.path.join(thu_muc_ra, "_tam-ren")
    os.makedirs(thu_muc_tam, exist_ok=True)
    loi = []
    for i, muc in enumerate(viec, 1):
        mau, ra = muc["mau"], muc["ra"]
        ten = os.path.basename(ra)
        print(f"[{i}/{len(viec)}] Dang ren {ten} tu mau "
              f"{os.path.basename(mau)} ...", flush=True)
        if not os.path.isfile(mau):
            print(f"LOI: khong thay file mau {mau}", flush=True)
            loi.append(ten)
            continue
        tam = ra + ".tam.wav"
        try:
            if os.path.exists(tam):
                os.remove(tam)
            ok = w.convert_ban(
                goc, mau, tam, thu_muc_tam,
                tien_do=lambda pct, _i=i: print(
                    f"TIEN_DO {_i}/{len(viec)} {pct}%", flush=True))
            if not ok or not w._wav_hop_le(tam):
                raise RuntimeError("convert khong ra file wav hop le")
            # Can khop khau hinh nhu worker goc (loi chi canh bao).
            try:
                w.can_dong_bo_audio(goc, tam)
            except Exception as e:
                print(f"CANH BAO can khop {ten}: {e}", flush=True)
            os.replace(tam, ra)
            print(f"[{i}/{len(viec)}] Xong {ten} "
                  f"({w._do_dai_giay(ra):.1f} giay).", flush=True)
        except Exception:
            traceback.print_exc()
            loi.append(ten)
            try:
                if os.path.exists(tam):
                    os.remove(tam)
            except Exception:
                pass
    if loi:
        print(f"LOI: {len(loi)}/{len(viec)} mau ren that bai: "
              + ", ".join(loi), flush=True)
        return 1
    print(f"Xong ren {len(viec)} mau OpenVoice (cao do 0).", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
