# -*- coding: utf-8 -*-
"""Giao dien web cuc bo: cho video vao -> chon/clone giong -> doc khop khau hinh.

Chay tren may Windows co GPU cua Dat (cung may da chay chay-thu-mau.bat):
  python giao-dien.py        (hoac chay giao-dien.bat)
Roi mo trinh duyet vao http://127.0.0.1:8765

Luon khoa 1 giong cho toan bo doan (giong mau chon tu danh sach tao san,
hoac clone tu file mau 3-10 giay) - khac ban thu v0.1 moi doan 1 giong.
Model OmniVoice nap 1 lan khi can dung dau tien, giu trong bo nho.

Thu muc lam-viec/ canh file nay chua: file tai len, giong mau, ket qua.
"""
import importlib.util
import json
import os
import re
import subprocess
import sys
import threading
import time
import traceback
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs, unquote

# Tranh duong torch.compile can triton (Windows hay thieu module nay)
os.environ.setdefault("TORCH_COMPILE_DISABLE", "1")

GOC = os.path.dirname(os.path.abspath(__file__))
LAM_VIEC = os.path.join(GOC, "lam-viec")
THU_MUC_GIONG = os.path.join(LAM_VIEC, "giong-mau")
CONG = 8765
FILE_LUU_DOAN = os.path.join(LAM_VIEC, "doan-da-chep.json")

CAU_MAU = ("Xin chào các mẹ, hôm nay mình giới thiệu một sản phẩm rất tiện "
           "cho bé, mẹ nào quan tâm thì nghe mình chia sẻ nhé.")


def _nap_module(ten, ten_file):
    spec = importlib.util.spec_from_file_location(
        ten, os.path.join(GOC, ten_file))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# Windows: faster-whisper (ctranslate2) can cuDNN/cuBLAS nam trong thu muc
# lib cua PyTorch CUDA - dang ky duong dan DLL de chep loi dung duoc GPU.
try:
    import torch as _torch
    _lib_torch = os.path.join(os.path.dirname(_torch.__file__), "lib")
    if os.path.isdir(_lib_torch) and hasattr(os, "add_dll_directory"):
        os.add_dll_directory(_lib_torch)
except Exception:
    pass

chep_mod = _nap_module("chep_loi", "chep-loi.py")
doc_mod = _nap_module("doc_omnivoice", "doc-omnivoice.py")
ghep_mod = _nap_module("ghep_khop", "ghep-khop.py")

# ---------------- trang thai dung chung ----------------
KHOA = threading.Lock()
TRANG_THAI = {"dang_chay": False, "viec": "", "log": [], "xong": None}
DU_LIEU = {"file_goc": None, "tong_thoi_luong": 0, "cum": []}
MODEL = {"model": None, "thiet_bi": None}


def luu_du_lieu():
    """Luu bang doan da chep + text da sua, de mo lai giao dien khong mat."""
    try:
        os.makedirs(LAM_VIEC, exist_ok=True)
        with KHOA:
            du_lieu = dict(DU_LIEU)
        tam = FILE_LUU_DOAN + ".tam"
        with open(tam, "w", encoding="utf-8") as f:
            json.dump(du_lieu, f, ensure_ascii=False)
        os.replace(tam, FILE_LUU_DOAN)
    except Exception:
        pass


def khoi_phuc_du_lieu():
    """Nap lai bang doan tu lan chay truoc (neu file goc con trong lam-viec)."""
    try:
        with open(FILE_LUU_DOAN, encoding="utf-8") as f:
            du_lieu = json.load(f)
        cum = du_lieu.get("cum") or []
        if not cum:
            return
        file_goc = du_lieu.get("file_goc")
        if file_goc and not os.path.isfile(file_goc):
            ung_vien = os.path.join(LAM_VIEC, os.path.basename(file_goc))
            file_goc = ung_vien if os.path.isfile(ung_vien) else None
        with KHOA:
            DU_LIEU.update({
                "file_goc": file_goc,
                "tong_thoi_luong": du_lieu.get("tong_thoi_luong", 0),
                "cum": cum})
        print(f"Da khoi phuc {len(cum)} doan da chep tu lan chay truoc.")
    except Exception:
        pass


