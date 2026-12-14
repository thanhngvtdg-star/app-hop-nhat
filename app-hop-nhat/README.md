# App hợp nhất — chống phát lặp + đổi giọng

Một app dạng thư mục hợp nhất các mảnh đã test sau lỗi 12h05m (11/12/2026):
giao diện OmniVoice v0.5, DSP đổi nhấn nhá v4.4, script trộn OBS hybrid,
shader/overlay v1.3.18. Logic đầy đủ: `logic-big-update.md` (bản duyệt).

## Chạy

Cài bằng bộ cài (khuyên dùng): tải artifact từ GitHub Actions, chạy
`App-Hop-Nhat-Setup-v<version>.exe`, bấm cài là dùng — app cài vào
`%LOCALAPPDATA%\App-Hop-Nhat` (không cần quyền admin), có shortcut
Desktop + Start Menu; lần đầu mở app tự cài thư viện/model (cần
mạng, chỉ 1 lần). Gỡ cài đặt không xóa `du-lieu/` (giọng, pool,
state chống lặp) nên cài bản mới dùng tiếp dữ liệu cũ.
Bản zip portable (GitHub Actions): giải nén trọn gói, bấm đúp
`App-Hop-Nhat.exe` — mở thẳng **cửa sổ app desktop riêng** (Flet,
tiếng Việt có dấu, nhận diện **Thanh.ngvt** (thanh.ngvt.dg)
v1.7.0: xanh ngọc #0B6B4F + amber, chip GPU/OmniVoice, thẻ tiến
trình % thật + ETA, nhật ký kỹ thuật thu gọn), không mở trình duyệt. Lần đầu chạy có cửa sổ console đi kèm hiện tiến độ cài thư
viện vào Python nhúng, xong tự mở cửa sổ app.
Exe kèm sẵn **Python nhúng 3.11** trong `python-nhung/` và
**ffmpeg/ffprobe static** trong `ffmpeg/` cạnh exe (v1.5.3) nên máy
Windows mới không cần cài Python/ffmpeg trước; lần đầu chạy tự cài
thư viện + PyTorch CUDA vào Python nhúng (cần mạng, vài GB ổ trống,
chỉ 1 lần — torch/model không đóng sẵn trong gói exe). Launcher kiểm
tra lúc khởi động: thư mục app ghi được, driver NVIDIA qua
`nvidia-smi` (không có GPU/driver thì báo rõ, app vẫn chạy CPU chậm
hơn), cổng 8765. OBS Studio cài riêng trên máy mới, add script
`obs/obs-tron-app.py` 1 lần; OpenVoice ở `C:\openvoice` không đi
theo thư mục app — máy mới bấm **Cài OpenVoice** trong app để cài
lại. Chép cả thư mục app sang máy mới là mang theo `du-lieu/`
(giọng, pool, state chống lặp) + `test bug/`. Chi tiết: mục "Chạy
trên máy mới" trong `HUONG-DAN.txt`.
Model nạp 1 lần (v1.5.4): mở app là OmniVoice tự nạp trước ở luồng
nền, các lần tạo/đọc sau không nạp lại; Whisper cache theo tên model
dùng chung cho chép lời + chấm điểm, đổi model mới nạp lại.
Bản thư mục: chạy `python mo-app.py` mở cửa sổ app desktop
(`python mo-app.py --web` mở bản web cũ). Bản web dự phòng:
bấm đúp `mo-app.bat`, trình duyệt mở `http://127.0.0.1:8765`.
Dữ liệu `du-lieu/` dùng chung cả hai giao diện.
`mo-app.bat` bỏ qua pip khi thư viện đã đủ (`mo-app.bat --ep-cai` để
ép cài lại). Dừng ren/nhân bản không ghi file lỗi test bug; cài thẳng
vào OBS sao lưu `global.ini.bak`/`user.ini.bak` trước khi sửa.

## Quy trình 4 tab

1. **Chuẩn bị** — thả video gốc sạch, chép lời Whisper mặc định
   **large-v3** (lâu nhất, chính xác nhất; lần đầu tải ~3GB; chọn
   medium/small nếu muốn nhanh; GPU lỗi tự rơi CPU, không tự hạ
   model), sửa bảng đoạn (tự lưu). Chép lời mẫu clone + chấm điểm
   giọng cũng large-v3; đọc OmniVoice num_step 32 (chất lượng cao
   nhất, lâu hơn). Video gốc tự copy thành
   `du-lieu/video-cam.mp4`.
2. **Tạo giọng** — OmniVoice tạo 1–50 giọng mẫu (mặc định 8, chọn
   Nữ/Nam/Cả hai), chấm điểm tự động 0–10 (Whisper nghe lại câu mẫu
   đo rõ chữ + kiểm tra vỡ tiếng/khoảng lặng/độ lớn), hay nhất lên
   đầu, xóa giọng không ổn; mặc định dùng tất cả giọng còn lại đọc
   ép duration khớp mốc, mỗi giọng thành giọng nền kèm nhãn
   `engine=omnivoice` + điểm (OBS hòa lượt dùng thì điểm cao xoay
   trước, mọi giọng vẫn dùng hết). Clone 3–10s (chép lời mẫu tự
   động) vẫn có.
   Đường OpenVoice (lộ mặt) ở hộp dưới cùng tab: nút **Cài
   OpenVoice** (lần đầu tự clone repo + tải checkpoint V2 về
   `C:\openvoice`), mẫu panel cũ tự liệt kê, thêm mẫu mới, thanh
   tau 0,1–0,7, ren cao độ 0 từ audio gốc, nghe chọn bản hay nhất
   lưu thành giọng nền tự gắn nhãn `engine=openvoice`. Ren chạy
   tiến trình con riêng, lỗi tự ghi `test bug/`.
