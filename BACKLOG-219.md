# SD Studio · Backlog 219 và đối chiếu Rinachi 221

## Bảng kiểm SD Studio theo Rinachi 221

**Cập nhật 29/12/2026.** Xem cột trạng thái trước khi đọc nhật ký cũ. Dấu tích chỉ áp dụng cho phạm vi ghi trên từng dòng. Các nhận xét cũ ở dưới có thể đã được xử lý ở lần build sau.

✅ Đã xử lý · 🟨 Đã làm một phần · 🧪 Cần kiểm thử hoặc đối chứng · ⬜ Chưa xử lý · ⏸ Tạm hoãn

| Tổng mục | ✅ Đã xử lý | 🟨 Một phần | 🧪 Cần kiểm tra | ⬜ Chưa xử lý | ⏸ Tạm hoãn |
|---:|---:|---:|---:|---:|---:|
| 59 | 24 | 13 | 16 | 2 | 4 |

### Ưu tiên đang mở

| Mã | Trạng thái | Công việc | Điều kiện hoàn tất |
|---|---|---|---|
| FE01 | ✅ | Xuất toàn phim với prompt mới, 11 phần giọng mới | Cả hai MP4 có 33.894 khung, 30 FPS, −12,1 LUFS. [So từng phần](bin/phase8/long219/chinese219/Compare-clockfinal221/Review-parts.csv) |
| FE11 | 🟨 | Độ dài lời Review | Đã chặn phản hồi từ chối, xuất lại với 11 đoạn giọng, 598 trang phụ đề và lớp chữ vàng theo cấu hình 221. Khác lời do Gemini, chưa duyệt tay từng câu. |
| FE02 | 🟨 | Tên riêng và diễn giải sai | Soát tên theo OCR, nghe lại đoạn nghi ngờ, kiểm tra trên phim khác |
| FE03 | 🧪 | Khôi phục phiên AI thật | Kiểm tra đăng nhập lại, xoay tài khoản và chạy tiếp phần thiếu khi được phép |
| EV01 | 🧪 | Spin, Camera Roll, Snap Zoom, Spin Zoom và Blur In | SD đã xuất được. Cần video gốc hợp lệ cho từng hiệu ứng để so từng khung |
| EV02 | 🟨 | Chuyển cảnh và lớp phủ còn lệch | Đã sửa cặp Parallax → Whip Pan Left và thêm tùy chọn khớp khung xoay 221. FX221H giảm từ 2,13 xuống 1,6418/255 khi bật. Còn 4 khung sai số trên 20/255 ngoài hai đoạn này. |
| EV03 | 🧪 | Review hình ảnh không thoại | Đã thử đọc cảnh 8 giây. Cần thử tiếp viết lời, tạo giọng và xuất phim dài |
| MA01 | 🧪 | Mốc giọng từng trang DESIRES | Đã so MP4 cùng nguồn. Cần đối chiếu mốc tự động khi Rinachi không còn báo WinError 3 |

### Fast Edit và Edit Video