def ghi_log(dong):
    with KHOA:
        TRANG_THAI["log"].append(str(dong))
        if len(TRANG_THAI["log"]) > 300:
            TRANG_THAI["log"] = TRANG_THAI["log"][-300:]
    print(dong, flush=True)


def chay_viec(ten_viec, ham):
    """Chay 1 viec nen; tra False neu dang co viec khac chay."""
    with KHOA:
        if TRANG_THAI["dang_chay"]:
            return False
        TRANG_THAI.update({"dang_chay": True, "viec": ten_viec,
                           "log": [], "xong": None})

    def _chay():
        try:
            ket_qua = ham()
            with KHOA:
                TRANG_THAI["xong"] = {"ok": True, "ket_qua": ket_qua}
        except Exception as e:
            traceback.print_exc()
            ghi_log(f"LOI: {e}")
            with KHOA:
                TRANG_THAI["xong"] = {"ok": False, "loi": str(e)}
        finally:
            with KHOA:
                TRANG_THAI["dang_chay"] = False

    threading.Thread(target=_chay, daemon=True).start()
    return True


def nap_model():
    if MODEL["model"] is not None:
        return MODEL["model"]
    ghi_log("Dang nap model OmniVoice (lan dau se lau)...")
    import torch
    from omnivoice import OmniVoice
    co_gpu = torch.cuda.is_available()
    MODEL["thiet_bi"] = "GPU CUDA" if co_gpu else "CPU (se rat cham)"
    ghi_log(f"Thiet bi: {MODEL['thiet_bi']}")
    MODEL["model"] = OmniVoice.from_pretrained(
        "k2-fsa/OmniVoice",
        device_map="cuda:0" if co_gpu else "cpu",
        dtype=torch.float16 if co_gpu else torch.float32)
    ghi_log("Nap model xong.")
    return MODEL["model"]


def ten_an_toan(ten):
    ten = os.path.basename(unquote(ten or "file"))
    ten = re.sub(r"[^\w.\- ]", "_", ten, flags=re.UNICODE).strip()
    return ten or "file"


# ---------------- cac viec chinh ----------------
def viec_chep_loi(duong_file, model_asr):
    audio = chep_mod.doc_audio_16k(duong_file)
    tong = len(audio) / 16000.0
    ghi_log(f"File: {os.path.basename(duong_file)} ({tong:.1f} giay). "
            f"Dang chep loi bang Whisper {model_asr}...")
    doan_asr, info = chep_mod.chep_loi(audio, model_asr)
    cum = chep_mod.chia_cum(doan_asr)
    with KHOA:
        DU_LIEU.update({"file_goc": duong_file,
                        "tong_thoi_luong": round(tong, 3), "cum": cum})
    luu_du_lieu()
    ghi_log(f"Xong: {len(cum)} doan. Doc lai va sua text o bang ben duoi "
            "truoc khi doc (ten san pham, so tien ASR hay nghe sai). "
            "Bang doan da duoc luu, tat/mo lai giao dien khong mat.")
    return {"tong_thoi_luong": round(tong, 3), "cum": cum}


def viec_chep_loi_mau(ten_file, model_asr):
    duong_file = os.path.join(LAM_VIEC, ten_an_toan(ten_file))
    audio = chep_mod.doc_audio_16k(duong_file)
    ghi_log(f"Dang chep loi file mau clone bang Whisper {model_asr}...")
    doan_asr, info = chep_mod.chep_loi(audio, model_asr)
    text = " ".join(d["text"].strip() for d in doan_asr if d["text"].strip())
    ghi_log(f"Loi mau nghe duoc: {text}")
    ghi_log("Kiem tra lai o o loi thoai, sua cho dung tung chu roi moi doc.")
    return {"text": text}