3. **Nhân bản** — nút nhân tất cả giọng nền hoặc chọn 1 giọng;
   DSP Praat PSOLA 81 bản/giọng vào
   `du-lieu/bien-tau/<giọng>/`, nhãn nguồn copy thành
   `bien-tau/<giọng>/nguon.json`; giờ sạch = số bản × độ dài video ×
   số giọng (30 phút: 40,5 giờ/giọng).
4. **Phát live** — chọn chế độ phát, tổng vòng sạch còn lại cộng dồn
   từng giọng (OmniVoice = bản chưa phát; OpenVoice = ước tính
   nguồn/vị trí chưa dùng) quy ra giờ + trạng thái chống lặp từ
   `du-lieu/tron-mux-state.json` + hướng dẫn gắn OBS. Nút **Tạo scene
   OBS cho máy này** (v1.6.1) sinh `du-lieu/scene-obs-may-nay.json`
   với đường dẫn thật của thư mục app (scene mẫu còn đường dẫn cũ
   `C:\OBS-AntiReplay`, đừng import thẳng); import scene đó trong
   OBS (Scene Collection > Import), add `obs/obs-tron-app.py` 1 lần
   trong Tools > Scripts. Mọi đường dẫn OBS lấy file (Video Cam →
   `du-lieu/da-mux/video-cam-mix-NNN.mp4`, video gốc, pool, state,
   cấu hình, ffmpeg) đều suy từ thư mục app; script log rõ đường dẫn
   khi nạp và cảnh báo + ghi test bug nếu `thu_muc_mux` trong settings
   OBS lệch chuẩn, không tự đổi im lặng. Chuyển máy/thư mục: tạo lại
   scene + add lại script từ đường dẫn mới. **Tự dọn video đã
   dùng** (v1.6.2): app tự dọn `du-lieu/da-mux/` 1 lần khi mở app
   (script OBS vẫn tự xóa bản mux sau mỗi vòng live), tab Phát
   live hiện dung lượng da-mux + nút **Dọn video đã dùng ngay**
   báo MB giải phóng; luôn giữ bản mix mới nhất cho OBS phát ngay
   khi mở, không xóa video gốc/pool giọng/state, file đang bị OBS
   khóa thì bỏ qua.

## Chế độ phát + nhãn nguồn giọng (v1.2)

Script OBS **nhận ra** bản nào OpenVoice, bản nào OmniVoice qua nhãn
`bien-tau/<giọng>/nguon.json` (app tự gắn cho giọng OmniVoice; giọng
thả tay gắn ở tab Nhân bản / Phát live; chưa gắn = `chua-ro`).

- **Nguyên bản** (OmniVoice + DSP): nhiều kiểu giọng × 81 bản = pool
  cực lớn, mỗi vòng mux nguyên 1 bản chưa phát (giọng ít lượt phát
  nhất trước), không trộn đoạn. Hết pool thì cảnh báo + chu kỳ mới.
- **Trộn đoạn 60s** (chỉ OpenVoice pool mẫu nhỏ): trộn just-in-time,
  cấm lặp cặp đoạn + cấm lặp nguồn cùng vị trí (v1.3.18).
- **Tự động** (mặc định): theo nhãn từng giọng — mỗi vòng chọn giọng
  ít lượt dùng nhất rồi áp chế độ của giọng đó (OmniVoice nguyên bản,
  OpenVoice trộn đoạn, chưa-ro theo ngưỡng pool ≥ 30 bản/giọng như
  v1.1). Pool lẫn 2 loại vẫn đúng từng vòng; log OBS ghi giọng +
  engine + chế độ. Chọn thẳng Nguyên bản/Trộn đoạn thì ghi đè toàn
  bộ. Chế độ lưu `du-lieu/cau-hinh-phat.json`, script OBS đọc nhãn +
  cấu hình mỗi vòng nên gắn nhãn/đổi chế độ hiệu lực vòng kế tiếp.

## Cấu trúc

```
mo-app.exe/.bat     mở app (tự cài đặt lần đầu)
python-nhung/       Python 3.11 kèm bản exe (máy mới khỏi cài)
ffmpeg/             ffmpeg/ffprobe static kèm bản exe
app/                giao diện + chép lời + đọc + ghép + DSP
obs/                script phát OBS + shader/overlay/grain/scene mẫu
test bug/          lỗi tự ghi (gửi gói zip khi báo lỗi)
du-lieu/            tạo khi chạy: video-goc, giong, bien-tau, da-mux,
                    video-cam.mp4, cau-hinh-phat.json,
                    tron-mux-state.json
HUONG-DAN.txt       hướng dẫn dùng
VERSION.txt         phiên bản + phần chưa làm
```

## Test bug + giao diện rõ ràng (v1.3, OpenVoice v1.4)

Mọi lỗi của app và script OBS tự ghi file `loi-*.txt` vào thư mục
`test bug/` ở gốc app (thời gian, việc đang làm, traceback, version,
GPU, cấu hình phát, tóm tắt pool/state); cuối giao diện có số file
lỗi + nút **Tải gói test bug (.zip)** để gửi 1 file. Giải nén bản mới
đè lên không xóa thư mục này. Mọi nút/ô tick có chú thích làm gì /
mặc định / khi nào bật-tắt, chữ tương phản cao. Phần còn lại app
tự làm (dùng 1 lần, mux just-in-time, DSP gồm các mức cao độ).

## Giới hạn

OmniVoice là TTS, hợp video không lộ mặt (7/10, giống lồng tiếng);
lộ mặt đi đường OpenVoice/hybrid. Giờ sạch cứng theo số bản/giọng.
Chưa test live dài qua mốc 12h05m bằng app này.