| Mã | Trạng thái | Hạng mục | Đã kiểm tra hoặc còn phải làm |
|---|---|---|---|
| FE04 | ✅ | Ba chế độ Fast Edit | Đã xuất phim dài ở cả ba chế độ. [Số liệu và giới hạn](FAST-EDIT-219-AUDIT.md) |
| FE05 | ✅ | Hàng đợi và timeline | Đã kiểm tra cờ video và âm lồng khi nhập .rnc, lớp chữ độc lập, chặn xuất timeline rỗng. [Đo trên EXE](#audit-fe-ev-221) |
| FE06 | ✅ | Lưu tiến độ và xuất lại | Dùng lại kết quả hợp lệ, kiểm tra WAV hỏng, tiếp tục từ phần đã lưu |
| FE07 | ✅ | Tổng hàng đợi và nhật ký | Tính theo trọng số từng bước, log từng lượt viết và tạo giọng, thử hàng hai video |
| FE08 | ✅ | Phụ đề Lồng tiếng | Mốc từng từ, tách và ghép câu theo khoảng nghỉ, mốc cuối theo giọng thực |
| FE09 | ✅ | Review phim | Prompt theo thể loại, ngữ cảnh, hạn chế lặp, tốc độ đọc, ghép và làm mượt điểm nối |
| FE10 | 🧪 | So sánh cả ba chế độ sau mọi lần sửa | Cần đồng nhất phụ đề đầu vào, nguồn AI và cấu hình giọng. Không dùng thời gian chạy lại để so tốc độ nhận dạng |
| EV04 | ✅ | Mở .rnc độc lập | Đã mở 2 dự án thật, nhập thành bản sao. SD không cần gọi Rinachi |
| EV05 | ⏸ | Khóa riêng của SD Studio | Thiết kế khi chốt định dạng lưu. Không đóng gói khóa của ứng dụng khác |
| EV06 | ✅ | Keyframe và preview | Đường cong Bézier, đảo easing, proxy khi lỗi phát, lớp sóng âm |
| EV07 | ✅ | Che phụ đề và OCR | Dò dải chữ, lưu khoảng nguồn, quản lý giọng theo vai và lịch sử |
| EV08 | ✅ | Xuất video | Direct 1-Pass, chia đoạn dài, điểm khôi phục, nhật ký, thử QSV và ghép âm thanh |
| EV09 | 🧪 | Tình huống xuất lỗi | Đã mô phỏng 3 ngưỡng treo và theo dõi tệp tăng dung lượng. Còn mất điện, đầy đĩa, GPU khác và Turbo |
| EV10 | 🧪 | Biên tập nhiều lớp | Đã thử kéo mép, khóa, dồn lớp, Che Sub, watermark, fade, khung tự động và chọn chuyển cảnh sát nhau. Đã xuất tổ hợp 11 lớp trong SD. Chưa so từng thao tác của tổ hợp này trong Rinachi. |
| EV11 | 🧪 | Nhập và xuất dự án phức tạp | Đã sửa ưu tiên keyframe gốc khi clip có chuyển cảnh ở cả hai đầu. Kiểm tra nhập .rnc → lưu bản SD → mở lại và xuất cả 2 và 8 lớp. Còn các tổ hợp gain, kiểu chữ, hiệu ứng khác và xuất ngược .rnc. |

### Kho, Tải video và Manga

| Mã | Trạng thái | Hạng mục | Đã kiểm tra hoặc còn phải làm |
|---|---|---|---|
| KH01 | ✅ | Kho video | Ảnh bìa, tìm kiếm giữ lựa chọn, chọn khoảng, menu chuột phải, quét và phát hiện tệp hỏng |
| KH02 | ✅ | Ghép và phát .rnv | Ghép ảo, lịch sử, tiến trình phát riêng, tốc độ, âm lượng và toàn màn hình |
| KH03 | 🟨 | Bộ chọn Kho | Đã nối Fast Edit. Kiểm tra tiếp Editor, TTS, ảnh và Auto |
| KH04 | 🧪 | Trình phát nâng cao | Kiểm chứng nạp trước tập kế, đồng bộ âm thanh và chuyển tập liên tục |
| TV01 | ✅ | Tải video và hàng đợi | Giữ chất lượng từng mục, chống trùng, tiến độ, cache, tải tiếp MP4 có ETag mạnh |
| TV02 | ✅ | Thử phiên khách và theo dõi | Đã thử TikTok, Facebook và mùa trung gian của 2 phim Hongguo. [Chi tiết](KHO-TAI-VIDEO-219.md) |
| TV03 | 🧪 | Nguồn bị giới hạn | Cần link Mạn kịch thật, hồ sơ đăng nhập và trường hợp giới hạn khu vực |
| TV04 | 🧪 | Danh mục và tìm kiếm | 219 ẩn Hôm nay, TMDB và Dramabos. Không tự thêm tab. Rà tìm kiếm theo nguồn và bộ lọc |
| MA02 | ✅ | Review Manga 221 | Hộp thoại gộp, OCR khi thiếu chữ, viết theo lô, tạo giọng, xuất 24 trang DESIRES |
| MA03 | ✅ | Cuộn và chuyển cảnh | Cuộn liền hoặc từng trang, hai hướng, tốc độ, 8 chuyển cảnh và hoàn tác |
| MA04 | 🟨 | Tải manga và Kho manga | Đã có 5 nguồn. Rà cache, tải song song, tiến trình riêng, nhiều thư mục và đọc tiếp |
| MA05 | 🟨 | Đọc và sửa truyện | Kiểm tra tải ảnh khi cuộn, neo vị trí, chương, panel, cọ, thu phóng và phục hồi tệp lỗi |
| MA06 | 🧪 | Sản xuất truyện | Đối chiếu camera giữa xem trước và video, xuất SRT từng trang và dự án .rcomic nhiều lớp |

### Giọng đọc, nhận dạng, phụ đề và AI

| Mã | Trạng thái | Hạng mục | Đã kiểm tra hoặc còn phải làm |
|---|---|---|---|
| TT01 | ✅ | TTS | Đã xuất thử Edge, Google, CapCut và VieNeu. Có kiểm PCM và thử lại câu lỗi |
| TT02 | 🟨 | Chất lượng TTS | Đối chiếu tiếp chuẩn hóa âm lượng, giữ âm sắc, nghe khi đang tải và hiệu ứng theo nguồn |
| TT03 | 🟨 | Hồ sơ giọng clone | Đã sửa lựa chọn theo ngôn ngữ. Cần thử micro, thiết bị thu, waveform và Chatterbox |
| ST01 | ✅ | Nhận dạng | Đồng bộ 16 kHz, chọn CUDA theo VRAM, dự phòng CPU, lọc lời hát theo thiết lập |
| ST02 | 🧪 | Phần cứng STT | Xác nhận CUDA thật với nhiều kích thước model, kiểm tra khi thiếu VRAM |
| ST03 | ⏸ | Dịch sau nhận dạng | Theo yêu cầu tạm hoãn. So nội dung và thời gian từng câu cho tất cả nguồn |
| ST04 | 🟨 | Dịch hội thoại dài | Rà phong cách, nhất quán tên, chia lô, sửa riêng câu lỗi và tiếp tục sau mất mạng |
| SU01 | ✅ | Phụ đề Qt | Đọc và chỉnh SRT, chuẩn hóa mốc thời gian, kiểm thử trang phụ đề |
| SU02 | 🧪 | Xuất phụ đề | Rà ghi đè, thay đuôi tệp, loại chữ logo, dòng nối và giới hạn dòng |
| AI01 | ✅ | Cấu hình AI | Ưu tiên nguồn, giới hạn 2 × 4, lô Web/API 20/50, điều chỉnh khi lỗi và chuyển cấu hình cũ |
| AI02 | 🟨 | Phiên Web | Kiểm lại xác minh ChatGPT khách, hồ sơ, đính kèm ảnh, phục hồi phiên và dùng chung trình duyệt |
| AI03 | ⏸ | API đám mây thật | Đợi khóa thử được cấp, gồm Claude và Grok. Không lưu khóa trong tài liệu |
| AI04 | 🟨 | AI MCP | Đã có cửa sổ Qt, nhóm công cụ theo trang và xử lý tác vụ chờ. Rà gateway, quyền dữ liệu, công cụ và khôi phục phản hồi |

### Auto, công cụ và hệ thống

| Mã | Trạng thái | Hạng mục | Đã kiểm tra hoặc còn phải làm |
|---|---|---|---|
| AU01 | ✅ | Lịch và nhật ký Auto | Lưu từng bước, kiểm tra cấu hình, tiếp tục và xử lý trạng thái đăng chưa rõ |
| AU02 | 🟨 | Auto nhiều nguồn | Kiểm lại nguồn series, chọn Kho, đăng ký kết quả, theo dõi lời thoại và khóa thao tác |
| AU03 | 🧪 | Đăng video | Kiểm tra OAuth nhiều kênh, chia khối TikTok trên 16 MB, ảnh bìa và tiếp tục tải. Chưa đăng công khai để thử |
| AU04 | 🧪 | Chạy máy khác | Xác nhận worker không cần Python trên PATH và mở được lịch cũ |
| HT01 | ✅ | Khởi động và cấu hình | Cửa sổ chính Python Qt, Thiết lập chung, Trung tâm tài nguyên và dữ liệu đã có |
| HT02 | ✅ | Dung lượng build | Dọn bản build cũ, giữ bản sao gần nhất. Ngày 29/12 giảm từ 41,21 xuống 13,53 GiB |
| HT03 | ⬜ | Hoàn tất chuyển sang Qt | Thay các tiện ích hệ thống còn dùng WinForms, sau đó gỡ phụ thuộc SDStudio.Services.exe |
| HT04 | ⬜ | Công cụ sáng tạo | Trình chỉnh ảnh tích hợp, Soạn lời thoại và biên tập SRT đa ngôn ngữ |
| HT05 | 🟨 | Hỗ trợ và vận hành | Rà chủ đề, dọn theo nhóm, kiểm tra mạng, cảnh báo dung lượng, TLS, CPU và hộp thoại |
| HT06 | ⏸ | Dịch vụ máy chủ | Tài khoản, Credit, giá, ký bộ cài và cập nhật cần quyết định riêng cho SD Studio |

**Cách cập nhật** — Khi xử lý một mục, sửa ngay dòng có mã tương ứng và thêm bằng chứng vào nhật ký. Chỉ đánh ✅ khi đã kiểm tra đúng phạm vi. [Đối chiếu mã 219 và 221](AUDIT-219-LOGIC.md) · [Fast Edit](FAST-EDIT-219-AUDIT.md) · [Kho và Tải video](KHO-TAI-VIDEO-219.md)

---

## Nhật ký đối chiếu và báo cáo gốc

Các nhận xét bên dưới được giữ theo thời điểm ghi nhận. Bảng ở đầu tệp thể hiện trạng thái hiện tại.

## Rà lại 219 trước Edit Video

[Xem phạm vi kiểm tra và các mục còn mở](AUDIT-219-LOGIC.md). Đã đối chiếu trực tiếp hai gói 219 và 221 do người dùng cung cấp. Các dấu tích xác nhận phạm vi triển khai, giới hạn kiểm thử được ghi ở báo cáo.

## Sau khi chốt 219, chuyển chuẩn sang 221

- [x] Review Manga trong một hộp thoại. Ưu tiên thoại dịch và OCR sẵn có, RapidOCR trang thiếu chữ, đánh dấu trang không thoại. Viết song song theo lô, hỗ trợ yêu cầu phong cách, kết xuất narration.wav rồi gán khoảng giọng không chồng nhau cho trang. Đồng bộ menu, nhãn lớp và bảng thuộc tính.
- [x] Cuộn & Chuyển cảnh Manga. Cuộn nối trang hoặc từng trang, hai hướng, 1–3000 px/s, preset 60/120/220/400. Hỗ trợ crossfade, blur_dissolve, fade_black, flash_white, wipe_left, wipe_right, wipe_up, vertical_push. Kiểm khóa lớp, giới hạn thời gian, gỡ và hoàn tác một bước.
- [x] Điều chỉnh thanh tab. Giữ phiên bản SD Studio riêng. SD không dùng dịch vụ cấp quyền tải của Rinachi nên không áp dụng dung sai 1.800 giây.
- [x] So sánh 633 mục. Có 8 mục đổi, 625 giữ nguyên, gồm Fast Edit, Review phim, STT, lồng tiếng và xuất video.
- [x] DESIRES 24 trang, Gemini Web hai bên, kiểm tra cùng văn bản với CapCut BV074_streaming và hai bản MP4. Xem giới hạn đối chứng trong AUDIT-219-LOGIC.md.
- [ ] Rinachi 221 báo WinError 3 khi thêm giọng tự động. Cần đối chứng lại mốc từng trang do chính nút này tạo khi chạy được. Còn kiểm tra từng hiệu ứng và lỗi OCR board/boar ở trang 7.

## Phạm vi bằng chứng

Ưu tiên mã 219 từ studio_219_decrypted.zip trước. Chỉ dùng 212 khi thiếu mã tương ứng và ghi rõ phiên bản. Có 633 mục, 626 có tên, 7 chưa gán tên. Số lượng này không phải số mô-đun đã rà logic.

- AI-212.md dòng 102, 135, 141 và 151 ghi đối chiếu mã 212 cho STT, TTS, Phụ đề và Auto. DESKTOP-QT.md dòng 139 ghi Kho dùng mã 212 đối chiếu giao diện 217.
- DESKTOP-QT.md dòng 238 và FAST-EDIT-219-AUDIT.md dòng 8 ghi lượt đầu Fast Edit dùng mã 212, báo cáo thay đổi và ứng dụng 219. Dòng 43 của báo cáo Fast Edit có ghi kiểm tra mã 219 ở lượt sau, không đủ chứng minh đã kiểm hết 17 mô-đun.
- Kiểm tra điểm trong mã 219 lần này xác nhận speech_to_text.timed_cues dòng 39 và 102 có các ngưỡng 0,45 s, 6,5 s, 90 ký tự và 0,008. tts.srt_speech dòng 45 và 55 tạo tiếng từ SRT rồi ghép theo mốc. video_editor.film_review.pacing dòng 95 dùng review_pace_cache.json. Cần rà riêng từng phần còn lại trước khi kết luận tương đương.

**Cập nhật Fast Edit ngày 28/12** — [Báo cáo kiểm tra 219](FAST-EDIT-219-AUDIT.md) thay cho các số liệu Fast Edit cũ bên dưới. Đã qua 54 kiểm thử, xuất ba chế độ trên phim mẫu và kiểm tra lại nhãn Gemini khi phục hồi. Còn rà tên riêng, nhận dạng sai đồng âm, độ dài lời giữa nhiều lần sinh, lệch một khung hình, giao diện chưa so hết, hồ sơ đăng nhập thật và tệp dự án nhiều lớp. Đã chuyển sang Kho và Tải video theo yêu cầu.

**Kho và Tải video** — [Kết quả đối chiếu, bản build, kiểm thử và các mục còn mở](KHO-TAI-VIDEO-219.md). Đã rà lại Theo dõi phim, chọn tệp, RNV và tìm công khai. Đã kiểm tra 15 mùa Hongguo và quét kênh khách TikTok/Facebook trên Release. Đã đối chiếu trực tiếp bytecode 219 cho các nhánh ghi trong báo cáo, bổ sung phím RNV, kiểm tra âm thanh liên đoạn và tải tiếp HLS VOD. Còn Mạn kịch thật, tài khoản đăng nhập, phục hồi nguồn hỏng và các giới hạn nguồn. Chưa chuyển sang Edit Video. Các nhận xét gốc bên dưới được giữ để truy vết.

Nguồn là bản rà soát người dùng gửi. Đối chiếu lại với mã mới trước khi đánh dấu hoàn thành.

 Tôi đã đọc báo cáo rà soát dichnguoc/analysis/SD-Studio-vs-Rinachi-219-full-review.md và kiểm tra lại vài
  điểm trong code hiện tại (báo cáo lập 12:12, trước khi Fast Edit hoàn tất lúc 13:31 — riêng Fast Edit giờ
  đã có). Với các mảng SD đã làm, những chỗ còn thiếu so với Rinachi 219:

  Kho & Tải video

  - Thiếu Trang Hôm nay, TMDB/Dramabos, tìm danh mục công khai YouTube/TikTok/Facebook; chưa có hồ sơ
  cookie/phiên đăng nhập (chỉ dùng khách).
  - Cache danh mục/tập trên đĩa chưa dùng ở Qt (mở lại nguồn vẫn gọi mạng); chưa resume tệp dở theo byte; bố
   cục lưu khác (Output/... vs <root>/<Platform>/<Series>), thiếu suy metadata từ đường dẫn.
  - Chạy cả hàng ghi đè chất lượng đã chọn từng mục bằng thiết lập chung; thiếu vài tên miền Hongguo/kylin,
  iQIYI thiếu phantomjs; theo dõi thiếu đồng bộ mùa/tập mới; Manju chỉ link đơn.
  - Kho: thiếu library/picker dùng chung, 3 chế độ chọn có ô tích (xóa/ghép/tạo dự án), menu chuột phải, hộp
   hoàn tất ghép ảo, cache ảnh bìa/khung thật, tự làm mới 20s, giới hạn 20.000 tệp, kiểm MP4/.rnv khi quét;
  lịch sử ghép/xuất lưu txt thay vì INI/JSON.
  - Player .rnv: thiếu tốc độ, âm lượng, toàn màn hình/HUD, phím tắt, nạp trước tập kế, chuẩn hoá
  virtual_audio.

  Edit Video

  - Thiếu window export (xuất theo khoảng thời gian), recovery/checkpoint, export watchdog, export
  memory/preferences, turbo export đầy đủ.
  - Thiếu xóa watermark gốc, auto OCR dò dải phụ đề cứng, source_spans cho che phụ đề, gộp cue khi đọc
  (speech_phrasing), quản lý generated_speech, language detection, voiceover acoustics/reconnect.
  - Review: thiếu script_package (VOICE/CAPTION/3 hook), local vision/visual_scenes đọc khung hình, chống
  lặp câu giữa các phần (continuity), 7 prompt thể loại (SD gộp 1 ghi chú), MAX_REVIEW_FIT_RATIO; chọn kiểu
  review trong Thiết lập chung chưa có (mới có ở dialog/Auto).
  - Định dạng dự án SD là JSON RINACHI-CLONE-VIDEO-3, không mở chéo được .rnc; gain track tối đa 2.0 vs
  10.0; thiếu vài trường Clip (speaker_gender, voiceover_source_track_id, voiceover_ranges,
  editor_subtitle_path, text_wrap, line_spacing riêng).

  STT / Dịch / Web AI

  - STT chỉ CPU int8: thiếu GPU/CUDA + fallback, lọc lời hát, 7 dialogue style + fidelity, dialogue review
  (story bible/audit/memory), dialogue quality, online repair, translation_bounds chi tiết (cue 1200 ký tự,
  fragment ID, 4500 nguồn, partial batch, sub_offset/succeeded_batch), checkpoint job dài, TTS online song
  song.
  - Web: mở browser mới mỗi đợt (thiếu service Web duy trì nhiều phiên, engine dùng chung); thiếu kiểm tra
  đăng nhập bằng cookie DB, đính kèm ảnh, chat mới/xóa/temporary chat/từ chối cookie, ChatGPT Qt, web
  health/capacity, phân loại lỗi/cooldown xuyên tác vụ.
  - Direct voiceover: thiếu voiceover_plan, phân loại lỗi Web (mất kết nối/chờ nguồn/hết dung lượng/phiên),
  pause/resume, cache fragment, sửa lỗi chỉ định.

  TTS / Voice clone

  - TTS thiếu loudness/normalize, preserve formants, preview streaming, retry/cooldown tổng quát ngoài Edge,
   kiểm PCM toàn bộ, tự cài model/runtime clone trong job.
  - Voice clone thiếu chọn thiết bị thu, waveform/mức tín hiệu, thông báo lỗi micro chi tiết,
  snapshot/resolve selection đầy đủ.

  Manga / Dịch truyện

  - Nguồn/Kho: thiếu availability theo ngôn ngữ + cache metadata/content, tải trang song song, ưu tiên/hủy
  ảnh bìa, nhiều thư mục Kho, nút Đọc từ đầu/Mới nhất/Đọc tiếp.
  - Reader: thiếu cuộn liên tục lazy-load, zoom/fit/neo vị trí, slider/thumbnail/drawer chương, ẩn điều
  hướng, menu sửa/xóa bản ghi.
  - Dự án truyện: không mở .rcomic; thiếu mô hình panels (tách/ghép panel), đổi tên/xóa/thùng rác; comic
  thiếu prompt Review theo review-style/tone, kiểm tra ghi chú lời dẫn không rõ, cửa sổ dải ảnh liên tục,
  xuất SRT theo trang trong app, camera_keys.
  - Brush/layers thiếu công cụ chọn/retouch nhiều chế độ, nét mềm, phím tắt cọ, tay nắm đổi kích thước vùng,
   Ctrl+wheel zoom.

  Auto

  - Thiếu cover upload, speech monitor; node Kho chỉ dùng danh sách đường dẫn/copy media-library.txt, chưa
  chọn từ Kho thật hay đăng ký video đã xuất vào Kho.
  - Nguồn tải trong Auto chỉ Hongguo/Huolong (thiếu Mango/WeTV/iQIYI/DramaBox/Anime/TV).
  - OAuth YouTube 1 kênh, upload 1 PUT (không chia chunk/tiến độ/ảnh bìa/tùy chọn); Facebook/TikTok cơ bản,
  thiếu tùy chọn/xử lý lỗi.
  - Thiếu AutomationLock toàn UI, RunJournal/input signature, thư viện workflow tách file; worker gọi
  python.exe trên PATH.

  AI / MCP

  - Chưa phải tool-calling tổng quát: thiếu tool registry schema, ui_* và tool
  editor/timeline/workflow/download/preferences/jobs, ask_user, tool loop nhiều bước, nén kết quả tool,
  receipt/reply recovery, che khoá dữ liệu, McpGateway nội bộ, free pool/gpt4free, pricing/billing.
  - Ít provider hơn; thiếu OpenAI Responses, prompt cache system, rate window/retry 3 lần/usage
  callback/error category/Retry-After.

  Shell / Thiết lập

  - Thiếu support API, dọn rác nhóm cache/Kho/dự án có hủy/tiến độ, theme/appearance/font Qt (đang qua
  WinForms C#), network diagnostics, cpu governor, dialog guard, cảnh báo dung lượng đĩa; chưa migrate
  registry/đường dẫn cũ Rinachi; TLS chưa thống nhất secure_http/CA/Windows trust store.

  Ngoài các mảng trên, còn nguyên khối chưa có: trình chỉnh ảnh (đang mở Paint), Soạn lời thoại, SRT đa ngôn
   ngữ, auth/credit/pricing, bootstrap/update/protocol ký, và việc gỡ dần WinForms/SDStudio.Services.exe.


## Cập nhật 27/12/2026 15:05 · ưu tiên khi tiếp tục

- Đã sửa ghi đè chất lượng hàng đợi trong qt_video/video_worker.py. test_queue_quality.py kiểm tra cả mã nguồn và bản đóng gói, mô phỏng tải từng mục và thử lại. Chưa tải mạng lại. Đã có tạo Fast Edit từ nhiều video trong Kho.
- Fast Edit còn cần tự chạy tiếp sau khi phục hồi đăng nhập Web (hiện tiếp tục thủ công), thử visual_scenes thực với SmolVLM và llama-mtmd-cli chưa có trên máy, đối chiếu chi tiết mask và hiệu ứng từng khung, nhãn từng hành động undo và trình chỉnh ảnh đầy đủ. Thử kéo thả trực tiếp, 120 fps và dự án lớn. Mới nhập .rnc JSON rõ sang .sdfast, chưa hỗ trợ RNCX hoặc trao đổi hai chiều.
- Đối chiếu lại phim dài cả ba chế độ với cùng engine giọng trên Release cuối. Xem DESKTOP-QT.md để biết kết quả hiện tại. Tiếp tục các mục Kho và Tải video ở trên, đặc biệt cache danh mục/tập, tải tiếp theo byte, theo dõi mùa/tập và trình chọn media dùng chung.
## Đối chiếu bổ sung ngày 27/12/2026 · báo cáo 15:01

Phạm vi thực hiện trước khi tiếp tục backlog

- Đã sửa cách lấy nguồn giọng và mã giọng, phân biệt CapCut trực tiếp với dịch vụ, mặc định filter_params và Che Sub, xóa dấu và mở tab tương ứng, tick xóa riêng, đổi khung xuất thật, nhận dạng xoay metadata, khôi phục vị trí khi LoadedMedia, giới hạn end, âm lượng từng lớp, thay đổi tên mẫu không xóa kết quả, xuất lại hỗn hợp, mở Kho tại tệp vừa xuất. Có cắt và vẽ trên ảnh chụp, thẻ mẫu, đọc thêm trường dự án JSON, lưu các câu STT hoàn tất để chạy tiếp và tự chạy tiếp một video được chọn sau khi người dùng chủ động đăng nhập AI Web thành công.
- Kiểm tra lại thêm với người dùng trước khi đánh dấu tương đương toàn bộ. Cần đăng nhập thật, so sánh cả chuỗi cài đặt giọng và tên giọng gốc, kiểm tra các mẫu .rnc JSON ngoài dự án tự tạo, kiểm tra film dài Whisper Small sau khi tránh tranh CPU. Chưa hỗ trợ RNCX và ghi dự án tương thích hai chiều. Ảnh chụp chưa thay thế trình sửa ảnh đầy đủ. Cần kiểm thử giao diện thủ công định vị Kho, xác nhận lại hiển thị trường nâng cao và các mẫu nhiều lớp. Chưa so sánh từng khung hoặc chất lượng thoại của 3 chế độ với Rinachi.
- Kho và Tải video đã có cache đĩa danh mục 10 phút, danh sách tập 5 phút, nút làm mới bỏ qua cache, thêm năm miền Hồng Quả và nối lại MP4 trực tiếp bằng ETag mạnh cùng If-Range. Bài thử mô phỏng giữ đúng dữ liệu khi máy chủ trả 206 hoặc trả tệp mới 200. Chưa bao phủ HLS và các engine riêng. Còn các mục ở đầu tài liệu, gồm Hôm nay, TMDB, Dramabos, tìm danh mục công khai, quản lý phiên và picker dùng chung.


## Báo cáo UI và logic bổ sung sau Fast Edit · 27/12/2026

**Chờ người dùng review Fast Edit trước khi chuyển sang các phần còn lại.** Đây là báo cáo phân tích tĩnh do người dùng cung cấp. Kiểm tra lại mã, phiên bản và đầu ra thật trước khi sửa, nhất là quy định kích thước phần tải TikTok. Mục 1, 2, 5 có phần dùng chung với Fast Edit. Đối chiếu trạng thái trong DESKTOP-QT.md để tránh sửa trùng.

  P0 — nên sửa trước (sai đầu ra / crash / mất dữ liệu)

  1. Xuất video bị hạ xuống 480 px rồi phóng lại khi có bộ lọc hoặc phối màu toàn dự án.
     effects_engine.py:93,111,272-273,476-477: apply_preview_image_effects(... max_width=480), truyền None
  vẫn thành 480. timeline_render.py:52-61 (apply_filter, dùng cả lúc export qua Decoder.read :470-471) và
  timeline_render.py:352-354 (compose với project.color_settings, gọi max_width=None) đều đi qua đó.
  native_layers.py:50 từ chối mọi dự án có filter/color nên mọi video 1080p/4K có filter hoặc phối màu đều
  xuất từ ảnh 480px rồi scale ngược → mờ. Ảnh tĩnh có filter cũng vậy (:485-489).
  2. Đường xuất native bỏ qua watermark_removal (xóa watermark gốc).

     native_layers.py:50-55 loại trừ cover/chroma/crop/filters/watermark/logo nhưng thiếu
  c.watermark_removal, chuỗi filter :69-90 không áp cover_frame. timeline_render.py:53 đường Qt có áp. Fast
  Edit/Edit Video có xóa watermark gốc, không có các lớp khác → native path chạy và không xóa.
  3. Đổi khung hình dự án xong preview sai tỉ lệ.
     studio_editor.py:3298-3303 (select_profile) không gọi update_preview_size();
  timeline_preview.py:219-220 tính self.size một lần lúc tạo; preview vẫn compose theo size cũ (:235) trong
  khi export dùng project.width/height mới.
  4. Crash StopIteration khi xóa layer đang là “Khoảng thời gian” của Che Sub.
     timeline_project.py:240-241 find_track() dùng next() không default; video_overlays.py:37-43 active_at()
   gọi nó mỗi khung (timeline_preview.py:254, timeline_render.py:497); studio_editor.py:1941-1956 xóa layer
  không dọn project.subtitle_cover.track_id/clip.cover.track_id.
  5. Review trong Auto / Fast Edit luôn dùng tốc độ 100%, nhịp normal.
     Thiết lập Review ghi review-rate/review-gap-ms/review-pause-ms/review-density
  (review_settings.py:108-110, preference_keys.py:19), Edit Video đọc đúng (timeline_review.py:90-94), nhưng
   auto_worker.py:166 và fast_tools.py:86 đọc review-speed — khoá không có người ghi. Tương tự review-pace
  (timeline_review.py:382, review_dialog.py:663) không widget nào ghi → nhánh brief/detail chết.
  6. TikTok upload chia chunk sai khi file >16 MB.
     editor/auto_publish.py:58-67: count=size//chunk (chia phần nguyên, phải là ceil); 20 MB → khai
  total_chunk_count=1 nhưng gửi chunk 20 MB > chunk_size → TikTok từ chối.
  7. Comic mất dữ liệu im lặng / crash khi mở file lỗi.
     qt_video/comic_page.py:586,594: old=json.loads(self.path.read_text(...)) nằm ngoài try, chỉ bắt
  OSError; nếu .rcomic hỏng → ném ValueError/KeyError sau khi ghi .tmp nhưng trước replace(), không lưu được
   gì và vẫn báo “Chưa lưu”. comic_page.py:536-542 mở dự án không validate pages/regions → regions()
  (:796-798) KeyError khi mở.
  8. Auto: chuỗi “Tự nhận diện” bị gửi vào scan() và lịch legacy có thể làm sập trang Auto.
     automation_page.py:616 truyền source.currentText() (“Tự nhận diện”) → auto_sources.py:52-53 hiểu là
  nguồn/loại link → bấm “Quét và chọn tập” trong UI lỗi, còn chạy Auto thì có .replace("Tự nhận diện","")
  (auto_worker.py:310) nên chạy được. automation_page.py:778,919 truy cập p["options"]["Mode"] không default
   → plan migrate từ AutoSchedules.json/workspace cũ thiếu khóa → KeyError ngay trong __init__/refresh().

  Kho & Tải video

  - scan() nhận diện nền tảng bằng đường dẫn (video_library.py:50): video tải theo hàng đợi ghi thẳng
  Output/<tên> - Tập 001.mp4 bị xếp “Video khác”; MangoTV/WeTV/iQIYI/DramaBox/Anime/TV/BiliBili/XHS/YouTube
  không có nhãn/lọc; sidebar nền tảng chỉ 4 nút (:333).
  - Tìm kiếm render lại toàn bộ và mất vùng chọn (:375,431,471-490), trích ảnh bìa ffmpeg lại mọi lần, không
   cache.
  - remove() không dọn tham chiếu (:663-675): không gỡ shelf-merged.txt, shelf-references-*,
  video-history.txt, không cập nhật hàng đợi → worker.load() (:157-159) biến mục DONE thành lỗi “Tệp đã tải
  không còn trên ổ đĩa”. Không chặn xóa tệp đang tải/đang xử lý (Rinachi chặn bằng danh sách blocked).
  - select_range() (:515-523) ở cấp “bộ” xét item.data(ROLE)[0]["ep"] → gõ 1-5 chọn cả bộ chỉ vì tập đầu nằm
   trong khoảng.
  - Ghép ảo: build() gọi remember() sau khi tạo .rnv (:653-661,634-636) → lỗi ghi lịch sử làm cả tác vụ báo
  lỗi dù file đã tạo. MergeDialog chốt self.suffix theo files[0] (:170) nhưng vẫn cho đổi thứ tự
  (:161-169,230-236) → đuôi đích lệch định dạng.
  - Phát .rnv khóa Kho vô hạn: play/work chạy rnv.py play bằng subprocess.run không timeout, busy=True,
  reject() bị chặn (:389-393,539-574).
  - Tiến độ hàng đợi không phải tiến độ: QueueDialog.set_items đặt % theo số tập xong (video_page.py:868),
  thanh đứng 0% lúc tải; nhãn “Tốc độ —” (:939) không bao giờ cập nhật; chế độ hàng đợi không nối progress
  (:1037-1039). Bong bóng tiến độ chỉ thuộc trang Tải video (transfer_dialog.py:185,210-213), không có khi
  ẩn trang hoặc chạy hàng đợi.
  - Race dán link: select_source(..., load=False) (video_page.py:1569-1596) không tăng catalog_serial/không
  hủy catalog_worker; scan_link dùng đường này (:2577-2584) → phản hồi danh mục cũ đổ vào nguồn mới (:1985).
  - MangoTV nói một đằng làm một nẻo: UI nói tìm được “liên kết MangoTV” (:1803) nhưng apply_search
  (:1836-1845) gửi cả URL thành query → worker lọc 0 kết quả (video_sources.py:428-430); scan_link cho
  mgtv.com tương tự (:2590-2593).
  - Thiếu nút “Xóa bộ lọc” khi rỗng cho 6 nguồn mở rộng (:2026-2028; chỉ có ở Hongguo/Huolong :1670-1675 và
  BiliBili/XHS/Links :1530-1538).
  - Episodes rò dialog (:2176-2189 không deleteLater); “Chọn tất cả” khác giữa TV (chỉ hàng hiển thị) và
  nguồn khác (gồm cả ẩn >50 tập) (:723); đổi phần phim không xóa tích ẩn (:701-720).
  - Worker: links-add không chặn URL trùng (chỉ links-plan có, video_worker.py:352-374); links-validate trả
  folder cứng Mạn kịch (:191); log >10 MB làm nút Nhật ký hỏng vĩnh viễn (:120-128,177-181); cảnh báo chất
  lượng dùng max(width,height) thay vì min nên video dọc 720×1280 không cảnh báo khi xin 1080p
  (video_sources.py:522 vs general_settings.py:1273); batch() khi không còn file trả dict thiếu ok
  (video_worker.py:406) → TransferDialog.record báo “Không thể tải video.” oan (transfer_dialog.py:341-342);
   Card.image_cache là dict cấp class tăng vô hạn (:338,440); nguồn “Internet Archive/Wikimedia Commons” có
  trong worker (video_sources.py:404,525-556) nhưng UI không có nút.
  - Dữ liệu chết: video-history.txt chỉ được ghi (video_worker.py:390), không nơi nào đọc. catalog-cache-mb
  có UI/validate và ghi chú cache (general_settings.py:1274-1279) nhưng không có cache nào trong code.
  - Thiếu mới so với Rinachi (chưa ghi BACKLOG): hộp “Thông báo tập mới” + đánh dấu đã xem
  (download/workspace.py:1124-1202); Watchlist chọn nhiều/xóa hàng loạt/tìm cả tên gốc
  (followed_movies.py:212-214,845-868); kiểm giới hạn khu vực Hỏa Long (huolong.py:23-27,582-687); nút “Chi
  tiết lỗi” theo từng tập + dòng tốc độ theo bộ (shared_queue.py:236-325,374-445); “Mở video ghép ảo…” rời
  (collections/video_library.py:958-961).

  Edit Video / Phụ đề / Review

  - Lăn chuột vùng cuộn làm đổi tham số: editor_inspector.py:32-43 + studio_editor.py:1359-1363; export
  dialog nhiều QSpinBox/QDoubleSpinBox trong QScrollArea (export_dialog.py:219-220,285-291,303-329). Rinachi
   có ClickToWheelSpinBox/DragOnlySlider (parameter_control.py:13,20).
  - Fit lời dẫn Review không giới hạn & thiếu kiểm tra/viết lại: timeline_review.py:416-442 tăng tốc vô hạn
  ((duration+15)/span), đường nhiều đoạn lại báo lỗi (:477-478); thiếu
  measure_pace/script_issues/is_review_refusal+rewrite_request/_writing_evidence/_prepare_plot_context/_cast
  _for_review/_dialogue_chapters/_review_intervals/_length_target/audio_continuity.smooth_review_joins
  (Rinachi film_review/*). Ngân sách câu cố định theo .split() bỏ qua tiếng zh/ja
  (timeline_review.py:138-166,282,300,382-388); ngữ cảnh bị cắt cứng options.context[:3600] (:288); span
  tính toàn timeline kể cả khoảng trống (:366-371).
  - Xuất SRT/auto subtitle gồm cả chữ logo, Review thì loại (subtitle_tracks.py:37-42,
  auto_subtitles.py:96-100 vs review_dialog.py:56-58); subtitle_cues.format_subtitle_cues thiếu
  mark_continuations/max_lines.
  - Cắt đầu mất transition vào clip: studio_editor.py:2134-2136 + timeline_project.py:428-453.
  - Nguy cơ vượt giới hạn dòng lệnh Windows khi xuất nhiều clip âm thanh: timeline_render.py:608-646 sinh 6
  tham số/clip, mux()/export_layer_mp3() (:649-709) truyền hết vào argv, không chunk như
  native_layers.py:92.
  - Quick export vs Export đầy đủ mặc định sample rate khác: export_dialog.py:360-370 (compact 44.1 kHz,
  full 48 kHz). speed_preset có trong ExportOptions/timeline_render/fast_worker nhưng
  export_dialog.py:432-446 không truyền → Edit Video không chọn được fast/balanced/quality.
  - Spinner “Thời lượng” Watermark vô tác dụng: overlay_dialogs.py:50 nhưng studio_editor.py:2874 luôn lấy
  project.duration; :1629-1636 tự kéo dài watermark/logo đến hết timeline.
  - Review/Lồng tiếng không có nút hủy: studio_editor.py:2960-3001 submit ThreadPool, closeEvent :3372-3375
  chờ xong; chỉ bắt RUN_ERRORS (:3008-3030) nên wave.Error/KeyError có thể làm kẹt trạng thái nút.
  - Chuyển cảnh centered không fade âm thanh: timeline_render.py:357-363.
  - Hiệu ứng sai tên/mô tả: effects_engine.py:662-664 blur_in “Focus In” không blur; :683-688
  grayscale/sepia/vignette trong MOTION_EFFECTS/TRANSITIONS nhưng clip_transform không dùng
  saturation/vignette (:188-198) và evaluate_transition không có nhánh → chỉ crossfade thường.
  - “Xóa khép khoảng” chỉ dồn cùng layer, không clear selected_ids (timeline_actions.py:450-465).
  - Hiệu năng/rò: studio_editor.py:3192-3203,3231-3236 render đồng bộ mỗi seek/tick 33 ms; :1065-1099
  refresh_library() dựng lại toàn bộ list mỗi lần changed (kể cả kéo crop/object :2704,2793); cache
  audio_preview.py:14-29, media_thumbnails, timeline_widget.thumbnails không giới hạn (Rinachi có
  PixmapCache, preview_proxy, seek_requests).
  - Thư mục dữ liệu tách rời: review-pace.ini ở %LOCALAPPDATA%/SD Studio (timeline_review.py:325-353), draft
   phụ đề ở SD Studio/Subtitles (subtitle_page.py:93) trong khi preference ở Rinachi Studio-clone
  (studio_preferences.py:9) → công cụ dọn/migrate dễ sót.
  - Nhỏ: review_dialog.py:125 model Gemini mặc định hard-code "gemini-3.8-flash" (chưa xác minh tồn tại → có
   thể 404); timeline_preview.py:302-327 gain theo track.muted không theo track.visible (waveform lại theo
  visible); edit_session.py:120,138 gọi python.exe PATH khi thiếu .venv.
  - Thiếu mới so với Rinachi: Keyframe panel nâng cao (đồ thị nhiều dòng, chọn/kéo nhiều key, copy/paste,
  đổi easing hàng loạt, lưu/mở .keyframes.json, đảo/lặp, áp sang clip khác — keyframe_panel.py); proxy
  preview + cache + gộp seek; preflight FFmpeg theo filter khả dụng (transform_advanced.py:89-95); Workspace
   dự án Edit Video (ảnh bìa/tên/gần đây/đổi tên/xóa — project_workspace.py); chụp ảnh preview
  (save_preview_snapshot); zoom timeline giữ điểm dưới con trỏ; thanh tua bấm nhảy đúng chỗ; artwork hiệu
  ứng; preset fade nhanh/xóa hết hiệu ứng mục; watermark seed/đổi lộ trình; waveform live filtergraph;
  export_audio_disk.sparse_file/mix_block; auto_subtitles retry/resume/tách profile-layer; Review dialog
  kiểm nguồn AI trước + stages tiến độ + _edit_plot_context.

  STT / TTS / Web AI / Voice clone

  - Giọng cục bộ chọn ở trang TTS không được lưu: tts_page.py:427-430 chỉ request("select") khi self.index
  != 3; speech_jobs.py:259-263 chỉ lưu cho edge/google/capcut/capcut-web; không có chỗ nào ghi
  tts-voice-vieneu/piper/chatterbox/kokoro/windows (kiểm grep) → đóng/mở lại TTS reset về giọng đầu; cũng
  tách rời voiceover-local-voice/voiceover-online-voice-* của Thiết lập lồng tiếng.
  - 6 khoá preference là code chết trong translation_engine.dubbing:
  translation_engine.py:229,230,235,238,251 đọc voiceover-dialogue-style, voiceover-adaptation,
  voiceover-custom-prompt, voiceover-story-review, voiceover-context-profiles, voiceover-context-name —
  không có trong preference_keys.KEYS (:2-31) và không widget nào ghi → style/adaptation luôn mặc định,
  nhánh “rà soát lời thoại trước khi tạo giọng” (:250-258) không bao giờ chạy; gửi qua settings-save thì bị
  profile_store.validate (:119) từ chối.
  - VoiceLibrary.preview luôn dùng VieNeu bất kể hồ sơ là Chatterbox (voice_profiles.py:330-337); hồ sơ
  Chatterbox nghe thử sai engine.
  - FFmpeg/Python không nhất quán đường dẫn: speech_engine.py:84,127,152,221-237 gọi thẳng
  "ffmpeg.exe"/"ffprobe.exe"; review_transcribe.py:149,202 gọi "ffmpeg.exe"/"ffprobe.exe";
  voice_profiles.py:316-318 lại ưu tiên bin/Release/HongguoBridge/ffmpeg.exe; timeline_project.ffmpeg_tool
  :37-41 chỉ shutil.which dù bundle có sẵn ffmpeg trong Release; speech_catalog.refresh :169 dùng python_for
   (python.exe PATH khi không có .venv). Trên máy sạch không có FFmpeg/Python trên PATH, STT trang
  chính/TTS/Voice clone/Editor sẽ lỗi dù bundle có sẵn.
  - Web AI: web_sessions.py:355-356 một lane trả rỗng là cả batch ném lỗi (các lane khác có thể đã có kết
  quả nhưng bị bỏ, translate phải chạy lại); candidates có thể trùng guest slot 0 nếu cấu hình
  accounts/names chứa 0 (:329-338); WebChecks.inspect :403-405 nuốt lỗi im lặng cho slot >0 (UI có thể giữ
  trạng thái cũ); mỗi wave mỗi lane copy lại toàn bộ profile (worker_profile :266-274) → chậm với hồ sơ lớn
  (liên quan service Web bền đã có trong BACKLOG).
  - STT: stt_page.py đổi đuôi tệp xuất bằng tay không cập nhật self.extension (chỉ change_format/browse) →
  nhập .txt thành .srt; thư mục lưu STT chỉ đọc từ stt-output và không lưu lại theo phiên; khác Rinachi 219
  ở chỗ không truyền skip_lyrics theo translate_lyrics khi dịch STT; UI ghi rõ lựa chọn model/ngôn
  ngữ/provider chỉ trong phiên (ok, nhưng khác việc đổi qua lại thiết lập chung). Không thêm được mục vào
  hàng đợi hoặc chạy trong lúc queue bận (speech_jobs.py:276-279).
  - Nhỏ: subtitle_document.py:48 ghi mode "x" → export_srt (Edit Video) và “Xuất phụ đề ra SRT” của Fast
  Edit không ghi đè được tệp đã tồn tại (lỗi FileExistsError hiện thành cảnh báo chung). TTS preview dùng
  winsound (không pause/seek/âm lượng như QMediaPlayer của Rinachi). TTS speed range 50–150 (Rinachi
  tts/page.py:195 cũng 50–150 — khớp).

  Manga / Comic / Auto / AI / Shell (bổ sung)

  - Comic: đã nêu P0 save/open; thêm comic_page.py:196-197 shortcut Ctrl+Z/Y bám cả ô nhập (Rinachi lọc
  focus đang gõ), manga_page_worker.py:90 tô chữ luôn #181818 không theo nền (khác comic_engine.py:336),
  manga_page.py:932-938 chỉ nhớ 1 vị trí đọc, :637-682 start_download không guard re-entry (hiện che nhờ
  disable stack).
  - Auto: ngoài P0, automation_page.py:811 next_time() không bọc try → ngày giờ lỗi ném exception im lặng;
  :1043-1053 chỉ xử lý event có "key" nên bỏ mất event message/percent (auto_worker.py:48,59,113) → không
  hiện tiến độ bước dài; :918 thư mục đầu ra lịch chỉ tạo lần đầu, các lần sau dùng lại folder cũ (kèm cache
   steps.json skip=True ⇒ có thể báo “Đã xử lý” trỏ kết quả cũ, khác chạy tay :929-930); thiếu danh mục
  giọng thay gõ tay “Mã giọng” (automation_page.py:648 vs automation/v2/voices.py), không load quyền riêng
  tư TikTok từ tài khoản (automation_page.py:695 hardcode, auto_publish.py:57), check() đòi đường dẫn nguồn
  tồn tại nên không “kiểm tra sơ đồ” được khi ổ ngoài chưa gắn (auto_graph.py:134-137).
  - Manga / Dịch truyện thiếu mới: danh sách “tiếp tục đọc” nhiều bộ (download_ui.continue_history); Esc
  thoát chế độ đọc + điều hướng bàn phím (focus.py); tooltip+ngôn ngữ nhớ theo từng nguồn
  (source_tabs.sync); tiến độ lọc availability “Đang kiểm tra chương n/N bộ” (availability.py); bộ phím tắt
  vùng chữ Dịch truyện Ctrl+C/X/V/Delete/mũi tên/Ctrl+0 (story_translation/shortcuts.py); chế độ thời lượng
  theo nội dung mode='content' + camera theo region (video_plan.build_plan); padding cuộn ảnh ngắn
  (scroll_effect.plan; SD báo “Thời lượng quá ngắn để cuộn” khi <10 ms — comic_scroll.py:29).
  - Shell/Settings: profile_store.py:128-129 chỉ kiểm is_dir() nên cho chọn gốc ổ đĩa (C:\) làm thư mục
  tải/đích; Rinachi chặn (manga_download/storage.py::set_output_folder). assistant_chat.py:261-270 khi
  assistant-enabled != "1" handle() return trước cả stop/cancel/clear/ask → khung chat đang mở bị kẹt
  busy/spinner, nút Dừng/Clear vô hiệu. qt_host.py:44-46 int(words[1]) lệnh view sai định dạng ném
  ValueError trong slot. profile_store.prepare :102-105 values[k] có thể KeyError nếu engineDefaults thêm
  khóa ngoài KEYS (hiện chưa xảy ra). Thiếu hồ sơ ngữ cảnh dịch + chỉ báo “Chưa lưu/Chờ áp dụng” theo từng
  mục (preferences_dialog.py:515,1077, _section_keys/_update_indicators).

  Gợi ý thứ tự thêm/sửa: nhóm P0 (1–8) trước — đặc biệt lỗi 480 px và native watermark_removal ảnh hưởng
  trực tiếp chất lượng/đúng đắn đầu ra; sau đó nhóm preference chết (review-speed, 6 khóa dịch), Kho/worker
  (xóa/tải/tiến độ), rồi mới đến các mục UI/UX và parity module còn thiếu. Tất cả mục “Rinachi có” ở trên là
   từ bản decompile 212 + tên module 219 (các module film_review.* đổi bytecode ở 216/219 nên chi tiết hành
  vi 219 có thể khác); tôi chưa chạy app/ffmpeg thực tế để đo các lỗi phụ thuộc runtime (480 px, dòng lệnh
  dài, filter ffmpeg thiếu, shortcut Qt).

## Fast Edit 219 · Kiểm nội dung sau review 27/12/2026
- Đã thêm kiểm tra câu lỗi, quảng bá đăng nhập, lời dẫn trùng, khoảng thiếu phụ đề, ghi lại câu bị lỗi, cân âm giọng từng đoạn. Kiểm tra tệp thật bằng tools/verify_fast_export.py với đường dẫn MP4 và thư mục dự án. Kiểm tra tự động vẫn cần người duyệt cốt truyện, nhất là tên riêng từ Whisper.
- RNCX được bảo vệ vẫn chưa hỗ trợ. Chỉ hỗ trợ nhập .rnc JSON rõ, cần kiểm tra thêm tệp thực có nhiều lớp chữ, hiệu ứng và watermark.
- Chỉ thử phiên khách thật. Chờ người dùng cho phép thử hồ sơ đăng nhập riêng để kiểm tra hết phiên, đăng nhập lại và tự tiếp tục. Chưa có bản Rinachi 219 cùng phim cho Lồng tiếng và Review đầy đủ.
- Chờ duyệt Fast Edit trước khi chuyển module.

## Fast Edit 219 · Kiểm tra tiếng Trung thủ công ngày 28/12/2026

Dùng film.mp4 dài 18 phút 50 giây, Whisper Small, zh, Gemini Web khách, CapCut BV074_streaming 100%. Rinachi chạy từ giao diện. SD dùng hàng đợi Qt trên bin/Release/SD Studio.exe qua --fast-edit-batch, nhận dạng từ đầu. Giữ thiết lập tiếng Trung trong Rinachi. SD chỉ đặt ngôn ngữ ở công việc thử. Thư mục kiểm tra là bin/phase8/long219/chinese219. Hai tệp tham chiếu trong preset-parity/original là film - Fast Edit (4).mp4 và (5).mp4. Các số dưới đây chỉ áp dụng cho lần chạy này.

1. Đã thử Lồng tiếng. 81 cụm SD và 84 cụm Rinachi. 49 cặp ghép theo thứ tự, cách nhau tối đa 3 giây và độ giống từ tối thiểu 0,55. Trung vị sai lệch tuyệt đối đầu/cuối 40/280 ms trong nhóm này. Không suy ra cho tất cả các câu. Câu Theo kịp lệch +4 ms hai đầu. SD −14,2 LUFS, Rinachi −13,8 LUFS. Xem Release-Dub/Dialogue.csv và hai bảng đầy đủ theo chiều Rinachi và SD. Tệp xuất ở release-voiceover. Còn lỗi từ thừa đầu phim, danh từ riêng và nội dung sai nghĩa. Kiểm tra lại các câu tách hoặc nhập khác bản gốc.
2. Đã thử Review đầy đủ. 11 phần, SD 4280 từ và 858,029 giây lời dẫn, Rinachi 3879 và 815,692. Âm lượng −12,1 và −12,2 LUFS. Tệp xuất ở rerun-review. Dùng Release-Review/Review-parts.csv. Không dùng trung vị giao nhau của 726 dòng hiển thị SD với 11 đoạn Rinachi để kết luận về từng câu. Phần 10 kết thúc muộn 47,529 giây. Chưa có tham chiếu từng câu bên Rinachi. Ba lần gọi cùng một yêu cầu riêng trên Gemini Web qua SD trả 215, 160 và 191 từ. Chưa đo độ biến thiên qua nhiều lần Rinachi. Đã nghe mẫu, chưa duyệt thủ công toàn bộ.
3. Đã sửa thu âm theo mốc từ, giữ cờ nối, bỏ quét khoảng trống Fast Edit, kiểm tra đoạn lặp và đầu câu ngắn bằng VAD khi có, căn cuối theo PCM, chặn chữ Hán còn sót, thử lại giới hạn QPS, bỏ tái sử dụng mốc cũ. Review thử viết lại theo ngân sách từng phần, giữ bản hợp lệ ngắn hơn trong giới hạn dự phòng, kiểm tra checkpoint nhập giọng. Kiểm thử 37 ca trong qt_video/test_fast_edit.py. Timeline dùng độ dài WAV, đếm phần Review, lấy mẫu 17 ảnh. Ảnh chụp widget Qt ở timeline.png.
4. Còn chờ kiểm tra lần lượt nội dung sai tên và diễn giải, Review tóm tắt cùng cấu hình zh, dự án .rnc JSON nhiều lớp thật (7 mẫu đã thấy đều RNCX, cần bản xuất JSON), khôi phục đăng nhập thật khi được phép, script_package, liên kết tình tiết giữa các phần và prompt thể loại. Xác minh thêm phạm vi tự nhận diện nhiều cửa sổ trên Auto/Edit Video, cân âm đường ngoài Fast Edit, sai lệch thời lượng với nhiều bộ phim. Chưa đánh dấu tương đương hoàn toàn. Chờ người dùng duyệt Fast Edit trước các nhóm khác.

## Edit Video · 221 · kiểm tra 28/12/2026

- Đã đối chiếu cửa sổ Rinachi 221 phóng to, thanh công cụ, timeline và hộp Watermark. SD dùng vùng biên tập 1730 × 956. Chụp bằng editor/capture_editor.py với Qt Windows. Qt offscreen trên máy thử trả 0 họ phông và không dùng để đánh giá giao diện.
- Release đã chạy --editor nhúng qua QProcess, tải dự án, nhận view và đóng sạch. Đã kiểm tra lưu vùng xóa watermark, kế thừa khi nhập video, undo, chụp ảnh, tăng giới hạn gain layer, sửa mốc thước và thao tác chuột.
- Dùng các module trích từ PYZ Release trong môi trường kiểm thử Python Qt, xuất thật H.264 QSV 1080p 2 giây và 720p 24 giây với 24 đoạn narration.wav, AAC stereo 44100 Hz, giải mã lại thành công. Kiểm tra hủy CPU và xuất lại sau lỗi đích đã tồn tại. Nhật ký bin/edit221/Mix24.txt và cancel.txt.
- Chưa tương đương Direct 1-Pass của log Rinachi. SD dựng hình rồi trộn và ghép âm thanh. Giám sát treo mới áp cho tiến trình FFmpeg có đọc thống kê. Còn kiểm tra xuất theo khoảng, khôi phục checkpoint, OCR/source_spans, keyframe, script_package và tương thích dự án. Chưa đối chiếu mọi hộp thoại hay từng khung hình.

## Cập nhật Direct 1-Pass · 221 · 28/12/2026

- Thay cho ghi chú trước về bước ghép riêng. Đã đọc bytecode 221 của layer_exporter._run_direct, export_audio_disk.compact_audio, task_resources.budget. Ghép cả [finalv] và [out] trong cùng lệnh xuất sau khi chuẩn bị PCM, không xuất video trung gian. Khi cần Qt vẽ hiệu ứng, cấp khung qua pipe. Chuẩn hóa âm lượng vẫn phân tích âm thanh riêng. Sao chép nguyên bản vẫn dùng remux.
- Tiến độ theo out_time_us từ 15 đến 95%, chi tiết mỗi 5 điểm phần trăm hoặc 10 giây. Log theo số nhánh thực. DESIRES 24 trang có 51 nhánh, mẫu log Rinachi 53, không ép bằng nhau. Chưa đối chiếu từng bộ lọc hoặc từng khung với file Rinachi hoàn chỉnh.
- EXE Release đã mở editor nhúng. Chạy kiểm thử xuất bằng các module chính lấy từ PYZ Release trong Python Qt Windows. DESIRES-direct.mp4 trong bin/edit221, 1080p30 QSV 7/7, 39,6 giây, 4040 khung và AAC stereo 44100 Hz dài 134,672 giây. Chỉ một lệnh ghi MP4. FFmpeg giải mã lại thành công. So bản SD cũ 4041 khung, phần hình ngắn hơn một khung và lệch tiếng 5,3 ms. 24 trang có tương quan âm thanh tối thiểu 0,99998, sai số xám trung bình lớn nhất 0,467/255 tại mẫu giữa trang 96×54. Giữ khoảng trống 3,144–5 s của dự án. Xem DESIRES-direct.txt, compare-direct.json và direct-commands.json.
- 33 kiểm thử đạt, đã thử hủy và xuất lại sau lỗi. Các phần còn tồn như xuất theo khoảng, checkpoint và theo dõi tài nguyên vẫn cần xử lý riêng.

## DESIRES · Direct 1-Pass 53 nhánh · 28/12/2026

- Đã xác định chênh lệch 51/53. Đối chiếu bytecode 221 layer_exporter.run dòng 848–851, 996, 1259–1293, 1349, 1409–1415 và export_audio_disk.compact_audio dòng 101–119. 50 nhánh hình (nền, 24 xử lý ảnh, 24 overlay, đầu ra) và 3 nhánh âm (packed_audio, silence, amix + limiter). Nguồn stereo 44100 Hz làm mốc cho duration=first. Không gán cứng số nhánh.
- Release đã build và kiểm tra nhúng editor, 34 kiểm thử đạt. Chạy lại timeline DESIRES 24 trang bằng module từ PYZ Release trong Python Qt Windows. bin/edit221/DESIRES-53.mp4 1080p30, QSV 7/7, 37,2 giây. Một lệnh ghi MP4. Xem DESIRES-53-filters.txt, DESIRES-53.txt, commands53.json, compare53.json.
- So với bản SD 51 nhánh, cả 4040 khung xám thu nhỏ 96×54 trùng nhau. Âm thanh chậm đều 219 mẫu (~4,97 ms) do theo limiter 221 không bù look-ahead, không tích lũy qua trang. RMS lệch −0,0002 dB. Khoảng trống giữa trang 1–2 có sẵn trong dự án. Chưa so từng mẫu với MP4 hoàn chỉnh của Rinachi.

## Đối chiếu DESIRES với MP4 hoàn chỉnh Rinachi 221 · 29/12/2026

- Mở bản 1.0.0.221, xuất R221.rcomic thành work/preset-parity/original/R221-2.mp4. Dùng đúng 24 ảnh, narration.wav và 48 mốc clip gốc để dựng R221-input.sd. Timeline 151,056 giây khác dự án SD 134,672 giây có lời riêng. Kiểm thử mở editor nhúng bằng EXE và xuất SD-match.mp4 bằng module PYZ Release trong Python Qt Windows.
- Sửa atempo=1 cho giọng WAV khi xuất video, scale ảnh tĩnh theo kích thước chẵn, đóng gói MP4 phân đoạn. 34 test đạt. So 4532 khung 1080p30, không lệch PTS, SSIM TB 0,999892 và nhỏ nhất 0,998726. PCM stereo trùng SHA-256. 6507 gói AAC trùng mốc và thời lượng. 24 trang lệch 0 mẫu, −18,9 LUFS, đỉnh −4,0 dBTP. H.264 và AAC nén còn sai số nhỏ, không trùng từng byte. Kết quả bin/edit221/match-metrics.json, match-frames.csv, match-audio.csv.

## Edit Video · đối chiếu 221 ngày 29/12/2026

- Đối chiếu cửa sổ Rinachi trực tiếp với clip đã lưu và đọc các module 221 gồm keyframe_panel, window_export, export_recovery, export_watchdog, auto_subtitle_cover, subtitle_cover và export_preferences.
- Bảng Keyframe nằm dưới timeline, dùng chung tỷ lệ và vị trí cuộn. Có tự ghi, đường cong, thêm thuộc tính, chọn nhiều điểm, kéo, sao chép, dán, nội suy, lưu và mở mẫu JSON, lặp, đảo mốc, áp cho nhóm hoặc lớp. Đã thử Qt Windows với hoàn tác, khóa lớp và lưu mở lại. Còn khác đồ thị kéo chỉnh giá trị trực tiếp, cách đảo đường Bézier và một số biểu tượng.
- Xuất đoạn tự động với nhiều clip hoặc lệnh dài. SD dùng FFV1 và ghép theo chỉ số khung, âm thanh mã hóa một lần. Giữ tệp phục hồi cạnh đích khi hủy hoặc lỗi, kiểm tra SHA-256 trước khi dùng lại, dọn sau khi hoàn thành. Tốn đĩa hơn cắt đồ thị FFmpeg theo từng khoảng như 221. Chưa có dọn cache cũ toàn máy, xử lý riêng ổ đồng bộ đám mây, tự thử lại khi treo hoặc bảo đảm hiệu năng trên dự án hàng giờ. Chạy lại cùng dự án vào cùng thư mục để tiếp tục. Theo dõi tiến độ, CPU và I/O khi FFmpeg báo thống kê. Thêm 25 và 50 FPS.
- Che Sub khi lồng tiếng dùng RapidOCR cục bộ trên tối đa 12 ảnh, đo dải chữ thay đổi, lưu source_spans riêng theo clip, giữ vùng đặt tay. Khi OCR không dò được, dùng vùng mặc định tại khoảng thoại. Thử film.mp4 với 79 khoảng từ SRT sẵn có và thử cắt đầu, đổi tốc độ. Cần kiểm thêm phim dọc và phụ đề hai dòng. Phụ thuộc python.exe và ComicOCR.
- Hủy tạo giọng theo lần báo tiến độ, khôi phục nút khi tác vụ lỗi. Có giới hạn tăng tốc 1,18 lần tốc độ đã chọn cho lời Review nhập ngoài. Chưa ngắt ngay được yêu cầu mạng hoặc model đang chạy. Đã hạn chế dựng lại danh sách media và số ảnh thu nhỏ trên timeline.
- Chưa đóng toàn bộ Edit Video. Cần tiếp tục đối chiếu tương thích dự án .rnc/RNCX, quản lý lời đọc đã tạo, phục hồi phiên AI, chất lượng lời dẫn và tính liên tục theo thể loại, proxy xem trước, phối âm, hiệu ứng và hộp thoại còn lại. Không coi kết quả so hai đường xuất SD là đối chiếu khung hình với Rinachi.
- Kiểm thử cuối với EXE mở editor nhúng và Python Qt nạp module từ PYZ Release. 53 kiểm thử đạt. So hai đường xuất SD trên 181 khung hai lớp 30 FPS, đã sửa làm tròn sớm và gốc PTS. SSIM trung bình từ 0,896339 lên 0,992207, thấp nhất 0,983464. Dự án phục hồi 43 clip có 82 khung trùng độ sáng và âm PCM trùng đường xuất liền. Đoạn phim OCR và Keyframe 8 giây Intel QSV 25 FPS có 200 khung, âm AAC 8,021333 giây. Xem bin/edit221/{release-suite.log,release_window_test-current.log,native-final.log,finalfilm-current.log,keys.png,edit221-final.mp4}.

## Edit Video · đường cong, nhập dự án và giọng đọc · 221

- Mở lại clip đối chiếu trong Rinachi 221 và bật Đường cong. Đã đọc keyframe_panel, animation_curves.reverse, layer_model, speech_phrasing, generated_speech, voiceover.reconnect, preview_proxy và effects_engine từ mã 221 người dùng cung cấp.
- Đường cong cho một thuộc tính, chỉnh điểm và tay nắm Bézier, thang giá trị theo điểm và biên 18%, đảo easing và range theo đoạn, đồng hồ ở hàng thuộc tính. Thử với Qt Windows. Grayscale, Sepia, Vignette thuộc bộ lọc video trong 221. Focus In đã xử lý mờ ảnh và video, chưa xử lý mờ chữ.
- Mở .rnc v1/v2 thành bản sao .rncclone, xác thực và báo các mục không chuyển được. Thử cấu trúc JSON tạo theo layer_model, giữ file nguồn, lớp khóa, trim, keyframe, speaker_gender. Chưa chứng nhận mở chéo dự án Rinachi gốc, chưa xuất ngược .rnc. RNCX chỉ đi qua trình đọc hiện có nếu chủ dự án cung cấp khóa hợp lệ. Chưa hỗ trợ đầy đủ visualizer, overlay và transition.
- Tạo proxy có thể hủy, chỉ thay nguồn xem trước sau khi giải mã được khung thử. Tự tạo khi Qt lỗi hoặc chọn từ menu chuột phải. Áp hiệu ứng trên khung xem trước, không ghi sẵn vào proxy. Giới hạn bộ nhớ đệm trên đĩa 2 GiB, trừ tệp đang giữ. Gộp yêu cầu kéo thanh phát. Chưa kiểm trên mọi codec, .rnv hoặc cảnh dài.
- Lồng tiếng giữ SRT gốc, gom câu đọc theo vai và khoảng nghỉ. Lịch sử giọng cục bộ, bỏ khỏi danh sách giữ tệp. Review trực tuyến lưu gói lời dẫn, caption và ba hook. Kiểm thử mô phỏng lỗi mạng, dừng chờ và yêu cầu đăng nhập. Cần thử lại phiên Web thật, resume từng phần khi mất phiên và kiểm chứng nội dung Review trực tuyến.
- Kiểm tra Release 29/12 09:07 đạt 58 bài trên module đóng gói và 69 bài bổ sung trên mã nguồn (hai nhóm có thể trùng). EXE mở editor nhúng và tạo giọng cục bộ. Xuất đoạn phim thật 8 giây với dự án JSON thử 3 lớp, 6 clip, 3 câu thành 2 đoạn giọng. H.264 QSV 1280×720 30 fps, 240 khung, AAC 8,021 giây. Giải mã kiểm tra đạt. Video và nhật ký tại bin/edit221/Edit-221-curve-voice.mp4 và bin/edit221/complete-release.log.

### Edit Video 221 · chuyển cảnh và lớp phủ · 29/12
- Đối chiếu layer_model.visible_items_at, sync_video_overlays, editor_v2.apply_transition_to_item, _align_transition_overlap, _transition_base_keyframes, subtitle_cover, project_logo, logo_dialog và layer_exporter của 221. Nhập lớp theo thứ tự vẽ, ghép hai cạnh chuyển cảnh, khôi phục keyframe nền, logo, watermark, vùng che theo thời gian nguồn, fade cơ bản. Chưa hỗ trợ đầy đủ fade kèm keyframe opacity và kiểu chữ nâng cao.
- Rinachi đã mở bản sao TestLayers221.rnc có Logo và video, tự lưu sau khi chia clip. Hộp Crossfade còn chờ Áp dụng khi kiểm tra. RNCX cần khóa do chủ dự án cung cấp. Không coi phép thử JSON là đọc chéo RNCX.
- 59 bài đạt trên bộ mã Release. Mở long-layers.rncclone bằng EXE nhúng. Kiểm tra 40 kiểu chuyển cảnh với 5 mốc màu mỗi kiểu. Xuất từ module Release bằng long-layers.py với phim thật 480×200, 12 fps, 13.557 khung, 1.129,75 giây, tiếng AAC 1.129,771 giây. Direct 1-Pass QSV 96,2 giây. Kiểm tra giải mã trong bin/edit221/long-verify.log. Đối chiếu 11 khung với chính preview SD, sai số trung bình RGB 1,36–2,82 trên 255. Chưa so video xuất từ Rinachi.

### Kiểm tra lại .rnc 221 · 29/12 · thay thế tình trạng chờ Áp dụng
- Đã áp dụng Crossfade 1,96 giây và lưu bản sao TestLayers221.rnc trong Rinachi, xuất thành công. Sau đó tạo dự án kiểm soát LayersAB221.rnc (đỏ + xanh, Logo Orbit, Crossfade 1,50 s) trong Rinachi và mở lại sau lưu. LayerProject.save ghi qua tệp tạm rồi thay thế, load phân biệt JSON và RNCX. Hai tệp RNCX thật đã kiểm tra hủy khi không có khóa, chưa thử mở thành công bằng khóa chủ dự án. Thử đúng/sai khóa trên tệp tự tạo riêng, khóa chỉ cho một lần mở.
- LayersAB221-Shared.rnc và bản sao -Open có cùng SHA256. Cả hai ứng dụng mở được JSON v2. Hai video gốc xuất từ thao tác trực tiếp và từ JSON có cùng SHA256 luồng hình giải mã. Sửa Crossfade cặp mới, thứ tự lớp và logo Orbit. Giữ hành vi cũ cho dự án SD đã lưu chuyển cảnh căn giữa. Không suy rộng sang toàn bộ hiệu ứng.
- Release 10:02:49. 61 bài đạt, EXE mở SD-AB.rncclone. Đo 180 khung 640×360 30 fps, MAE RGB toàn khung từ 11,36 xuống 0,30 / 255. Mép trên logo khác 1 px. Xem bin/edit221/pair-result.log.
- Edit-221-long-crossfade.mp4, phim 1129,75 s 13557 khung, AAC 1129,771 s. QSV 92,4 giây. Đã sửa trình đo lấy khung cuối khi đọc sau EOF như Decoder.read, so 11 khung với compose của SD đạt, không so toàn phim với Rinachi.

### Mở .rnc · Release 29/12 10:19 (đã thay thế)
- Rinachi 221 mở LayersAB221.rnc trực tiếp, không hỏi khóa. Đã kiểm tra mã project_workspace, editor_v2, LayerProject.load/save và project_file.read_project_data/write_project_data.
- SD Studio nhập JSON và tệp có khóa hợp lệ thành bản sao. Mặc định khi thiếu khóa RNCX, chuyển tệp .rnc cục bộ cho RinachiStudioLauncher đã đăng ký. Đây là cửa sổ Rinachi riêng, cần có bản cài, chưa phải giải mã trong SD. Bộ lọc “Nhập bằng tệp khóa” chỉ dành cho người có khóa dự án.
- Đã chạy SD Studio.exe --open-project với LayersAB221.rnc thật, xác nhận cửa sổ Rinachi hiển thị LayersAB221, Logo, Đã lưu. SHA256 dự án không đổi. Bộ kiểm thử Release đạt 63 bài, nhật ký bin/edit221/rnc-release-suite.log.

### Edit Video · mở .rnc độc lập
- Bỏ chuyển dự án sang RinachiStudioLauncher. SD Studio đọc trực tiếp JSON phiên bản 1 (clips, texts, overlays, audios) và 2 (tracks, items), lưu bản sao .rncclone. Đường dẫn media tương đối tính từ thư mục tệp .rnc.
- RNCX mã hóa vẫn cần khóa hợp lệ. Nếu có tệp khóa riêng, dùng bộ lọc Nhập bằng tệp khóa hoặc cấu hình RINACHI_RNV_KEY_FILE. Khi thiếu khóa, báo lỗi tại chỗ và giữ nguyên bản gốc. Chưa đạt khả năng tự mở tệp RNCX của Rinachi 221 khi không có khóa.
- Mẫu di chuyển giữa máy ở bin/edit221/SD-Portable-221.zip. Giải nén cả thư mục, mở LayersAB221.rnc và giữ hai video cạnh tệp. Đây là bản JSON dùng kiểm tra chuyển cảnh và lớp chữ.
- Release 29/12 10:39 đạt 63/63 bài. Hồ sơ tạm trên cùng máy, giải nén lại mẫu JSON, EditSession.open gọi SD Studio.exe --editor và nhận ready. Xuất 180 khung, sai số RGB tuyệt đối trung bình 0,300/255 so với R221-Shared.mp4, mép trên lớp chữ lệch 1 px. LayersAB221.rnc và TestLayers221.rnc có mã hóa đều báo thiếu khóa, giữ nguyên tệp. Nhật ký bin/edit221/independent-{suite,check}.log.

### Edit Video · cấu hình khóa .rnc một lần
- Trang Dự án → Khóa .rnc cho phép lưu, thay, quên một khóa do người dùng cung cấp. Windows DPAPI bảo vệ khóa theo tài khoản trên máy hiện tại. Không sao chép khóa vào dự án hay Release. Trên máy khác cần cấu hình một lần bằng tệp khóa gốc.
- Khi mở RNCX, ưu tiên khóa riêng cho lần nhập, sau đó khóa đã lưu, nếu chưa lưu mới dùng cấu hình môi trường cũ. Không chuyển sang Rinachi, không ảnh hưởng thao tác ghi .rnv.
- Release đạt 65/65 bài. Thử khóa ngẫu nhiên, lưu từ hộp thoại Qt ở tiến trình riêng, xóa tệp thử, nạp lại dự án mã hóa và mở trình biên tập EXE, xuất 180 khung. Nhật ký bin/edit221/saved-key-check.log và saved-key-suite.log. Chưa có khóa hai dự án RNCX gốc và chưa thử trên máy thứ hai.

### Edit Video · xác nhận nhập hai dự án gốc 221
- Thay thế ghi chú thiếu khóa trước đó. Đã kiểm thử thành công LayersAB221.rnc (2 lớp, 3 clip) và TestLayers221.rnc (8 lớp, 5 clip), mỗi dự án có 1 chuyển cảnh. Trình biên tập SD Studio.exe báo ready, hai tệp gốc không thay đổi.
- Khóa do người dùng cung cấp chỉ dành cho nhập dự án tương thích. Không đưa khóa vào mã, bộ cài hoặc dự án SD. Dự án .rncclone lưu JSON không cần khóa. Nếu thêm mã hóa cho định dạng SD thì tạo khóa riêng độc lập, không dùng lại khóa nhập.
- [ ] Khi SD Studio hoàn thiện, chủ ứng dụng sẽ tự tạo khóa riêng cho SD Studio. Không tái sử dụng khóa nhập Rinachi, không nhúng khóa vào mã nguồn hoặc bản phát hành.

### Đối chiếu hai dự án gốc với Rinachi 221
- Mở trên cả hai ứng dụng. Xuất Rinachi từ giao diện, SD từ bộ xuất trong EXE Release sau khi mở lại .rncclone. FFmpeg h264_qsv, 30 fps. Đã sửa thời gian giữ hình khi hết nguồn, mặt nạ độ mờ theo thời gian, thu nhỏ logo Orbit và AAC 44,1 kHz.
- LayersAB221 có 180 khung, đổi màu từ khung 68 đến 90. TestLayers221 có 60 khung, nền đen từ khung 31, logo vẫn hiển thị (đếm từ 0). Sai số RGB trung bình lần lượt 0,1018 và 0,0095 trên thang 255. Chi tiết bin/edit221/metrics-final.log và *-qc.csv. 66 bài kiểm thử đạt.
- Chỉ xác nhận hai mẫu có crossfade và Orbit. Với các tổ hợp chưa hỗ trợ trực tiếp bằng FFmpeg, vẫn dùng bộ ghép Qt.

### Edit Video • kiểm tra hiệu ứng với Rinachi 221
- Đã đóng gói 60 ảnh thư viện, chỉnh thẻ và thao tác áp nhanh, ghép cặp 40 chuyển cảnh, lấy mẫu keyframe, sửa mốc Push/Whip, tránh nhân đôi chuyển động đã có đủ 5 đường cong, dùng FFmpeg cho bộ lọc xuất trên lớp thông thường. Lớp có chroma hoặc che vùng vẫn dùng xử lý ảnh riêng.
- EXE Release mở thử bản H gồm 94 clip. 71 test qua, có cảnh báo Opus. Xuất bằng module trong EXE ở bin/edit221/fx/Final-All.mp4 (40 chuyển cảnh, 17 chuyển động, 18 hình, 18 âm thanh) và Final-H.mp4. Mẫu hình học và âm thử 510 Hz, 320×180, 30 fps, 86,2 s.
- Đối chứng cùng FX221H.rnc với FX221H.mp4 của Rinachi, 2.586 khung hình. MAE RGB 2,27/255, xem bin/edit221/fx/metrics.csv và frames.csv. Chưa khớp Iris In 11,08, Parallax 30,46, Whip Pan Left 18,53. Kiểm tra biên clip 15–17 s, mặt nạ xoắn và dịch ngang. RMS chênh tối đa 0,32 dB ở Reverb, chưa kiểm định cảm nhận tiếng.
- Cần đối chiếu riêng Spin, Camera Roll, Snap Zoom, Spin Zoom và Blur In. Rinachi lỗi alphamerge trên mẫu tổng hợp. H thay 4 chuyển cảnh này bằng Crossfade và bỏ chuyển động Blur In, dùng keyframe cho 16 chuyển động. Không kết luận từng hiệu ứng riêng đều lỗi. Chưa so UI từng pixel.

### Edit Video • kiểm tra tách từng hiệu ứng 221
- Đã sửa Iris In xoay theo swirl × 90°, mặt nạ 160×90. Cho phép đọc cặp clip đã chồng có đoạn đuôi ngắn, giữ kiểm tra ba clip chồng nhau. EXE mở FXsolo9 và FXsolo11. 73 test qua, có cảnh báo Opus.
- bin/edit221/fx/Release-solo9.mp4 so với FXsolo9.mp4 Rinachi, 158 khung. MAE RGB từng giây có chuyển cảnh lần lượt Iris In 1,07, Parallax 0,64, Whip Pan Left 2,43. Chi tiết solo9-frames.csv.
- Release-solo11.mp4 dùng chung clip giữa Parallax và Whip Pan Left, 68 khung. Rinachi bật xoay theo khoảng thời gian trên canvas đường chéo. Khung số 30 có 55,72% điểm đen (max RGB <10) so với SD 0%. Giữ đủ hình trong SD. Hai giây này còn lệch 30,17 và 18,41. Xem solo11-frames.csv.
- Release-solo1,2,3,4,10 theo thứ tự Spin, Camera Roll, Snap Zoom, Spin Zoom, Blur In. SD xuất được và kiểm tra số khung cùng biến đổi hình. Từng dự án thử riêng trên Rinachi lỗi alphamerge với kích thước lần lượt 294/368, 288/368, 108×60/320×180, 124/368, 344/368. Chưa có đối chứng từng khung cho 5 mẫu này.

### Edit Video • rà soát mã 221 và kiểm thử Release
- Đối chiếu layer_model, audio_visualizer, editor_v2, transform_advanced, speech_phrasing, film_review.visual_scenes, local_vision, continuity và audio_continuity trong bộ 221. Gom câu đã xét nguồn, giới tính, khoảng nghỉ và giới hạn 30 giây / 700 ký tự. Chưa thấy bằng chứng cần thêm bộ chọn review_mode trong preferences_dialog.
- Đã nhập line_spacing, text_wrap, editor_subtitle_path, subtitle_continues và liên kết lớp sóng âm trực tiếp với audio_item_id. Cảnh báo khi thiếu nguồn. Đã thêm kiểm tra bộ lọc trước xuất, đổi ngưỡng lặp sang 12 từ, nối Review đọc cảnh cục bộ với video không thoại. Lấy bốn ảnh mỗi đoạn theo 5/35/65/95%, giữ mốc riêng vì mô hình có lúc chỉ đọc chữ thời gian trên ảnh.
- 79 bài qua với module Release (bin/edit221/audit-editor-suite.log), có cảnh báo Opus. EXE mở bản sao dự án JSON thử audit221.rnc bốn lớp. Xuất bằng module Release ra bin/edit221/Audit-Edit-221.mp4, H.264 960×540 240 khung / 8 s, AAC 8,023 s âm thử. Kiểm tra khung giây 2. Không phải phép so từng khung với bản xuất Rinachi.
- SmolVLM thật trên 8 giây phim bỏ âm nhận đúng giường và chăn nhưng đếm nhầm số ảnh. Chưa thử luồng viết lời và tạo giọng toàn phim từ cảnh ở lượt này.
- Vẫn mở các mục ghép giọng theo khoảng lặng và làm mượt điểm nối, bảy prompt thể loại và ngữ cảnh dài, đối chiếu sóng âm Qt với bản gốc, phục hồi sau ngắt ở các bước xuất và phiên đăng nhập thật. Giữ các ngoại lệ thử chuyển cảnh phía trên. Chưa chuyển STT / Dịch / Web AI.

### Edit Video • ghép lời và chuyển cảnh 221, cập nhật sau đợt rà soát
- Đã đối chiếu mã 221 film_review.audio_continuity / renderer / profiles / settings, voiceover.renderer, editor_v2, layer_exporter và effects_engine. Đính chính mục 7 prompt bên trên. Bảy mã cũ thuộc phần chuyển cấu hình. 221 dùng một hồ sơ phim tự nhận thể loại. SD giữ hồ sơ chung, thêm chỉ dẫn văn phong khi viết và rút gọn, chia ngữ cảnh trên 5.200 ký tự thành phần tối đa 8.500 ký tự. Thử bằng phản hồi giả, chưa kiểm tra chất lượng Gemini thật và chưa đồng nhất hoàn toàn cách nén ghi chú tùy chỉnh.
- Đã bỏ nghỉ 105 ms gán cứng khi không đặt. Mật độ 100%, gap và pause đều 0, hai cửa sổ tiếp giáp trong 25 ms thì dò đỉnh PCM mỗi 10 ms. Phân bổ thời gian dư vào khoảng nghỉ 85–380 ms, giữ đuôi tối đa 75 ms, đặt mốc tiếp theo cách cuối tiếng 180 ms khi đủ chỗ. Không sửa tệp giọng cache. Nâng revision Review lên 9. Với 11 đoạn giọng thật đã lưu, 10 điểm nối đo được 250–290 ms kể cả khoảng trống đầu đoạn sau. Xem bin/edit221/join-marks.json và Review-joins-221.mp4 (12 giây, 360 khung, AAC).
- Mờ đen và chớp trắng phủ cả lớp trên, xem trước sin² theo curve, xuất làm tròn từng nửa theo FPS. Module lấy từ EXE Release qua 88/88 test, còn cảnh báo Opus. Hủy rồi tiếp tục xuất theo đoạn 82 khung, sai số độ sáng 0 và PCM giống bản liền mạch. Chưa bao phủ mất điện và mọi điểm ngắt.
- Đối chiếu bản FX221H.mp4 Rinachi đã xuất trước đó, 2.586 khung, MAE RGB 2,13/255. Mờ đen 1,01, chớp trắng 1,25. Xem bin/edit221/fx/joins-metrics.csv và joins-frames.csv. Cặp Parallax / Whip Pan Left chung clip vẫn khác vì giữ đủ hình. Năm hiệu ứng không có bản đối chứng riêng vẫn giữ lưu ý cũ. Tệp xuất so sánh tạm đã dọn.

### 221 · Kiểm tra Review ngày 29/12/2026 và dọn bản build

- Cùng film.mp4, tiếng Trung, CapCut BV074_streaming tốc độ 100. Rinachi nhận dạng lại, có chuyển nguồn AI khi Gemini Web không ổn định. SD dùng aligned.srt 210 câu có sẵn. Gemini Web viết mới 11 phần, phần 3 viết lại sau khi lọc từ nhiễu. Ghép checkpoint chữ từ hai lượt và tạo mới toàn bộ 11 phần giọng. Không dùng phép đo này để kết luận tốc độ STT.
- MP4 thực tế Rinachi / SD dài 1129,800 / 1129,767 s, cùng −12,1 LUFS, đỉnh −1,8 / −1,9 dBTP. Lời kết thúc 974,038 / 859,759 s. Kiểm tra theo phần tại bin/phase8/long219/chinese219/Compare-221/Review-parts.csv. Còn tên đáng nghi ở cả hai bên. Chưa kiểm chứng toàn bộ nội dung bằng tai.
- Đã sửa lỗi dọn thư mục chứa kịch bản, lọc nhiễu nhận dạng, bổ sung nhật ký theo phần, tỷ lệ hàng đợi và một mục tiêu độ dài theo tốc độ giọng đo được. Cần chạy lại toàn phim với prompt chốt sau lượt xuất trên, cùng nguồn AI và đầu vào để đánh giá đuôi chưa có giọng. Release đã qua 94 kiểm thử và xuất clip 5 s, xác minh giải mã.
- bin từ 41,21 còn 13,53 GiB. Chỉ dọn bản đóng gói cũ, bản thử, WAV thử lỗi và video thử trùng. Giữ bản sao Release gần nhất, thư mục có liên kết và dữ liệu dự án. Chi tiết bin/edit221/size-before.txt, size-audit.txt, cleanup221.csv.

### FE01 và FE11 · Review đầy đủ ngày 29/12/2026, 16h06

- EXE Release, cùng film.mp4, SRT Trung 210 câu, Gemini Web viết lại, CapCut BV074_streaming tốc độ 100. 11 WAV khác nhau tạo từ 15h38 đến 15h42. Bỏ khoảng 85–100% còn sót trong prompt tiếng Việt, kiểm thử trực tiếp yêu cầu gửi AI.
- Sửa sai lệch một khung khi âm thanh dài hơn hình 40 ms ở cả nhập Fast Edit và tạo dự án Review. Lần xuất cuối giữ chính xác WAV mới, kiểm bằng SHA-256. 96 kiểm thử đạt. Hai bên cùng 480×200, 33.894 khung và 1.129,800 giây. Cùng −12,1 LUFS, đỉnh SD −1,9 và Rinachi −1,8 dBTP.
- SD 4.038 từ, lời kết thúc 846,293 giây. Rinachi 221 bản (10) 4.721 từ, kết thúc 974,038 giây. Khoảng nghỉ cộng lại đều 1,050 giây. Còn nghi vấn Phàm Thành và Hoắc/Họa Hứa Niên. Rinachi nhận dạng lại và có chuyển nguồn AI, không thể quy chênh lệch cho riêng prompt. Chưa nghe thủ công toàn bộ. Tệp đo tại bin/phase8/long219/chinese219/Compare-clockfinal221/metrics.json.

## FE11 · Kiểm tra cùng SRT và Gemini Web ngày 29/12/2026

Cả hai bên dùng film.mp4 (1.129,79 s), aligned.srt SHA-256 8A41991311516409FEA3F5DC60AD3FE0E3C1074EE2F18DC46F821CAC41A3AFA2, Gemini Web, Review đầy đủ và CapCut BV074_streaming 100%. Rinachi đã khôi phục thứ tự Gemini Web → ChatGPT Web → Google Dịch.

- So sánh cũ 974,038 và 846,293 s lệch 127,745 s, chưa kiểm soát nguồn AI và transcript. Lần mới đổi cả mốc tham chiếu.
- SD 1 là lượt chạy EXE toàn phim với giọng mới, sau khi sửa hiệu chuẩn, mục tiêu từ và căn tốc độ tối đa 1,18×. SD 2 và 3 chỉ viết kịch bản lần nữa. SD mới dùng module từ EXE sau khi bổ sung target_length, length_unit, duration_seconds và bỏ ràng buộc số đoạn cho Review đầy đủ. Các lượt cùng 208 dòng đã làm sạch và 11 cửa sổ. SD mới đã tạo WAV mới đủ 11 phần từ kịch bản lần 4 bằng CapCut, chưa render lại MP4. Thời điểm cuối 1098.319 s, chênh +23.225 s với Rinachi.
- Hai MP4 đều −12,1 LUFS. Với tốc độ từng phần của Rinachi, chênh số từ tương ứng −115,605 s. Nhịp đọc và độ dài câu bù 17,056 s, khoảng nghỉ giữa các phần bù 0,525 s. Đây là phép phân rã theo số từ, không chứng minh quan hệ nhân quả.
- WAV riêng của Rinachi và SD 1 lần lượt −11,88 và −11,93 dBFS RMS. Các khung 20 ms vượt −45 dBFS cộng lại 965,24 và 870,06 s.
- Tổng trong bảng không gồm khoảng nghỉ giữa các phần. Số từ tách theo khoảng trắng. Mới có một lượt Rinachi dùng đúng SRT này. Chưa kết luận độ biến thiên riêng của Rinachi.

| Phần | Rinachi từ | SD 1 từ | SD 2 từ | SD 3 từ | SD mới từ | Rinachi giây | SD 1 giây | SD 1 trừ Rinachi (s) | SD mới giây | SD mới trừ Rinachi (s) |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | 546 | 331 | 385 | 275 | 542 | 102.708 | 69.475 | -33.233 | 102.708 | 0.0 |
| 2 | 533 | 539 | 344 | 479 | 524 | 102.708 | 107.715 | 5.007 | 102.708 | 0.0 |
| 3 | 539 | 411 | 378 | 476 | 550 | 102.709 | 83.715 | -18.994 | 102.709 | 0.0 |
| 4 | 507 | 375 | 550 | 536 | 555 | 102.708 | 78.155 | -24.553 | 102.708 | 0.0 |
| 5 | 440 | 418 | 385 | 422 | 548 | 97.045 | 87.645 | -9.4 | 102.708 | 5.663 |
| 6 | 540 | 495 | 459 | 442 | 463 | 105.735 | 102.325 | -3.41 | 98.105 | -7.63 |
| 7 | 545 | 309 | 373 | 397 | 537 | 105.029 | 65.085 | -39.944 | 106.235 | 1.206 |
| 8 | 561 | 441 | 417 | 514 | 489 | 102.708 | 92.045 | -10.663 | 102.815 | 0.107 |
| 9 | 411 | 537 | 452 | 534 | 517 | 90.555 | 107.285 | 16.73 | 103.258 | 12.703 |
| 10 | 353 | 466 | 523 | 431 | 442 | 77.995 | 97.515 | 19.52 | 90.965 | 12.97 |
| 11 | 397 | 412 | 491 | 378 | 413 | 84.668 | 85.059 | 0.391 | 82.875 | -1.793 |
| Tổng | 5372 | 4734 | 4757 | 4884 | 5580 | 1074.568 | 976.019 | -98.549 | 1097.794 | 23.226 |

Tệp đo trong bin/phase8/long219/chinese219/Compare-sameSrt221 gồm Review-parts.csv, Gemini-4-runs.csv và metrics.json.

## FE11 · Đo lặp lại Gemini Web trên bản cuối 29/12/2026

Cùng SRT, chọn tiếng Trung, Review đầy đủ, 11 phần, CapCut BV074_streaming 100%. Lượt 1 mỗi bên từ lần đo trước, thêm hai lượt mới mỗi bên. SD2 xuất trực tiếp bằng EXE, SD1 và SD3 đo WAV qua module đóng gói. Bỏ lượt chỉ render lại giọng đã lưu. Đã khôi phục ba nguồn AI của Rinachi.

| Lượt | Số từ | Kết thúc giọng (s) | Tệp | LUFS |
|---|---:|---:|---|---:|
| R1 | 5372 | 1075,093 | (11).mp4 | −12,1 |
| R2 | 5061 | 1006,207 | (12).mp4 | −12,1 |
| R3 | 5615 | 1122,526 | (13).mp4 | −12,0 |
| SD1 | 5580 | 1098,319 | WAV | — |
| SD2 | 5462 | 1095,636 | stable221-review/film - Fast Edit.mp4 | −12,1 |
| SD3 | 5544 | 1111,903 | WAV | — |

R2 phần 6 đọc lời từ chối của Gemini, 19 từ trong 3,425 giây. Giữ số liệu để truy vết, loại khỏi trung bình đối chứng nội dung. SD trung bình 1101,953 giây, R1 và R3 trung bình 1098,810 giây. Hai nhóm lệch 3,14 giây. Mẫu nhỏ, khác biệt theo từng phần còn lớn. Chưa duyệt thủ công từng câu.

Đã giải mã cả bốn MP4, H.264/AAC, 480×200, 30 fps, 1129,8 giây. Khung giây 312 của Rinachi có lớp Khoảnh khắc vàng và phụ đề lớn hơn. Không dùng để kết luận giống hình ảnh. Dữ liệu ở bin/phase8/long219/chinese219/Stability221 gồm Parts.csv, Scripts.csv, 11.json, 12.json, 13.json, SD.json và hai khung mẫu.

## FE11 · Chặn lời từ chối trước khi tạo giọng ngày 29/12/2026

| Hạng mục | Kết quả |
|---|---|
| Tái hiện | Bản cũ chấp nhận câu từ chối R2 với cảnh ít thoại. Chưa thấy lỗi này trong ba lượt SD đo trước đó. |
| ✅ Release | 107 kiểm thử đạt, gồm 7 ca mới. Kiểm tra phản hồi, phần đã lưu và kịch bản trước khi đọc. Chỉ viết lại phần lỗi, dừng báo lỗi nếu hết lượt mà vẫn bị từ chối. |
| ✅ Thử trên bản sao SD2 | Chèn câu từ chối R2 vào phần 6 và phát lại ở phản hồi đầu. Gemini Web thật viết lại 463 từ, CapCut BV074_streaming tạo giọng mới 96,345 giây. 10 phần khác giữ nguyên chữ và từng byte WAV nguồn. |
| Phạm vi | Ghép WAV đủ 11 phần dài 1084,906 giây. Chưa xuất lại MP4 ở lần thử này. Bộ nhận diện dựa trên mẫu câu Việt và Anh. |

Tệp kiểm chứng trong bin/phase8/long219/chinese219/guardlive221 gồm Part-06.wav, Review-phim.wav và Loi-dan.txt. Nhật ký guardlive221.log và bin/edit221/verify-guard221.log.

## FE11 · Đối chứng hình và tiếng trên MP4 Release ngày 29/12/2026

| Kiểm tra | Rinachi 221 | SD Studio |
|---|---|---|
| ✅ Video | R1 và R3 có 33.894 khung | H.264, 480×200, 30 fps, 33.894 khung, 1129,8 giây |
| ✅ Âm thanh | AAC 44,1 kHz stereo | AAC 44,1 kHz stereo, âm gốc 0,30 và lời dẫn 1,00 |
| ✅ Đo toàn phim | −12,1 và −12,0 LUFS, đỉnh −1,7 và −1,8 dBTP | -12,0 LUFS, đỉnh -1,9 dBTP |
| ✅ Lớp chữ | Khoảnh khắc vàng, Georgia 33, giữa hình | Nạp theo dự án đối chứng. Giữ trọn phim, kể cả sau lời dẫn |
| ✅ Phụ đề | Be Vietnam Pro 33, một dòng 42 ký tự, ngắt theo độ dài trang | 11 phần giọng đã sửa, 598 trang. Kiểm tra nét chữ trên khung giữa từng trang và 2 khung sau lời dẫn |
| 🟨 Nội dung và hình ảnh | Hai kịch bản Gemini độc lập | Có khác câu chữ và độ mềm của bóng, không thêm dấu phẩy thừa đầu dòng. Chưa đối chiếu thủ công từng câu |

Bản Release gọi trình xử lý Python trong editor/fast_worker.py. Tệp và số liệu nằm ở bin/phase8/long219/chinese219/visual221-final, đường dẫn trong result.json. Đối chứng dùng lại MP4 (11) và (13). Test hồi quy 114 ca đạt, nhật ký bin/edit221/verify-visual221.log.

<a id="audit-fe-ev-221"></a>
## Rà soát Fast Edit và Edit Video · Rinachi 221 · 29/12/2026

Đã đọc mã 221 trong `Desktop/dichnguoc/studio_221_decrypted.zip` theo `module_map_221.json`. Đối chiếu tĩnh và kiểm thử SD Studio. Chưa chạy lại GUI Rinachi hoặc ba lượt phim dài trên EXE này.

| Mục | Điểm đối chiếu 221 | Kết quả trên SD Studio |
|---|---|---|
| FE05 | fast_edit.document và pipeline.export_readiness | Nhận video_enabled và narration_enabled. Tắt video cũng tắt âm gốc. Chặn cấu hình không có đối tượng trước khi chạy. |
| EV07 | Che Sub và tham chiếu layer | Bỏ liên kết layer đã xóa. Giữ vùng che theo mốc nguồn. Không lỗi với ID cũ không tồn tại. |
| EV09 | export_watchdog.ExportWatchdog.observe | Kiểm tra số khung, thời gian, dung lượng FFmpeg và tệp đích, CPU và I/O. Mô phỏng không hoạt động 120 s, chưa có khung 180 s, ngừng tiến triển khi còn hoạt động 360 s. |
| EV10 | editor_v2.ripple_delete, split_item, _trim_item, trim_selected_to_playhead, apply_fade_preset | Dồn các lớp không khóa, từ chối thay đổi gây chồng clip. Tách độc lập tham số, giới hạn mép theo thời lượng nguồn, tốc độ và clip kề. Giới hạn fade từng đầu ở nửa clip. |
| EV10 | editor_shell, layer_model, _sync_auto_canvas và _change_aspect | Khung tự động ưu tiên video sớm nhất, xét thứ tự lớp nếu cùng mốc rồi đến video trong kho dự án. Kích thước lưu thủ công của dự án SD cũ được giữ lại. Thử Qt hoàn tác, làm lại và xuất MP4 dọc 180 × 320. |

Release SHA-256 bắt đầu bằng `341AC21AA51F`. Bộ kiểm thử nạp mô-đun trong EXE khi có và mã Python bổ trợ cho worker. 131 kiểm thử đạt, gồm 17 trường hợp mới trong `editor/test_finalaudit221.py`. Hai lượt `--fast-edit-batch` trên EXE cùng clip đỏ có âm 440 Hz và chữ SD đều đủ 60 khung. Đỉnh âm khi bật video 0.0941, khi ẩn 0, lớp chữ vẫn hiện. Chỉ lưu kết quả đo trong `bin/edit221/audit-batch.json` và nhật ký `bin/edit221/verify-canvas221.log`.

Còn mở FE02, FE03, FE10, FE11, EV01, EV02, EV03, EV09, EV10, EV11. EV05 tạm hoãn. Chưa chuyển sang KH03.

### Edit Video · Parallax, Whip Pan Left và tổ hợp nhiều lớp · Release E60FE3295D1D

Đã mở FXsolo11 trên Rinachi 221, đối chiếu thẻ Chuyển cảnh, timeline và preview. Đã đọc layer_exporter, editor_v2 và layer_timeline bản 221. Dùng lại MP4 xuất từ Rinachi 221 làm mốc, xuất mới ở SD. Sai số dưới đây là trung bình trị tuyệt đối của chênh lệch từng kênh RGB trên thang 255, so cùng chỉ số khung hình từ 0.

| Dự án | Số khung | Kết quả |
|---|---:|---|
| FX221H · 94 clip, 40 chuyển cảnh | 2586 | Bật khớp 221. Parallax 15–16 giây đạt 1,4110, Whip Pan Left 16–17 giây đạt 1,6522. Toàn tệp 1,6418. Khung 1566, 1710, 1806 và 1950 còn trên 20. |
| FXsolo11 · cặp nối tiếp | 68 | Bật khớp 221 đạt 1,3386, mặc định đạt 21,1932. Ở giây 1, vùng đen của MP4 gốc là 55,72%, SD bật khớp 55,55%, mặc định 0%. Giữ mặc định đầy khung giống preview. |
| FXsolo9 · chuyển cảnh tách rời | 158 | Parallax 0,7662 và Whip Pan Left 1,6613. Khung 37 và 97 của gốc đen hoàn toàn trong khi SD còn hình. |
| LayersAB221 · 2 lớp | 180 | Toàn ảnh 0,1018, vùng góc trên phải 0,4311. Hai bản đều im lặng. |
| TestLayers221 · 8 lớp | 60 | Toàn ảnh 0,0095. Âm thanh quy về mono 44,1 kHz cùng 89.088 mẫu, tương quan 0,999991. |
| Overlay11 · thử riêng SD | 68 mỗi bản | Ghép từ FXsolo11 và TestLayers221, 11 lớp, 9 đối tượng, 3 chuyển cảnh. Thử cả hai chế độ, kiểm tra chữ động tại 5 mốc, video thu nhỏ và âm thanh. Chưa có MP4 Rinachi của tổ hợp này. |

Ở dự án nhập có cặp Parallax → Whip Pan trên clip phù hợp, bật “Khớp khung xoay 221” trong thiết lập xuất nếu cần tái hiện vùng đen. Không áp dụng dịch khung cho clip có keyframe biến đổi thủ công, crop hoặc chuyển động riêng.

Đã mở 3 bản sao trong tiến trình --editor của EXE Release, không thay đổi tệp gốc. 136 kiểm thử đạt với bộ nạp mô-đun đóng gói, có 5 bài mới trong editor/test_paired_edges221.py. Đo xuất qua export_timeline nạp từ EXE. Kết quả ở bin/edit221/whip221-1798551965224050200/scores.json, combo.json và các CSV. Nhật ký ở bin/edit221/verify-whip221.log.
