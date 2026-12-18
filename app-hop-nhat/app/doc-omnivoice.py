# -*- coding: utf-8 -*-
"""Buoc 2: OmniVoice doc tung cum, ep duration dung do dai cum goc.

Doc doan.json (moc thoi gian) + doan.txt (text da sua, neu co) o buoc 1,
doc tung cum bang OmniVoice voi duration = do dai cum goc va
postprocess_output=False de do dai ra khop tuyet doi, ghi vao doan-tts/.

Giong doc:
  - Mac dinh: giong tu dong (model tu chon).
  - Clone giong: --ref-wav mau.wav --ref-text "loi thoai cua mau"
    (mau 3-10 giay, cung ngon ngu tieng Viet, sach tieng on).
  - Thiet ke giong: --thiet-ke "female, young adult, high pitch"
    (luu y: thiet ke giong chi hoc tieng Trung/Anh, tieng Viet co the
    khong on dinh - clone giong on dinh hon).

Can GPU NVIDIA + da cai: pip install omnivoice (kem PyTorch CUDA).
Lan chay dau model tu tai ve tu HuggingFace (can mang + o dia).

Cach dung:
  python doc-omnivoice.py
  python doc-omnivoice.py --ref-wav giong-mau.wav --ref-text "xin chao cac me"
"""
import os as _os
_os.environ.setdefault("TORCH_COMPILE_DISABLE", "1")
# Tranhtrang 429 HuggingFace cho kernels-community/rotary trong transformers >=5.x
_os.environ.setdefault("USE_HUB_KERNELS", "NO")
import argparse
import json
import os
import re
import sys

# ---------- chuan hoa so thanh chu tieng Viet (gia tien, phan tram...) ----------
_DON_VI = ["không", "một", "hai", "ba", "bốn", "năm", "sáu", "bảy", "tám", "chín"]


def _doc_3_so(n, day_du=False):
    tram, chuc, dv = n // 100, (n % 100) // 10, n % 10
    phan = []
    if tram or day_du:
        phan.append(f"{_DON_VI[tram]} trăm")
    if chuc == 0:
        if dv and (tram or day_du):
            phan.append("linh")
    elif chuc == 1:
        phan.append("mười")
    else:
        phan.append(f"{_DON_VI[chuc]} mươi")
    if dv:
        if dv == 1 and chuc > 1:
            phan.append("mốt")
        elif dv == 5 and chuc >= 1:
            phan.append("lăm")
        else:
            phan.append(_DON_VI[dv])
    return " ".join(phan)


def so_thanh_chu(n):
    if n == 0:
        return "không"
    if n > 999_999_999_999:
        # So qua lon (ma don hang, so dien thoai dai...): doc tung chu
        # so, tranh tran bang nhom ty gay IndexError.
        return " ".join(_DON_VI[int(c)] for c in str(n))
    nhom = [(10 ** 9, "tỷ"), (10 ** 6, "triệu"), (10 ** 3, "nghìn"), (1, "")]
    phan, con = [], n
    for gia_tri, ten in nhom:
        q, con = divmod(con, gia_tri)
        if q:
            phan.append(_doc_3_so(q, day_du=bool(phan)) + (f" {ten}" if ten else ""))
    return " ".join(phan)


def chuan_hoa_text(text):
    """Doi so thanh chu de TTS doc dung: 149.000d, 50%, 1,5, 3-4..."""
    t = text
    # khoang so: 3-4 -> ba den bon (chi khi ca 2 phia la so thuan)
    t = re.sub(r"\b(\d+)\s*-\s*(\d+)\b",
               lambda m: f"{so_thanh_chu(int(m.group(1)))} đến "
                         f"{so_thanh_chu(int(m.group(2)))}", t)
    # so co dau phan cach nghin: 149.000 / 1.500.000
    # (khong doi so thap phan kieu 1.5 - dau cham + 1-2 chu so)
    t = re.sub(r"(?<![\d.])\d{1,3}(?:\.\d{3})+(?!\d)",
               lambda m: so_thanh_chu(int(m.group(0).replace(".", ""))), t)
    def _thap_phan(nguyen, le):
        return (f"{so_thanh_chu(int(nguyen))} phẩy "
                + " ".join(_DON_VI[int(c)] for c in le))
    # 2k5 -> hai phay nam nghin (2500); 149k/149kđ -> ... nghin
    t = re.sub(r"(?<![\d.])(\d+)k(\d)(?![\d])",
               lambda m: _thap_phan(m.group(1), m.group(2)) + " nghìn", t)
    t = re.sub(r"(?<![\d.])(\d+)[.,](\d+)k(?=đ|₫|(?![A-Za-zÀ-ỹ\d]))",
               lambda m: _thap_phan(m.group(1), m.group(2)) + " nghìn", t)
    t = re.sub(r"(?<![\d.])(\d+)k(?=đ|₫|(?![A-Za-zÀ-ỹ\d]))",
               lambda m: so_thanh_chu(int(m.group(1))) + " nghìn", t)
    # so thap phan dau phay/cham + phan tram: 1,5% / 12.5%
    t = re.sub(r"\b(\d+)[.,](\d+)\s*%",
               lambda m: _thap_phan(m.group(1), m.group(2))
                         + " phần trăm", t)
    # so thap phan dau phay/cham: 1,5 / 1.5 (phan cach nghin da xu ly)
    t = re.sub(r"\b(\d+)[.,](\d{1,2})\b",
               lambda m: _thap_phan(m.group(1), m.group(2)), t)
    t = re.sub(r"\b(\d+),(\d{3,})\b",
               lambda m: _thap_phan(m.group(1), m.group(2)), t)
    # phan tram nguyen
    t = re.sub(r"(\d+)\s*%",
               lambda m: f"{so_thanh_chu(int(m.group(1)))} phần trăm", t)
    # so nguyen con lai (khong dung vao chu+so nhu MK7, D3, K2)
    t = re.sub(r"(?<![A-Za-zÀ-ỹ\d.])\d+(?![A-Za-zÀ-ỹ\d])",
               lambda m: so_thanh_chu(int(m.group(0))), t)
    # don vi tien: 149.000d / 149.000₫
    t = re.sub(r"(\S)\s*đ\b", r"\1 đồng", t)
    t = t.replace("₫", " đồng")
    return re.sub(r"\s+", " ", t).strip()


