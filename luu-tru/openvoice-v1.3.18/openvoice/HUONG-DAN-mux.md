# Bản mux 1 nguồn — ghép tiếng vào video, hết lệch hình/tiếng

> Ngày làm: 29/11/2026. Cập nhật 04/12/2026 (v1.2.5 — sửa 4 lỗi ở đoạn nhận mẫu giọng: panel hết đếm trùng mẫu, xếp mẫu theo số tự nhiên, mẫu dịch cao độ kiểm tra hạn với mẫu gốc, file .tam.wav không tính là mẫu). Cập nhật 07/12/2026 (v1.2.6 — ghép bù mux khi chạy lại sau batch đủ, script OBS dọn mux hết hạn khi nạp, kiểm tra ổ trống trước khi ghép mux). Bản này thay cách cũ (2 nguồn riêng: Video Cam câm + Audio Giong wav) bằng **1 nguồn duy nhất**: Video Cam chạy file mp4 đã ghép sẵn tiếng.
> Vì hình và tiếng nằm trong cùng 1 file, OBS tự đồng bộ theo timestamp nên không còn chuyện 2 nguồn khởi động lệch nhau mỗi vòng — không cần Render Delay / Sync Offset nữa.

## Trong gói có gì

| File | Để làm gì |
|---|---|
| `obs-doi-video-mux-khi-het-video.py` | Script OBS mới: hết 1 vòng thì tự đổi Video Cam sang file mux tiếp theo (video-cam-vXX.mp4), phát lại từ 0:00. Có xáo trộn (shuffle-bag) như bản cũ, có timer 2 giây phòng lỡ tín hiệu `media_ended`. |
| `mux-giong-vao-video.py` | Chương trình ghép tay (dự phòng): gộp 1 lượt các file `giong-vXX.wav` chưa có file mux với `video-cam.mp4` thành `video-cam-vXX.mp4` trong `da-mux` (`python mux-giong-vao-video.py --mot-lan`). Từ v1.2.3 KHÔNG cần chạy cửa sổ canh chừng trong lúc live nữa — script OBS tự ghép dần bản tiếp theo trong lúc phát. Video copy nguyên (`-c:v copy`, không encode lại), chỉ encode tiếng sang AAC 128k, 1 bản ~1–2 phút. |
| `HUONG-DAN-mux.md` | File này. |

## Cách lắp (làm 1 lần, sau live — đừng đổi giữa live)

### 1. Ghép thử 2 bản đầu