def viec_tao_giong(so_luong, uu_tien_nu):
    import soundfile as sf
    model = nap_model()
    os.makedirs(THU_MUC_GIONG, exist_ok=True)
    co_san = [f for f in os.listdir(THU_MUC_GIONG) if f.endswith(".wav")]
    bat_dau = len(co_san) + 1
    moi = []
    for i in range(so_luong):
        kwargs = {"instruct": "female, young adult"} if uu_tien_nu else {}
        audio = model.generate(text=CAU_MAU, language="vi",
                               num_step=16, **kwargs)
        mang = audio[0] if isinstance(audio, (list, tuple)) else audio
        ten = f"giong-{bat_dau + i:02d}.wav"
        sf.write(os.path.join(THU_MUC_GIONG, ten), mang, 24000)
        with open(os.path.join(THU_MUC_GIONG, ten + ".txt"), "w",
                  encoding="utf-8") as f:
            f.write(CAU_MAU)
        moi.append(ten)
        ghi_log(f"Da tao {ten} ({i + 1}/{so_luong})")
    ghi_log("Nghe thu va chon 1 giong hay nhat. Giong da tao duoc luu lai "
            "de dung cho video sau.")
    return {"giong_moi": moi}


def _co_luong_video(duong_file):
    """True neu file goc co luong hinh (ffprobe); khong chac thi cu thu."""
    try:
        ket = subprocess.run(
            ["ffprobe", "-v", "error", "-select_streams", "v:0",
             "-show_entries", "stream=codec_type", "-of", "csv=p=0",
             duong_file],
            capture_output=True, text=True, timeout=30)
        return bool(ket.stdout.strip())
    except Exception:
        return True


def ghep_video(file_goc, duong_audio):
    """Mux audio-khop.wav vao video goc -> lam-viec/video-khop.mp4.

    Giu nguyen hinh goc (-c:v copy, khong ren lai), chi thay tieng.
    File goc chi co tieng (khong hinh) hoac mux loi thi tra None,
    ket qua audio-khop.wav van dung duoc nhu cu.
    """
    if not file_goc or not os.path.isfile(file_goc):
        return None
    if not _co_luong_video(file_goc):
        ghi_log("File goc khong co hinh - chi xuat audio-khop.wav.")
        return None
    duong_ra = os.path.join(LAM_VIEC, "video-khop.mp4")
    try:
        subprocess.run(
            ["ffmpeg", "-y", "-v", "error", "-i", file_goc,
             "-i", duong_audio, "-map", "0:v:0", "-map", "1:a:0",
             "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
             "-movflags", "+faststart", duong_ra],
            check=True, capture_output=True, text=True, timeout=600)
    except Exception as e:
        ghi_log(f"Khong mux duoc video ({e}) - dung audio-khop.wav "
                "mux tay nhu cu.")
        return None
    ghi_log("Da ghep tieng vao video goc: video-khop.mp4 "
            "(hinh giu nguyen, chi thay tieng).")
    return "video-khop.mp4"