def doc_doan(thu_muc):
    """Doc doan.json; neu co doan.txt thi lay text da sua tu do."""
    with open(os.path.join(thu_muc, "doan.json"), encoding="utf-8") as f:
        du_lieu = json.load(f)
    cum = du_lieu["cum"]
    duong_txt = os.path.join(thu_muc, "doan.txt")
    if os.path.exists(duong_txt):
        dong = []
        with open(duong_txt, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#"):
                    continue
                m = re.match(r"\[\s*[\d.]+\s*->\s*[\d.]+\s*\]\s*(.*)", line)
                dong.append(m.group(1).strip() if m else line)
        if len(dong) == len(cum):
            for d, text in zip(cum, dong, strict=True):
                d["text"] = text
            print(f"Da lay text da sua tu doan.txt ({len(dong)} doan).")
        else:
            print(f"CANH BAO: doan.txt co {len(dong)} dong nhung doan.json co "
                  f"{len(cum)} doan - dung text goc trong doan.json.")
    return du_lieu, cum


def main():
    ap = argparse.ArgumentParser(description="OmniVoice doc tung cum ep duration")
    ap.add_argument("--thumuc", default=".", help="thu muc chua doan.json/doan.txt")
    ap.add_argument("--ref-wav", help="file mau giong 3-10 giay de clone")
    ap.add_argument("--ref-text", help="loi thoai cua file mau giong")
    ap.add_argument("--thiet-ke", help='mo ta giong, vd "female, young adult"')
    ap.add_argument("--model", default="k2-fsa/OmniVoice",
                    help="model OmniVoice (mac dinh ban goc)")
    ap.add_argument("--num-step", type=int, default=32,
                    help="so buoc khu nhieu (mac dinh 32: lau hon, "
                         "chat luong cao nhat; 16 nhanh hon)")
    args = ap.parse_args()

    du_lieu, cum = doc_doan(args.thumuc)
    ra = os.path.join(args.thumuc, "doan-tts")
    os.makedirs(ra, exist_ok=True)

    try:
        import torch
        import soundfile as sf
        from omnivoice import OmniVoice
    except ImportError as e:
        print(f"Thieu thu vien: {e}\nCai dat: pip install omnivoice soundfile "
              "(kem PyTorch ban CUDA cho GPU NVIDIA).")
        return 1

    co_gpu = torch.cuda.is_available()
    print(f"Thiet bi: {'GPU CUDA' if co_gpu else 'CPU (se rat cham)'}")
    model = OmniVoice.from_pretrained(
        args.model,
        device_map="cuda:0" if co_gpu else "cpu",
        dtype=torch.float16 if co_gpu else torch.float32)

    kwargs_giong = {}
    if args.ref_wav:
        kwargs_giong = {"ref_audio": args.ref_wav,
                        "ref_text": args.ref_text or ""}
        print(f"Clone giong tu: {args.ref_wav}")
    elif args.thiet_ke:
        kwargs_giong = {"instruct": args.thiet_ke}
        print(f"Thiet ke giong: {args.thiet_ke}")
    else:
        print("CANH BAO: giong tu dong = MOI DOAN 1 GIONG KHAC NHAU "
              "(model tu chon lai moi lan doc). Muon 1 giong duy nhat cho "
              "ca video thi dung giao-dien.py de chon/clone giong, hoac "
              "truyen --ref-wav + --ref-text.")

    loi = 0
    for i, d in enumerate(cum, 1):
        muc_tieu = round(d["end"] - d["start"], 3)
        text = chuan_hoa_text(d["text"])
        audio = model.generate(
            text=text, language="vi", duration=muc_tieu,
            num_step=args.num_step, postprocess_output=False,
            pad_duration=0.0, fade_duration=0.02, **kwargs_giong)
        # generate tra ve list cac mang numpy (24kHz)
        mang = audio[0] if isinstance(audio, (list, tuple)) else audio
        duong_ra = os.path.join(ra, f"doan-{i:03d}.wav")
        sf.write(duong_ra, mang, 24000)
        thuc_te = len(mang) / 24000.0
        lech = thuc_te - muc_tieu
        dau = "OK " if abs(lech) <= 0.12 else "LECH"
        if abs(lech) > 0.12:
            loi += 1
        print(f"[{i:3d}/{len(cum)}] {dau} muc tieu {muc_tieu:.2f}s, "
              f"ra {thuc_te:.2f}s (lech {lech:+.2f}s) | {text[:60]}")
    print(f"\nXong {len(cum)} doan vao {ra}/"
          + (f" ({loi} doan lech > 0,12s - buoc ghep se keo lai)" if loi else ""))
    print("Buoc 3: python ghep-khop.py")
    return 0


if __name__ == "__main__":
    sys.exit(main())