1. Copy cả 2 file `.py` vào máy live, đặt cạnh nhau trong `C:\OBS-AntiReplay\audio-doi-giong\` (hoặc chỗ nào cũng được, miễn nhớ đường dẫn).
2. Mở cmd tại thư mục đó, chạy 1 lượt:
   ```
   python mux-giong-vao-video.py --mot-lan
   ```
   Đợi nó báo `Đã ghép giong-v01.wav -> video-cam-v01.mp4` và `v02`. Kiểm tra thư mục `da-mux` có 2 file mp4 mới.
3. Mở 1 file `video-cam-v01.mp4` bằng trình phát thường (Films & TV / VLC), nghe xem tiếng khớp miệng không. Nếu khớp ở đây mà trước đây lệch trên live thì đúng bệnh 2 nguồn — bản mux sẽ hết.

### 2. Đổi OBS sang 1 nguồn

1. Trong OBS, **gỡ script cũ** `obs-doi-audio-khi-het-video.py` ra (Tools → Scripts → chọn script cũ → nút `−`).
2. **Xóa hoặc ẩn nguồn "Audio Giong"** trong scene Live Chính (chuột phải → Remove). Bắt buộc — nếu để lại, tiếng wav sẽ phát chồng lên tiếng trong file mux thành tiếng đôi.
3. **Trả về 0 các số chỉnh lệch cũ**: chuột phải Video Cam → Filters → xóa filter **Render Delay** (nếu có); Chỉnh sửa → Thuộc tính âm thanh nâng cao → hàng Video Cam, cột Sync Offset để **0**. Các số này bù cho bệnh cũ, giữ lại sẽ làm lệch file mux vốn đã khớp.
4. Đặt file của Video Cam thành `da-mux\video-cam-v01.mp4` (chuột phải Video Cam → Properties → Browse). Kiểm tra **tắt tick Loop**.
5. Thêm script mới: Tools → Scripts → `+` → chọn `obs-doi-video-mux-khi-het-video.py`. Kiểm tra Properties: Tên nguồn VIDEO = `Video Cam`, Thư mục file mux = `C:\OBS-AntiReplay\audio-doi-giong\da-mux`, tick Xáo trộn (mặc định bật), Giữ lại số file mux = 2.

### 3. Chạy live

1. Không cần mở cửa sổ muxer riêng nữa: từ v1.2.3, worker chỉ ghép trước 3 bản đầu vào `da-mux`, script OBS tự ghép dần bản tiếp theo trong lúc bản hiện tại đang phát (ffmpeg chạy nền, không block OBS), file nào phát xong thì script tự xóa, chỉ giữ 2 bản mới nhất. Cả buổi live dù chạy 100 bản cũng chỉ tốn ~4–6GB — đừng ghép sẵn cả loạt rồi mới live, ổ sẽ đầy (gặp 02/12: ghép hết 106 bản x 1,4 GB làm đầy ổ C: giữa chừng). Chỉ dùng `python mux-giong-vao-video.py --mot-lan` khi muốn ghép tay vài bản trước giờ live.
2. Bật live như bình thường. Xem log script trong OBS (Tools → Scripts → xem dòng `[doi-mux]`) để biết nó đổi bản nào.

## Ổ cứng: chỉ tốn ~4–6GB, không phải 100GB

- Script OBS sau khi đổi sang bản mới sẽ **quét thư mục da-mux và tự xóa file mux cũ**, chỉ giữ 2 file mới nhất (bản đang chạy + bản trước đó) — kể cả file đã phát ở buổi live trước. Cả buổi live dù chạy 50 bản cũng chỉ tốn ~4–6GB.
- File `.wav` gốc trong `da-doi` **không bị xóa** — muốn ghép lại bản nào thì xóa file mux của bản đó trong `da-mux` rồi để script OBS ghép lại trong lúc live (hoặc chạy `mux-giong-vao-video.py --mot-lan`).
- Đừng ghép sẵn cả 50 bản một lúc rồi mới live — cứ để script OBS ghép dần trong lúc live chạy.

## Nếu có sự cố

| Hiện tượng | Xử lý |
|---|---|
| Hết vòng mà vẫn phát lại cùng 1 giọng | File mux tiếp theo chưa ghép kịp — xem log script OBS (dòng `[doi-mux]` trong Tools → Scripts): nếu báo "Đang ghép dần ..." thì đợi 1 vòng nữa là có; nếu báo ghep lỗi thì kiểm tra ffmpeg còn trong PATH không. Tạm thời script phát lại bản hiện tại để live không câm. |
| Nghe tiếng đôi (vang) | Nguồn Audio Giong cũ chưa xóa/ẩn — xóa hẳn khỏi scene, đừng chỉ mute (mute vẫn có lúc bị script cũ bật lại nếu script cũ chưa gỡ). |
| Vẫn lệch sau khi đổi sang mux | Phát thử file mux bằng trình phát thường: nếu ở đó đã lệch thì lỗi nằm ở file (tiếng convert lệch), không phải OBS; nếu ở đó khớp mà live lệch thì lỗi nằm sau OBS (Live Studio / cáp ảo / đường tiếng sang điện thoại) — dừng chồng filter trong OBS. |
| Muốn quay lại bản cũ | Gỡ script mux, thêm lại script cũ `obs-doi-audio-khi-het-video.py`, thêm lại nguồn Audio Giong, đặt Video Cam về `video-cam.mp4` (câm). Không mất gì — file wav và video gốc còn nguyên. |

## Đã gộp muxer vào app/worker (v1.2.3 — mux dần)

- Từ v1.2.4, thay video-cam.mp4 thì lần chạy worker tiếp theo tự xóa hết file mux cũ trong `da-mux` (nhận biết video đã đổi bằng kích thước + ngày sửa, lưu dấu ở `da-mux/.video-goc.txt`) và ghép lại từ video mới — file mux cũ không bao giờ được phát. Từng file mux cũng được kiểm tra hạn khi ghép (phải mới hơn cả file wav và video gốc, không thì ghép lại) ở worker, script OBS và muxer dự phòng. Nút 'Khôi phục scene Mux' từ v1.2.4 dùng bản mux thấp nhất đang có thay vì bắt buộc `video-cam-v01.mp4`.
- Từ v1.2.0 worker tự ghép mux sau mỗi bản xong; từ v1.2.3 worker chỉ **ghép trước 3 bản đầu** vào `da-mux` (tick "Ghép tiếng vào video" ở bước 3, `--mux-truoc 3`), script OBS **tự ghép dần bản tiếp theo trong lúc bản hiện tại đang phát** (ffmpeg chạy nền, tick "Tự ghép video tiếp theo khi đang phát" trong Properties) rồi **xóa file đã phát, chỉ giữ 2 bản mới nhất** — kể cả file phát ở buổi live trước, xoa lỗi thì lần đổi sau thử lại. Không còn cửa sổ muxer chạy riêng trong lúc live. Gộp hết 106 bản x 1,4 GB làm đầy ổ C: giữa chừng (gặp 02/12) nên đừng ghép sẵn cả loạt — cứ để ghép dần.
- Chưa đổi tên thư mục `da-doi` hay `video-cam.mp4` — mọi đường dẫn giữ nguyên như bản cũ để không phải sửa lại panel.
