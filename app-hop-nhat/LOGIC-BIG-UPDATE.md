# Big Update — Logic app hợp nhất chống phát lặp + đổi giọng

Ngày: 11/12/2026. Trạng thái: BẢN LOGIC ĐỂ ĐẠT DUYỆT, chưa build.
Nguyên tắc: chỉ hợp nhất những gì đã test thật, không thêm tính năng chưa kiểm chứng.

## 1. Những gì đã test xong, đưa vào app

| Mảnh | Nguồn | Đã chứng minh |
|---|---|---|
| Chống lặp audio theo vị trí đoạn | OpenVoice v1.3.18 | Mô phỏng: trùng nguồn cùng vị trí 0% tới vòng 30 (bản cũ 36%); giới hạn sạch ~25h thực tế / 30h trần với 20 mẫu, video 30 phút |
| Shader hạt nhiễu quấn thời gian theo giờ | v1.3.18 | 1.724 giá trị hash/khung ở mọi mốc 0/6/12/24h (bản cũ tụt còn 32 ở 24h) — sửa đúng điểm yếu quanh 12h05m |
| Trộn just-in-time, mẫu không bao giờ phát nguyên bản | v1.3.6 → v1.3.18 | Mỗi vòng 1 bản trộn mới, dùng xong xóa, pattern không lặp; sửa lỗi mất scene (refcount) ở v1.3.17 |
| DSP đổi nhấn nhá/vân tay | doi_nhan_nha v4.4 | Lưới 9×9 = 81 bản/giọng; 111 bản test vân tay khác nhau, Praat giữ dễ nghe (WER 2,6–7,7%); giữ nguyên số mẫu nên khớp khẩu hình |
| Hybrid OpenVoice × DSP | Hybrid v1.0 | 1 giọng/vòng, chọn giọng ít dùng nhất trước; 1 giọng ≈ 40,5h sạch, 5 giọng ≈ 202,5h lý thuyết; test 30/30 |
| OmniVoice đọc khớp mốc | UI v0.5 | Ép duration từng cụm: lệch tối đa 0,04s trên file thật; GPU CUDA + Whisper large-v3 chép lời sạch; tự mux video; tự lưu bảng đoạn |
| Kết luận chất giọng | Đạt chấm 11/12 | OmniVoice 7/10, tròn vành rõ chữ nên giống lồng tiếng → hợp video KHÔNG lộ mặt. Video lộ mặt đi đường đổi giọng giữ hơi thở gốc (hybrid) |

## 2. Ý tưởng hợp nhất: 1 app, 2 đường giọng, 1 lõi chống lặp

```
                    ┌─ Đường A (lộ mặt): OpenVoice ren mẫu → chọn giọng hay nhất
Video gốc sạch ─────┤
(rõ tiếng,          └─ Đường B (không lộ mặt): OmniVoice clone/tạo giọng
 không nhạc nền)        → chép lời → sửa text → đọc khớp mốc → audio mới
                              │
                    DSP nhân 81 bản / giọng   (cả 2 đường đều qua đây)
                              │
                    OBS trộn just-in-time + shader + overlay
                    (state chống lặp theo vị trí, 1 giọng/vòng)
```

Điểm hợp nhất quan trọng: **audio ra của OmniVoice cũng vào được DSP + trộn**
như một "giọng" — tức video không lộ mặt cũng có 81 bản × số giọng clone,
live dài không lặp, thay vì 1 file đọc duy nhất phát đi phát lại.

## 3. Hình thức app

Đề xuất: **1 giao diện web cục bộ duy nhất** (như giao diện OmniVoice v0.5
Đạt đang dùng, mở bằng 1 file .bat, chạy 127.0.0.1) thay cho panel tkinter
cũ + nhiều thư mục rời. Lý do: đã chạy thật trên máy Đạt, sửa lỗi nhanh,
hiển thị bảng đoạn/nghe thử/xem video ngay trên trang.

4 tab theo đúng quy trình:

1. **Chuẩn bị** — thả video gốc vào; app tách audio, chép lời (Whisper GPU,
   chọn small/medium/large-v3), hiện bảng đoạn sửa text; tự lưu, tắt/mở
   không mất. Kiểm tra đầu vào: cảnh báo nếu có nhạc nền to / tiếng nhỏ.
2. **Tạo giọng** — 2 lựa chọn:
   - OpenVoice: ren N mẫu (chỉ cao độ 0), nghe chọn các mẫu hay nhất.
   - OmniVoice: tạo 8 giọng nữ nghe chọn, hoặc clone từ mẫu 3–10s
     (chép lời mẫu tự động). Đọc khớp mốc ra audio nền.
   Giọng đã chọn lưu thành "hồ sơ giọng" dùng lại cho video sau.
3. **Nhân bản** — mỗi giọng đã chọn → DSP 81 bản; hiện tiến độ, dung lượng,
   và **thời lượng sạch ước tính** (số giọng × 40,5h với video 30 phút,
   tự tính theo độ dài video thật).