def _doc_va_ghep(ref_wav, ref_text, giu_nen):
    import soundfile as sf
    with KHOA:
        cum = [dict(d) for d in DU_LIEU["cum"]]
        tong = DU_LIEU["tong_thoi_luong"]
        file_goc = DU_LIEU["file_goc"]
    if not cum:
        raise ValueError("Chua co doan nao - chep loi truoc da.")
    model = nap_model()
    thu_muc_tts = os.path.join(LAM_VIEC, "doan-tts")
    os.makedirs(thu_muc_tts, exist_ok=True)
    for i, d in enumerate(cum, 1):
        muc_tieu = round(d["end"] - d["start"], 3)
        text = doc_mod.chuan_hoa_text(d["text"])
        audio = model.generate(
            text=text, language="vi", duration=muc_tieu, num_step=16,
            postprocess_output=False, pad_duration=0.0, fade_duration=0.02,
            ref_audio=ref_wav, ref_text=ref_text)
        mang = audio[0] if isinstance(audio, (list, tuple)) else audio
        sf.write(os.path.join(thu_muc_tts, f"doan-{i:03d}.wav"), mang, 24000)
        lech = len(mang) / 24000.0 - muc_tieu
        ghi_log(f"[{i}/{len(cum)}] muc tieu {muc_tieu:.2f}s "
                f"(lech {lech:+.2f}s) | {text[:50]}")
    nen = file_goc if (giu_nen and file_goc) else None
    audio_ghep, bao_cao = ghep_mod.ghep(cum, tong, thu_muc_tts, nen_goc=nen)
    duong_ra = os.path.join(LAM_VIEC, "audio-khop.wav")
    ghep_mod.ghi_wav(duong_ra, audio_ghep)
    lech_lon = max((abs(b["lech"]) for b in bao_cao if "lech" in b),
                   default=0.0)
    ghi_log(f"Xong: audio-khop.wav ({len(audio_ghep) / 24000:.2f}s, "
            f"goc {tong:.2f}s, lech lon nhat {lech_lon:.2f}s).")
    ten_video = ghep_video(file_goc, duong_ra)
    return {"file_ra": "audio-khop.wav", "file_video": ten_video,
            "bao_cao": bao_cao}


def viec_doc_giong_co_san(ten_giong, giu_nen):
    ref_wav = os.path.join(THU_MUC_GIONG, ten_an_toan(ten_giong))
    if not os.path.exists(ref_wav):
        raise ValueError(f"Khong thay giong {ten_giong}")
    ref_text = CAU_MAU
    duong_txt = ref_wav + ".txt"
    if os.path.exists(duong_txt):
        with open(duong_txt, encoding="utf-8") as f:
            ref_text = f.read().strip() or CAU_MAU
    ghi_log(f"Doc bang giong da chon: {ten_giong} (khoa 1 giong cho moi doan)")
    return _doc_va_ghep(ref_wav, ref_text, giu_nen)


def viec_doc_clone(ten_file_mau, loi_mau, giu_nen):
    goc_mau = os.path.join(LAM_VIEC, ten_an_toan(ten_file_mau))
    if not os.path.exists(goc_mau):
        raise ValueError(f"Khong thay file mau {ten_file_mau}")
    if not loi_mau.strip():
        raise ValueError("Can go loi thoai cua file mau giong de clone.")
    # chuan hoa mau ve wav 24k mono cho chac
    ref_wav = os.path.join(LAM_VIEC, "giong-clone.wav")
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", goc_mau,
                    "-vn", "-ar", "24000", "-ac", "1", ref_wav], check=True)
    ghi_log(f"Clone giong tu {ten_file_mau} (khoa 1 giong cho moi doan)")
    return _doc_va_ghep(ref_wav, loi_mau.strip(), giu_nen)


# ---------------- giao dien web ----------------
TRANG_HTML = """<!DOCTYPE html>
<html lang="vi"><head><meta charset="utf-8">
<title>OmniVoice khop khau hinh</title>
<style>
 body{font-family:system-ui,sans-serif;max-width:900px;margin:24px auto;padding:0 16px;line-height:1.5}
 h1{font-size:22px} h2{font-size:17px;margin-top:28px;border-bottom:2px solid #ddd;padding-bottom:4px}
 button{background:#0b6;color:#fff;border:0;border-radius:6px;padding:9px 16px;font-size:15px;cursor:pointer}
 button:disabled{background:#aaa;cursor:wait}
 input[type=text],textarea,select{width:100%;padding:8px;border:1px solid #bbb;border-radius:6px;font-size:15px}
 table{width:100%;border-collapse:collapse} td,th{border-bottom:1px solid #eee;padding:5px;vertical-align:top}
 td input{width:100%;padding:6px;border:1px solid #ccc;border-radius:4px}
 #log{background:#111;color:#9f9;padding:12px;border-radius:8px;height:180px;overflow:auto;
      font-family:monospace;font-size:13px;white-space:pre-wrap}
 .giong{display:flex;align-items:center;gap:10px;padding:6px 0;border-bottom:1px solid #eee}
 .tab{display:inline-block;padding:8px 14px;border:1px solid #bbb;border-bottom:0;border-radius:8px 8px 0 0;cursor:pointer}
 .tab.chon{background:#0b6;color:#fff}
 .hop{border:1px solid #bbb;border-radius:0 8px 8px 8px;padding:14px}
 .nho{color:#666;font-size:13px}
</style></head><body>
<h1>OmniVoice khop khau hinh</h1>
<p class="nho">Cho video vao, chon hoac clone 1 giong, doc khop moc thoi gian goc.
Mot giong duy nhat cho toan bo doan.</p>

<h2>Buoc 1: Video / audio goc</h2>
<input type="file" id="fileVideo" accept="video/*,audio/*">
<label class="nho">Model chep loi:
 <select id="modelAsr" style="width:auto">
  <option value="small">small (nhanh)</option>
  <option value="medium">medium</option>
  <option value="large-v3">large-v3 (chinh xac nhat, cham)</option>
 </select></label>
<button id="nutChep" onclick="chepLoi()">Chep loi</button>
<div id="bangDoan"></div>

<h2>Buoc 2: Chon giong</h2>
<span class="tab chon" id="tabCoSan" onclick="doiTab(true)">Giong co san (nghe va chon)</span>
<span class="tab" id="tabClone" onclick="doiTab(false)">Clone giong cua minh</span>
<div class="hop" id="hopCoSan">
 <label><input type="checkbox" id="uuTienNu" checked> Uu tien giong nu</label>
 <button id="nutTaoGiong" onclick="taoGiong()">Tao 8 giong mau</button>
 <div id="dsGiong"></div>
</div>
<div class="hop" id="hopClone" style="display:none">
 <p class="nho">File mau 3-10 giay, tieng Viet, sach tieng on, chi dung giong ma ban co quyen dung.</p>
 <input type="file" id="fileMau" accept="audio/*,video/*">
 <button id="nutChepMau" onclick="chepLoiMau()">Chep loi mau tu dong</button>
 <p>Loi thoai cua file mau (go dung tung chu, hoac bam nut tren roi sua lai):</p>
 <textarea id="loiMau" rows="2"></textarea>
</div>

<h2>Buoc 3: Doc + ghep</h2>
<label><input type="checkbox" id="giuNen"> Giu nhac/hieu ung o khoang lang cua video goc</label><br><br>
<button id="nutDoc" onclick="docVaGhep()">Doc bang giong da chon + ghep khop</button>
<div id="ketQua"></div>

<h2>Nhat ky</h2>
<div id="log"></div>

<script>
let cum = [], giongChon = null, dungClone = false, tenFileMau = null;
let henLuuTimer = null;
function henLuu() {
  clearTimeout(henLuuTimer);
  henLuuTimer = setTimeout(async () => {
    cum.forEach((d,i) => { const o = document.getElementById('doan'+i);
      if (o) d.text = o.value; });
    try { await fetch('/api/luu-doan', {method:'POST',
      headers:{'Content-Type':'application/json'},
      body:JSON.stringify({cum:cum})}); } catch(e) {}
  }, 600);
}
async function taiDoanDaLuu() {
  try {
    const r = await fetch('/api/doan-da-luu'); const j = await r.json();
    if (j.ok && j.cum && j.cum.length) {
      cum = j.cum; veBangDoan();
      const ghi = document.createElement('p'); ghi.className = 'nho';
      ghi.textContent = 'Da khoi phuc bang doan tu lan chay truoc' +
        (j.ten_file ? ' (' + j.ten_file + ')' : '') +
        ' - sua tiep hoac qua Buoc 2, khong phai chep loi lai.';
      document.getElementById('bangDoan').prepend(ghi);
    }
  } catch(e) {}
}

async function taiLen(file) {
  const r = await fetch('/api/tai-len?ten=' + encodeURIComponent(file.name),
    {method:'POST', body:file});
  const j = await r.json();
  if (!j.ok) throw new Error(j.loi || 'tai len loi');
  return j.ten;
}
async function goiApi(duong, duLieu) {
  const r = await fetch(duong, {method:'POST',
    headers:{'Content-Type':'application/json'}, body:JSON.stringify(duLieu)});
  const j = await r.json();
  if (!j.ok) { alert(j.loi || 'co loi'); return null; }
  return j;
}
async function choXong() {
  while (true) {
    const r = await fetch('/api/trang-thai'); const j = await r.json();
    document.getElementById('log').textContent = j.log.join('\\n');
    const log = document.getElementById('log'); log.scrollTop = log.scrollHeight;
    if (!j.dang_chay && j.xong) return j.xong;
    await new Promise(s => setTimeout(s, 800));
  }
}
function khoaNut(khoa) {
  ['nutChep','nutTaoGiong','nutDoc','nutChepMau'].forEach(id =>
    document.getElementById(id).disabled = khoa);
}
async function chepLoi() {
  const f = document.getElementById('fileVideo').files[0];
  if (!f) { alert('Chon file video/audio truoc da'); return; }
  khoaNut(true);
  try {
    const ten = await taiLen(f);
    if (!await goiApi('/api/chep-loi',
        {ten:ten, model:document.getElementById('modelAsr').value})) return;
    const xong = await choXong();
    if (xong.ok) { cum = xong.ket_qua.cum; veBangDoan(); }
  } catch(e) { alert(e.message); } finally { khoaNut(false); }
}
function veBangDoan() {
  let h = '<p class="nho">Sua text neu ASR nghe sai (ten san pham, so tien) roi moi doc.</p><table>';
  cum.forEach((d,i) => {
    h += `<tr><td style="white-space:nowrap">${d.start.toFixed(2)}s</td>
      <td style="white-space:nowrap">${(d.end-d.start).toFixed(2)}s</td>
      <td><input id="doan${i}" oninput="henLuu()" value="${d.text.replace(/"/g,'&quot;')}"></td></tr>`;
  });
  document.getElementById('bangDoan').innerHTML = h + '</table>';
}
function doiTab(coSan) {
  dungClone = !coSan;
  document.getElementById('hopCoSan').style.display = coSan ? '' : 'none';
  document.getElementById('hopClone').style.display = coSan ? 'none' : '';
  document.getElementById('tabCoSan').className = 'tab' + (coSan ? ' chon' : '');
  document.getElementById('tabClone').className = 'tab' + (coSan ? '' : ' chon');
}
async function taiDsGiong() {
  const r = await fetch('/api/giong-co-san'); const j = await r.json();
  let h = '';
  j.giong.forEach(ten => {
    h += `<div class="giong"><input type="radio" name="giong" value="${ten}"
      onchange="giongChon=this.value;localStorage.setItem('giongChon',this.value)"> <b>${ten}</b>
      <audio controls src="/api/file/giong-mau/${ten}"></audio></div>`;
  });
  document.getElementById('dsGiong').innerHTML =
    h || '<p class="nho">Chua co giong mau nao - bam "Tao 8 giong mau".</p>';
  const daChon = localStorage.getItem('giongChon');
  if (daChon) { const o = document.querySelector(
      `input[name=giong][value="${daChon}"]`);
    if (o) { o.checked = true; giongChon = daChon; } }
}
async function chepLoiMau() {
  const f = document.getElementById('fileMau').files[0];
  if (!f) { alert('Chon file mau giong truoc da'); return; }
  khoaNut(true);
  try {
    const ten = await taiLen(f);
    if (!await goiApi('/api/chep-loi-mau',
        {ten:ten, model:document.getElementById('modelAsr').value})) return;
    const xong = await choXong();
    if (xong.ok) document.getElementById('loiMau').value = xong.ket_qua.text;
  } catch(e) { alert(e.message); } finally { khoaNut(false); }
}
async function taoGiong() {
  khoaNut(true);
  try {
    if (!await goiApi('/api/tao-giong',
        {so_luong:8, uu_tien_nu:document.getElementById('uuTienNu').checked})) return;
    await choXong(); await taiDsGiong();
  } finally { khoaNut(false); }
}
async function docVaGhep() {
  if (!cum.length) { alert('Chep loi truoc da'); return; }
  cum.forEach((d,i) => d.text = document.getElementById('doan'+i).value);
  const giuNen = document.getElementById('giuNen').checked;
  khoaNut(true);
  try {
    let j;
    if (dungClone) {
      const f = document.getElementById('fileMau').files[0];
      if (!f) { alert('Chon file mau giong truoc da'); return; }
      if (!document.getElementById('loiMau').value.trim()) {
        alert('Chua co loi thoai cua file mau. Bam "Chep loi mau tu dong" roi sua lai cho dung, hoac go tay.');
        return;
      }
      tenFileMau = await taiLen(f);
      j = await goiApi('/api/doc-clone', {cum:cum, ten_file_mau:tenFileMau,
        loi_mau:document.getElementById('loiMau').value, giu_nen:giuNen});
    } else {
      if (!giongChon) { alert('Chon 1 giong mau truoc da'); return; }
      j = await goiApi('/api/doc-giong-co-san',
        {cum:cum, ten_giong:giongChon, giu_nen:giuNen});
    }
    if (!j) return;
    const xong = await choXong();
    if (xong.ok) {
      let h = `<p><b>Xong!</b> Nghe thu:</p>
         <audio controls src="/api/file/audio-khop.wav?t=${Date.now()}"></audio><br>
         <a href="/api/file/audio-khop.wav" download>Tai audio-khop.wav</a>`;
      if (xong.ket_qua.file_video) {
        h += `<p><b>Video da ghep tieng moi</b> - xem khop khau hinh ngay tai day:</p>
         <video controls style="width:100%" src="/api/file/video-khop.mp4?t=${Date.now()}"></video><br>
         <a href="/api/file/video-khop.mp4" download>Tai video-khop.mp4</a>`;
      }
      document.getElementById('ketQua').innerHTML = h;
    }
  } catch(e) { alert(e.message); } finally { khoaNut(false); }
}
taiDsGiong(); taiDoanDaLuu();
</script></body></html>
"""