4. **Phát live** — nút mở/kiểm tra OBS: kiểm tra scene, script trộn, shader,
   overlay, Loop tắt; hiện vòng sạch còn lại, cặp đoạn đã dùng, giọng đang
   phát; nút khôi phục scene (logic v1.3.16) và cảnh báo khi sắp chạm
   giới hạn sạch (~25h với cấu hình 20 mẫu đường A).

## 4. Cấu trúc thư mục duy nhất

```
C:\OBS-AntiReplay-App\
  app\            giao diện + script (1 file .bat mở)
  du-lieu\
    video-goc\    video + audio tách + bảng đoạn đã sửa
    giong\        hồ sơ giọng (OpenVoice mẫu / OmniVoice clone)
    bien-tau\     81 bản DSP theo từng giọng
    da-mux\       bản trộn phát 1 lần rồi xóa
    trang-thai.json        state ren/nhân bản
    tron-mux-state.json    state chống lặp (giữ nguyên định dạng v1.3.18)
  obs\            shader, overlay, grain, scene mẫu, script trộn
```

- Một gốc duy nhất thay cho 3 gốc hiện tại (OBS-AntiReplay,
  OBS-AntiReplay-Hybrid, thư mục OmniVoice) — hết cảnh chép file qua lại.
- State chống lặp giữ nguyên định dạng v1.3.18: đang live dở nâng cấp lên
  app mới không mất lịch sử chống lặp.
- Nút "cắt" cũ bỏ: app quản lý theo video, đổi video mới thì tạo hồ sơ
  video mới, không xóa giọng đã ren của video cũ.

## 5. Lõi chống lặp (giữ nguyên logic đã sửa sau 12h05m)

- Trộn 60s/đoạn, 1 giọng cho cả vòng, chọn giọng ít dùng nhất trước.
- Cấm lặp cặp đoạn kề nhau VÀ cấm lặp nguồn ở cùng vị trí (v1.3.18).
- Shader hạt quấn fmod(t, 3600); overlay/grain như hiện tại.
- Script OBS: handler media_ended chỉ đặt cờ, timer 2s trên luồng chính
  đổi file (sửa crash v1.3.15); không release scene thừa (v1.3.17);
  khôi phục scene không bao giờ trỏ Video Cam vào file mẫu nguyên bản.
- Panel hiển thị vòng sạch còn lại theo công thức đã xác minh từ code:
  int(((tổng cặp − cặp đã dùng) // 29) × 0,56) cho video 30 phút,
  tổng quát hóa theo số đoạn của video thật.

## 6. Cài đặt 1 lần

1 file .bat: tự tìm Python → cài thư viện → kiểm tra GPU → chưa có thì
cài PyTorch CUDA cu128 + triton-windows (bài học 11/12) → mở giao diện.
Mọi .bat ASCII thuần + CRLF (bài học lỗi dấu). Chép lời/đọc/ren giọng
chạy GPU; DSP + trộn chạy CPU; lỗi GPU chép lời tự rơi về CPU.

## 7. Thứ tự build đề xuất

1. **Khung app + tab Chuẩn bị + tab Tạo giọng (OmniVoice)** — tái dùng
   nguyên giao diện v0.5, thêm quản lý hồ sơ video/giọng.
2. **Tab Nhân bản** — gắn DSP v4.4, chuẩn hóa 16k mono, ước tính giờ sạch.
3. **Tab Phát live + script OBS hợp nhất** — script trộn hybrid nhận cả
   giọng OpenVoice lẫn OmniVoice; kiểm tra/khôi phục scene.
4. **Đường OpenVoice trong tab Tạo giọng** — ren mẫu, chọn mẫu hay.
5. Test: mô phỏng chống lặp (như test v1.3.18/hybrid), test giao diện
   trên Linux, Đạt test live thật 2–3 vòng rồi mới live dài.

Mỗi bước xong là dùng được ngay, không phải chờ đủ 5 bước.

## 8. Rủi ro / giới hạn nói thẳng

- OmniVoice vẫn là TTS: hợp không lộ mặt; app không biến nó thành giọng
  live thật. Đường A giữ nguyên chất lượng OpenVoice hiện tại (DSP không
  sửa được giọng gốc "chua" — chọn mẫu hay vẫn là khâu quyết định).
- Giới hạn sạch cứng theo số nguồn/vị trí: muốn live sạch lâu hơn phải
  thêm giọng, app chỉ hiển thị đúng con số, không hứa hơn.
- Chưa test live dài bản hybrid/OmniVoice+DSP; mốc 12h05m cần 1 buổi
  live thật qua mốc đó để xác nhận hết lỗi.
- Seed-VC/RVC chưa chốt — để ngoài big update này, gắn thêm sau nếu Đạt chọn.

## 9. Cần Đạt chốt trước khi build

1. Hình thức app: web cục bộ 1 giao diện (đề xuất) hay giữ panel cũ?
2. Thứ tự build như mục 7, hay ưu tiên đường A (OpenVoice) trước?
3. Có giữ khả năng chạy 2 máy (xuất/nhập hồ sơ giọng + state) trong bản này không?