class XuLy(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def _json(self, du_lieu, ma=200):
        than = json.dumps(du_lieu, ensure_ascii=False).encode("utf-8")
        self.send_response(ma)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(than)))
        self.end_headers()
        self.wfile.write(than)

    def _doc_json(self):
        n = int(self.headers.get("Content-Length", 0))
        return json.loads(self.rfile.read(n).decode("utf-8")) if n else {}

    def do_GET(self):
        duong = urlparse(self.path).path
        if duong == "/":
            than = TRANG_HTML.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(than)))
            self.end_headers()
            self.wfile.write(than)
        elif duong == "/api/trang-thai":
            with KHOA:
                self._json(dict(TRANG_THAI))
        elif duong == "/api/doan-da-luu":
            with KHOA:
                self._json({"ok": True, "cum": DU_LIEU["cum"],
                            "tong_thoi_luong": DU_LIEU["tong_thoi_luong"],
                            "ten_file": os.path.basename(
                                DU_LIEU["file_goc"] or "")})
        elif duong == "/api/giong-co-san":
            os.makedirs(THU_MUC_GIONG, exist_ok=True)
            ds = sorted(f for f in os.listdir(THU_MUC_GIONG)
                        if f.endswith(".wav"))
            self._json({"ok": True, "giong": ds})
        elif duong.startswith("/api/file/"):
            tuong_doi = unquote(duong[len("/api/file/"):])
            dich = os.path.normpath(os.path.join(LAM_VIEC, tuong_doi))
            if not dich.startswith(os.path.normpath(LAM_VIEC)) \
                    or not os.path.isfile(dich):
                self._json({"ok": False, "loi": "khong thay file"}, 404)
                return
            with open(dich, "rb") as f:
                than = f.read()
            kieu = {".mp4": "video/mp4", ".wav": "audio/wav",
                    ".mp3": "audio/mpeg"}.get(
                        os.path.splitext(dich)[1].lower(),
                        "application/octet-stream")
            self.send_response(200)
            self.send_header("Content-Type", kieu)
            self.send_header("Content-Length", str(len(than)))
            self.end_headers()
            self.wfile.write(than)
        else:
            self._json({"ok": False, "loi": "khong co duong nay"}, 404)

    def do_POST(self):
        phan = urlparse(self.path)
        duong = phan.path
        try:
            if duong == "/api/tai-len":
                ten = ten_an_toan(parse_qs(phan.query).get("ten", ["file"])[0])
                os.makedirs(LAM_VIEC, exist_ok=True)
                n = int(self.headers.get("Content-Length", 0))
                with open(os.path.join(LAM_VIEC, ten), "wb") as f:
                    con = n
                    while con > 0:
                        khoi = self.rfile.read(min(1 << 20, con))
                        if not khoi:
                            break
                        f.write(khoi)
                        con -= len(khoi)
                self._json({"ok": True, "ten": ten})
                return
            du_lieu = self._doc_json()
            if duong == "/api/luu-doan":
                cum_moi = du_lieu.get("cum")
                if isinstance(cum_moi, list) and cum_moi:
                    with KHOA:
                        DU_LIEU["cum"] = cum_moi
                    luu_du_lieu()
                self._json({"ok": True})
                return
            if duong == "/api/chep-loi":
                duong_file = os.path.join(
                    LAM_VIEC, ten_an_toan(du_lieu["ten"]))
                ok = chay_viec("chep-loi", lambda: viec_chep_loi(
                    duong_file, du_lieu.get("model", "small")))
            elif duong == "/api/chep-loi-mau":
                ok = chay_viec("chep-loi-mau", lambda: viec_chep_loi_mau(
                    du_lieu["ten"], du_lieu.get("model", "small")))
            elif duong == "/api/tao-giong":
                ok = chay_viec("tao-giong", lambda: viec_tao_giong(
                    int(du_lieu.get("so_luong", 8)),
                    bool(du_lieu.get("uu_tien_nu", True))))
            elif duong in ("/api/doc-giong-co-san", "/api/doc-clone"):
                with KHOA:
                    if du_lieu.get("cum"):
                        DU_LIEU["cum"] = du_lieu["cum"]
                luu_du_lieu()
                if duong == "/api/doc-giong-co-san":
                    ok = chay_viec("doc", lambda: viec_doc_giong_co_san(
                        du_lieu["ten_giong"], bool(du_lieu.get("giu_nen"))))
                else:
                    ok = chay_viec("doc", lambda: viec_doc_clone(
                        du_lieu["ten_file_mau"], du_lieu.get("loi_mau", ""),
                        bool(du_lieu.get("giu_nen"))))
            else:
                self._json({"ok": False, "loi": "khong co duong nay"}, 404)
                return
            self._json({"ok": ok,
                        "loi": None if ok else "Dang co viec khac chay, cho ti."})
        except Exception as e:
            traceback.print_exc()
            self._json({"ok": False, "loi": str(e)}, 500)


def main():
    os.makedirs(THU_MUC_GIONG, exist_ok=True)
    khoi_phuc_du_lieu()
    may_chu = ThreadingHTTPServer(("127.0.0.1", CONG), XuLy)
    dia_chi = f"http://127.0.0.1:{CONG}"
    print(f"Giao dien OmniVoice dang chay tai {dia_chi}")
    print("Giu cua so nay mo trong luc dung. Ctrl+C de dung.")
    threading.Timer(1.0, lambda: webbrowser.open(dia_chi)).start()
    try:
        may_chu.serve_forever()
    except KeyboardInterrupt:
        print("Da dung.")


if __name__ == "__main__":
    main()
