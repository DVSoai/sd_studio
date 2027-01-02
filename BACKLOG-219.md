# SD Studio · Backlog 219 và đối chiếu Rinachi 221–226

## Quy tắc đối chiếu cho mọi hạng mục

**Lấy hành vi, giao diện và icon của bản Rinachi được chỉ định làm chuẩn. Nếu có ý tưởng cải thiện khác bản gốc, chỉ ghi vào mục đề xuất riêng để duyệt sau. Không tự áp dụng vào bản đang làm.**

- [ ] Đọc sâu mã Rinachi trong Desktop\dichnguoc đúng bản đang dùng (giao diện và mã hiện là 226, ghi rõ nếu dùng đối chứng cũ). Lần theo từng thao tác từ giao diện đến dữ liệu, xử lý nền, lưu trạng thái, lỗi và khôi phục. Chỉ tra bản cũ khi bản hiện tại thiếu mã và ghi rõ giới hạn.
- [ ] Mở bản gốc đối chiếu bố cục, icon, menu và hành vi từng nguồn với SD Studio. Giữ ứng dụng Python Qt hoạt động độc lập.
- [ ] Ghi lại module và hàm đã đối chiếu, kết quả build, dữ liệu thử thật trên Release, phần chỉ kiểm tra qua mã và sai khác còn lại. Đề xuất cải tiến thêm đưa vào hàng chờ theo thứ tự.

## Bảng kiểm SD Studio theo Rinachi 221–226

**Cập nhật 02/01/2027.** Xem cột trạng thái trước khi đọc nhật ký cũ. Dấu tích chỉ áp dụng cho phạm vi ghi trên từng dòng. Các nhận xét cũ ở dưới có thể đã được xử lý ở lần build sau.

✅ Đã xử lý · 🟨 Đã làm một phần · 🧪 Cần kiểm thử hoặc đối chứng · ⬜ Chưa xử lý · ⏸ Tạm hoãn

| Tổng mục | ✅ Đã xử lý | 🟨 Một phần | 🧪 Cần kiểm tra | ⬜ Chưa xử lý | ⏸ Tạm hoãn |
|---:|---:|---:|---:|---:|---:|
| 63 | 45 | 0 | 15 | 0 | 3 |

[Kiểm tra 15 mục trên 226](#audit226) · [Cập nhật 226](#update226) · [Review và chọn nguồn 225](#sel225) · [CapCut · 420 bài](#cap225) · [Kiểm tra 15 mục](#deep225) · [AI02 · Web khách 225](#web225-guest) · [15 mục lượt trước](#audit15-225) · [Auto 225 · rà soát cuối](#auto225-final) · [Bản 225 và 15 mục](#check225) · [Đối chiếu 17 mục](#check17) · [EV03 · Review không thoại](#ev03-224) · [Rà 20 mục cần kiểm tra](#check20) · [TV05–TV08 · Tải video](#tv58) · [EV02, EV04, AI04](#three224) · [Năm mục trước](#five224) · [Sáu mục và dự án 11 lớp](#six224) · [Đợt trước](#partial224) · [Giải thích chênh 48 giây](#join224) · [Review thật 11 phần](#live-review-224) · [Sửa lời vượt trần](#review-limit-224) · [Chạy lại Rinachi 224](#film224-repeat) · [Đo lại phần 1 và 8](#film224-pace) · [Lượt trước](#film224-final) · [Kết quả FE và Web 224](#fe-web-224) · [Rà soát trước HT04](#ra-soat-ht04) · [Kết quả 11 lớp và 4 khung hình](#kiem-tra-lop) · [Hạng mục bổ sung 222](#bo-sung-222) · [Kết quả rà soát cuối](#kiem-tra-cuoi-222) · [Bộ chọn Kho](#kh03-bo-chon) · [Kho và trình phát](#kh04-player) · [Drawer 223](#thay-doi-223) · [Thay đổi 224](#thay-doi-224)

<a id="audit226"></a>
### Rà lại 15 mục 🧪 · Rinachi 226

**Release 02/01/2027 · SHA-256 `EF98961957A9DCCD619B545DE660009D1146808A0DF3C5A1BAC3AD7B04460B92`**. [Build](bin/audit226/build-final.log) khớp 173 mô-đun với mã hiện tại. [256/256 bài tự động đạt](bin/audit226/release.log) với mô-đun lấy từ EXE, có video đầu vào cho Auto. [Khởi chạy trực tiếp EXE](bin/audit226/launch-final.log) tạo dự án, xuất MP4 H.264/AAC và giải mã thành công. Các phép thử dịch vụ thật được ghi riêng. Giữ 🧪 ở 15 dòng còn điều kiện chưa kiểm chứng.

Đã mở bản gốc, xem màn hình dự án Fast Edit và Edit Video, Thiết lập chung → Cấu hình AI, Hồ sơ Web, Review phim và Auto → Kết nối nền tảng. So mã 226 trong `Desktop\dichnguoc` ở các nhánh dưới. Các phép đối chiếu dùng dữ liệu đã đo trên 225 chỉ áp dụng cho hàm có bytecode không đổi ở 226. Không tính đây là một lượt xuất mới từ Rinachi.

| Mục | Đã đối chiếu hoặc sửa | Cần kiểm tra sau |
| --- | --- | --- |
| FE11 | `film_review.renderer` và `audio_continuity` với 11 WAV có sẵn. So mốc bắt đầu, số mẫu và nội dung PCM sau ghép đều [khớp 11/11](bin/audit226/final-verify-clock.log). | Chưa có cặp WAV đầu vào giống hệt cho lần lệch 48,041 giây. Chưa quy nguyên nhân cho Gemini. |
| FE02 | OCR lại phim 18 phút 50 giây, 216 nhóm. Đoạn trích 125 giây giữ 32 mốc và câu đã khóa, sửa đúng 去主殿拿到金佛 ở 61,96 giây. | Hình ở giây 9 đoạn trích chỉ đủ đọc 两大家族. Chưa có cơ sở tự điền họ thứ hai. |
| FE03 | Đã kiểm tra đường chạy tiếp và loại nguồn hết hạn qua mã, kiểm thử tự động và phiên khách. | Giữ hoãn đăng nhập thật theo yêu cầu. |
| EV01 | `effects_engine` và `audio_continuity` cho 304 kết quả, gồm 40 chuyển cảnh, 35 hiệu ứng đối tượng, 18 hiệu ứng âm thanh và 11 WAV. [Không khác kết quả hàm](bin/audit226/final-deep225.log). [Xuất và giải mã 11 dự án FXsolo](bin/audit226/final-verify-solo.log). | Thiếu MP4 đối chứng cho từng hiệu ứng trên 226. |
| EV02 | Dự án 11 lớp, 9 clip, 3 chuyển cảnh. [So trước và sau lưu](bin/audit226/final-verify-round.log). MAE khi đổi libx264 sang QSV là 1,206/255 cho hình và 2,752/32.768 cho mẫu tiếng. | Không dùng chênh CPU và GPU của SD làm số đo với Rinachi. Chờ bản gốc xuất được sau lỗi alphamerge ở 225. |
| FE09 | Đã so `_ask` và `_complete_narration`. Trần ban đầu 1,15 × mục tiêu và hệ số tính lại từ thời lượng thật 1,05 rồi nhân 0,92 đều có trong 226. [8 phản hồi Gemini khách](bin/audit226/genres.log) dùng 3 câu tự soạn, 29–40 tiếng trước khi kiểm tra độ dài. Lượt tự động viết “Ba” ở câu đầu và “bà” ở câu sau dù nguồn cùng nói về bà. | Cần duyệt phim đủ dài và tính đúng nghĩa theo thể loại. |
| EV09 | Đã sửa theo `window_export` và `export_recovery`. Với dự án xuất theo đoạn, chỉ chia đôi khi bộ giám sát phát hiện treo hoặc gặp một trong 6 mã lỗi có thể phục hồi. Tối đa 3 lần mỗi lượt, mỗi nửa tối thiểu 5 giây. Đã mô phỏng tiến trình thoát -11 giữa lúc ghi qua pipe, hủy sau lần chia rồi nối lại, giải mã đủ 170 khung đánh số từ 0 đến 169 đúng thứ tự. [Dừng tiến trình](bin/audit226/final-crash225.log) và [từ chối ghi](bin/audit226/final-recovery225.log) đều giữ đoạn đầu. | Chưa thử mất điện, lỗi bộ nhớ thật, phần cứng GPU khác hoặc Turbo. |
| EV11 | Mở, lưu với khóa thử riêng rồi mở lại dự án nhiều lớp. Khung hình và mẫu tiếng trước/sau trùng khi giữ cùng bộ mã hóa. | Cần MP4 nhiều lớp từ gốc để so trực tiếp. |
| TV03 | Tải lại tập 1 bộ 7723621462992489497 từ web công khai qua hàng đợi, [hiện tốc độ và giải mã hết](bin/audit226/episode226.log). 10.215.802 byte, H.264/AAC, 82,268 giây, trùng từng byte với tệp đã tải trên Rinachi 226. | Vẫn thiếu liên kết chia sẻ trực tiếp hainanyuyue.com hoạt động và phiên cho nguồn giới hạn. |
| AI01 | Đối chiếu `web_health.failed`, `online_profiles`, `online_parallel`. Chờ lỗi lặp của tài khoản 90/180/300 giây, khách 15 giây, xác minh khách 120 giây. | Chưa thử xoay nhiều tài khoản đã đăng nhập. |
| AI02 | [Gemini](bin/audit226/web-exe.log) và [ChatGPT](bin/audit226/exe-chat.log) khách trả lời 42 trên EXE. Khi đang chạy nhiều bài, Gemini báo không nhận ảnh sau 31,8 giây, khác thông báo bài thử mong đợi. [Thử ảnh riêng](bin/audit226/exe-image.log) báo cần đăng nhập sau 4,8 giây. Chưa gửi ảnh thành công. Không suy ra nguyên nhân chỉ từ hai lần đo. | Chưa xác nhận phục hồi đăng nhập hoặc đính kèm ảnh với tài khoản thật. |
| AI03 | Kiểm tra phản hồi SSE nén gzip trên máy chủ HTTP cục bộ. | Thiếu khóa Claude, Grok và API thật cho trợ lý phụ đề 226-01. |
| AU03 | Đã chỉnh [hộp Kết nối](bin/audit226/connections.png), logo màu, khoảng cách và trạng thái trống theo `automation.connections_ui.PlatformConnectionsDialog`. Kiểm tra ba cỡ cửa sổ, danh mục CapCut khi icon ở thư mục riêng và [chạy thử hai video](bin/audit226/auto.log) không đăng. | Chưa OAuth hoặc đăng công khai. |
| AU04 | `automation.v2.scheduling` khớp 1.176 tình huống. | Cần Windows thứ hai. |
| HT05 | Sửa theo `disk_space.SpaceRequest.check`. Hiện cảnh báo đầu tiên trước đường dẫn, dừng kiểm tra khi gặp thư mục thiếu chỗ. Đã thử ngưỡng 63/64 MiB và nhiều thư mục. | Chưa thử ổ đầy vật lý. |

**Ghi chú kiểm tra.** Ảnh Auto lấy từ widget Qt trong Release, không có thanh tiêu đề Windows. Còn khác nhẹ nét chữ và chiều rộng tab. Mẫu Gemini 8 thể loại đo trước lần build chỉnh giao diện Auto và đường dẫn danh mục CapCut. FFmpeg 8.0 báo `Error parsing Opus packet header` cả trên WebM tạo thẳng bằng FFmpeg. [Hai bộ giải mã](bin/audit226/webmcheck.log) đều trả đủ 96.000 mẫu ở 48 kHz cho 2 giây. Theo dõi khi nâng FFmpeg.

**226-01 · Trợ lý sửa phụ đề.** Đã đối chiếu `_AiChatWorker.run`, dừng xin tiếp khi phản hồi bị cắt mà không có bản sửa mới. Khóa ô nhập khi đang gửi, trả tiêu điểm khi xong, giữ tab đã sửa nếu không có đề xuất. Đã kiểm thử bằng máy chủ cục bộ. Đăng nhập thật 224-05 và đối chứng Chatterbox 222-02 vẫn hoãn.

<a id="update226"></a>
### Cập nhật theo Rinachi 226 · 02/01/2027

Bảng dưới theo dõi riêng thay đổi phiên bản, không cộng trùng vào 63 mục chính. Đã đối chiếu báo cáo `226_vs_225_diff.txt` và đọc bytecode 226 trong `Desktop\dichnguoc\studio_226`. Trên Rinachi, mở TestDub222 → Sửa phụ đề & Lồng tiếng → ✨ Sửa bằng AI. Bản gốc yêu cầu API Key. Giao diện bên trong trợ lý được đối chiếu qua mã, chưa có ảnh gốc sau bước nhập khóa.

| Mục | Trạng thái | Đã làm và giới hạn kiểm thử |
|---|---|---|
| 226-01 · Trợ lý sửa phụ đề | 🧪 | Đã làm theo `ai_subtitle_proofread` và `subtitle_dubbing_dialog` cho Fast Edit và Edit Video. [Chat](bin/check226/chat.png), [đề xuất thử](bin/check226/suggestions.png), [câu chờ đọc](bin/check226/pending.png). Chỉ gửi khi bấm Gửi, gửi toàn bộ lời phụ đề và câu nguồn nếu có tới API dùng khóa. Ba gợi ý, lịch sử chat, khôi phục các mục JSON đầy đủ, tối đa ba lượt khi bị cắt, chọn từng câu, xóa và hoàn tác danh sách. Đã kiểm tra HTTP cục bộ, chưa có khóa đám mây để so nội dung trả về. |
| 226-02 · Âm lồng | ✅ | Nút Áp dụng, lưu trạng thái đã sửa và lý do, nhắc tạo giọng lại, bộ lọc đã tạo lại, giữ lịch sử. [Hộp hai câu](bin/check226/dub.png). Kiểm tra riêng việc sửa câu thứ hai bằng Piper, không suy rộng sang mọi giọng. |
| 226-03 · Tốc độ và hàng đợi | ✅ | Đối chiếu `transfer_metrics`, `progress_dialog`, `workspace`, `shared_queue` và `dramabox.backend`. Tính tốc độ theo byte khi thiếu số đo, cửa sổ 6 giây, giữ số đo gần nhất tối đa 8 giây khi còn tải, cập nhật tiến độ nhóm khoảng 250 ms và hiện ngay trạng thái kết thúc. Đã tải tập 1 thật của DramaBox qua MP4 trực tiếp và so SHA-256 với Rinachi 226. HLS vẫn dùng yt-dlp. |
| 226-04 · Tải thêm tập | ✅ | Theo `manju_page.EpisodeDialog`, 50 tập mỗi lần, tự cuộn 360 ms, tô sáng 1.500 ms, nhãn số tập mới 2.600 ms và báo hết. Đã thử 99 tập DramaBox trên cả hai và 195 tập Mạn kịch trên SD. Giới hạn của bản gốc ghi bên dưới. Link riêng hainanyuyue.com vẫn ở TV03. |
| 226-05 · Fast Edit | ✅ | Màu nền vùng xem trước #0b0d13. SD dùng QWidget tự vẽ, không có lớp trang trí cũ cần bỏ. Giữ tên và nhận diện SD Studio. |
| 226-06 · Đổi tài khoản từ bảng giá | ⏸ | Thuộc HT06. Rinachi dừng theo dõi thanh toán và đếm ngược, xóa yêu cầu QR, đóng tải danh mục, đăng xuất rồi trở về đăng nhập. SD Studio chỉ có hồ sơ cục bộ. Chưa có dịch vụ tài khoản, giá và QR riêng để nối hành vi này. Không dùng tài khoản hoặc dịch vụ của Rinachi. |

**Thử lại Mạn kịch với tên gốc · 02/01/2027**

- Bộ Hồng quả `7723621462992489497`, chỉ tập 1. Rinachi 226 vẫn báo đường dẫn quá dài ở 0% khi dùng tên dịch tiếng Việt trong `C:\R226`. Đọc `file_paths`, `storage_layout`, `manju_engine`, `public_series_client`, `runtime_link_client` và `queue_engine` cho thấy bộ tải web tạo thêm thư mục làm việc. Thư mục bộ phim đo được 140 đơn vị UTF-16. Khi thêm mức dự phòng 120 cho cấp nền tảng, tổng vượt giới hạn 240 ngay cả trước khi cộng tên tệp. Đây là nguyên nhân phù hợp với lỗi quan sát được, chưa có stack trace lúc xuất lỗi.
- Giữ nguyên `C:\R226`, dùng tên gốc 33 ký tự và nguồn web. Rinachi báo 1 thành công, 0 lỗi, số dư từ 499.990 còn 499.980. Đã trả lại thư mục tải ban đầu, tắt bộ tải web, bật lại dịch tiêu đề và kiểm tra đủ ba thẻ trước khi thử. Tệp đối chứng nằm trong `C:\R226\Hongguo`.
- SD đã thêm [tùy chọn nguồn web](bin/check226/comic-web-settings.png) cho Hồng quả. Giữ mặc định tải từ nền tảng, tách thẻ và bộ nhớ đệm danh sách tập, không dùng số tập mở trên web để thay số tập theo dõi. Theo `hongguo_public_episodes`, chỉ nhận liên kết công khai đúng bộ có mã số. Hộp chọn [1/1 tập](bin/check226/comic-web-initial.png) giống Rinachi. Hai liên kết tiếp theo trên trang dùng mã chữ và số nên bị bỏ qua. Mục TV03 cho link chia sẻ riêng vẫn để sau.
- [Đối chiếu bản web](bin/check226/comic-web.log) trùng từng byte, 10.215.802 byte, H.264/AAC, 640×360, 82,268005 giây. SHA-256 `216C8BF7D745B135626AF5AEE2A6CD8B504B344A93B761AD1FB46AE265AB75BC`. Rinachi hiện 8,3 MB/s tại 21%, lần quan sát sau đã hết thẻ. SD hiện 12,0 MB/s tại 30% và [16,1 MB/s tại 84%](bin/check226/comic-web-speed.png), hoàn tất ở giây 9,304 và trả kết quả sau 11,52 giây. Các mẫu khác thời điểm nên chưa đủ để kết luận ứng dụng nào nhanh hơn.
- SD tải được với [tên dịch dài nhập lại cho phép thử](bin/check226/comic-longweb.log), đường dẫn sau rút gọn 229 đơn vị UTF-16, giữ mã bộ và tập. Tệp trùng bản tên gốc. [Tải mặc định](bin/check226/comic-final226.log) vẫn được HEVC/AAC 1920×1080 cùng thời lượng. Đã thử [cuộn tới 195/195](bin/check226/comic-short-end.png) trên SD qua 50 → 100 → 150 → 195. Nguồn web của cả hai chỉ hiện 1/1 nên chưa đối chiếu được cuộn 195 tập trực tiếp trên Rinachi. [DramaBox](bin/check226/drama-final226.log) cuộn từ 50 đến 99, tải và giải mã lại tập 1 thành công.
- [Build Release](bin/check226/build-web.log) xác minh 173 mô-đun, [164/164 bài đạt](bin/check226/web-suite.log). SHA-256 EXE `8CDBF5D366730CDAFDC6132EB82E95342B73B381E172F8BEDD63BDF93B8AA400`. Kiểm thử dùng giao diện Qt nạp từ gói Release, gọi bộ tải EXE trong thư mục tạm riêng.

**Lượt đo trước khi thử tên gốc · 02/01/2027**

[Release trước](bin/check226/build-final.log) đã xác minh 173 mô-đun, [160/160 bài đạt](bin/check226/final-suite.log). SHA-256 EXE `91A341284934D1DBD026965322B3828C756394EE5730D93C72DF9BB0D20A2E0E`. Dùng bộ điều khiển Qt nạp giao diện từ EXE, bấm “Tải hàng đợi” trong hai thư mục thử độc lập, gọi bộ tải của EXE, kiểm tra hộp kết quả và giải mã toàn bộ bằng FFmpeg.

- [DramaBox](bin/check226/drama-click.log) hiện 18,6–22,4 MB/s ở các lần cập nhật. Từ khi bấm đến hộp kết quả là 16,737 giây. [Lúc chuẩn bị](bin/check226/drama-pending.png) · [Đang tải](bin/check226/drama-speed.png) · [Kết quả](bin/check226/drama-result.png).
- [Mạn kịch](bin/check226/comic-click.log) hiện 750,9 KB/s ở 97%, tổng thời gian 26,927 giây. Hai lượt qua hàng đợi cùng 13.640.622 byte, SHA-256 `4cbebc3b2d1b19c5a19d92256381fc88b642f389917c476cec9b338fbf970de0`. [Đang tải](bin/check226/comic-speed.png) · [Kết quả](bin/check226/comic-result.png).

| Nguồn và mẫu thử | Rinachi 226 | SD Studio |
|---|---|---|
| DramaBox · Hôn Nhân Chớp Nhoáng: Cưới Một Tặng Hai · tập 1, ID `577353414` | Tải thành công. Lượt này trừ 10 credit. Tải thêm từ 50 lên 99, tự cuộn và hiện +49. | [Danh sách sau cuộn](bin/check226/drama-end.png). [Lượt thử qua EXE](bin/check226/drama-queue.log) trùng từng byte với bản gốc, 17.842.650 byte, H.264/AAC, 720×1280, 169,018 giây. SHA-256 `F798D4C573F7CCC7EB0ABF1936D93377CDE242F567917BAAD3B58F3465C57D21`. |
| Hongguo → Mạn kịch · `谁让这个文盲修仙的第九季` · tập 1, ID `7723621466159205438` | Bộ tải mặc định báo `EMPTY_RESPONSE`. Nguồn web hiện 1/1 trong hộp chọn, báo thư mục lưu quá dài khi còn 0%. Chưa thu được video hay tốc độ. Đã bỏ đúng hai thẻ thử, trả về nguồn mặc định, giữ ba thẻ có sẵn. | [Cuộn 50 → 100 → 150 → 195](bin/check226/comic-end.png), thanh cuộn tới cuối sau từng lần. [Tập 1 qua EXE](bin/check226/comic-queue.log) HEVC/AAC, 1920×1080, 82,268 giây. Lần tải trực tiếp trước sửa và lần tải qua hàng đợi SD có kích thước khác nhau (19.247.816 và 13.640.622 byte), cùng độ phân giải và thời lượng. Chưa xác định nguyên nhân. |

- Đã đọc bản dịch ngược và đối chiếu bytecode 226 ở các hàm lấy dữ liệu phim, liệt kê tập, tải, đo tốc độ và cập nhật thẻ. SD trước đây chỉ đọc trang `/watch`, báo sai trạng thái của tập 1. Nay ưu tiên dữ liệu trang phim tiếng Việt, vẫn kiểm tra vùng, quyền mở tập và luồng công khai. Không dùng phiên hay bộ tải của Rinachi.
- Tách trạng thái đang xử lý và đang tải, hiện tối đa ba dòng hoạt động, hiện “—” khi chưa có dữ liệu tiến độ và giới hạn 99% cho tới khi xong mọi tập. Khi chọn thêm, không tự chọn cả bộ nếu đã có tập trong hàng đợi.
- Chưa đủ mẫu đối chiếu tốc độ mạng. DramaBox trên Rinachi hoàn thành trước khi ghi được số MB/s ổn định. Mạn kịch trên Rinachi dừng trước khi nhận dữ liệu nên chưa so được cuộn tới tập mới ở nguồn này. Tốc độ hiển thị là mẫu tức thời, thời gian chạy EXE còn gồm khởi động và lấy luồng.

**Lượt thử cục bộ trước khi sửa tải thật · 02/01/2027**

- [Build](bin/check226/build.log) kiểm tra đủ 173 mô-đun Qt. EXE `bin/Release/SD Studio.exe` có SHA-256 `7688D05FFE73EE43F0D22143C3D117B21BC5F2C534CC7C2901DC7FA72938665E`. [158/158 bài đạt](bin/check226/release-suite.log) với các mô-đun ứng dụng nạp từ EXE. Lượt đầu trên mã nguồn có một lần hết thời gian chờ khi đổi nguồn MangoTV. Bài thử nay chờ trạng thái tải xong tối đa 3 giây thay vì ngủ cố định 530 ms, giữ nguyên thời gian chờ trong ứng dụng. [Chạy lặp riêng đạt 3/3](bin/check226/catalog-repeat.log).
- [Piper tiếng Việt](bin/check226/redub_live-release.log) tạo lại câu thứ hai, lưu và đọc lại trong [Edit Video](bin/check226/edit-redub.png) và [Fast Edit](bin/check226/fast-redub.png). Track 4 giây, mono 24 kHz PCM16, giữ nguyên 28.800 mẫu đầu. [Nghe riêng câu đã tạo](bin/check226/piper226.wav). Đề xuất được đưa vào để thử riêng bước lồng tiếng. Chưa kiểm thử đầu cuối bằng khóa thật.
- [MP4 1.137.201 byte](bin/check226/realtransfer-release.log) qua yt-dlp dùng máy chủ cục bộ, trùng từng byte và giải mã hết bằng FFmpeg. [Tiến độ và kết quả](bin/check226/test_transfer_feedback-release.log), [gom 176 tập thành một thẻ](bin/check226/test_queue_groups-release.log), [cuộn và kết thúc tô sáng](bin/check226/shot-release.log) đều đạt.

<a id="sel225"></a>
### Review và chọn nguồn · Rinachi 225

Đối chiếu cửa sổ Review phim của Rinachi 225 và ảnh hộp chọn Layer 4 với mã `video_editor.voiceover.source_selection`, `voiceover.dialog`, `voiceover.settings_ui`, `film_review.dialog`, `context_dialog`, `context_documents` và `language_detection`. Ảnh SD lấy vùng nội dung Qt, không gồm thanh tiêu đề Windows.

| Mục | Đã kiểm tra | Còn mở hoặc để sau |
|---|---|---|
| FE09 | [Chọn một câu](bin/check15/selection-1-225.png) · [4 trên 6](bin/check15/selection-6-225.png) · [Sau áp dụng](bin/check15/review-selected225.png). Tùy chỉnh mở hộp riêng, tìm trên cả ba cột, chọn tất cả kể cả dòng ẩn, cấm áp dụng khi rỗng. Hủy giữ lựa chọn trước. Mỗi layer và loại nguồn có lựa chọn riêng trong tác vụ. Bỏ câu liền trước sẽ ngắt nối ở bản sao, giữ mốc và dữ liệu gốc. | [Hai tiến trình](bin/check15/final2-review-bridge225.log) giữ lựa chọn và mô tả khi trả về từ cửa sổ thiết lập mô phỏng. Chưa thử cửa sổ thiết lập thật trong luồng này hoặc duyệt tay toàn bộ thể loại. |
| FE09 | [Mô tả video và cốt truyện](bin/check15/review-plot225-text.png) có khung bo góc, đếm tới 40.000 ký tự, ghép nhiều tệp TXT và DOCX. [Đối chiếu đọc tệp và nhận diện ngôn ngữ](bin/check15/final2-plot-compare225.log). | Các mẫu ngôn ngữ ngắn chỉ chứng minh hành vi trên tập thử. |
| AU04 | [CUDA](bin/check15/lang225.log) và [ép CPU](bin/check15/lang225-cpu.log) dùng cùng phim 125,016 giây, Whisper base. CUDA float32 được 38 dòng. Lúc VRAM còn 1.503 MiB dưới ngưỡng 1.536 MiB, chuyển CPU int8 được 41 dòng. CPU chọn zh và tự phát hiện cùng cho 41 dòng. Cả hai kết quả trùng nội dung các lượt cũ tương ứng. | Khác thiết bị và độ chính xác tính toán giải thích được hai kết quả. Chưa có máy Windows thứ hai. |
| FE02, FE11 | [Khung 10 giây](bin/check15/fe02-10s.png) không đủ rõ để xác nhận họ thứ hai. [Kiểm tra ghép giọng](bin/check15/final2-deep225.log) với 11 WAV. | Không tự điền tên. Thiếu các đoạn giọng gốc của đúng lượt chênh 48 giây để tách nguyên nhân. |
| EV01, EV02, EV11 | [Xuất 11 FXsolo](bin/check15/last-verify-solo.log) và [dự án 11 lớp](bin/check15/last-verify-round.log) trên bản kiểm tra trước khi tách hộp chọn. Trước và sau lưu, kết quả giải mã trùng khi giữ cùng encoder. | Khác encoder có sai khác. Lỗi alphamerge 112×62 và 320×180 trên Rinachi 225 vẫn ngăn đối chứng xuất dự án tương ứng. |
| EV09, HT05 | [Dừng worker](bin/check15/last-crash225.log) và [lỗi ghi](bin/check15/last-recovery225.log) trên bản trước khi tách hộp chọn. Tiến trình mới chỉ render lại hai đoạn từ khung 10 và 20 rồi giải mã đủ 30 khung. | Chưa thử mất điện, đầy ổ thật hoặc GPU khác. |
| TV03, FE03, AI01, AI02, AI03, AU03 | [Chạy Auto hai video tại máy](bin/check15/last-auto225-multi.log), [so lịch chạy](bin/check15/final2-sched225.log). | Hoãn đăng nhập thật và kiểm thử nhiều tài khoản theo yêu cầu. Thiếu link Mạn kịch khả dụng và khóa Claude/Grok. Chưa đăng bài ra ngoài. |

[Build Release](bin/check15/selection225-build.log) đã xác minh 170 mô-đun Qt. SHA-256 EXE `7A85DCACCAF2A8D5A003287AED46E8E4FE11AE5B1DC79A891A9A9216A0497CED`. [9/9 bài riêng](bin/check15/selection225-focused.log) và [bấm nút chọn](bin/check15/final2-selection-final225.log) qua Qt nạp mã trong EXE bằng `release_modules`. [Tạo giọng Piper mới](bin/check15/final2-plot-render225.log) bằng lời dẫn mẫu đã có. [MP4](bin/check15/review-plot225.mp4) 480×200, 30 fps, 6,133 giây, [phụ đề](bin/check15/review-plot225.srt) kết thúc tại 6,130 giây. FFmpeg giải mã hết hình và tiếng.

[429/429 bài qua trên mã đóng gói](bin/check15/selection225-full.log), gồm 420 bài trước và 9 bài Review. Lượt thử kéo dài 629,407 giây. Khi máy bận, 25 tiến trình con FFmpeg hoặc FFprobe thuộc riêng bộ thử được chuyển về Normal trong lượt chạy. Không sửa mức ưu tiên mặc định của ứng dụng. Không dùng lượt này để so tốc độ.

Các dòng phiên bản 224-05 và 222-02 giữ nguyên, lần lượt còn thiếu thử nhiều phiên đăng nhập thật và WAV Chatterbox đối chứng từ Rinachi.

<a id="cap225"></a>
### Danh mục CapCut khi chạy chung · 01/01/2027

- [x] Đối chiếu mã 225 trong `Desktop\dichnguoc\studio_225`. `PreferencesDialog._load_capcut_voices` chuyển việc tải sang `StudioHub.start_job`. Với dịch vụ riêng, `features/tts/capcut.list_capcut_voices` gọi GET `/v2/speakers` (25 giây, tối đa 4 MiB). `PlaybackKeys.close` gỡ bộ lọc phím toàn ứng dụng. SD dùng QProcess và chỉ cập nhật danh sách khi Qt nhận tín hiệu kết thúc.
- [x] Tách thời gian HTTP và vòng sự kiện Qt. Trong [phép đo trước sửa](bin/check15/cap225-before.log) sau 83 bài, Qt còn 16.942 widget. HTTP nội bộ đã trả sau 0,20 giây kể từ khi tạo tiến trình, nhưng bộ hẹn giờ 0 ms cũng phải chờ 10,62 giây. Fast Edit ẩn vẫn nhận sự kiện toàn ứng dụng trong lúc Qt dọn các widget chờ xóa. [Chỉ bỏ bộ lọc khi ẩn](bin/check15/cap225-filter.log) đã giảm thời gian trong vòng chờ từ 10,65 xuống 0,77 giây.
- [x] SD gắn bộ lọc khi hiện và gỡ khi ẩn, hủy lịch cập nhật tiến độ, chuyển việc và vẽ Auto khi đối tượng Qt bị hủy. Kiểm thử dọn đúng cửa sổ Fast Edit, Auto và Thiết lập chung sau từng bài. Đã kiểm tra phím Space qua hai lần hiện lại, [24 bài Auto rồi tải danh mục 10 lần](bin/check15/cap225-auto-repeat.log) đạt 34/34. Giữ nguyên hạn 12 giây và các kiểm tra chọn, lưu giọng `demo`.
- [x] [Build Release](bin/check15/cap225-final-build.log) xác minh 167 mô-đun. SHA-256 EXE `70DA08AE5CF72A1EF0F7A9784DD90FCC172F99106251F0535D19439CA813568B`. [420/420 bài](bin/check15/cap225-final.log) trong 110,619 giây, cùng tên và thứ tự với lượt 419/420, không tách nhóm, không bỏ qua. Windows Qt trong một tiến trình kiểm thử Python nạp mã đóng gói từ EXE qua `release_modules`. [Đo lại riêng trên bản này](bin/check15/cap225-after.log) còn 523 widget sau nhóm 83 bài, vòng chờ 0,214 giây, tổng từ lúc gọi tải đến lúc nhận kết quả 0,224 giây. Bài này dùng HTTP cục bộ, không đo tốc độ máy chủ CapCut công cộng.

<a id="deep225"></a>
### Kiểm tra lại 15 mục trên bản 225 · 01/01/2027

**Đăng nhập thật để sau theo yêu cầu.** Phạm vi gồm FE03, AI01, AI02 và 224-05, cả phiên hết hạn và xoay nhiều tài khoản. TV03 và AU03 không dùng tài khoản thật. Các mục dưới đây giữ 🧪 nếu còn thiếu đối chứng, kể cả khi bộ kiểm thử tự động đã qua.

Đã mở Rinachi 1.0.0.225 trên Windows, xem Nhịp review, Thể loại ngữ cảnh, danh sách Chuyển cảnh và chạy đúng một lượt xuất FXsolo11. Đối chiếu mã 225 ở `Desktop\dichnguoc\studio_225`. Chỉ bộ thử nạp các hàm gốc. SD Studio vận hành độc lập.

| Mục | Đã đo hoặc đã sửa | Giới hạn |
|---|---|---|
| FE11 | Chạy trực tiếp `film_review.audio_continuity._smooth_join` của 225 và `review_joins` của Release trên cùng 11 WAV. [Mốc tính theo mẫu, độ dài và SHA-256 của PCM trùng 11/11](bin/check15/final-deep225.py.log), kể cả phần 2, 6, 11. | Đã loại trừ phép nối trên bộ WAV này. Chưa có WAV từng phần trước ghép của lượt gốc để quy toàn bộ 48,041 giây cho Gemini. |
| FE02 | [OCR thật 47 dòng](bin/check15/final-locked225.py.log). Giữ 32 mốc và một câu khóa, câu 62 giây nhận đúng chữ 金佛 ở nhánh tự nhận dạng. [SRT nhập](bin/check15/final-verify-ocr.py.log) chỉ sửa tên. | Không tự thay nội dung khác của SRT. Họ thứ hai gần giây 9 vẫn thiếu bằng chứng. |
| FE03 | Kiểm tra giữ phần đã xong và dừng khi gặp xác minh. | Hoãn đăng nhập lại. |
| EV01 | [Chạy hàm gốc 225](bin/check15/deep225-ref.log) và [hàm đã đóng gói](bin/check15/final-deep225.py.log). So 40 chuyển cảnh ở 101 vị trí cho mỗi kiểu nội suy và từng mép, 35 hiệu ứng hình, 18 hiệu ứng âm thanh. Cả 304 kết quả kể cả 11 WAV trùng nhau. [Xuất và giải mã 11 FXsolo](bin/check15/final-verify-solo.py.log). | Kết quả hàm khớp vẫn cần MP4 gốc riêng để so điểm ảnh. |
| EV02, EV11 | [Rinachi 225 dừng ở alphamerge](bin/check15/rinachi225-11.log) với 112×62 và 320×180 sau khi thử QSV rồi libx264. [Bản sao Overlay11 trên SD](bin/check15/deep225-layers.log) có 11 lớp, 9 đối tượng, 3 chuyển cảnh, 68 khung H.264 và AAC. [Lưu rồi mở lại](bin/check15/final-verify-round.py.log) khớp từng mẫu âm và từng điểm ảnh khi giữ encoder. | Lỗi bản gốc để sau. Không có FXsolo11-2.mp4 để so trực tiếp. Credit hiển thị 499.900 trước và ngay sau lượt lỗi. |
| FE09 | Sửa thứ tự thể loại và lựa chọn duy nhất Theo hồ sơ ngữ cảnh. Bỏ ảnh hưởng của tone cũ đến lời dẫn, nhận cả hai ID đọc cảnh, giữ ghi chú riêng. Đồng bộ giới hạn tốc độ Review 50–150% khi nhận từ thiết lập hoặc MCP. [11 cấu hình lời nhắc](bin/check15/deep225-profiles.log) dùng phản hồi giả lập. | Chưa duyệt nội dung phim dài từng thể loại. |
| EV09 | [Dừng đột ngột tiến trình sau đoạn 1 khi còn khóa](bin/check15/final-crash225.py.log), khởi động tiến trình mới, chỉ xuất lại đoạn 2 và 3 rồi giải mã đủ 30 khung. [Thử riêng lỗi ghi đoạn 2](bin/check15/final-recovery225.py.log). | Chưa thử mất điện thật hay GPU khác. |
| TV03 | Đối chiếu `manju_engine.verify_episode` và kiểm thử báo thiếu thời lượng với sai số 2% kẹp ở 0,8–3 giây. | Dữ liệu tải mô phỏng, vẫn cần link Mạn kịch thật hợp lệ. |
| AI01, AI02 | Giữ [kết quả khách](#web225-guest). Chạy lại bài thử đổi nguồn, xác minh và gửi chữ sau khi ảnh bị từ chối. | Hoãn đăng nhập và nhiều tài khoản thật. |
| AI03 | [HTTP cục bộ trên Release](bin/check15/final-api15.py.log), nhận gzip và ghép SSE thành Đã nhận, giữ model và stop. | Chờ khóa nhà cung cấp. |
| AU03 | [Auto Qt xử lý 2/2 video](bin/check15/final-auto225-multi.py.log) và báo 100%. | Chạy thử, không đăng bài. |
| AU04 | [1.176 tình huống lịch](bin/check15/final-sched225.py.log) khớp trực tiếp với `automation.v2.scheduling.due/mark` bản 225. Chạy EXE với [PATH chỉ có Windows](bin/check15/deep225-portable.log) và [PATH thường](bin/check15/deep225-normal.log) trên phim 125,016 giây. Cùng 38 dòng và trùng nội dung. | [Đã tái hiện chênh 38 và 41 dòng giữa GPU và CPU](#sel225). Chưa có máy Windows thứ hai. |
| HT05 | Theo `disk_space.request_space`, ghép các yêu cầu thiếu dung lượng đồng thời trong cùng tác vụ Qt. Tác vụ khác hoặc lỗi phát sinh sau khi trả lời có hộp riêng. Thử tiếp tục, dừng và yêu cầu lại. | Chưa làm đầy ổ đĩa vật lý. |

[Build Release](bin/check15/deep225-build.log) kiểm tra 167 mô-đun Qt. SHA-256 EXE `62D8A4DC602A9BEFF7464F488791E4CAC2F47AAC9EC63E8611C1C853D6FDB061`. [Chạy chung 419/420 đạt](bin/check15/deep225-final.log). Bài `test_custom_catalog` còn ở trạng thái tải danh mục CapCut thử trên localhost khi kiểm tra sau vòng chờ tối đa 12 giây. [Chạy tách nhóm 70/70 đạt](bin/check15/deep225-ui.log) và [lặp riêng 6/6 đạt](bin/check15/deep225-repeat.log) với cùng EXE và cùng giới hạn chờ. [Đã tìm ra nguyên nhân và kiểm tra lại đủ 420 bài trên bản mới](#cap225). Các bài kiểm thử Python nạp mô-đun từ EXE qua `release_modules`, hai lượt Auto chạy trực tiếp EXE. Thử tự động dùng Windows Qt do plugin offscreen cho sai kích thước trên ba bài Auto.

<a id="web225-guest"></a>
### AI02 · Gemini Web và ChatGPT Web khách · 01/01/2027

Đã kiểm tra hai nguồn hiển thị phiên khách trong Thiết lập chung của Rinachi 1.0.0.225. AI MCP đang tắt. Các phép thử mạng bên gốc chạy trực tiếp bằng các mô-đun Web 225 trong `Desktop\dichnguoc` với Qt và Chromium của bản cài, ngoài cửa sổ trò chuyện. Bên SD chạy `SD Studio.exe --ai-inference` trên hồ sơ tạm, mỗi lượt chỉ dùng một nguồn. Dùng ảnh màu xanh lá tự tạo và câu hỏi 17+25.

| Phép thử | [Mô-đun Rinachi 225](bin/check15/r225-pair.log) | SD Studio Release |
| --- | --- | --- |
| ChatGPT khách | Trả 42 sau 7,7 giây, không hiện xác minh | [Trả 42 sau 14,9 giây](bin/check15/web225-final-chat.log), không hiện xác minh trong lượt này |
| Gemini khách gửi ảnh | Hết thời gian sau 26,8 giây trước khi mở bộ chọn tệp | [Báo cần đăng nhập sau 10,9 giây](bin/check15/web225-final-gem.log). Menu Files bị khóa trong [giao diện Web](bin/check15/menu-sd.log) |
| Gemini khách hỏi bằng chữ | Trả 42 sau 10,5 giây | Trả 42 sau 10,2 giây. [Thử thêm cùng tiến trình](bin/check15/web225-same-worker.log) vẫn nhận chữ ngay sau khi ảnh bị từ chối |

- Đối chiếu `chatgpt_chromium`, `web_translation_browser`, `web_translation_dom`, `web_attachments` và `online_profiles`. SD dùng Chrome/Edge sẵn có với cửa sổ thu nhỏ và hồ sơ riêng, nhận diện các ô nhập, nút gửi/dừng và phản hồi mới. Vẫn dừng nếu dịch vụ yêu cầu xác minh.
- Gemini nhận diện menu tải ảnh mới. Khi dịch vụ yêu cầu đăng nhập, SD báo rõ và không đưa phiên vào thời gian chờ cho văn bản. Chưa có bằng chứng bản gốc gửi được ảnh ở chế độ khách.
- [Build](bin/check15/web225-build.log) kiểm tra 167 mô-đun Qt. EXE SHA-256 `A1F026530A459D097ECC1C010C8C4FA8FF76D1A44A2FD46A23C79B2383E72EAE`. [65/65 kiểm thử Release đạt](bin/check15/web225-release.log) và [9 tình huống menu kèm kiểm tra bản nháp](bin/check15/gemini-ui225.log).
- 🧪 Còn thử gửi ảnh và khôi phục phiên bằng tài khoản đăng nhập thật. Việc xác minh có thể thay đổi theo phiên.

<a id="auto225-final"></a>
### Auto 225 · đối chiếu lần cuối trên Windows · 01/01/2027

Đối chiếu trực tiếp 5 tab Auto, sơ đồ, khối đăng và hộp kết nối trên Rinachi 225. Dùng Python 3.12 đọc luồng lệnh trong `Desktop\dichnguoc\studio_225\features\automation` qua [bản liệt kê bytecode](bin/check15/r225/ref). SD Studio chạy độc lập. Hộp tiến độ và các nhánh cần tài khoản được đối chiếu qua mã, không chạy đăng bài trên Rinachi.

| Phạm vi | Điểm đối chiếu | Kiểm tra trên SD Studio |
|---|---|---|
| ✅ Quy trình | `redesign`, `v2.ui.Controller.duplicate`, `active_view`, `v2.validation.preflight` | Menu Thao tác có 6 lệnh. Nhân bản các khối được chọn, giữ liên kết nội bộ và dịch 70 px theo mỗi trục. Kiểm tra mốc 512 MiB và 5 GiB. Kiểm cấu trúc 30 mẫu, không thực thi toàn bộ dịch vụ của từng mẫu. [Sơ đồ](bin/check15/Auto225-inspector-facebook.png) |
| ✅ Soạn bài và Hashtag | `compose_ui`, `content_presets`, `page._social_publish_config`, `Controller.hydrate` | Sửa bố cục ba cột, kéo thả video, ảnh bìa, mẫu gốc, đếm hashtag, chọn bài mặc định hoặc tự nhập. Kiểm tra đổi kênh, xóa kênh, gắn lại bài, ngăn chọn nhầm kênh. [Soạn bài](bin/check15/Auto225-6.png) · [Hashtag](bin/check15/Auto225-7.png) |
| ✅ Lịch và lịch sử | `schedule_ui`, `v2.scheduling`, `Controller.tick/finished/resume_selected` | Thẻ lịch, thống kê, trạng thái rỗng, kiểm lịch đến hạn khi bận. Tiếp tục nạp lại sơ đồ và chờ Bật Auto, không tự chạy ngay khi bấm trong Lịch sử. Thử đọc lại kết quả đã có và xóa bản ghi thử mà vẫn giữ video. [Lịch](bin/check15/Auto225-2.png) · [Lịch sử](bin/check15/Auto225-history.png) |
| ✅ Tiến độ | `run_modal.AutoRunModal.sync_view`, `redesign.run_percent`, `Controller.item_event` | Hiển thị riêng tiến độ tệp và bước, nhật ký, thu nhỏ, mở lại, trạng thái sau khi kết thúc. Hai video thật qua Chuyển mã và Đăng Facebook thử, 2/2 tệp, chỉ ghi thông báo thử một lần mỗi tệp. [Tiến độ](bin/check15/Auto225-multi.png) · [Nhật ký](bin/check15/Auto225-multi-log.png) · [Kết quả](bin/check15/auto-multi-final.log) |
| 🧪 AU03 | `connections_ui.PlatformConnectionsDialog.refresh`, `connections.resolve_node_connection`, `page._add_coming_soon_card`, `social_publish` | Facebook Page v27.0 chạy thử cục bộ. TikTok và YouTube hiện Đang phát triển theo 225. Giữ dữ liệu cũ và bộ xử lý cũ. Chưa xác minh bằng tài khoản thật hoặc đăng công khai. [Kết nối](bin/check15/Auto225-connections.png) · [Thêm Page](bin/check15/Auto225-new-channel.png) · [TikTok](bin/check15/Auto225-tiktok.png) |
| 🧪 AU04 | Môi trường chạy | Chưa thử trên máy Windows thứ hai. Kiểm tra giao diện 1730×943, 1090×615 và 875×600. Ở cửa sổ nhỏ, tên dài trong ô chọn có thể bị rút gọn. Chưa xác nhận mọi icon và khoảng cách trùng từng điểm ảnh. |

[Bản Release](bin/Release/SD%20Studio.exe) SHA-256 `2B65CBE8317FD9F27F3DFBF55466C30E0389ABE750B1023B3061FC92A6F0954C` · [Build 167 mô-đun](bin/check15/auto-final-build.log) · [47 bài kiểm thử](bin/check15/auto-final-suite.log) · [Qt và Facebook chạy thử](bin/check15/auto-final-ui.log). Kiểm thử Qt nạp mã trong PYZ của EXE. Worker rời `editor/auto_worker.py` đã được sửa để gộp nhật ký xuất bản trùng và chạy lại các bài kiểm thử cùng lượt 2 tệp. Chạy trực tiếp `SD Studio.exe --auto` trên MP4 125 giây cho [MP4 H.264/AAC 480×200, 125,016 giây](bin/check15/auto225-output/sample-auto.mp4), [41 dòng nhận dạng](bin/check15/auto225-output/sample-auto.txt), [giải mã toàn bộ không lỗi](bin/check15/auto-final-exe.log). Giữ AU03 và AU04 ở 🧪.

<a id="check225"></a>
### Rinachi 225 và 15 mục cần đối chứng · 01/01/2027

Đã xem trực tiếp Auto trên Rinachi 225, gồm thanh điều hướng, Soạn bài, Hashtag, Lịch chạy, Lịch sử và Kết nối nền tảng. Không tiếp tục chụp cửa sổ sau khi người dùng hỏi về viền vàng. Các hộp con chủ yếu đối chiếu qua mã và kiểm tra điều khiển Qt. Chưa có kết luận khớp từng điểm ảnh. Đọc bytecode Python 3.12 trong `Desktop\dichnguoc\studio_225`, [24 mô-đun mới hoặc thay đổi](bin/check15/r225/ref). Trong [32 mô-đun của nhóm kiểm tra trước](bin/check15/refs225.log), 28 giữ nguyên phần mã, 4 đổi ở giao diện API, bố cục Auto, đăng mạng xã hội và YouTube. SD Studio vẫn chạy độc lập.

**Bản Release trước lượt rà soát lại** · SHA-256 `09EDC96CC23AF5B632A3BB9AEF427ADB301FF18446642839BBB1643B4E6973EC`. [Build kiểm tra 167 mô-đun](bin/check15/build225.log). [340 bài qua](bin/check15/suite225.log) gồm kiểm tra mã lấy từ EXE, worker và một số lệnh trên EXE. Sau đó phát hiện thiếu youtube.svg trong hộp Kết nối. Bổ sung tệp rời vào nguồn và cả hai thư mục icon Release, [chạy lại 8 bài có kiểm tra 3 tab](bin/check15/icons-final.log). Không cộng trùng số bài. Đã dọn video đối chiếu FX221H sau khi ghi CSV.

| Nhóm 225 | Đã thực hiện | Chưa xác nhận |
|---|---|---|
| Auto · giao diện và dữ liệu | 5 tab, 30 mẫu, nút kết nối, quản lý bộ hashtag, bài soạn và xem trước, chọn bìa, gắn bài vào các khối Facebook, lịch dạng thẻ, xóa bản ghi lịch sử, nhật ký và chạy lại, giữ khối đã chọn. Giữ dữ liệu hàng đợi cũ. [Kiểm tra 3 cỡ cửa sổ và chạy thử video](bin/check15/post-final.log). | Chưa so từng icon và hộp con ở mọi tỷ lệ DPI. Chưa so trực tiếp hành vi khi đổi kênh đang dùng trên Rinachi. |
| Auto · đăng video | Đối chiếu connections, compose_ui, content_presets, v2.validation, v2.ui, social_publish, youtube. Thông tin xác thực qua kho Windows. Kiểm tra tách khỏi lưu. Mặc định Graph v27.0, YouTube và TikTok có nhãn đang phát triển. Chạy thử Facebook đạt 100%, không đăng bài. | AU03 và AU04 vẫn cần điều kiện thử bên dưới. |
| API tương thích OpenAI | Đối chiếu providers, http_client, inference, llm_translation, translation_api_dialog. Kiểm tra URL gốc, /v1, /models, chuyển hướng cùng nguồn, chặn khác nguồn, giải nén có giới hạn, HTML, SSE, ghép lời gọi công cụ, bỏ response_format khi 400/422. Máy chủ thử cục bộ trả 422 rồi gzip/SSE thành công. | Chưa dùng khóa thật. SD giữ tên ứng dụng riêng trong User-Agent. |
| DramaBox | Cache URL bìa và mã phim 404 trong 30 phút, giới hạn 512 mục, bổ sung bìa thiếu với tối đa 8 tác vụ. Phân biệt chặn vùng, VIP và đã mở mà thiếu luồng. [EXE thử danh mục, yêu thích, hàng đợi](bin/check15/drama225.log) với 74 tập, 64 tập VIP. Ca thử có cờ chặn Việt Nam nên kiểm tra đúng thông báo vùng thay cho dự đoán VIP cũ. | Không tải nội dung bị chặn. Nhánh 404 và hết hạn kiểm bằng dữ liệu thử. |

<a id="audit15-225"></a>
### Rà lại 15 mục trên Release 225 · 01/01/2027

[SD Studio.exe](bin/Release/SD%20Studio.exe) · SHA-256 `E0F51ABA812D2E1B8FC01CBEC90477A6A3C4EF6F6F9AF0608E51FECA91F83C4C`. [Build xác minh 167 mô-đun Qt](bin/check15/left15-build.log), [347/347 bài kiểm tra đạt](bin/check15/left15-suite.log). Bộ kiểm tra sử dụng các module từ EXE khi có và worker Python của ứng dụng. Chạy riêng EXE cho Auto và gọi API nội bộ. Không tính các lượt thử Gemini thủ công vào 347 bài. Đã dọn MP4 thử FX221H và bản Auto trùng SHA-256 sau khi đo.

**15 mục 🧪** vẫn tính trong bảng 63 mục. Mỗi dòng ghi rõ bằng chứng đã có và lý do chưa đóng. Giữ các số liệu cũ ở các mục lịch sử để tra cứu.

**Lượt kiểm tra lại 01/01/2027 · Rinachi 225** — đọc bytecode trong [thư mục đối chiếu](bin/check15/r225/ref), xem trực tiếp Fast Edit, Edit Video, thư viện chuyển cảnh, tab Mạn kịch của Hongguo, Lịch chạy và thẻ Cấu hình AI. Đã kiểm tra biểu tượng Mạn kịch trên Qt. Không xác nhận khớp từng điểm ảnh hoặc mọi hộp thoại con. Giao diện Hongguo có tab Mạn kịch riêng, khác đường dẫn chia sẻ hainanyuyue.com cần kiểm ở TV03.

**Phân biệt nguyên nhân** — `film_review.web_reply` bên gốc và `review_package.web_prompt` bên SD thêm mã theo dõi mới cho mỗi yêu cầu. Hai lượt đầu có nội dung giống nhau nhưng khác mã. Phép thử [gửi lại nguyên prompt, kể cả mã theo dõi](bin/check15/left15-repeat.log) cho ba câu trả lời khác nhau, 30/34/34 từ. Có câu tự thêm chi tiết người cháu đi dưới mưa. Bài này dùng đoạn thoại ngắn tự soạn, không phải chạy lại cả phim. Dữ liệu phim [hai bản Rinachi 224 và SD](bin/check15/words15.log) cho tổng thời lượng các phần lần lượt 1.027,800 / 1.036,913 / 1.084,954 giây. Hai lượt gốc khác văn bản 11/11 phần. SD so với lượt gốc thứ hai chênh +23,996 / +19,200 / +36,088 giây ở phần 2/6/11, các phần khác bù lại nên tổng +48,041 giây. Cột word_component chỉ ước tính theo tốc độ đọc trung bình từng phần. Không thể quy hết cho Gemini khi thiếu WAV tách rời trước ghép của bản gốc.

| STT | Mục | Đã kiểm tra mã và chạy thử | Điều kiện còn thiếu |
|---:|---|---|---|
| 1 | FE11 | Đối chiếu `film_review.audio_continuity` với `review_joins`. Khung 10 ms, khoảng nghỉ 85–380 ms, đệm 180 ms và giữ đuôi 75 ms. [11/11 tệp SD đúng mốc và PCM](bin/check15/left15-clock.log) khi áp công thức gốc trên cùng WAV. | Chưa có WAV từng phần của Rinachi trước ghép để đo trực tiếp. |
| 2 | FE02 | `fast_edit.pipeline.source_cues` tách nhập SRT và tự nhận dạng. Sửa `fast_worker` và `fast_ocr.reconcile` khi có câu được bảo vệ. [47 dòng OCR, giữ 32 mốc, 1 câu khóa và sửa đúng câu 60/62 giây](bin/check15/left15-locked.log). [SRT nhập chỉ sửa tên](bin/check15/left15-ocr.log), giữ nguyên câu ngoài tên ở giây 62 theo phạm vi tùy chọn. | Ký tự họ thứ hai ở 9,25 giây có điểm OCR thấp, chưa đủ tin cậy để sửa tự động. SRT nguồn lệch với [khung 62 giây](bin/check15/sec62.png) trước bước Gemini. |
| 3 | FE03 | `fast_edit.pipeline.retry_ai`, `online_profiles`, kiểm tra tiếp tục đúng đoạn, giữ kết quả thành công và dừng khi cần xác minh. | Cần đăng nhập lại trên hồ sơ thật. |
| 4 | EV01 | Đối chiếu `effects_engine.evaluate_transition/evaluate_object_effect`. [5 công thức × 101 vị trí](bin/check15/left15-new.log) và [xuất, giải mã 11 FXsolo](bin/check15/left15-solo.log). | Thiếu MP4 gốc 225 riêng cho Spin, Camera Roll, Snap Zoom, Spin Zoom và Blur In. |
| 5 | EV02 | Đọc `layer_exporter` và nhánh alphamerge. [Xuất mới, so 2.586 khung FX221H](bin/check15/left15-FX.log) với MP4 221, MAE trung bình 0,958/255, lớn nhất 3,579/255. | Chưa có đối chứng nhiều lớp mới từ 225. Lỗi alphamerge là ghi nhận cũ ở gốc. |
| 6 | FE09 | Đọc `film_review.profiles/settings/web_reply`. [11 cấu hình prompt](bin/check15/left15-profile.log) và Gemini khách thật trên 4 thể loại với tình huống tự soạn. [Bộ kiểm tra tiếng Việt](bin/check15/left15-guard.log) từ chối phản hồi không dấu của thể loại hình sự. | Chưa duyệt toàn phim cho từng thể loại. Không suy ra bản đọc đúng nghĩa chỉ vì qua kiểm tra ngôn ngữ. |
| 7 | EV09 | `ExportWatchdog.observe` và `export_recovery`. [FFmpeg bị treo và xuất lại](bin/check15/left15-new.log). [Chặn ghi đoạn 2, khởi chạy tiến trình khác, giữ đoạn 1, chỉ xuất đoạn 2–3, giải mã 30 khung](bin/check15/left15-recovery.log). | Chưa thử mất điện, ổ đầy vật lý và GPU khác. |
| 8 | EV11 | [11 lớp, 9 clip, 3 chuyển cảnh](bin/check15/left15-new.log). [Xuất trước và sau lưu](bin/check15/left15-round.log) khớp hình và âm thanh khi giữ cùng x264 hoặc QSV. Đổi encoder cho MAE hình 1,206/255. | Thiếu dự án nhiều lớp khác kèm MP4 từ gốc 225. |
| 9 | TV03 | `manju_engine.verify_episode` và `video_sources` cùng ngưỡng 2% kẹp trong 0,8–3 giây. [Nút Qt 107 px có icon, hàng tuần tự, dừng, lỗi một phần và HTTPS](bin/check15/left15-manju.log). Phản hồi tải mô phỏng. | Chưa có liên kết chia sẻ thật hợp lệ và phiên đủ quyền. |
| 10 | AI01 | `WebHealth.failed` và `online_profiles`. Kiểm tra chờ 90/180/300 giây, đổi nguồn khi bị tạm ngưng, cô lập lỗi, phiên khách sau cùng bằng mô phỏng. | Chưa xoay nhiều tài khoản đăng nhập thật. |
| 11 | AI02 | [Đo lại phiên khách 225](#web225-guest). ChatGPT và Gemini đều trả 42. Gemini khách không gửi được ảnh ở cả hai bên. | Cần phiên đăng nhập để thử đủ đính kèm và phục hồi phiên. |
| 12 | AI03 | `ai_mcp.http_client._parse_sse_chat` nhận khoảng trắng, trả model, index và lý do kết thúc. Đã sửa `ai_api.py`, [máy chủ cục bộ trả gzip + SSE có thụt dòng](bin/check15/left15-api.log), ghép đúng hai mảnh và giữ model, index, stop. Bộ kiểm tra cũng thử chuyển hướng. | Chưa gửi yêu cầu bằng khóa thương mại thật. |
| 13 | AU03 | Đọc `automation.social_publish.upload_facebook_reels` và cấu hình kết nối. [Qt xử lý hai video thật ở chế độ chạy thử](bin/check15/left15-auto.log), thử các bước đăng qua mô phỏng. | Chưa đăng công khai hay dùng OAuth thật. |
| 14 | AU04 | Đối chiếu `v2.scheduling.due/mark`. [Chạy trực tiếp EXE với PATH chỉ có Windows và System32](bin/check15/left15-exe.log), 125,016 giây, H.264/AAC, 41 dòng nhận dạng, giải mã đủ. | Vẫn dùng tài nguyên SD trên máy này, chưa thử trên Windows thứ hai. |
| 15 | HT05 | `disk_space.is_full/check/show_prompt`, `system_limits` và bài thử Qt cho cảnh báo 64 MiB, hủy, tiếp tục và thử lại video gián đoạn. Có lỗi ghi thật ở EV09. | Lỗi từ chối ghi khác lỗi hết dung lượng. Chỉ mô phỏng ổ đầy. |

<a id="check17"></a>
### Kiểm tra lại 17 mục với Rinachi 224 · 01/01/2027

Đã mở Rinachi 224 và xem Fast Edit, Edit Video, Tải video, cấu hình Web/API, Auto và Hỗ trợ. Đã đọc luồng xử lý và các nhánh điều kiện từ mã 224 trong `Desktop\dichnguoc`. [Danh sách mã đối chiếu cục bộ](bin/check17/ref) gồm 31 tệp phân tích. Các số đo từ video Rinachi cũ được ghi rõ phiên bản. Không xuất thêm lượt tính phí trên Rinachi.

| Thứ tự | Mục | Kết quả kiểm tra và thay đổi | Phần chưa xác nhận |
|---:|---|---|---|
| 1 | FE11 🧪 | Đối chiếu `film_review.audio_continuity`, `pacing`, `renderer.write_part`. Áp công thức nối giọng vào 11 WAV gốc của SD. Dùng mốc mili giây thì khớp từng mẫu. Dùng mốc chưa làm tròn thì điểm cuối chỉ lệch 3 mẫu ở 24 kHz, tức 0,125 ms. Hai đầu ra 224 có 918,57 và 931,21 giây có tiếng, SD có 990,85 giây theo cùng ngưỡng đo. [Số liệu từng phần](bin/check17/join.json) | Chưa có WAV rời trước ghép của Rinachi để tách ảnh hưởng của văn bản và TTS. Không thể quy toàn bộ chênh lệch cho Gemini. |
| 2 | FE02 🧪 | Đối chiếu `fast_edit.pipeline.source_cues`, đọc 47 dòng RapidOCR. Khi bật đối chiếu tên SRT, yêu cầu tên đầy đủ xuất hiện ở các dòng độc lập, khớp âm họ, có bằng chứng gia đình và xưng hô cùng mốc. Đã sửa ở 8,720, 24,940 và 32,120 giây. Không đổi 32 khoảng SRT, không gắn bảng sửa tay. Tăng phiên bản bộ nhớ đệm OCR. | Ở giây 62, phụ đề hình là 去主殿拿到金佛 nhưng SRT là 去煮电脑的惊妇. Chế độ đối chiếu tên giữ nguyên câu ngoài phạm vi. Còn sai nghĩa đoạn lấy tượng Phật và cần duyệt tên gia tộc thứ hai. |
| 3 | FE03 🧪 | Đối chiếu `fast_edit.pipeline` và `page`. Sửa trường hợp thông báo gián đoạn ghi cả hai dịch vụ, đăng nhập lại một dịch vụ phù hợp được tiếp tục đúng một lần. Thử đăng nhập bằng tín hiệu mô phỏng. Khi chạy Lồng tiếng thật, SD thử lại sau 10 và 20 giây rồi tạo giọng thành công. | Chưa đăng nhập lại tài khoản thật. |
| 4 | EV01 🧪 | Đọc `effects_engine.evaluate_transition/evaluate_object_effect`. Kiểm tra 101 vị trí mỗi hiệu ứng Spin, Camera Roll, Snap Zoom, Spin Zoom, Blur In. Xuất và giải mã đủ [11 dự án FXsolo](bin/check17/solo.log) trên SD. | Chưa có đủ MP4 riêng từng hiệu ứng của Rinachi 224. |
| 5 | EV02 🧪 | Đối chiếu `layer_exporter`, `effects_engine`. Xuất lại FX221H bằng SD và đo 2.586 khung so với MP4 gốc **221**. MAE trung bình 0,958/255, lớn nhất 3,579/255. [Dữ liệu từng khung](bin/check17/fx/FX221H.csv) | Cần video đối chứng 11 lớp của 224. Lỗi alphamerge ở gốc đã ghi riêng. |
| 6 | FE09 🧪 | Đọc `film_review.profiles/settings/dialog/renderer`. Thử lại hồ sơ phim thoại tiếng Trung, Gemini Web và CapCut. Đã đọc lời dịch và lời dẫn, thấy diễn giải sai do đầu vào ở FE02. | Chưa duyệt các thể loại còn lại, không suy rộng từ một phim. |
| 7 | FE10 ✅ | Cùng đoạn phim 125 giây, SRT 32 câu, Gemini Web, CapCut BV074_streaming, tốc độ 100%, âm gốc 30%, giọng 100%, 30 fps. Tạo giọng mới cho cả ba chế độ. Xem bảng dưới. | Phạm vi lần này là đoạn từ giây 54 đến 179, không tính tốc độ STT và không phải lượt xử lý lại toàn bộ 18 phút 50 giây. |
| 8 | EV09 🧪 | Đọc `export_watchdog.ExportWatchdog.observe`, `export_recovery`, `export_audio_disk` và `export_visual_disk`. Theo dõi CPU và I/O giữa hai mẫu liên tiếp, bỏ qua ghi log li ti, cập nhật lại mốc khi tệp bị thu nhỏ. Kiểm tra ba ngưỡng 120/180/360 giây. Thử FFmpeg đi kèm bị chặn đầu vào với ngưỡng thử 1,1 giây, dừng và xuất lại đủ 10 khung. | Chưa thử mất điện, ổ đầy thực, GPU khác, Turbo. Khi chạy script ngoài app bằng FFmpeg qua Chocolatey, tiến trình con có thể còn chạy. EXE dùng FFmpeg đi kèm. |
| 9 | EV10 ✅ | Mở bản sao Overlay11-224.rnc trên 224, tên nội bộ FXsolo11. Thử khóa, ẩn, tắt âm, di chuyển lớp trên cùng xuống rồi đưa lên. Đã trả trạng thái cũ. Rinachi tự lưu bản sao thành RNCX. Đọc `editor_v2`, `editor_shell`, `layer_timeline`. Đổi icon, chú thích, tên hỗ trợ truy cập và trạng thái ba nút trong Chi tiết theo hành động sắp thực hiện. SD thử trên lớp 1, 5, 11, kiểm tra hoàn tác, làm lại và thứ tự. [Ảnh bảng Chi tiết](bin/check17/inspector.png) | Phạm vi là thao tác lớp. Chênh lệch hình khi xuất theo EV02. |
| 10 | EV11 🧪 | SD mở lại bản sao 224 qua cấu hình khóa của người dùng, đủ 11 lớp, 9 clip và 3 chuyển cảnh. Với mẫu 11 lớp lưu lại và đọc bằng khóa riêng tạm của SD, trước và sau lưu khớp từng mẫu âm và điểm ảnh khi dùng cùng bộ mã hóa x264 hoặc QSV. [MP4](bin/check17/roundtrip11.mp4) | Chờ dự án phức tạp khác có MP4 gốc hợp lệ. |
| 11 | TV03 🧪 | Đối chiếu `manju_engine.episode_duration/verify_episode`, `manju_page`, `source_session`. Ưu tiên trường duration_ms kể cả khi bằng 0. Thử dữ liệu mẫu, lỗi truy cập, thử lại, phân trang. | Chưa có link chia sẻ Mạn kịch hoạt động và phiên có quyền. Danh mục Mạn kịch trong Hongguo chưa chứng minh tải từ link riêng. |
| 12 | AI01 🧪 | Đọc `online_profiles`, `web_health.WebHealth.failed`, kiểm tra hai danh sách tài khoản và thứ tự phiên khách. Hộp cấu hình 224 cho thấy cả hai nguồn có 0/1 tài khoản đã đăng nhập. | Cần đối chứng xoay nhiều tài khoản thật. |
| 13 | AI02 🧪 | Sửa chờ khi khách hết phiên, lần đầu được phục hồi ngay, lỗi lặp chờ 15 giây. Gemini Web khách chạy thật. [ChatGPT khách](bin/check17/guest.log) yêu cầu xác minh. | Chưa thử đính kèm ảnh và khôi phục phiên sau đăng nhập thật. |
| 14 | AI03 🧪 | Đối chiếu `translation_api_dialog`, thử GET danh mục qua mô-đun đóng gói. OpenRouter trả 489 model, Anthropic và xAI trả 401 khi không có khóa. [Kết quả](bin/check17/cloud.log) | Chưa tạo nội dung qua khóa Claude hoặc Grok. |
| 15 | AU03 🧪 | Đọc `automation.youtube.upload_video` và `social_publish`. Thử máy chủ HTTP cục bộ, truyền video và ảnh bìa, ngắt tải, phục hồi theo Range, nhiều kênh. [Bảng YouTube](bin/check17/youtube.png) rộng 221 px, tối thiểu 219 px trên Windows. | Chưa dùng OAuth thật và chưa đăng công khai. |
| 16 | AU04 🧪 | Đọc `automation.v2.scheduling.due/mark`, `storage`, `engine`. Sửa lịch lặp không có mốc đầu bị đẩy lùi mãi, xử lý mốc có múi giờ và bỏ ngày hỏng riêng lẻ. Đọc lại lịch cũ, giữ trạng thái tắt, không tạo trùng sau khởi động lại, thử bốn dạng lịch khi bỏ Python khỏi PATH. | Cần Windows thứ hai. |
| 17 | HT05 🧪 | Đối chiếu `disk_space.show_prompt`. Chỉnh hộp 540 × 240, thời điểm cập nhật và thông báo lưu tiến độ theo khả năng phục hồi. Thử yêu cầu lớn hơn dung lượng ổ thật rồi thử lại với mức đủ trên Qt. | Không làm đầy ổ và chưa thử lỗi ghi vật lý. |

#### Kết quả Release và đầu ra

- Bản đóng gói cuối `5d744cd71db19166a8f0ffa87707c10fd8c67327bc111bbfa85438b8a425acbb` đã qua kiểm tra 164 mô-đun Qt và 331/331 ca kiểm thử (330,787 giây). [Nhật ký kiểm thử](bin/check17/complete.log) · [Kiểm tra FFmpeg, thao tác nhiều lớp, lịch Auto, dung lượng](bin/check17/evidence.log).
- Bản `b9bd381e` đã chạy lại Gemini Web và tạo giọng mới với bản sửa họ bằng OCR. Bản cuối bổ sung sửa icon Edit Video, đã xuất lại từ các tệp giọng và phụ đề vừa tạo, không gọi AI lần nữa. SRT đầu vào cùng SHA-256 `2223ea400477c74793bc0ee933d392f0d3cee4c23da2b418a71c0db30cc962c9`.
- FFprobe đếm đủ 3.750 khung H.264 mỗi tệp, video 125,000 s và AAC 125,023 s. Đo trên tệp đã giải mã. Khi dùng cùng QSV, hình và tiếng của cả ba MP4 khớp từng luồng với lần tạo giọng mới. Lượt xuất lại Lồng tiếng dùng x264 có SSIM 0,983612 so với QSV, âm lượng tích hợp vẫn −12,5 LUFS. WAV giọng và SRT giống nhau. [Xuất lại](bin/check17/repeat.log) · [Lồng tiếng QSV](bin/check17/retry-same.log) · [So hình và âm](bin/check17/difffinal.log) · [CSV trước và sau sửa họ](bin/check17/family-check.csv).
- Đây là so giữa hai lần chạy SD, không phải ba MP4 mới từ Rinachi 224. Đã dọn 13 MP4 thử trung gian, giữ lại các đầu ra dưới đây và số đo.

| MP4 từ EXE cuối | Câu đầu vào | Câu xuất | Cuối phụ đề (s) | MP4 (s) | LUFS giọng / MP4 | Họa Hứa Niên / Hoắc Tuyết Niên |
|---|---:|---:|---:|---:|---:|---:|
| [Lồng tiếng](bin/check17/retry-same-voiceover/sample%20-%20Fast%20Edit.mp4) | 32 | 38 | 111,788 | 125 | −12,2 / −12,5 | 0 / 2 |
| [Review đầy đủ](bin/check17/reexport-review/sample%20-%20Fast%20Edit.mp4) | 32 | 75 | 125,000 | 125 | −12,0 / −12,0 | 0 / 4 |
| [Review tóm tắt](bin/check17/reexport-review_summary/sample%20-%20Fast%20Edit.mp4) | 32 | 61 | 112,590 | 125 | −12,0 / −12,0 | 0 / 4 |

<a id="ev03-224"></a>
### EV03 · Review không thoại, đối chứng trực tiếp Rinachi 224 · 01/01/2027

**Kết luận** — Trước khi sửa, SD đã đọc đủ 38 cảnh nhưng gom lại thành 11 phần dài theo quy tắc của phim có thoại. Rinachi 224 viết và tạo giọng theo từng cảnh. Bản SD mới giữ 38 phần từ lúc lập kế hoạch đến khi ghép giọng. Lời do Gemini Web viết riêng cho từng lượt nên độ dài từng đoạn vẫn khác nhau.

| Lượt | Phần | Tiếng theo khoảng trắng | Có tín hiệu (s) | Lặng trong WAV (s) | Tiếng cuối trong MP4 | Hết WAV | Âm lượng MP4 (LUFS) |
|---|---:|---:|---:|---:|---:|---:|---:|
| SD trước sửa | 11 | 3.566 | 680,48 | 76,11 | 12:36,45 | 12:36,59 | −12,1 |
| Rinachi 224 | 38 | 5.617 | 1.020,13 | 99,61 | 18:39,60 | 18:39,74 | −11,9 |
| SD sau sửa | 38 | 5.556 | 1.027,55 | 97,70 | 18:45,11 | 18:45,25 | −12,0 |

- Cùng `bin/check20/vision/visual224.mp4`, video không âm thanh dài 1.129,750 s. Hai bên chạy Review đầy đủ, Gemini Web, CapCut `BV074_streaming`, tiếng Việt, tốc độ và mật độ 100%, âm lồng 1,0. Âm gốc đặt 0,3 ở Rinachi và 0 ở SD, nguồn không có luồng tiếng. Một lượt Rinachi đã xuất thành công, trừ 50 credit. Đã lưu lại ba nguồn và ngữ cảnh ban đầu. SD dùng lại mô tả SmolVLM từ 152 ảnh của cùng phim, tạo lời và giọng cho 38 cảnh, tiếp tục từ các phần đã đạt trong lần thử mới. Không ghép giọng từ lần 11 phần.
- Đối chiếu mã trong `Desktop/dichnguoc/studio_224` ở `fast_edit.pipeline.source_cues`, `film_review.visual_scenes.scene_plan/read_scenes`, `renderer.render_film_review/write_part/_length_target`, `pacing.measure_pace` và `audio_continuity._smooth_join`. Mỗi cảnh dài tối đa 30 s, lấy hình ở 5%, 35%, 65%, 95%. Chỉ dùng cảnh kề để nối mạch. Giữ mốc từng clip, chỗ trống và các cảnh mô tả giống nhau. Tăng phiên bản bộ nhớ đệm Review hình ảnh để bỏ kế hoạch cũ. Xếp lượt cho các yêu cầu viết đơn cùng nguồn Web để tránh hết hạn chờ khóa phiên. Lỗi một cảnh vẫn giữ các cảnh đã hoàn tất.
- Tách nguyên nhân bằng cách chạy lại phép ghép 224 độc lập trên các WAV thành phần SD ở 24 kHz. Kiểm khoảng lặng theo khối 10 ms, chỉ nới chỗ nghỉ đủ điều kiện (85 đến dưới 380 ms), giữ đuôi tối đa 75 ms khi làm mượt, dành 180 ms trước giọng tiếp. Kết quả khớp từng mẫu PCM cho 11/11 đoạn cũ và 38/38 đoạn mới của SD. Tổng các đoạn mới trước khi ghép dài 1.089,996 s, sau ghép dài 1.125,252 s. Đo tiếng cuối trên WAV và luồng AAC đã giải mã với cùng ngưỡng đỉnh 200/32768. Chỉ số này đo tín hiệu, không đánh giá nghĩa từng câu.
- SD cũ hết tiếng sớm 363,15 s. SD mới hết tiếng muộn 5,51 s. So với 224, SD mới có thêm 7,42 s tín hiệu và ít hơn 1,91 s lặng. Cảnh 38 bắt đầu muộn hơn 1,508 s và dài thêm 4,006 s (148 tiếng so với 119). Trung vị chênh lệch tuyệt đối độ dài đoạn là 1,13 s, lớn nhất 9,79 s ở cảnh 20. Rinachi chỉ lưu WAV đã ghép và kịch bản hoàn chỉnh. Hai ứng dụng không dùng chung từng câu đầu ra của Gemini hoặc WAV thô, nên chưa thể tách riêng ảnh hưởng của mô tả cảnh, Gemini và TTS. FE11 phim có thoại vẫn theo dòng riêng.
- Release `2ae1b07f2bcaec8d4f29d6c5d7b814987105cc9681a421d6d162762c28a783d4` đã kiểm 164 module Qt. [327 kiểm thử từ gói Release](bin/check20/finaltest38.log) đạt. Đã kiểm 641 câu phụ đề SD, giải mã trọn hai MP4 H.264/AAC, hình dài 1.129,767 s. [Phim SD mới](bin/check20/vision/visual224%20-%20Fast%20Edit.mp4) · [Log xuất](bin/check20/compare-visual/final38.log) · [So từng cảnh](bin/check20/compare-visual/parts.csv) · [Số đo](bin/check20/compare-visual/summary.json) · [Đối chiếu PCM](bin/check20/compare-visual/SD38-replay.json).

<a id="check20"></a>
### Rà 20 mục cần kiểm tra · Rinachi 224 · 01/01/2027

Bản đối chiếu mở trực tiếp là Rinachi Studio 224. Đã kiểm tra màn hình Fast Edit, Chuyển cảnh trong Edit Video, Hongguo, Tải manga nguồn 5, Dịch truyện, Cấu hình AI, Lịch chạy và Hỗ trợ. Phạm vi từng dòng được ghi bên dưới. Không tính việc thấy nút hoặc đọc mã là đã chạy dịch vụ thật.

| STT | Mã | Đã đối chiếu và kiểm thử | Điều kiện còn thiếu |
|---:|---|---|---|
| 1 | FE11 | Đọc `audio_continuity._smooth_join` và `smooth_review_joins`. Tính lại 11 phần từ dữ liệu đối chứng. So với lượt 224 thứ hai, SD có thêm 59,640 s tiếng nói, bớt 11,599 s khoảng lặng, tổng dài hơn 48,041 s. [Đo lại](bin/check20/join.log) | Thiếu WAV rời trước nối của Rinachi. Chưa tách riêng được biến thiên Gemini và TTS. |
| 2 | FE02 | [So cụm từ từng phần](bin/check20/names.csv) trên hai lượt 224 và SD đã lưu. Phàm Thành ở 1 và 10, Họa Hứa Niên ở 1, tượng Phật vàng ở 10 đều có ở cả ba. Tổ Minh chỉ có ở 11 của SD. | Cần duyệt đúng cảnh và bản dịch mới. Không tự thay tên theo tần suất. |
| 3 | FE03 | Đọc `fast_edit.pipeline.retry_ai`, `direct_voiceover`. SD đặt lại số lần thử và đồng hồ 600 giây khi hoàn tất thêm việc. Đọc lại cùng tiến độ không đặt lại. Thử lỗi mô phỏng, chờ theo giây làm tròn lên và lưu phần xong. | Đăng nhập lại thật. |
| 4 | EV01 | Mở Chuyển cảnh trên 224. Đã xuất lại 11 dự án FXsolo và giải mã toàn bộ hình, tiếng bằng FFmpeg. [Kết quả](bin/check20/finalRender.log) | Chưa có bản gốc hợp lệ riêng cho 5 hiệu ứng. |
| 5 | EV02 | Đọc `layer_exporter._transition_reveal_mask_chain`. SD xuất Overlay11 thành H.264 320×180, 68 khung và AAC 2,273 s. | Giữ ghi chú lỗi alphamerge trên 224, chưa có cặp phim mới để so ảnh. |
| 6 | EV03 ✅ | Đọc `visual_scenes.scene_plan`, `_frame_images`, `read_scenes.run`, `local_vision.SceneReader.describe`. Dùng chung cho hai trình biên tập. Chia đều tối đa 30 s, lấy ở 5%, 35%, 65%, 95%, mỗi ảnh tối đa 512×512, ghi thời điểm từng mô tả, giữ kết quả hợp lệ. Đổi phiên bản dữ liệu cảnh, lật hình sẽ đọc lại. | SD dùng CLI cục bộ, 224 dùng máy chủ llama cục bộ. [Nhật ký đọc cảnh](bin/check20/newvision.log) |
| 7 | FE09 | Đọc `film_review.profiles`, kiểm tra hồ sơ hình ảnh, các câu nguồn của phần lân cận, giới hạn lời dẫn và yêu cầu viết lại khi bị từ chối. | Chưa duyệt nội dung thật của mọi thể loại. |
| 8 | FE10 | Kiểm tra chuyển chế độ, tách cấu hình từng tệp, lịch sử, phục hồi và mốc câu trên bộ thử. | Chưa chạy lại ba chế độ đồng nhất SRT, giọng và nguồn trên hai ứng dụng trong lượt này. |
| 9 | EV09 | Kiểm tra mã `export_watchdog.ExportWatchdog.observe`. Ba ngưỡng mặc định 120/180/360 giây. Đã chạy kiểm thử đồng hồ, tín hiệu I/O, lỗi GPU và chuyển sang CPU bằng mô phỏng. | Mất điện, ổ đầy thực, GPU khác, Turbo. |
| 10 | EV10 | SD Qt mở bản sao 11 lớp, thử bật tắt hiển thị, tiếng, khóa trên lớp 1, 5 và 11, hoàn tác, làm lại, đổi thứ tự rồi hoàn tác. [Ảnh SD](bin/check20/edit11.png) | Thao tác tay cùng dự án 11 lớp trên 224. |
| 11 | EV11 | Nhập tệp thật `Overlay11-224.rnc` với 11 lớp, 9 đối tượng và 3 chuyển cảnh. Đã xuất và giải mã hết MP4. | Lỗi xuất của gốc trùng EV02. |
| 12 | TV03 | Xem danh mục Hongguo. Mạn kịch trong bộ lọc không xác nhận được dịch vụ liên kết riêng. Đọc `manju_engine.download_episodes`, kiểm thử bộ phân tích, nhận biết từ chối và thử lại bằng dữ liệu mẫu. | Cần liên kết hoạt động và phiên hợp lệ. |
| 13 | MA04 ✅ | Đọc `manga_download.providers._katana_rows` và `transport.fetch`. Cả hai hiển thị 35 truyện. Sửa 3 lượt tối đa, HTTP 429/5xx và Retry-After 1–30 giây, đọc khối 128 KiB, dừng khi 401/403/404. [EXE với 3 thư mục trống](bin/check20/maRelease.log) tải thành công cả 3 lần chương 11 Bocchiman, mỗi lần đủ 29 trang, giải mã ảnh và kiểm tra ZIP. | Phạm vi xác nhận là nguồn 5 và chương thử. |
| 14 | MA05 ✅ | Đọc `ComicWorkspace.export` và `render_page`. 24 PNG mới do Rinachi 224 xuất từ DESIRES221 được so trực tiếp với ảnh do mô-đun Qt của Release dựng. [24/24 ảnh RGB giống hệt](bin/check20/finalPages.log), 0/21.039.644 điểm ảnh khác. | Phạm vi xác nhận là bộ trang này. |
| 15 | AI01 | Đã thấy Gemini Web → ChatGPT Web → Google Dịch trên 224. Đọc `web_health.available_sources/failed`, kiểm thử loại nguồn vừa bị chặn và chọn khách sau tài khoản. | Nhiều tài khoản đăng nhập thật. |
| 16 | AI02 | [ChatGPT khách](bin/check20/guest.log) yêu cầu xác minh. Đã thử khôi phục, chọn lại tab lỗi và xoay nguồn bằng mô phỏng. | Chưa kiểm chứng phục hồi phiên đăng nhập và gửi ảnh thật. |
| 17 | AI03 | Đối chiếu giao diện nguồn AI. Kiểm thử giao thức, chọn model, lỗi HTTP, hủy và kiểm tra dữ liệu dịch bằng bộ thử. | Chủ dự án để khóa Claude và Grok lại sau. |
| 18 | AU03 | Đọc `youtube.upload_video` và `social_publish.upload_tiktok/upload_facebook_reels`. Thử truyền khối, tải bìa, đổi kênh và phục hồi gián đoạn trên máy chủ thử. | Không xuất bản lên tài khoản người dùng. |
| 19 | AU04 | Đọc `automation.v2.scheduling.due/mark` và `storage.RunJournal`. [Nạp lịch cũ mô phỏng định dạng AutoSchedules.json](bin/check20/host.log), khởi động lại không trùng, giữ tắt, giữ tệp nguồn, PATH không có Python. Thử 4 kiểu lịch. | Chưa chạy trên Windows thứ hai. |
| 20 | HT05 | Xem Hỗ trợ, đọc `storage_space.require_space/SpaceGuard.check`. [Hộp thoại Qt đo ổ thực](bin/check20/host.log) từ chối yêu cầu vượt dung lượng toàn ổ rồi cho tiếp tục với yêu cầu thường. | Chưa tạo lỗi ghi giữa chừng trên ổ đầy thật. |

[Build Release](bin/film224/check20-build.log) · [321/321 bài kiểm thử trên mô-đun đóng gói](bin/check20/verified.log) · [Dự án Qt 11 lớp](bin/check20/guiFinal.log) · [Thử lịch cũ và dung lượng](bin/check20/host.log)

Ở lượt đầu đã kiểm lại 164 mô-đun trong EXE với mã nguồn. SHA-256 `5BC32758823FF5CFA33B400BDFC9E75960063A7264A3D76403DC08A3F73735E0`. Bộ thử dùng thư mục tài nguyên SDStudioRuntime và danh mục giọng cạnh EXE. Khi dùng thiết lập giải mã như cửa sổ chính, bài thử 11 lớp không còn cảnh báo D3D11 của lần chạy Qt offscreen. Đã giải mã 2.318 khung trên 12 MP4 thử rồi xóa các MP4 tạm.

#### Kết quả bản trước khi đối chứng EV03 trực tiếp với Rinachi 224

[Đóng gói](bin/film224/check20-stage.log) · [Triển khai 164 mô-đun](bin/film224/check20-deploy.log) · [322/322 bài kiểm thử](bin/check20/finalSuite.log) · [Xuất 12 dự án](bin/check20/latest-render.log) · [11 lớp](bin/check20/latest-gui.log) · [So lại 24 PNG](bin/check20/latest-compare_pages.log)

SHA-256 của `bin/Release/SD Studio.exe` là `102DD985F4CDECE5C5F724F59EB44E80327AA156B1DD43EC922E765B0EA6DC80`. Bộ kiểm thử Python nạp mô-đun đã đóng gói. Phim dài chạy trực tiếp bằng EXE. Trên bản này 12 dự án vẫn giải mã đủ 2.318 khung, 24 trang vẫn trùng RGB.

- **EV03 ✅** Đã hoàn tất luồng đọc cảnh → viết lời → tạo giọng → xuất phim dài. Nguồn là phần hình phim MangoTV dài 1.129,750 s, bỏ âm thanh, không dùng SRT lời thoại. SmolVLM đọc trên máy, 152 ảnh từ 38 khoảng. Chỉ gửi mô tả chữ cho Gemini Web và lời bình cho CapCut BV074_streaming. Lượt đầu còn nhãn mô tả trong phần 1 và 2. Đối chiếu `film_review.profiles.visual_narration_issues`, bổ sung kiểm tra khi viết, đọc lại kịch bản và dùng lại kết quả. Khi chạy tiếp, phần 1 cần hai lần yêu cầu, phần 2 một lần. Nhật ký chỉ có hai lần tạo lại giọng cho hai phần này. Giữ nguyên 9 phần còn lại.
- [Chạy EXE](bin/check20/filmfinal.log) · [Đối chiếu trước và sau](bin/check20/proof.log) · [Âm lượng](bin/check20/volume-final.log) · [MP4 cuối](<bin/check20/vision/visual224 - Fast Edit (1).mp4>) · [SRT](<bin/check20/vision/visual224-review-8egkkqe6/Fast Edit.srt>). 11 phần, 3.566 từ tách bằng khoảng trắng, 405 câu phụ đề khớp lời. H.264 480×200 30 fps 1.129,767 s, AAC 1.129,773 s. FFmpeg giải mã hết. WAV mono 24 kHz s16 đo −12,0 LUFS, MP4 −12,1 LUFS. Chưa nghe thủ công hết phim.
- **Giới hạn EV03 / FE11 ở lượt cũ** Xem [kết quả EV03 sau sửa](#ev03-224). Giọng và phụ đề kết thúc ở 756,590 s, còn 373,177 s cuối không có giọng vì nguồn đã bỏ âm thanh. `render_film_review` bật nối liền khi mật độ 100%, nghỉ và khoảng cách đều 0. [Mã 224](bin/check20/continuity224.log) kiểm khoảng cách cửa sổ nguồn ≤25 ms rồi `smooth_review_joins` dời mốc tiếp theo theo `_smooth_join`. SD có cùng quy tắc trong `review_joins.arrange`. Chưa có kết quả Rinachi cùng lời để khẳng định thời gian hay chất lượng tương đương. Giữ FE11 mở. Đề xuất sau khi đối chứng là thêm tùy chọn giữ lời theo cảnh khi phần cuối bị trống, chưa đổi mặc định.
- **FE02** [01:26,8](bin/check20/cue86.8.png) và [02:37,6](bin/check20/cue157.6.png) xuất hiện tên 霍雪年 trong hình, SRT đầu ghi nhầm 祸许年. [16:24,2](bin/check20/full984.2.png) có chữ 金佛 nên không coi “tượng Phật vàng” là lỗi tự bịa. [17:58](bin/check20/full1078.png) là danh đề kèm lời hát, SRT nhận nhầm 祖明, chưa đủ căn cứ cho nhân vật “Tổ Minh”. `fast_ocr.imported_names` cần nhiều dòng độc lập, không tự xóa câu trong SRT nhập tay. Để sau kiểm tra tách lời hát dọc khi dùng SRT chưa gắn nhãn. Không thêm bảng sửa riêng cho phim này.

<a id="tv58"></a>
### TV05–TV08 · Tải video · Rinachi 224

Đã mở bản 224 và đối chiếu thanh nguồn, biểu tượng, bộ lọc, thẻ, hộp chọn tập và phân trang. Đọc mã 224 trong `Desktop\dichnguoc\studio_224\features\download` gồm `catalog_paging.CatalogPages.fill`, `expanded/page`, `source_cards`, `huolong.Catalogue.browse_search`, `source_modules/mango/search`, `source_modules/mango/backend.episodes` và vòng đời phiên khách. SD dùng Python Qt và trình duyệt tạm riêng.

| Mã | Đối chiếu và thay đổi | Bằng chứng |
|---|---|---|
| TV05 | Trên Rinachi, `以爱为营` có 36 tập trong hộp chọn. SD từng ghi 64 tập kể cả sau khi mở. Nay thẻ ghi 64 mục, khi mở xong cập nhật thành 36 tập chính. Dữ liệu nguồn có 1 nhãn 番外 và 27 nhãn 彩蛋. Không suy diễn ngoại truyện từ phép trừ. Giữ số xác nhận theo nguồn, ID và phiên bản lồng tiếng trong 5 phút. Ẩn số chưa biết. | [Ảnh sau khi mở](bin/tv58-MangoTV-release.png) · [Đo tại thẻ và hộp chọn](bin/tv58-card2.log). WeTV 432 tập. Hồng Quả trả đủ 1.000, trường hợp 999/1.000 kiểm bằng dữ liệu mô phỏng. |
| TV06 | Hỏa Long `开心锤锤` trên 224 có 13 mục. Hạng 7 và 8 lần lượt 40 và 50 tập. Hồng Quả `反转` hạng 10 là `遮天：第一季`, 1.000 tập. Đối chiếu tiêu đề, vị trí và số tập trên giao diện gốc. SD giữ ID đầu tiên, đọc tiếp cả khi lô ngắn và dừng nếu nguồn lặp ID. | [Các lượt SD có thời điểm, ID và trạng thái cache](bin/tv58-live.log). Bốn lượt mỗi nguồn (lần đầu, cache và hai lần làm mới) giữ thứ tự. Hai trang chủ đề 反转 trả 16 + 5 ID không trùng. ID đo bên SD, giao diện gốc không hiện ID. |
| TV07 | MangoTV phân biệt phản hồi rỗng, sai định dạng, thiếu trình duyệt, mất kết nối và hết thời gian. Dừng bằng tín hiệu cho phiên tạm thu dọn trước, bỏ kết quả cũ. Khi máy đang build, hai lượt tìm mất 9,47 và 6,23 giây. | [Tìm lúc build](bin/tv58-busy.log) · [Hủy khi trình duyệt đang chạy](bin/tv58-cancel2.log) · [Không tìm thấy trình duyệt và giả lập đóng sớm](bin/tv58-guest.log). Hủy thật sau khi trình duyệt mở, dọn xong sau 2,11 giây, không có kết quả đến muộn. Mạng chậm, thiếu và đóng trình duyệt sớm kiểm bằng mô phỏng. |
| TV08 | Ghi nhớ tối đa 10 ngữ cảnh trong phiên, 10 phút, tách nguồn, thể loại, chủ đề, từ khóa và kiểu Anime. Bổ sung phím mũi tên, Home, End, Enter, Page Up/Down. Sửa lỗi về trang trước sau khi đổi nguồn. Khi thiếu chiều ngang, thu gọn nhãn thành biểu tượng có chú thích. | [10 trang Hồng Quả, quay lại 5, 2, 1, 10](bin/tv58-deep2.log) · [Ảnh 1920](bin/tv58-Hongguo-release.png) · [Kích thước thực tế Qt](bin/tv58-sizes.log). 160 ID duy nhất, quay lại không gọi thêm truy vấn danh mục. Kiểm tra 48 tổ hợp cho 8 nguồn phim trên một máy Windows, 1366×768 và 1920×1080 ở 100%, 125%, 150% bằng hệ số Qt. Chưa kiểm máy vật lý thứ hai. |

[Đóng gói](bin/film224/tv58-final-build.log) · [Kiểm thử tự động trên mã đóng gói](bin/tv58-release-tests.log) · [Kiểm thử hồi quy](qt_video/test_tv58.py). Release SHA-256 `19BE446A9AF7ADC3972449301A7ED47B4662CB00CF5116992940E113EDD42B2E`. Đã xác minh 164 mô-đun, đạt 37/37 kiểm thử. Tải thật tập 1 WeTV *Tales of Demon and God* từ hàng đợi, 37.364.269 byte, H.264 864×486, AAC, 475,221 giây. FFmpeg giải mã hết không báo lỗi. Dùng thư mục và hàng đợi thử riêng. Không giữ lại MP4 thử sau khi giải mã.

<a id="three224"></a>
### EV02, EV04 và AI04 · 01/01/2027

[SD Studio.exe](bin/Release/SD%20Studio.exe) · SHA-256 `3A345283EABC90267C991BB4D21BA811C73D5619358F6E1A34B8531FEE82BF13` · [Build và kiểm tra mô-đun](bin/film224/y3-final-build.log) · [136/136 bài kiểm thử](bin/film224/y3-final-tests.log). Đối chiếu tĩnh các hàm trong `Desktop\dichnguoc\studio_224`. Các phép thử Qt nạp mã đóng gói trong EXE. [Thử hộp lưu và khởi chạy EXE xuất MP4](bin/film224/y3-final-save.log). Các liên kết trong bin chỉ dùng tại máy.

| Mục | Đã đối chiếu và sửa | Phạm vi xác minh |
|---|---|---|
| EV02 | `video_editor/layer_exporter.LayerExportWorker.run` dòng 1175–1184, 1233–1255, 1268–1269 và `animation_curves.expression`. Khi xuất ảnh có keyframe, khớp tỷ lệ trong hộp chẵn trước khi đệm trong suốt. Với góc xoay động, tính cạnh theo đường chéo rồi cắt phần thập phân của tọa độ góc trái, kể cả số âm. Giữ nguyên phép xem trước. Tách quy tắc khung chữ cuối khỏi quy tắc chọn nhánh FFmpeg cho chuyển cảnh. | [FX221H](bin/film224/ev02-y3-final/FX221H.mp4) · [CSV từng khung](bin/film224/ev02-y3-final/FX221H.csv) · [Theo hiệu ứng](bin/film224/y3-final-colors.log). Đủ 2.586 khung ở 30 fps. So MP4 đối chứng **221** đã lưu, MAE RGB trung bình giảm từ 1,072 xuống 0,958/255, cực đại từ 4,277 xuống 3,579/255. Bốn khung 1728, 1740, 1770 và 1794 còn 1,026 / 1,167 / 0,609 / 1,012 trên 255. Sai số lớn nhất còn ở khung 189 của Push Left. Chưa trùng tuyệt đối từng điểm ảnh. |
| EV04 | `video_editor/layer_model.LayerProject.save/load/to_dict/from_dict`, `editor_v2._rebuild_edge_transitions` và `project_file.read_project_data/write_project_data`. Chuột phải **Lưu** rồi chọn bản sao JSON hoặc RNCX. Có thể tạo tệp khóa riêng mới hoặc chọn khóa của mình. Không tự lấy khóa nhập cũ, không ghi đè, không hạ xuống JSON nếu khóa sai. Lưu tệp khóa riêng và giữ lại để nhập lại. Không thay đổi định dạng lưu mặc định của SD hay khóa của dự án cũ. | [RNCX 11 lớp](bin/film224/y3-final-encoder.log) · [MP4](bin/film224/y3-final-11layers.mp4). Trước và sau khi mở lại trên SD, 9 đối tượng, 3 chuyển cảnh, 2,25 giây. So riêng x264 và QSV, mỗi cặp khớp 68 khung RGB và 54.056 mẫu PCM mono 24 kHz. [JSON](bin/film224/y3-final-animation.log) có MAE hình 0,155/255 ở lượt đầu, [thử lại](bin/film224/y3-final-animation-repeat.log) khớp 60 khung, hai lượt đều trùng âm thanh. Chưa xác định nguyên nhân dao động. [Cuộn, khôi phục, watermark, chuyển cảnh và làm mờ](bin/film224/y5-three-final.log). Kiểm tra cả lưu lại dưới dạng .rncclone rồi mở lại. Các trường riêng SD dùng để khôi phục mốc kết thúc, chuyển động và trạng thái trước cuộn. Trình đọc khác có thể bỏ qua các trường này. Chưa thử mở bằng ứng dụng khác với khóa SD. |
| AI04 | `ai_mcp/tools.GuiTools._execute` dòng 591–649 và `safe_widget`. Bổ sung chọn hàng, cột, tích, bỏ tích, nhấp đúp theo sự kiện Qt, chọn tab và thay đổi giá trị. Kiểm tra hiển thị, trạng thái khóa và trường riêng tư. Giữ chỉ số từ 0 khi dùng id và từ 1 với target cũ. | [Thử bằng hồ sơ tạm](bin/film224/y3-final-controls.log). Qua Enter mở Kho, thử 6 hộp chức năng, TTS, STT, Fast Edit hai MP4, chỉnh câu thứ hai, đổi tab và cỡ chữ, chọn chương manga trong cây dùng dữ liệu thử. Chỉ điều khiển các tiện ích đã cho phép. API đám mây thật vẫn theo AI03. |

**Tạm hoãn riêng lỗi của bản gốc** · [Lượt xuất 11 lớp trên Rinachi 224](#six224) dừng ở `alphamerge` do mặt nạ 320×180 khác hình 112×62. Không phát sinh lượt tính phí mới. Không có MP4 gốc 224 của dự án này để so trực tiếp. Kết quả 11 lớp ở trên đo tính toàn vẹn khi lưu và mở lại trong SD. EV05 vẫn dành cho định dạng và quản lý khóa mặc định sau này.

<a id="five224"></a>
### Rà lại năm mục còn thiếu · 31/12/2026

**Release cuối** · [SD Studio.exe](bin/Release/SD%20Studio.exe) · SHA-256 `94F964E27A1B815151397CE077AE8D12D79C1CEFC0F1769AECE4FEE582304D7B`. [Build và kiểm tra 163 mô-đun](bin/film224/y5-verified-build.log) · [131/131 bài kiểm thử](bin/film224/y5-verified-tests.log) · [MP4 FX221H](bin/film224/ev02-y5-verified/FX221H.mp4) · [CSV từng khung](bin/film224/ev02-y5-verified/FX221H.csv). Đây là lượt kiểm tra sau sửa hiệu ứng, không cộng dồn với lượt 195 bài trước đó.

- [Đối chiếu FX221H](bin/film224/y5-verified-colors.log) đủ 2.586 khung. Trung bình từ 1,275 xuống 1,072/255, giảm 16%. Cao nhất từ 6,145 xuống 4,277/255. Còn lệch ở khung 1728, 1740, 1770, 1794 trên hai ảnh thu phóng 51–52. Mốc khung bắt đầu từ 0. Chưa kết luận sai khác còn lại là do nội suy hay bộ mã hóa.
- [Dự án 11 lớp](bin/film224/y5-verified-encoder.log) · trước và sau khi SD lưu JSON rồi mở lại, 68 khung RGB và 54.056 mẫu mono PCM 24 kHz trùng nhau trên từng bộ mã hóa x264 và QSV. So chéo x264 với QSV có khác biệt. [Cắt ảnh và chuyển động](bin/film224/y5-verified-animation.log) trùng 60 khung và âm thanh. Không có MP4 224 cho ca 11 lớp.
- Đã sửa lỗi tiến trình FFmpeg con còn chạy khi khởi động qua trình bao trên Windows. Thay vòng lặp vô hạn bằng số khung theo thời lượng ảnh và dọn cây tiến trình do bộ lọc mở khi dừng trước hạn. Sau bài dừng giữa chừng và bài [xuất đủ](bin/film224/y5-bounded.log), không còn tiến trình tạo hạt của phép thử. Chỉ giữ MP4 cuối và bảng đo, đã dọn các MP4 trung gian của lượt này.

Đối chiếu mã trong `Desktop\dichnguoc\studio_224`. Kết quả của từng phép thử chỉ áp dụng cho dữ liệu và phiên bản nêu dưới đây. Nhật ký trong `bin` lưu tại máy, không đưa vào Git.

| Mục | Đã sửa và kiểm tra | Còn lại |
|---|---|---|
| FE02 | Lần theo `fast_edit/pipeline.source_cues`, `film_review/renderer.render_film_review`, `_prepare_plot_context` và `_cast_for_review`. Có hàm truy tìm nhân vật nhưng không thấy luồng chính gọi hàm này. SD giữ ưu tiên sửa tay, giới hạn từ OCR theo lời thoại trong từng phần hoặc lô dịch và không đưa tên vào Review chỉ dựa trên hình. [Fast Edit EXE với SRT](bin/film224/y5-verified-srt.log) giữ 29/29 mốc trên 104 giây, đổi 祸许年 thành 霍雪年 trên bản làm việc. [WeTV 120 giây trên bản trước sửa hiệu ứng](bin/film224/y5-wetv-final.log) nhận 24 câu, 27 nhóm OCR và 光辉之城. Đã kiểm tra mã băm đầu vào và giải mã hết cả hai MP4. | 🧪 Chưa duyệt ngữ nghĩa của lời dẫn mới. Đã kiểm tra nội dung gửi đi ở ba phần giả lập. Không gửi phim hay văn bản cho dịch vụ bên ngoài trong đợt này. OCR là tùy chọn của SD. |
| EV02 | `video_editor/layer_exporter.LayerExportWorker.run` dòng 1199–1200 làm tròn xuống số chẵn theo mỗi chiều. Bốn khung lệch nhất của [lượt đầu](bin/film224/y5-colors.log) đều nằm ngoài chuyển cảnh, ở các ảnh có keyframe thu phóng. Đã sửa bước xuất ảnh nhập có thay đổi tỉ lệ. Video khác tỉ lệ khung dùng kênh alpha sau khi đệm và thu phóng để giữ lớp nền. Đã chạy FFmpeg cho cặp 112×62 và cặp ngang/dọc 45 khung. | 🟨 Vẫn có khác biệt hình ảnh với mẫu lưu từ 221. Không suy ra nguyên nhân chỉ từ phiên bản FFmpeg. |
| EV04 | Đối chiếu `editor_v2._transition_duration_limit` dòng 5168 và `_rebuild_edge_transitions` dòng 5898–5935, `layer_model.set_keyframe` dòng 147–161. Khi xuất bản sao, dành chỗ cho cạnh đối diện, dùng thời lượng tối thiểu 50 ms cho mỗi cạnh khi lấy mẫu, cập nhật điểm đầu tiên trong ngưỡng 1/60 giây, giữ nội suy và lưu mốc đến sáu chữ số thập phân. | 🟨 Chỉ ghi JSON LayerProject v2. RNCX yêu cầu khóa được cấp khi đọc và chưa hỗ trợ ghi. Các ngoại lệ chưa biểu diễn được gồm chuyển cảnh không ghép cặp, mờ động, chuyển động riêng của watermark và cuộn truyện. Giữ bản dự án SD. |
| AI04 | Đối chiếu `ai_mcp/tools.GuiTools._execute` dòng 591–649. Bổ sung truy vấn điều khiển đang hiện, lọc danh sách, tối đa 100 hàng, chọn nhãn hoặc chỉ số từ 0 theo `id`. Giữ tương thích lệnh cũ `target` từ 1. [Kiểm tra Qt](bin/film224/y5-verified-controls.log) dùng hồ sơ tạm, Enter mở Kho, sáu hộp hệ thống, nhập TTS, chọn STT, chọn và bỏ tích rồi tích lại trong hàng đợi Fast Edit có hai MP4 thật, chỉnh riêng âm lượng video và nhạc. | 🟨 Giới hạn theo danh sách điều khiển được phép. Chưa bao phủ mọi bảng, cây và biểu mẫu của 224. Không tự xác nhận thao tác hệ thống. API thật vẫn theo AI03. |
| HT05 | Đọc `disk_space.run_with_space`, `resume_storage.wrapped`, `tts/retry.recover_speech`, `automation/v2/library_output.execute` và hai renderer Review, lồng tiếng. Thêm hộp thử lại cho hàng đợi giọng, Edit Video và lưu Kho từ Auto. Có thể dừng trong lúc chờ. Đã thử ngưỡng 63/64 MiB, hàng 1 → 2 → 2 → 3 và tình huống hết chỗ sau khi chép MP4 thật, trước khi ghi chỉ mục. [Chạy Auto thực tế hai lượt](bin/film224/y5-autopipe.log) dùng lại cả năm bước ở lượt sau. Chỉ một bản MP4 được giữ lại, nội dung và thời điểm ghi không đổi. | 🧪 Lỗi đầy ổ được mô phỏng, chưa thử làm đầy ổ thật. Bước tạo giọng trực tuyến có thể gọi lại dịch vụ. Auto chỉ thử lại bước lưu Kho, không phát lại thao tác đăng video. |

**⏸ Hoãn lỗi có ở bản gốc.** [Lần xuất trên Rinachi 224](#six224) đã thất bại ở `Parsed_alphamerge_56` với kích thước 112×62 và 320×180 cả trên QSV và x264. Không chạy lại lượt tính phí. Bản SD vẫn xuất được. Chưa có MP4 của 224 để so từng khung cho ca này.

[195 kiểm thử trước khi chỉnh thu phóng](bin/film224/y5-release.log) · [Thử công thức trên sáu ảnh](bin/film224/y5-quant.log). Các bài kiểm thử Qt nạp mô-đun của EXE qua PyInstaller và dùng các worker Python trong dự án. Hai phép thử Fast Edit gọi trực tiếp EXE. Bản MP4 đối chứng cũ được giữ riêng.

#### EV02 · Đo cùng 2.586 khung FX221H

Đối chứng bằng tệp Rinachi 221 đã lưu. Không dùng các số đo này làm kết quả so hình với 224. Đo trung bình trị tuyệt đối chênh lệch kênh RGB trên thang 255, đánh số khung từ 0.

| Phiên bản SD | Trung bình toàn phim | Cao nhất theo khung | Quan sát |
|---|---:|---:|---|
| [Trước sửa](bin/film224/y5-colors.log) | 1,275 | 6,145 | Bốn khung lệch nhất ở ảnh thay đổi tỉ lệ. |
| [Làm tròn kích thước](bin/film224/y5-final-colors.log) | 1,129 | 5,866 | Khung 1395 giảm từ 6,145 xuống 3,013. Bốn khung lệch nhất chuyển sang ảnh xoay. |
| [Tính mốc theo FFmpeg](bin/film224/y5-source-pts.log) | 1,103 | 5,527 | Khung 2009 còn 2,193. Theo [showinfo](bin/film224/y5-pts.log), ở 30 fps, biểu thức `66.6/TB` cho 1997,9999999999998 và mốc nguyên bắt đầu từ 1997. Dùng thời gian nguồn cho xoay và thu phóng, thời gian đầu ra cho vị trí lớp. |
| [Thêm Film Grain và VHS theo thời gian](bin/film224/y5-source-noise.log) | 1,072 | 4,277 | Ảnh có nhiễu động được lặp trước bộ lọc. Thử hai bộ lọc với kênh alpha 180, giữ nguyên độ trong suốt và cùng hình khi đọc lại cùng mốc. |

Ở 73,2–74,2 giây, chênh lệch RGB trung bình giữa các khung liên tiếp sau khung đầu của hiệu ứng Film Grain là [0 trước sửa](bin/film224/y5-graindiff.log), [4,886 sau sửa](bin/film224/y5-grainnew.log) và 5,178 trên mẫu 221. Đây là phép đo chuyển động của hạt trong từng video. Mã 224 dùng `effects_engine.build_video_filter_chain` với `noise=alls=…:allf=t+u`. Trong SD, nhánh này áp dụng khi có thể dùng chuỗi lọc FFmpeg. Tổ hợp có che phụ đề, tách màu nền hay xóa watermark vẫn dùng xử lý riêng.

<a id="six224"></a>
## Sáu mục còn làm dở · kiểm tra trực tiếp ngày 31/12/2026

**[Release](bin/film224/y6-build-final.log)** · `9FA791165382A29F72DAC2DF97DDE7B97B73F5A419D1AE7385AB400582DCAFAA`. Đối chiếu 163 mô-đun Qt đóng gói với mã nguồn. [153 bài kiểm thử](bin/film224/y6-release-final.log) đạt. Các bài Edit Video nạp mô-đun trong EXE qua PyInstaller. Fast Edit và tải HTTP chạy trực tiếp lệnh của EXE. Tệp trong bin chỉ lưu tại máy thử, bản video phụ được dọn sau khi đo.

**Dự án 11 lớp.** Rinachi 1.0.0.224 đã mở [bản sao JSON](bin/film224/Overlay11-224.rnc) và nhận 11 lớp, 9 đối tượng, 3 chuyển cảnh. Một lần bấm xuất từ 20:45:06 đến 20:45:11, MP4 320×180, 30 fps, Balanced. Direct 1-Pass lập 23 nhánh rồi ứng dụng tự thử hai lượt h264_qsv và một lượt libx264. Cả ba dừng tại `Parsed_alphamerge_56` vì đầu vào 112×62 và 320×180. Không có MP4 gốc hợp lệ cho lượt này. Số dư hiển thị trước và sau đều 499.950. Không chạy lại giao dịch.

| Mục | Đọc mã 224, sửa và kiểm thử SD Studio | Phần còn lại |
|---|---|---|
| FE02 | Kiểm tra tab Phụ đề và `fast_edit/pipeline.source_cues`. SRT nhập sẵn mặc định giữ nguyên. Khi bật OCR, cần bằng chứng ở hai thời điểm khác nhau và chữ khớp gần mốc câu. Không thay bí danh do người dùng đặt, không dùng hai bản chụp trùng làm bằng chứng. [EXE với SRT](bin/film224/y6-srt-final.log) giữ 29/29 mốc trên đoạn 104 giây, sửa 祸许年 thành 霍雪年, tệp nguồn không đổi. [EXE với WeTV](bin/film224/y6-wetv-final.log) chạy Whisper base CUDA, 120 giây, 23, 24 hoặc 29 câu tùy lượt nhận dạng, 27 nhóm OCR và nhận ra 光辉之城. Cả hai MP4 giải mã hết. | OCR là tùy chọn riêng của SD. Lần này không gửi lại nội dung cho Gemini hoặc TTS. Còn phải duyệt phiên âm và ý nghĩa lời dẫn. |
| EV02 | `video_editor/layer_exporter.LayerExportWorker.run` dòng 1161–1164, 1199–1200 và 1270–1289. Kích thước khung sau thu phóng được làm tròn xuống số chẵn, trong khi mặt nạ gốc có thể giữ kích thước canvas. SD dùng kích thước đã thu phóng cho cả hai đầu vào FFmpeg. [Cặp video gốc tách riêng](bin/film224/y6-overlay-final.log) đã chạy đủ 60 khung với mặt nạ 112×62. [Video đủ 11 lớp](bin/film224/Overlay11-SD224-final.mp4) đi qua đường dựng hỗn hợp, giải mã đủ 68 khung H.264 và tiếng AAC. | Thiếu MP4 đối chứng 224 do lỗi trên. Sai số 1,275/255 của FX221H so với mẫu 221 là phép đo khác. |
| EV04 | Kiểm tra `layer_model.set_keyframe`, `editor_v2._crop_geometry/_crop_preset/_bake_object_animation`. Quy đổi bốn mép cắt sang tỉ lệ, lưu tắt tiếng từng clip và hiệu ứng đơn. Chuyển động thành năm đường keyframe, lấy 30 mẫu/giây, 2–120 khoảng. Cắt theo tỉ lệ thành bốn mép kèm bù kích thước. [Lưu và mở lại](bin/film224/y6-layers-final.log) trong SD cho 2.586/2.586 khung FX221H trùng trước mã hóa. Trên dự án 11 lớp, 68 khung RGB và 54.056 mẫu PCM 24 kHz trùng sau giải mã. | Ghi JSON v2. Chưa ghi RNCX, chưa đổi được chuyển cảnh không ghép cặp, chuyển động làm mờ động, watermark kèm chuyển động riêng hay cuộn truyện. Giữ dự án SD để sửa tham số gốc. |
| TV03 | Kiểm tra giao diện Hongguo, Mạn kịch, `download/manju_page._build_search_dialog/_download_public_links`, `search_translation.ChineseSearchTranslation`, `public_pages.kylin_info`. Không dịch link, mã hoặc chuỗi quá dài. Không ghi đè nội dung mới khi bản dịch cũ về muộn. Mạn kịch nhận tiến độ như hàng tải, không còn giới hạn 100 giây của truy vấn ngắn. Lấy thời lượng tệp khi luồng báo N/A. [Tải bằng EXE trên máy](bin/film224/y6-download-final.log) qua HTTP, thử lại sau lỗi, so từng byte và chạy hàng song song. [Kịch bản Mạn kịch](bin/film224/y6-manju-final.log) kiểm nút, thứ tự, lỗi một phần, dừng và HTTPS. | Dữ liệu Mạn kịch mô phỏng. Chờ link chia sẻ thật và hồ sơ đăng nhập thử. Chưa tái hiện hết phiên Xiaohongshu thực. |
| AI04 | Kiểm tra Thiết lập chung trên Rinachi, giữ AI MCP tắt. Đọc `ai_mcp/tools.GuiTools._execute` dòng 561–586 và `privacy`. Bổ sung mở sáu hộp thoại hệ thống, trạng thái tác vụ, tài nguyên và 30 thao tác gần nhất. [Qt trên hồ sơ thử](bin/film224/y6-mcp-wait.log) đã mở Kho bằng Enter với hai cách gọi, kiểm tra mở lại năm hộp không nhân đôi và vào Thiết lập chung. [Hỗ trợ](bin/film224/y6-support.png) · [Dọn rác](bin/film224/y6-storage.png). | Giữ danh sách thao tác giới hạn, không tự xác nhận thay đổi hệ thống. API đám mây bằng khóa thật vẫn hoãn. |
| HT05 | Đọc `disk_space.folders/SpaceRequest.check/request_space/run_with_space` và `task_resources.ffmpeg_env`. Kiểm tra thư mục xuất, thư mục tạm và nơi lưu tiến độ. Fast Edit [thử lại đúng video bị gián đoạn](bin/film224/y6-retry.log), giữ video xong và thứ tự còn lại. Kiểm tra ngưỡng 63/64 MiB. Bộ nhớ đệm CUDA dùng thư mục SD có quyền ghi và tôn trọng biến môi trường sẵn có. | Lỗi hết chỗ được mô phỏng. Chưa bao phủ mọi tiến trình nền. Không chủ động lấp đầy ổ đĩa. |

**[FE02 · kiểm tra lại WeTV](bin/film224/y6-wetv-repeat.log).** Lần nhận dạng chia địa danh thành một câu riêng đã làm OCR thêm lại tên vào câu tiếp. Sửa worker Python `editor/fast_ocr.py` chạy ngoài EXE. Chỉ bỏ tiền tố nếu tên đã có ở câu sát trước, có bằng chứng trên màn hình và vế sau phù hợp với lời nói. [Chín kiểm thử liên quan](bin/film224/y6-names.log) đạt, trong đó có thêm ca kiểm tra không xóa tiếng gọi lặp thật. [Dữ liệu OCR từ lượt chạy sau sửa](bin/film224/y6-ocr-proof.json) có 23 câu không chồng mốc. Đoạn 55,36–56,80 giây có 光辉之城, đoạn 56,80–58,94 giây chỉ còn 经历了漫长的黑暗时代. Các kết quả đã lưu từ lượt cũ không tự đổi.

**Kiểm tra bộ mã hóa trên Release.** Khi chạy nhiều bài song song, [hai tệp 11 lớp](bin/film224/y6-layers-final.log) có dung lượng 83.484 và 115.913 byte, sai số RGB trung bình 1,20554/255 và sai số PCM 2,75187 đơn vị s16. [Đo lại bốn lượt có ghi rõ encoder](bin/film224/y6-encoder.log) cho hai bản libx264 cùng 83.484 byte và hai bản h264_qsv cùng 115.913 byte. So cùng encoder trước và sau khi chuyển .rnc cho sai số bằng 0 cả hình lẫn tiếng. So chéo hai encoder tái hiện cả hai sai số trên. Không dùng kết luận này để giải thích thay cho mẫu FX221H khác.

**[Điều kiện so âm thanh khi chuyển dự án](bin/film224/y6-animation-final.log).** Với mẫu 2 giây cắt 1:1 có di chuyển và mờ vào/ra, trước và sau khi lưu .rnc có 60 khung trùng nhau. Để mặc định, `timeline_render.direct_audio` xuất AAC 48 kHz cho dự án SD và 44,1 kHz cho dự án nhập. Quy về PCM mono 24 kHz cho 48.128 và 48.483 mẫu, chênh 355 mẫu. Đặt cả hai ở 44,1 kHz thì 48.483 mẫu trùng nhau. Kết quả này chỉ áp dụng cho mẫu trên, chưa so được với AAC xuất trực tiếp từ Rinachi 224.

<a id="partial224"></a>
## Đợt trước · Ưu tiên các mục đang làm dở · 31/12/2026

Đối chiếu mã trong `Desktop/dichnguoc/studio_224` và dữ liệu thử đã lưu. Đợt này không chạy một lượt Gemini mới hay trừ credit Rinachi. Các phép thử lưu rồi mở lại diễn ra trong SD Studio. Mỗi hàng ghi rõ đâu là kết quả so với ứng dụng gốc.

| Mã | Đã làm và kiểm tra | Còn lại |
|---|---|---|
| FE02 | `fast_edit/pipeline.source_cues` dùng SRT nhập sẵn. SD cũng mặc định giữ SRT. Chỉ khi bật đối chiếu tên bằng OCR mới dùng chữ lặp lại trên phim, ưu tiên sửa tay và giữ nguyên mốc. [Phát lại hai bộ dữ liệu](bin/film224/fe02-replay.json) giữ 210/210 mốc phim đầu và thay 4 cụm trên bản làm việc. Đoạn 104 giây xuất thật giữ 29/29 mốc. Với WeTV, nhận dạng tiếng Trung bằng Whisper base CUDA trong 120 giây, 27 nhóm OCR, sửa lỗi gợi ý tên bị cụt khi nhiều dòng bắt đầu bằng cùng một địa danh bốn chữ. | Không coi gợi ý OCR là bản dịch đã duyệt. Còn khả năng sai diễn giải và phiên âm, nhất là chỗ không có chữ trên phim. Không tự sửa kết quả AI cũ. |
| EV02 | Đọc `task_resources.video_encoder`, `layer_exporter.LayerExportWorker` và `editor_v2._rebuild_edge_transitions`. [FX221H trên QSV](bin/film224/ev02-qsv/FX221H.csv) đủ 2.586 khung so với MP4 Rinachi 221 đã lưu, sai số kênh RGB trung bình 1,275/255 và cao nhất 6,145/255. Lần cũ dùng x264 trung bình 1,501/255. | Cùng h264_qsv nhưng khác phiên bản FFmpeg. Chưa chứng minh chênh màu chỉ do bộ mã hóa. Không đặt hệ số màu theo từng phim. |
| EV04 | Đọc `project_file.decode_project`, `layer_model.LayerProject.to_dict/from_dict`, `editor_v2.apply_transition_to_item` và các nhánh lưu, khôi phục đường cong. Chuột phải **Lưu** hoặc **Ctrl+Shift+S** để ghi bản sao JSON v2 **không mã hóa**, chứa đường dẫn media, không chứa khóa. Từ chối ghi đè, kiểm tra lại trước khi công bố tệp. Giữ thời lượng tệp nguồn khi trim, đổi tốc độ và chồng hình. Khóa riêng lớp logo ngắn trong bản sao nếu cần và hiện thông báo. [Đo trước và sau khi lưu](bin/film224/layers-final.log) khớp 2.586 khung FX221H, 94 đối tượng, 40 chuyển cảnh. Dự án 11 lớp, 9 đối tượng, 3 chuyển cảnh dài 2,25 giây cho 68 khung và 54.056 mẫu mono 24 kHz trùng nhau sau giải mã. | Xem kết quả mở bản sao trên 224 ở [đợt sau](#six224). Không ghi RNCX. Đọc RNCX vẫn cần khóa do chủ dự án cung cấp. Chưa hỗ trợ xuất hiệu ứng riêng, chuyển cảnh không ghép cặp, tắt tiếng riêng, cắt theo tỉ lệ và cuộn truyện. Lưu SD vẫn là cách giữ toàn bộ dự án. |
| TV03 | Đọc `download/manju_engine.episode_duration/verify_episode`. Đã kiểm tra thời lượng mili giây, giữ video Mạn kịch có hình và thời lượng hợp lệ nhưng báo khi hụt quá 2%, ngưỡng 0,8–3 giây. Sửa lỗi thụt dòng che lỗi tải thường và làm mất lượt thử lại BiliBili. Kiểm tra bằng phản hồi mô phỏng. | Còn giới hạn theo nguồn, link Mạn kịch và đăng nhập thật. |
| MA05 | Đọc `story_translation/workspace.Bubble.paint`, `Bubble.__init__`, `ComicWorkspace.render_page`. Áp dụng lề 2 px, màu mặc định, chữ thường và phép đo Qt khi nhập dự án. [DESIRES trên Windows](bin/film224/ma05-win.log) xuất CBZ 24 trang, 117 vùng, so cách vẽ dựng lại từ mã 224 khớp 21.039.644 điểm ảnh. | Chuyển sang 🧪. So với ảnh cũ lưu trong dự án còn 232.584 điểm khác trong vùng chữ, ngoài vùng chữ là 0, MAE 1,0894/255. Cần ảnh xuất mới từ 224 để kết luận. |
| AI04 | Đọc `ai_mcp/privacy.sensitive_key, scrub_text, public_data`. Che thêm trường đường dẫn runtime, engine và chữ ký trong dữ liệu lồng và URL. Kiểm tra không làm mất tham số thường. | Chưa thử API thật, giữ giới hạn các công cụ được phép thao tác. |
| HT05 | Đọc `network_diagnostics`, `secure_http`, `disk_space`, `task_resources.budget/configure_process`, `dialog_guard`. Thêm mã chẩn đoán mạng, TLS xác thực cho model và bảng tin Qt, cảnh báo hết chỗ khi tải model và xuất Edit Video, kiểm tra trống tối thiểu 64 MiB trước thử lại, giới hạn CPU cho FFmpeg, tránh mở trùng năm hộp hệ thống. | Đã mô phỏng thiếu chỗ, chưa thử hết đĩa thật. Chưa phủ toàn bộ worker và hộp thoại trong ứng dụng. Không cam kết tiếp tục đúng byte bị ngắt. |

### Bản Release đã kiểm tra ngày 31/12/2026

- [Nhật ký đóng gói](bin/film224/release-verified.log) và lần kiểm tra lại tại `bin/Release/SD Studio.exe` cho thấy 163 mô-đun Qt đóng trong EXE khớp nguồn. `tools/verify_qt_build.py` chạy trước khi thay Release, không bao gồm worker Python rời. SHA-256 của EXE là `8961B900AFB24C7EF8E763B63C1940788E6CBF888CEB57A44C0B4A63EF32AB3C`.
- [58/58 bài kiểm thử đạt](bin/film224/final-check.log). [Bản sao thử 11 lớp](bin/film224/Overlay11-224.rnc) đọc lại bằng SD Studio có 9 đối tượng và 3 chuyển cảnh, dài 2,25 giây. Bản sao cần các tệp nguồn trên máy.
- Hai lượt Fast Edit chạy trực tiếp trên EXE, giữ nguyên dữ liệu đầu vào, FFmpeg giải mã toàn bộ hình và tiếng không báo lỗi. [SRT nhập](bin/film224/srt-release.log) dài 104,023 giây, giữ 29 mốc, 44 nhóm OCR, sửa một tên. [WeTV](bin/film224/wetv-release.log) dài 120,023 giây, 25 câu nhận dạng, 27 nhóm OCR, giữ đủ tên 光辉之城. Cả hai chỉ thử nhận dạng hoặc nhập SRT, OCR và xuất MP4, tắt dịch và tạo giọng.

<a id="join224"></a>
## FE11 · Phân bổ khoảng lặng và ghép giọng

Đọc `film_review/audio_continuity` dòng 11–120, `film_review/renderer` dòng 284–409 và 569–710, `voiceover/renderer` và so với `editor/review_joins.py`, `timeline_review.py`. Phát lại 11 WAV thật của SD Studio qua [phép tính độc lập](bin/film224/join-audit-224.py). Với cùng mốc mili giây, mọi đoạn PCM đều trùng. Dùng mốc giây chưa làm tròn, độ lệch biên lớn nhất 11 mẫu ở 24 kHz, cuối phim sớm hơn 3 mẫu (0,125 ms). Trường `identical` trong [JSON](bin/film224/join-audit-224.json) là phép so mốc chưa làm tròn.

| Phần | Số tiếng Rinachi lần 2 → SD | Thời gian vượt ngưỡng âm Rinachi → SD | Chênh độ dài đoạn |
|---|---:|---:|---:|
| 2 | 383 → 555 | 73,82 → 96,73 s | +23,996 s |
| 6 | 177 → 289 | 33,13 → 53,71 s | +19,200 s |
| 11 | 312 → 538 | 61,08 → 97,10 s | +36,088 s |

Tính cả 11 phần, SD có thêm 59,640 giây tín hiệu vượt ngưỡng và ít hơn 11,599 giây còn lại, tổng +48,041 giây. Đo ngưỡng tín hiệu theo cửa sổ 10 ms chỉ là ước lượng. Hai lượt Rinachi cũng khác số tiếng. Chênh nằm chủ yếu ở nội dung và giọng tạo ra trước khi ghép. Thiếu WAV rời của Rinachi để tách riêng tác động của Gemini và TTS. Không đổi công thức ghép để ép khớp một lượt.

<a id="live-review-224"></a>
## FE09 và FE11 · Review đầy đủ qua Gemini Web và CapCut TTS · 31/12/2026

[Nghe 33 đoạn và xem SRT theo phần](bin/film224/live224-compare.html) · [CSV](bin/film224/live224-compare.csv) · [MP4](bin/film224/live224b/film%20-%20Fast%20Edit.mp4) · [Nhật ký](bin/film224/live224b/run.log) · [Kiểm tra đầu ra](bin/film224/live224-verified.json) · [Căn giọng và khoảng lặng](bin/film224/live224-joins.json)

| Lượt | Tiếng theo khoảng trắng | Hết lời (s) | WAV (LUFS) | MP4 (LUFS) |
|---|---:|---:|---:|---:|
| Rinachi 224 lần 1 đã lưu | 5.067 | 1.028,850 | −12,1 | −12,1 |
| Rinachi 224 lần 2 đã lưu | 5.091 | 1.037,858 | −12,1 | −12,0 |
| SD Studio Release 196BAC988FFC chạy mới | 5.397 | 1.085,899 | −12,0 | −12,0 |

- [x] Cùng phim và 210 câu SRT tiếng Trung (SHA-256 8a4199131151…), Gemini Web duy nhất, CapCut BV074_streaming 100%. Lượt hoàn tất live224b chạy từ đầu, không nạp kết quả cũ. 11 WAV mới khác 46 mã băm đối chứng. Đo 11 mốc sau khi phân bổ khoảng lặng, khớp từng mẫu PCM với WAV ghép. 597 mốc SRT xuất không chồng, khớp lời sau chuẩn hóa theo 11 phần, không thấy chữ Hán hoặc lời từ chối trong phần đọc SD.
- [x] MP4 H.264 QSV 480 × 200, 30 fps, 33.894 khung, dài 1.129,800 s, giải mã hết hình và tiếng bằng FFmpeg. So với lần 2, mức tích hợp toàn MP4 bằng nhau, từng phần chênh tối đa 0,3 LU. Đo tương quan WAV với tiếng MP4 ở giữa mỗi phần cho độ lệch ước tính 0,125–5 ms trên SD.
- [x] SD kết thúc giọng muộn hơn 48,041 s so với lần 2 và 57,049 s so với lần 1. So với lần 2, phần 1 −4,283 s, phần 8 +2,140 s. Chênh lớn nhất ở phần 11 (+36,088 s, 538 so với 312 tiếng), 2 (+23,996 s) và 6 (+19,200 s). Phần 8 được căn 1,010× rồi thêm 5,227 s khoảng lặng. Không có WAV thô từng phần của Rinachi để quy hết chênh lệch cho Gemini hoặc khâu ghép.
- [ ] Phần 2 cần ba lượt viết. Các đoạn được nhận có 289–555 tiếng, dưới trần 576. Nhật ký không ghi nhận cắt lời vượt trần trong lượt thật này. Giữ [ca kiểm tra tràn có kiểm soát](#review-limit-224) riêng.
- [ ] Cần kiểm tra phiên âm phần 1–2, 5, 10 và 11. Riêng 帕鹏巷 có ba cách gọi, SD còn diễn giải 祖明 thành tên Tổ Minh trong đoạn giống lời nhạc. Chưa duyệt tai toàn bộ.
- [ ] Lượt live224 trước đó hết thời gian chờ ở phiên khách, thử tiếp tục còn lỗi. Gửi riêng được, chạy trọn lượt mới thành công. Chưa xác định nguyên nhân. Không ghép kết quả giữa hai lượt.

<a id="review-limit-224"></a>
## FE09 và FE11 · Lời Review vượt trần · 31/12/2026

[Phim xuất từ Release](bin/film224/overflow-film/film%20-%20Fast%20Edit.mp4) · [Nghe riêng phần 8](bin/film224/overflow-8.mp3) · [Lời đã đọc và câu bỏ đi](bin/film224/overflow-8.txt) · [Kết quả đo](bin/film224/overflow-film-verified.json)

| Phạm vi | Kết quả |
|---|---|
| ✅ Mã 224 | Đọc renderer._ask.request, _short_existing_voice, write_part, pacing.script_issues, spoken_units và voice_sentences.normalize_lines, rewrite_request trong Desktop/dichnguoc/studio_224. Áp dụng tại editor/timeline_review.py dùng chung Fast Edit và Edit Video. |
| ✅ Xử lý tràn | Giữ nguyên mục tiêu khi yêu cầu sửa, truyền riêng trần 115% và khoảng tiếng mỗi câu. Sau một lần sửa tiếng Việt, nếu vẫn dài thì lấy các câu liên tiếp từ đầu. Riêng phần kết lấy từ cuối, khôi phục thứ tự đọc. Dừng trước câu vượt trần hoặc quá 34 tiếng, kiểm tra lại trước khi ghi kết quả. Giữ caption và ba hook. Khi không đủ câu hợp lệ thì viết lại riêng phần lỗi. Tách bước kiểm tra WAV sau TTS. |
| ✅ Kiểm thử | Build Release 196BAC988FFC. 95 ca Fast Edit, Web và cập nhật, thêm 14 ca Review. Đối chiếu cách chọn câu trên 6 phản hồi Gemini lưu sẵn × 10 ngưỡng × 2 hướng, khớp 120/120 với công thức dựng lại từ mã. |
| ✅ Xuất thử | EXE chạy lại phim gốc 210 câu, 11 phần, giữ SRT và giọng CapCut BV074_streaming ở 100%. Máy chủ thử tại 127.0.0.1 phát lại lời đã lưu để chủ động tạo tình huống vượt trần. Phần 8 dùng cùng phản hồi Gemini 586 tiếng cho cả hai lần, mục tiêu 501, trần 576. Bỏ câu cuối 17 tiếng, còn 569, khớp từng câu cả trước và sau TTS. CapCut tạo giọng mới 11 phần. Phần 8 căn 1,129×, từ 631,368 đến 740,863 giây, -12.2 LUFS. MP4 1129,800 giây, -12.1 LUFS, FFmpeg giải mã hết hình và tiếng. |
| ✅ Thử cả hai hướng | Khi cắt riêng đoạn 102,73 giây, Fast Edit chia 2 khoảng. Cùng dữ liệu tràn, giữ 289 tiếng đầu và 280 tiếng cuối, trần 289 mỗi phần. Đã kiểm tra WAV, MP4 và nội dung caption, ba hook. |
| 🧪 Giới hạn đối chiếu | Lượt bổ sung lúc đó bị duyệt tự động chặn. Sau xác nhận của người dùng đã [chạy đủ 11 phần thật](#live-review-224). Đã thử CapCut và MP4 thật với phản hồi Gemini đã lưu. Chưa có phản hồi thô của Rinachi để so hai ứng dụng trên cùng dữ liệu AI trước bước sửa. Không xác nhận đồng nhất mọi lần sinh nội dung. |

<a id="film224-repeat"></a>
## FE09 và FE11 · Chạy lại Rinachi 224 với cùng SRT · 31/12/2026

[Nghe phần 1 của cả ba bản](bin/film224/rerun-224.html) · [Lời dẫn, mốc và LUFS của 11 phần](bin/film224/rerun-224.csv). Dữ liệu thử lưu tại máy. SD dùng bản Release đã đo ở lượt sd3. Lần chạy mới chỉ thực hiện trên Rinachi 224.

| Lượt | Phần 1 | Phần 6 | Phần 8 | Mốc hết WAV | Giọng / MP4 |
|---|---:|---:|---:|---:|---:|
| Rinachi trước (15) | 196 tiếng · 42,535 s | 375 tiếng · 81,895 s | 511 tiếng · 106,645 s | 1028,850 s | -12.1 / -12.1 LUFS |
| Rinachi mới (14) | 533 tiếng · 102,708 s | 177 tiếng · 39,855 s | 519 tiếng · 105,795 s | 1037,858 s | -12.1 / -12.0 LUFS |
| SD Studio sd3 | 483 tiếng · 102,603 s | 278 tiếng · 60,475 s | 489 tiếng · 101,235 s | 1022,318 s | -12.1 / -12.1 LUFS |

- Đã đối chiếu cấu hình lưu trong hai dự án Rinachi và SHA-256 của SRT với SD. Giữ nguyên 210 câu, Gemini Web, CapCut BV074_streaming 100%, mật độ 100%. Tách kết quả cũ trước khi chạy, kiểm tra WAV khác đường dẫn và khác SHA-256. Tên MP4 (14) được dùng lại sau (15).
- Cùng mốc 102,708 giây, phần 1 Rinachi tăng 337 tiếng và 60,173 giây. SD chỉ ngắn hơn lần mới 0,105 giây. Với cùng 196 tiếng cũ, SD đọc lại lệch 0,030 giây. Khoảng im từ 0,3 giây ở ngưỡng −40 dB trên phần 1 lần lượt tổng cộng 4,783 / 0,617 / 9,862 giây. Thời lượng gần nhau vẫn có thể khác nhịp nghỉ.
- Đọc lại mã 224 film_review.renderer._dialogue_chapters, _length_target, _ask.request, _short_existing_voice và write_part. Mục tiêu 501 tiếng, trần 576. Không ép đủ 501. Lúc 13:57:32 Rinachi yêu cầu sửa câu, 13:57:50 vẫn báo quá 34 tiếng, 13:58:09 chấp nhận phần 1 sau ba yêu cầu. Không thấy log rút gọn theo câu ở phần 1. Lượt trước thiếu phản hồi thô, nên chưa tách được tác động của Gemini khỏi yêu cầu viết lại và kiểm tra của ứng dụng.
- Xuất thành công MP4 480 × 200, 30 fps, 1.129,8 giây, 33.894 gói hình H.264. Giải mã hết hình và tiếng bằng FFmpeg -xerror, mã thoát 0. Rinachi gặp lỗi định dạng ở đường giải mã GPU, tự chuyển sang xuất tuần tự ba đoạn bằng CPU giải mã và GPU mã hóa. Đã khôi phục Gemini Web → ChatGPT Web → Google Dịch. Lượt chạy hết 50 credit.
- Chưa kết luận tương đương mọi nhánh. Khác biệt chọn câu trọn nghĩa khi vẫn vượt trần đã [xử lý ở lượt sau](#review-limit-224). Phần 7 Rinachi mới còn một chữ Hán trong “đại帅”. Giữ trạng thái kiểm thử, không bù cứng thời lượng theo phim.

<a id="film224-pace"></a>
## FE09 và FE11 · Kiểm tra phần 1 và 8 theo mã 224 · 31/12/2026, lượt sau

[Nghe và so từng phần](bin/film224/review-224-final.html) · [Bảng thời gian và LUFS](bin/film224/sd3-vs-R224.csv) · [Kết quả chạy EXE](bin/film224/sd3/film%20-%20Fast%20Edit.mp4). Tệp kiểm thử để tại máy. Đối chứng là bản Rinachi 224 (15) đã tạo mới trong ngày, không chạy thêm lượt tính phí.

| Kiểm tra | Bằng chứng |
|---|---|
| Nguồn và mốc | Đọc mã 224 trong Desktop/dichnguoc, theo subtitles.import_srt → fast_edit.pipeline.source_cues và speech → film_review.renderer._dialogue_chapters. Phim 1.129,79 giây chia 11 khoảng, theo thời điểm bắt đầu câu, lấy cả mốc trái và loại mốc phải. Phần 1 từ 0 đến 102,708 giây, 21 câu. Phần 8 từ 718,957 đến 821,665 giây, 17 câu. EXE mới khớp đủ 11 khoảng và 210 câu. Trước sửa SD bỏ hai câu lặp ở phần 1 và 3. |
| Độ dài | Đọc pacing.measure_pace, speech_duration, voiceover.renderer._leading_padding và renderer._length_target. Mẫu CapCut thật 43 tiếng dài 8,472 giây, bỏ 2.400 mẫu im đầu ở 24 kHz, còn 8,372 giây. Tốc độ 5,1362 tiếng/giây trùng bộ nhớ đệm 224 cho BV074_streaming 100%. Nhân 0,95 rồi làm tròn, mục tiêu 495 → 501 tiếng. Mức 115% là trần kiểm tra chữ, không phải sàn. Kiểm tra WAV có ngưỡng riêng 118%. |
| Lệnh viết | renderer.render_film_review và _ask. Chờ phần đầu trước khi chạy song song để chống lặp. Tách riêng ba câu trước và ba câu sau. Đưa lời nguồn vào source_dialogue. Chưa kết luận mọi câu lệnh và phản hồi Gemini giống nhau. |
| Đo Gemini | Ba lượt riêng trên SD, cùng dữ liệu từng phần, chỉ đổi mã theo dõi. Phần 1 được 482 / 430 / 520 tiếng, phần 8 được 520 / 586 / 505 tiếng trước sửa. Lượt 586 vượt trần 576. Không có bản trả lời thô trước chỉnh sửa của lần chạy Rinachi. |
| Giữ lời cố định | Cho CapCut đọc đúng lời từ Rinachi, giữ mốc vào. Phần 1 có 196 tiếng, 42,535 → 42,505 giây. Phần 8 có 511 tiếng, 106,645 → 107,725 giây. Kiểm tra riêng công thức audio_continuity._smooth_join trên cùng PCM với SD cho kết quả giống từng mẫu và mốc kế ở cả hai phần. Đây là phép tính đối chứng theo mã, không phải hai ứng dụng trả PCM giống nhau. |
| Lệch cũ | Phần 1 cộng 60,068 và phần 8 trừ 52,550 giây, cộng lại chỉ 7,518 trong 62,004 giây. Chín phần kia và khoảng nghỉ chiếm 54,486 giây. Không bù cứng theo phim. |
| Release | SHA-256 EEAC3CCD4C6390F234430D423681F7D48CA42613DE6F8DE54BABA88D1D4E283A, 160/160 module khớp, 91/91 kiểm thử đạt. Gemini Web và CapCut tạo lại 11 phần. SD 4919 tiếng, 1022,318 giây, chênh -6,532 giây so với Rinachi. Giọng -12,1 LUFS, MP4 -12,1 LUFS. |

| Phần | Tiếng R / SD mới | R (s) | SD trước (s) | SD mới (s) | Chênh (s) | Giọng LUFS R / SD mới |
|---:|---:|---:|---:|---:|---:|---:|
| 1 | 196 / 483 | 42,535 | 102,603 | 102,603 | +60,068 | -12,0 / -12,0 |
| 2 | 534 / 278 | 106,355 | 101,895 | 59,245 | -47,110 | -12,1 / -12,1 |
| 3 | 571 / 526 | 107,355 | 93,285 | 109,245 | +1,890 | -12,1 / -12,0 |
| 4 | 504 / 515 | 106,655 | 107,695 | 104,015 | -2,640 | -12,0 / -12,0 |
| 5 | 538 / 493 | 105,475 | 107,538 | 104,185 | -1,290 | -12,1 / -12,1 |
| 6 | 375 / 278 | 81,895 | 102,708 | 60,475 | -21,420 | -12,1 / -12,3 |
| 7 | 534 / 437 | 105,745 | 102,708 | 91,165 | -14,580 | -12,0 / -12,1 |
| 8 | 511 / 489 | 106,645 | 54,095 | 101,235 | -5,410 | -12,0 / -12,2 |
| 9 | 573 / 471 | 106,655 | 108,705 | 96,925 | -9,730 | -12,1 / -12,1 |
| 10 | 364 / 518 | 80,935 | 107,595 | 105,395 | +24,460 | -12,3 / -12,1 |
| 11 | 367 / 431 | 77,550 | 101,187 | 86,780 | +9,230 | -12,2 / -11,9 |

<a id="film224-final"></a>
## FE09 và FE11 · Cùng SRT và giọng mới trên Rinachi 224 và SD Studio · 31/12/2026

- [Báo cáo nghe từng phần](bin/film224/review-224.html) và [bảng CSV có lời dẫn, mốc, LUFS giọng và MP4](bin/film224/sd2-vs-R224.csv) là tệp thử cục bộ trong bin. Bản SD cuối nằm ở `bin/film224/sd2/film - Fast Edit.mp4`. Bản Rinachi là `work/preset-parity/original/film - Fast Edit (15).mp4`.
- Fast Edit, Review đầy đủ 100%, film.mp4 dài 1.129,79 giây, cùng aligned.srt 210 câu Trung SHA-256 `8a41991311516409fea3f5dc60ad3fe0e3c1074ee2f18dc46f821cac41a3afa2`, Gemini Web, CapCut BV074_streaming 100%, âm gốc 0,3 và lời dẫn 1. Đã phục hồi thứ tự Gemini Web → ChatGPT Web → Google Dịch trên Rinachi.
- Lượt (14) chỉ dựng lại giọng cũ, trừ 20 credit. Đã loại khỏi phép so và dọn tệp sau khi kiểm tra âm AAC trùng bản (13). Lượt (15) tạo mới trừ 50 credit. Đã kiểm tra dự án tham chiếu chuyển sang WAV mới. SD chạy EXE ở hai thư mục thử riêng, không dùng lại kết quả. 11 WAV mới có thời điểm tạo và nội dung khác lượt đầu.
- Đọc mã 224 trong `film_review.renderer` (_ask, _dialogue_chapters, _complete_narration, render_film_review), voice_sentences và voiceover.renderer. Bản SD cũ dừng lấy câu ở câu dài hơn 34 tiếng trong lúc căn giọng. Năm phần 2, 4, 5, 8, 10 mất 1.289 tiếng so với lời đã duyệt. Phần 5 chỉ cần 75,24 giây trong khung 102,71 giây nhưng mất 327 tiếng. Đã sửa `editor/timeline_review.py` để giữ ranh giới câu và yêu cầu biên tập phần lời trước TTS. Tách kiểm tra câu khỏi bước rút khi WAV vượt 118% thời gian. Đổi phiên bản lưu tạm ở `editor/fast_artifacts.py`.
- Lượt cuối sửa lời trước TTS ở phần 5 và 10. Không phần nào bị rút sau TTS. 599 câu phụ đề hiển thị, mốc cuối 1.090,854 giây. Cùng 33.894 khung 480×200, 30 FPS. Giọng R / SD -12,1 / -12,1 LUFS. MP4 R / SD -12,1 / -12,0 LUFS.
- WAV gồm khoảng nghỉ. Rinachi 5.067 tiếng, 1.028,850 giây. SD trước sửa 2.714 tiếng, 560,971 giây. SD sau sửa 5.422 tiếng, 1.090,854 giây. Gemini viết độc lập mỗi lượt. Trị tuyệt đối chênh thời lượng phần trung bình 19,132 giây. Phần 1 dài hơn 60,068 giây, phần 8 ngắn hơn 52,550 giây. Giọng từng phần lệch tối đa 0,4 LU. Đã kiểm tra audio_continuity._smooth_join, hai lần nối sau phần 6 và 7 không có khoảng trống giữa mốc vì đã sát thời gian tiếp theo. Còn khác cách kể và tên riêng, ví dụ 金福 thành Kim Phúc / Jin Fu. Chưa nghe duyệt thủ công toàn phim. Không dùng bảng sửa tên hoặc hệ số bù theo phim.
- Release SHA-256 `9F0D668C2A51DE3FE21EA2BC9D5BCE5EB025CCFC0CE794395B74E649CA884276`, so 160/160 module đóng gói với nguồn, 89/89 kiểm thử đạt.

| Phần | Tiếng R / SD mới | R (s) | SD cũ (s) | SD mới (s) | SD mới − R (s) | Giọng LUFS R / SD mới |
|---:|---:|---:|---:|---:|---:|---:|
| 1 | 196 / 507 | 42,535 | 102,708 | 102,603 | +60,068 | -12,0 / -12,1 |
| 2 | 534 / 497 | 106,355 | 68,765 | 101,895 | -4,460 | -12,1 / -12,1 |
| 3 | 571 / 462 | 107,355 | 33,445 | 93,285 | -14,070 | -12,1 / -12,1 |
| 4 | 504 / 522 | 106,655 | 14,875 | 107,695 | +1,040 | -12,0 / -12,1 |
| 5 | 538 / 566 | 105,475 | 9,195 | 107,538 | +2,063 | -12,1 / -12,1 |
| 6 | 375 / 540 | 81,895 | 61,725 | 102,708 | +20,813 | -12,1 / -12,0 |
| 7 | 534 / 521 | 105,745 | 21,275 | 102,708 | -3,037 | -12,0 / -12,0 |
| 8 | 511 / 268 | 106,645 | 13,045 | 54,095 | -52,550 | -12,0 / -12,0 |
| 9 | 573 / 509 | 106,655 | 106,575 | 108,705 | +2,050 | -12,1 / -12,1 |
| 10 | 364 / 520 | 80,935 | 27,735 | 107,595 | +26,660 | -12,3 / -12,2 |
| 11 | 367 / 510 | 77,550 | 100,683 | 101,187 | +23,637 | -12,2 / -11,8 |

<a id="fe-web-224"></a>
## FE09, FE11, drawer và dịch Web · 31/12/2026

Bản Release 10:15:26, SD Studio.exe SHA-256 `F68AB95B591D351627C6B6018E9AB64AA81D199DD5D11625E79BAF985B423E17`. So mã biên dịch 160 module có nguồn trực tiếp trong editor và qt_video, bỏ đường dẫn biên dịch, khớp 160/160. Đã đọc mã 224 tại `Desktop\dichnguoc\studio_224` và phần speech_to_text đã được người dùng cung cấp ở dạng Python. Lượt này đối chiếu theo mã, không chạy Rinachi song song. Các nhận xét trong phần rà soát trước HT04 và đính chính HT04 ở dưới là trạng thái trước lượt sửa này.

| Nhóm | Mã 224 và thay đổi trong SD | Kiểm tra |
|---|---|---|
| FE09 | film_review.profiles, settings, renderer._ask. Sửa catalog và chỉ dẫn theo phim, hình ảnh và ẩm thực. Hai ID visual_scenes và visual_video_review cùng dùng quan sát hình ảnh kể cả khi Fast Edit chuyển cảnh thành SRT. Làm mới phiên bản bộ nhớ đệm lời dẫn. | Kiểm tra prompt cuối với ba ID hình ảnh và thử viết Review, Review tóm tắt bằng Gemini Web. Chưa chấm lời dẫn trên mọi thể loại. |
| FE11 | film_review.renderer._complete_narration và render_film_review. Tách ngưỡng chữ 115% khỏi ngưỡng giọng 118%. Bỏ đường hạ sàn 60%. Đo giọng đã tạo, thử rút lời và đọc lại tối đa hai lần khi vượt nhiều. Nhánh cho phép căn tốc độ vẫn có thể căn bản cuối. | Piper thật. Hệ số 1,115× cho đúng 3.680 ms. Với cửa sổ 2.792 ms, bản đầu 4,07 giây được rút còn câu kết và đọc lại thành 1.351 ms. Đây là thử giới hạn, chưa đánh giá khả năng giữ đủ ý trên phim dài. |
| 223-01, 223-02 | fast_edit.page.layout_drawer, fast_edit.ui.build trong bản 224. Bảng phải dựa trên body và vùng xem trước căn giữa. | Qt Windows 45/45 trường hợp đúng chiều rộng và không tràn ngang bảng phải. Đo thêm 10/10 lần kéo video ngang, dọc đúng tọa độ. |
| 224-02 đến 224-06 | web_health.failed, direct_voiceover.translate_direct, llm_translation.stage_requester, online_profiles.translate, online_parallel.AdaptiveWindow và ProviderGate.failed. Xem [bảng 224](#thay-doi-224). | Gemini Web khách thật 5/5 câu Anh → Việt. Giả lập mất kết nối, tài khoản vừa bị đưa vào thời gian chờ, hạn mức và giữ câu hợp lệ khi một tab lỗi. Chưa xác nhận nhịp từng tab và đăng nhập nhiều tài khoản thật. |

**Kiểm thử EXE** với cùng video mẫu tự tạo 640 × 360, SRT 5 câu và giọng Piper vi_VN-vais1000-medium. Chạy riêng 3 lượt Gemini Web và 3 lượt cục bộ với SRT Việt. Cả 6 tệp có 528 khung H.264 ở 24 fps, dài 22 giây, AAC 22,023 giây. Mức đỉnh dưới đây do FFmpeg volumedetect đo trên MP4 cuối.

| Lượt Gemini Web | Lời dẫn hoặc phụ đề | Đỉnh | Tệp trong bin/ht224/real224/exports |
|---|---|---|---|
| Review | 16,159 giây | −3,9 dB | train - Fast Edit.mp4 |
| Review tóm tắt | 13,974 giây | −3,7 dB | train - Fast Edit (1).mp4 |
| Lồng tiếng | spoken.srt đủ 5 câu, giữ mốc bắt đầu, kết thúc theo giọng | −3,9 dB | train - Fast Edit (2).mp4 |

**Nhật ký** trong bin/ht224. fe224b.log và revision224final.log ghi 78 + 39 kiểm tra đạt. frozen224.log ghi 36 bài chạy lại bằng mã trích từ EXE, không cộng trùng. Xem thêm ui224b.log, drag224.log, pace224.log, live224.log và local224.log.

<a id="ra-soat-ht04"></a>
## Rà soát trước HT04 · Rinachi 224 · 31/12/2026

Dấu ✅ xác nhận phần việc đã nêu trong từng dòng. Chỉ so sánh giao diện hoặc đọc mã chưa đủ để kết luận mọi trường hợp đều giống nhau. Các hàng 222, 223 và 224 là bảng chi tiết, không cộng lặp vào tổng 63 mục.

| Mã | Kết luận sau khi đọc lại |
|---|---|
| EV04 | Đúng về giới hạn nhập. Mã `rnv.py` và `edit_project_key.py` cần khóa được cung cấp hoặc lưu trước. Hai lần mở thành công trên máy đã cấu hình không chứng minh máy sạch tự mở được. Không gắn khóa của ứng dụng khác vào SD. EV05 vẫn hoãn. |
| FE09, FE11 | Đúng một phần. SD dùng ngưỡng 1,05 / 1,15 và hạ sàn tới 60% trong một số lần thử. `render_review_passages` vẫn kiểm tra giọng thật và căn tốc độ. `film_review.renderer._complete_narration` của 224 đo thời lượng, kiểm tra đuôi im lặng, thử rút lời và có đường trả văn bản sau khi hết lượt. Mã 224 tại dòng 32, 365 và 710 cho phép tỷ lệ 1,18 và truyền preserve_narration_pace=False. Nhánh khóa tốc độ mới truyền allow_speedup=False vào voiceover.renderer._fit_duration và báo ReviewPaceError khi vượt mốc. SD cũng có 1,18 ở bước căn âm. Không nhầm với 1,05 / 1,15 ở bước giới hạn chữ. |
| ST04, AI01 | Đúng về khác biệt với 224. SD đã giữ câu đúng và thử lại câu thiếu trong `dialogue_translation.py`. Còn kiểm tra và xử lý theo từng mục [224-02 đến 224-06](#thay-doi-224). Không áp quy tắc 90/180/300 giây cho mọi loại lỗi vì `WebHealth.failed` còn các nhánh khác. |
| FE04, FE05 | Bảng phải SD còn dùng 270 px hoặc một phần ba chiều rộng, tối đa 500 px. Bản 224 kế thừa 24% vùng body, giới hạn 270–340 px, mặc định 300 px. Còn thử căn preview, tọa độ kéo. [Chi tiết 223](#thay-doi-223). |
| MA04, MA05, EV02 | Giữ bằng chứng lần thử trước. Chưa thử lại MangaKatana, đo lại nét chữ truyện hoặc đo lại sai số màu chuyển cảnh trong đợt rà soát này. EV02 vẫn 🟨. |
| FE08, 222 | Có ghép lời theo khoảng nghỉ và giới hạn 600 ký tự, xử lý âm bằng khối 480 mẫu, ghi spoken.srt, lọc lời hát, kiểm tra nhiều cửa sổ, gói lời dẫn và chống lặp. Công cụ đo có đọc spoken.srt và .review-timing.json. 222-02 vẫn cần WAV đối chứng. Không tính đây là phép thử phim mới. |
| HT03 | Nhận xét còn WinForms đã cũ. Bản Release đã bỏ tiến trình dịch vụ, mở thử trực tiếp và qua 234 bài kiểm tra. Phần máy chủ thuộc HT06. |
| Hàng chờ | 223-01…03 và 224-02…06 chưa triển khai đầy đủ. TV05…08 đã xử lý trong [đợt kiểm tra 224](#tv58). Giữ các mục thử thực tế và mục tạm hoãn theo bảng bên dưới. |
| HT04 | [Đã kiểm thử bản Release](#ht04-224). Đã chụp giao diện Phụ đề đang hoạt động của 224. Hai module `transcript.page` và `srt.workspace` có trong bản 224 nhưng không được đăng ký trong `StudioHub._build_pages` hoặc `navigate`. Không nhầm với nút dịch tự động trong Auto. |

### Đối chiếu bản đính chính sau khi hoàn thành HT04

| Hạng mục | Kết luận và căn cứ |
|---|---|
| Bản Release | Nhận xét lúc 09:07 đã cũ. Sau khi build HT04 lúc 09:50:29, so 160 module Python có trong gói và có tệp nguồn trực tiếp ở editor hoặc qt_video. Cả 160 trùng sau khi bỏ đường dẫn biên dịch. Kiểm tra này không bao gồm mọi tài nguyên ngoài EXE. |
| FE09 · Hồ sơ | Đúng về khác biệt. Catalog SD có 3 hồ sơ, ghi chú chinese_movie_story dài 199 ký tự. Mã 224 có hướng dẫn chung dài hơn trong film_review/profiles. Chưa thể suy ra chất lượng lời dẫn chỉ từ độ dài ghi chú. |
| FE09 · Đọc cảnh | Đã xác nhận lệch ID trong review_direction. Edit Video đặt source=visual nên bỏ chỉ dẫn phim thoại. Fast Edit tạo visual-scenes.srt, gọi auto_worker.review rồi workflow_review.create với source=subtitle. Thử hàm trong EXE với visual_scenes trả 430 ký tự hướng dẫn phim thoại, với visual_video_review trả 0. Cần thống nhất ID và kiểm tra cả prompt cuối. Chưa sửa trong HT04. |
| FE11 · Nhịp | Đối chiếu bytecode 224 tại film_review/renderer dòng 365, 705–713 và voiceover/renderer dòng 295–308. Không có quy tắc luôn khóa tốc độ trong luồng Review này. Ngưỡng 1,18 là điều kiện nhận thời lượng cùng kiểm tra kịch bản. Chưa kết luận thuật toán thử lại, giới hạn chữ và tốc độ cuối hai bên giống nhau. |
| ST04 · Phục hồi câu | Thử unpack trong EXE với 2 câu. L002 giữ đúng vị trí thứ hai, ID trùng bị loại. Mảng JSON không ID được nhận khi đủ 2 phần tử, mảng thiếu bị loại. Kiểm tra chữ Hán chỉ áp dụng nguồn Trung/Nhật sang Việt, phát hiện sao chép tiếng Anh cần ít nhất 4 từ. translate_indices đưa câu lỗi lên đầu, sau ba lượt có thể tách nhóm rồi thử tiếp. Cần kiểm tra câu lỗi kéo dài có trì hoãn các lô sau hay không. |
| AI01 · Phiên Web | Thử _health trong EXE với trạng thái giả. Bốn lỗi thường liên tiếp của tài khoản cho 0/60/60/60 giây, khách 0/15/15/15. Rinachi 224 cho tài khoản 0/90/180/300 theo WebHealth.failed dòng 139–149. Quota, xác minh và phiên khách có nhánh riêng. Chưa thử sự cố tài khoản thật. |
| EV04 | verify-release-221.log ghi PASS cho LayersAB221.rnc và TestLayers221.rnc khi đã có khóa. Log còn lỗi ffprobe ở bước sau. Chỉ dùng hai dòng PASS để xác nhận mở dự án. |
| MA04, MA05 | Không có kết luận mới về sai logic. Các ghi chú thử lại tải và chênh nét chữ là giới hạn của lần đo cũ, không dùng chúng làm bằng chứng lỗi triển khai. |

<a id="ht04-224"></a>
## HT04 · Soạn lời thoại và biên tập SRT thủ công · 31/12/2026

| Phần | Đối chiếu Rinachi 224 và SD Studio |
|---|---|
| Đường mở | Thanh bên Rinachi 224 chỉ mở `features.subtitle_editor.page.SubtitleEditorPage` khi chọn Phụ đề. Không thấy hai trang thủ công được đăng ký ở `StudioHub._build_pages`, `StudioHub.navigate` hoặc nhập từ module khác. Đã chụp trang Phụ đề đang chạy, chưa có ảnh trực tiếp của hai trang ẩn trên Rinachi. SD giữ nhấp trái như trước, nhấp phải nút **Phụ đề** để chọn công cụ. Lối mở mới này dành riêng cho SD. |
| Soạn lời thoại | Đọc `features.transcript.page.build`, `StudioHub._page`, `_card`, `open_local_file` và `save_text`. Chọn video hoặc âm thanh, yêu cầu trình phát mặc định mở tệp, nhập thủ công, kiểm tra nội dung và xuất TXT có BOM. SD giới hạn tệp mở bằng ứng dụng ngoài vào các đuôi media, không mở tệp thực thi. |
| Biên tập SRT | Đọc `SubtitleWorkspace` từ khởi tạo, chọn đích, nạp nguồn, làm mới, sửa từng bản, chọn nơi lưu tới xuất và ghi Kho. Mặc định nguồn Trung, đích Việt. 16 ngôn ngữ, 5 loại nội dung. Hai lựa chọn nguồn và loại nội dung không tự gọi AI. Chỉ xuất các bản đủ câu, tên `<tên gốc>.<mã>.srt`, mặc định cạnh tệp gốc. Đăng ký Kho phụ đề. SD hỏi trước khi thay tệp đã có. |
| Giao diện | Đối chiếu `tab_art.TabHero`, `studio_hub._field`, `_path_row`, `_button` và `_stamp`. Banner 178 px, icon chọn, phát, lưu 20 px. Hộp sửa 1040 × 660, hàng 62 px, cột đầu 175 và 365 px chỉ đọc, cột Bản dịch sửa được. Giữ bản nháp theo ngôn ngữ trong phiên làm việc. |
| Mốc thời gian | Đọc `subtitles._seconds`, `import_srt`, `export_srt` và `SubtitleEditDialog.translated_lines`. Nhận dấu chấm hoặc phẩy, mốc mili giây, nội dung nhiều dòng. Không dùng ngưỡng 20 ms của trình chỉnh timeline. Xuất UTF-8 BOM theo thứ tự thời gian. |
| Đề xuất để sau | Mã 224 chỉ xóa bản nháp khi số câu thay đổi. Đổi sang phim khác có cùng số câu có thể giữ nhầm bản dịch. SD giữ quy tắc này. Cân nhắc hỏi lại theo tệp và mốc thời gian ở đợt cải tiến sau. |
| Bản đóng gói HT04 | Đã build bin/Release/SD Studio.exe lúc 09:50:29 ngày 31/12/2026, đối chiếu module và ảnh nền trong gói. Đã mở trang biên tập SRT qua menu chuột phải trên EXE. Đã kiểm tra cả hai trang với mã trích từ EXE ở 1730 × 943. 18 bài công cụ và điều hướng, 224 bài hồi quy đều đạt. Nhật ký trong bin/ht224 gồm ht04-final.log, ht04-regression.log và ht04desk.log. |
| Dữ liệu thử | Đã xuất loi-thoai.txt UTF-8 BOM với WAV mẫu 6,06 giây. Hộp chọn tệp và lệnh gọi trình phát ngoài được mô phỏng, chưa nghe thủ công. Đã nhập lời dịch mẫu vào bảng Qt, xuất compare212.en.srt và compare212.ja.srt, bỏ qua bản Pháp thiếu câu, xác nhận lưu vào Kho thử. Giữ đúng 500–3500, 4000–5800 và 6500–9500 ms. Kiểm thử riêng cả 16 mã ngôn ngữ bằng dữ liệu kỹ thuật. Tệp và ảnh transcript.png, srt.png, dialog.png ở bin/ht224/ht04-check. |

<a id="ht03-224"></a>
## HT03 · Cửa sổ và tiện ích hệ thống Qt · 31/12/2026

| Phần | Đối chiếu và phạm vi |
|---|---|
| Mẫu 224 | Mở trực tiếp Rinachi 1.0.0.224, chụp và xem Cập nhật, Lịch sử phiên bản, Hỗ trợ, Tài liệu hỗ trợ và Account. Đọc các hàm trong `studio_hub`, `bootstrap/update_monitor`, `features/system_tools/{support_dialog,account_dialog,sidebar,usage_panel}` và `system_metrics` từ `Desktop/dichnguoc/studio_224`. Không gọi dịch vụ của Rinachi trong SD Studio. |
| Khung chính | `desktop_main.Desktop` tự khởi tạo trang, nhận lệnh, báo thay đổi thiết lập và chờ tác vụ khi đóng. Bỏ phụ thuộc tiến trình WinForms, bỏ biên dịch C# và bỏ tệp dịch vụ khỏi danh mục đóng gói mới. Giữ mã cũ để tra cứu. Các lệnh thử chuyên biệt của WinForms không còn được chuyển tiếp. |
| Thanh bên | 190 px mở rộng, 64 px thu gọn, nút thu gọn rộng 44 px. Windows API đọc CPU, RAM, lưu lượng mạng mỗi 2 giây. GPU dùng PDH. Không tính tốc độ từ bộ đếm của card mới kết nối. |
| Cập nhật | `UpdateDialog` 610 × 355, lịch sử 620 × 480. Đọc phiên bản của SD Studio, xem thông tin phát hành và kiểm tra lại. Danh mục phiên bản chỉ cung cấp thông tin. Chỉ trình cập nhật của bản cài SD có quyền áp dụng bản đã xác minh chữ ký. |
| Hỗ trợ | `SupportDialog` 925 × 680, tối thiểu 660 × 480, tài liệu 820 × 620 có 3 tab, sao chép tab đang mở. Hỗ trợ tài liệu cục bộ và kênh HTTPS tùy chọn, tối đa 12 liên hệ, giới hạn phản hồi 384 KiB, chờ 6 giây, hủy khi đóng. |
| Account | 660 × 650, rộng tối thiểu 510 px, hai thẻ Credit dùng dấu SD và bốn tab. Giữ lối vào Thiết lập chung từ hồ sơ cục bộ. HT06 đang hoãn nên số dư và quyền trực tuyến chưa xác định. Các nút liên quan giao dịch, đăng xuất và làm mới tài khoản bị vô hiệu hóa. |
| Giới hạn | Chưa có máy chủ SD để đối chứng cập nhật có ký qua mạng, lịch sử phát hành, nội dung hỗ trợ trực tuyến và tài khoản thật. Không lấy phiên, số dư, logo hoặc địa chỉ máy chủ của Rinachi. Chưa chạy trên máy Windows thứ hai. |
| Kiểm thử HT03 | Đã so mã đóng gói với nguồn, chuyển dịch vụ cũ từ Release sang `bin/ht224/retired-ht03` để có thể khôi phục, chạy EXE trực tiếp và mở cả ba cửa sổ. 10 bài kiểm thử HT03 và 224 bài hồi quy đạt. Kiểm tra các module từ EXE, gọi trực tiếp EXE với `--test-update`, `--download`, `--qt-video-query`. Tải clip MP4 từ máy chủ thử cục bộ, kiểm tra từng byte và giải mã FFmpeg. Thử lỗi tải, tải lại và hàng đợi song song bằng dữ liệu tạm. |
| Bằng chứng | Trong `bin/ht224` có `ht03-final.log`, `ht03-regression.log`, `ht03-download.log`, `ht03desk.log` cùng ảnh Qt Windows của các cửa sổ `update-ht03.png`, `support-ht03.png`, `documents-ht03.png`, `account-ht03.png`. Kiểm tra nút không chồng nhau ở kích thước nhỏ. Qt offscreen trên máy này thiếu phông, chỉ dùng ảnh Windows để đối chiếu. |

<a id="auto-audit224"></a>
## Auto · Rà soát mã và giao diện 224 · 31/12/2026

Đối chiếu màn hình Rinachi 224 đang chạy ở 1920 × 1032 với giao diện SD Studio. Ảnh liên kết dưới đây là của SD Studio. Đọc mã 224 trong `Desktop\dichnguoc\studio_224\features\automation` và `v2`, từ thao tác trên màn hình đến dữ liệu đưa vào tiến trình xử lý.

| Trạng thái | Phần đối chiếu | Kết quả |
|---|---|---|
| ✅ | [Quy trình](bin/ht224/desktop-home.png), [kho mẫu](bin/ht224/final-templates.png), [sơ đồ 8 khối](bin/ht224/desktop-editor.png) | Đối chiếu `page.GraphView`, `GraphScene.nearest_input_port`, `ui_icons`, `redesign.TemplateDialog`. Sửa icon, nhóm khối, kéo thả đúng vị trí, bắt cổng tương thích trong 34 px và Ctrl + lăn chuột để thu phóng. |
| ✅ | [Hàng đợi](bin/ht224/queue-filled.png), [lịch](bin/ht224/plan-filled.png), [lịch sử](bin/ht224/history-filled.png) | Kiểm tra với dữ liệu mẫu và thanh cuộn. Đối chiếu `ui.Controller.tick/enqueue/save_plan`, `scheduling.identity/due/mark` và `page.AutomationWorkspace._schedule_config`. Sửa lịch [định kỳ](bin/ht224/inspect-schedule-0.png), [ngày](bin/ht224/inspect-schedule-1.png), [tuần](bin/ht224/inspect-schedule-2.png), [tùy chọn](bin/ht224/inspect-schedule-3.png). Đổi vị trí khối không làm mất nhận diện lịch. Thử một mốc đến hạn rồi kiểm tra lại, chỉ chạy một lần. |
| ✅ | Luồng dữ liệu của 36 mẫu | Đối chiếu `templates.make_recipe`, `validation.runnable_graph`, `engine.execute_workflow`, `operations.task_profile`. Kiểm tra cấu trúc cả 36 mẫu. Sửa nhánh kích hoạt, gom kết quả nhánh điều kiện, nguồn bộ/tập, ưu tiên SRT sẵn có và tương thích dữ liệu cũ. Chưa chạy xuyên suốt cả 36 mẫu với dịch vụ thật. |
| ✅ | [Video đầu vào](bin/ht224/final-video.png), [lồng tiếng](bin/ht224/final-dub.png), [kết xuất](bin/ht224/final-render.png) | Đối chiếu `configuration.configure`, `workflow._transcode/_render_projects`, `library_sources`, `library_output`. Sửa thứ tự tự nhiên, ghép SRT theo tên, tắt tiếng gốc ở mức 0, thông số giọng đọc, phụ đề ghi lên hình, định dạng và thư mục xuất. |
| ✅ | [Kiểm thử Release](bin/ht224/auto224-final.log) · [Media](bin/ht224/auto224-media.log) · [Tích hợp](bin/ht224/auto224-desk.log) | Đạt 224/224 bài kiểm thử hồi quy liên quan, gồm Auto và các mô-đun dùng chung. Chạy mô-đun Qt lấy từ EXE qua chương trình thử và worker thật. Chạy hai video + SRT đảo thứ tự, kiểm tra hai kết quả khi bỏ qua STT, xuất và giải mã MP4/MOV/MKV/WebM. Chạy thêm Kho → dự án → xuất → lưu Kho, STT âm thanh thật và lồng tiếng tạo MP4 có AAC. |
| 🧪 | [Đăng video](bin/ht224/final-youtube.png) và máy khác | YouTube, Facebook, TikTok và API ở chế độ thử. Chưa xác thực OAuth hoặc đăng công khai. SD yêu cầu xác nhận riêng khi đăng thật, chưa hỗ trợ đăng thật theo lịch. Chưa thử Windows thứ hai. |
| ✅ | [Chờ lượt tiếp theo](bin/ht224/waiting224.png) | Đối chiếu `ui.Controller.toggle_mode/run_current/tick/finished/stop_mode` và `ActiveView.finish`. Bật Auto từ sơ đồ xử lý khối Bắt đầu, giữ khóa chỉnh sửa và chờ lịch hoặc hàng đợi. Bài thử thêm việc sau lượt đầu, kiểm tra thực thi đúng một lượt rồi tắt và mở khóa. Khi đến hạn trong lúc bận, lịch vào hàng đợi đúng một lần. |
| ✅ | [Giọng và hồ sơ clone](bin/ht224/profile224.png) | Đối chiếu `configuration.configure/save_voice` và `operations.task_profile`. Chọn nguồn, ngôn ngữ, giọng hoặc nhập mã. Hồ sơ chọn theo mã cục bộ, không lưu đường dẫn máy vào sơ đồ. Kế thừa Thiết lập chung khi không tùy chỉnh. Kiểm tra ba khối TTS, Lồng tiếng, Review, đầu vào hồ sơ bị thiếu và đổi nguồn. [Thử VieNeu](bin/ht224/auto224-profile.log) với mẫu Windows tổng hợp dài 6,04 giây, xuất WAV mono 24 kHz 16 bit dài 3,20 giây. |

### Đề xuất sau Auto · Chưa triển khai

| Ưu tiên | Ý tưởng khác Rinachi | Lý do và cách kiểm chứng nếu được duyệt |
|---|---|---|
| 1 | [ ] Xem trước các mốc chạy tiếp theo khi sửa lịch | Giúp phát hiện trùng giờ và nhầm ngày trước khi bật. So từng mốc hiển thị với nhật ký chạy thử theo ngày, tuần và danh sách ngày riêng. |
| 2 | [ ] Xem trước danh sách ghép video và SRT trước khi đưa vào hàng đợi | Giúp nhận ra tập thiếu phụ đề hoặc nhiều tệp trùng tên. Thử với tập 2, tập 10, tệp trùng và tệp thiếu. |

<a id="auto-layout224"></a>
## Auto · Đối chiếu bố cục và thanh cuộn 224 · 31/12/2026

Đã mở và chụp trực tiếp các màn hình Quy trình, Hàng đợi, Lịch chạy, Lịch sử và sơ đồ 8 khối có YouTube của Rinachi 224 để so với SD Studio ở 1920 × 1032. Đọc mã trong `studio_224/features/automation` gồm `page.NodeItem`, `EdgeItem.update_path`, `AutomationWorkspace.fit_graph`, `redesign.AutoRedesign` (build_activity, refresh_home, resize_tools), `v2.ui.Controller` (table, sync_options, refresh_queue, refresh_history, arrange) và `v2.templates.make_recipe`.

| Vị trí | Đã xử lý |
|---|---|
| [Hàng đợi](bin/ht224/desktop-queue.png) và [Lịch chạy](bin/ht224/desktop-schedule.png) | Tiêu đề và thao tác nằm ngoài khung. Hai nút, hai ô tích, nhãn và ô số nằm trên cùng hàng trong khung. Hàng bảng 44 px, tiêu đề 34 px, cột tối thiểu 80 px. Giới hạn thử lại theo gốc 0–5, cấu hình cũ lớn hơn 5 được đưa về 5. Hồ sơ mới mặc định bỏ tích Bỏ qua phần đã xử lý. |
| [Lịch sử](bin/ht224/desktop-history.png) | Một bảng chính với hai nút ở đáy. Khi chưa chọn lượt, khóa nút tiếp tục và mở thư mục trên đầu. SD giữ chi tiết bước qua nhấp đúp. Credit vẫn để trống vì SD dùng chế độ cục bộ. |
| [Quy trình](bin/ht224/desktop-home.png) và [Sơ đồ](bin/ht224/desktop-editor.png) | Sắp lại thẻ và thanh công cụ, thu gọn dưới 1250 px, tách thanh tên và thao tác dưới 1150 px. Cột trái 155–230 px, phải 245–350 px. Khối rộng 300 px, cao theo số cổng với bước 28 px và tối thiểu 132 px. Nút vừa khung giới hạn 100%. Giữ tọa độ đã lưu. |
| [Bảng có dữ liệu thử](bin/ht224/history-filled.png) | Thử danh sách 15 quy trình, 32 mục chờ, 26 lịch và 41 lượt, cuộn và chọn dòng. Thử 34 loại khối ở cột thông số 245 px. Chưa khẳng định mọi phông và icon trùng từng pixel. |
| Rãnh thanh cuộn | Bổ sung nền cho hai phần rãnh ở trước và sau con trượt trong các kiểu của Phụ đề dùng chung với Auto, Trợ lý, Sản xuất truyện, Thiết lập chung, chọn Kho, Sửa ảnh, Tài nguyên và Giao diện. Bổ sung quy tắc riêng cho trang Tải video khi mở độc lập. Trước đây trang này nhận nền tối từ cửa sổ chính, còn quy tắc của hộp chọn tập Phim truyền hình chỉ áp dụng trong hộp đó. |
| Kiểm tra cuộn | `test_scrollbar_styles.py` dựng riêng các bộ kiểu của 17 mô-đun, lấy mẫu rãnh ở đầu, giữa và cuối, kể cả thanh ngang có kiểu riêng và phần ghi đè ở Fast Edit và Tải video. `test_automation_page.py` gửi sự kiện con lăn vào 3 bảng, kiểm tra dòng chọn và khả năng cuộn tới dòng cuối. Chưa kiểm mọi cửa sổ, chủ đề và tỉ lệ DPI trên máy khác. |

Bản Release 08:36:42 đã đối chiếu mã đóng gói của 22 mô-đun với mã nguồn. [216/216 bài kiểm thử đạt](bin/ht224/layout-final.log), gồm kiểm tra lại tệp đã xử lý khi bật và tắt tùy chọn bỏ qua. Thử thêm 4 bài về cuộn và bố cục từ mã nguồn ở từng mức phóng đại Qt 125%, 150%, 200% trên cùng máy. Chạy video thử ở chế độ không đăng trên YouTube, Facebook, TikTok và API. Ảnh bảng có dữ liệu mẫu khi cuộn gồm [Hàng đợi](bin/ht224/queue-filled.png), [Lịch chạy](bin/ht224/plan-filled.png), [Lịch sử](bin/ht224/history-filled.png).

<a id="anh-au03-224"></a>
## Sửa ảnh và AU03 · Rinachi 224 · 31/12/2026

| Phần | Đã đối chiếu và triển khai | Kiểm tra còn lại |
|---|---|---|
| Sửa ảnh | Mở bản gốc, xem bố cục, nhóm nút, thanh công cụ và lớp. Đọc MiniImageEditorDialog, _CanvasSizeDialog, ImageEditorCanvas, LayerDocument, ImageLayer, apply_adjustments, tách nền và SnapshotPreviewDialog trong mã 224. SD có trình Python Qt riêng ở thanh trên, Kho ảnh và ảnh chụp từ Fast Edit, Edit Video. | Chưa so từng pixel, từng mẫu chữ hoặc độ chính xác tách nền trên ảnh tóc và nền phức tạp. |
| Công cụ | Di chuyển, chọn vùng, cọ, tẩy, sao chép, tách nền, chữ, cắt, màu và bộ lọc, hình và làm mờ. Kéo, đổi kích thước, khóa, ẩn, đổi thứ tự, trộn lớp, hoàn tác và làm lại. Lưu PNG, JPEG, WebP và thêm vào Kho. | Đã bổ sung [Soạn lời thoại và SRT đa ngôn ngữ](#ht04-224). |
| Đăng video | So giao diện Auto và bảng YouTube trên Rinachi 224. Đọc AutomationWorkspace._youtube_config, _social_publish_config, publishing_help, cover_upload, YouTubeConnectWorker.run, upload_video, upload_tiktok và upload_facebook_reels. Bổ sung hướng dẫn 5 tab, chọn ảnh từ đĩa hoặc Kho, lưu thông tin đăng nhập trong kho bảo mật Windows, tách khỏi tệp chia sẻ quy trình. | Chưa xác thực kênh thật hoặc tạo bài đăng trên các nền tảng. |
| YouTube | Chọn kênh, quyền xem, hẹn giờ, thẻ, trẻ em, nội dung AI và ảnh bìa. Thử gián đoạn HTTP 503 sau 8 MiB, tiếp tục theo vị trí máy chủ đã nhận, kiểm tra nguyên vẹn video, chỉ khởi tạo một phiên. | Hai kênh OAuth dùng dữ liệu mô phỏng. Chưa thử hết hạn phiên tải thật. |
| TikTok | Lấy quyền xem theo tài khoản, bật tắt tương tác, nội dung thương mại, AI và thời điểm bìa. Thử mốc 505 ms, từ chối mốc cuối video. Tệp không quá 64 MiB gửi một khối. Mẫu lớn hơn 64 MiB gửi 7 khối, đối chiếu toàn bộ dữ liệu. | Cần đối chứng trạng thái xử lý thực tế sau khi nền tảng nhận video. |
| Facebook và API | Page ID, Graph API, bản nháp hoặc xuất bản, gửi bìa trước khi hoàn tất Reel. Thử lỗi ảnh bìa và xác nhận dừng trước bước hoàn tất. Thử gửi multipart tới API riêng. | Chưa xác minh quyền Trang thật và máy chủ API của người dùng. |

- Dữ liệu thử do FFmpeg tạo trong thư mục tạm. Kiểm tra truyền video qua HTTP trên máy này, chuyển địa chỉ đích về 127.0.0.1 và mô phỏng phản hồi, OAuth cùng kho mật khẩu. Không gửi video lên dịch vụ thật. Bật đăng thật cần xác nhận từng lượt.
- Ảnh kiểm tra [Chỉnh sửa ảnh](bin/ht224/layer.png), [Cọ vẽ](bin/ht224/brush.png), [YouTube](bin/ht224/youtube.png), [TikTok](bin/ht224/tiktok.png), [Facebook](bin/ht224/facebook.png).
- Đọc lại các hàm `_extract_border_palette`, `_flood_mask_from_seeds`, `_feather_alpha_mask` và `remove_background_color` của 224. Đã sửa cách lấy tối đa 5 cụm màu từ dải biên, xét độ chênh từng cặp điểm ảnh, chọn màu theo trung vị 3×3 và xử lý viền. Giữ độ trong suốt có sẵn. Cần Pillow khi đóng gói, máy dùng bản Release không phải cài thêm thư viện này.
- Đối chiếu `_social_publish_config.update_tiktok_token`. Khi đổi mã, xóa lựa chọn đang hiển thị và khóa quyền xem tới khi tải lại hoặc bỏ thay đổi. Chặn đăng bằng kết nối cũ. Xuất và nhập tệp quy trình đều loại bỏ thông tin kết nối và tắt đăng thật.
- Nhật ký giữ mã bài, đường dẫn hoặc trạng thái đang xử lý khi có. Nếu bìa thay đổi trong lúc YouTube tải dở, không dùng lại phiên trước hoặc tự đăng lần hai. SD giữ tùy chọn Facebook bản nháp và bước xác nhận đăng thật.
- Release 08:12 ngày 31/12. So 14 mô-đun với mã nguồn và kiểm tra gói xử lý ảnh trong EXE. [210/210 kiểm thử đạt](bin/ht224/au-tests.log) khi nạp mô-đun từ EXE và chạy worker trên đĩa. Từ Desktop Qt mở Sửa ảnh, tạo bìa 1280×720, chạy video 3 giây qua YouTube, Facebook, TikTok, API riêng trong chế độ thử, kiểm tra trạng thái trong lịch sử. 10 ca truyền tệp chạy lại riêng bằng runtime Auto.
- [Kiểm tra truyền tệp trong môi trường chạy Auto](bin/ht224/transport.log).

<a id="ht-au224"></a>
### Giao diện, Dọn rác và AU02 · Rinachi 224 · 31/12/2026

Đã xem trực tiếp hai hộp thoại, sơ đồ Auto và bộ chọn Kho trên Rinachi 224. Đọc mã 224 trong Desktop/dichnguoc theo từng hàm. SD Studio chạy độc lập. Không dùng tệp hoặc tiến trình Rinachi trong lúc chạy.

Release 31/12 lúc 07:14. Đã kiểm tra 9 module đóng gói khớp mã nguồn, chạy 189 kiểm thử đạt, thử giao diện với hồ sơ tạm và module từ EXE. Auto gọi lệnh tải bằng bản Release. Nhật ký và ảnh thử ở `bin/ht224` trên máy phát triển.

| Trạng thái | Đối chiếu mã 224 | Thực hiện và cách kiểm |
|---|---|---|
| ✅ | `appearance_dialog.AppearanceDialog`, `theme_presets`, `theme_preview`, `ui_theme` | Python Qt. Chọn bảng màu, xem trước, chỉnh nền và màu nhấn, chọn phông, khôi phục mặc định. Đã lưu Dracula, mở lại rồi khôi phục trong hồ sơ thử. Phông dự phòng Segoe UI nếu thiếu Nunito. Chưa so màu từng nét tự vẽ trên mọi trang. |
| ✅ | `storage.scan_storage`, `clean_storage`, `storage_dialog._paths_in_use`, `StorageDialog._update_selection` | Chọn cache, bỏ chọn, chi tiết, quét lại, dừng, xác nhận trước khi dọn. Dự án chỉ thống kê. Kiểm tra lại tệp bị thay đổi, đường dẫn liên kết, tệp đang dùng và tuổi tệp tải dở. Dọn thật 8 KB cache thử, kiểm tra video thử vẫn còn. Không dọn dữ liệu người dùng. |
| ✅ | `StorageDialog._metric` và `_render` | Đo độ rộng tên và số kèm đơn vị theo phông thật. Tính lại ngay trong lần cập nhật dữ liệu, tự chia 2 hàng khi không đủ chỗ. Kiểm tra ảnh ở 100%, 125%, 150% và số dài đến 1023,9 TB. |
| ✅ | `library_sources.resolve_videos`, `operations._series/_episode`, `engine._select_source`, `library_output._save/_take` | Nguồn bộ Hongguo và Huolong, dải tập, chất lượng. Chọn nhiều tệp từ Kho, đối chiếu tên SRT, từ chối trùng, lưu qua tệp tạm và kiểm tra kết quả trước bước tiếp theo. Quét 191 tập Hongguo và 800 tập Huolong. Tải tập 1 Hongguo 7717682679008742424, HEVC 140,267 giây và AAC 140,272 giây. Render và lưu hai video H.264 dài 3 giây. |
| ✅ | `active_view.ActiveView`, `lock.AutomationLock`, `speech_monitor.SpeechMonitor.upstream_stages` | Khi chạy hiển thị sơ đồ, bước, thời gian, nhật ký và tiến độ thật, khóa thao tác chỉnh sửa rồi mở lại. Nhận dạng WAV 6 giây ra SRT. Lồng tiếng cục bộ bằng Windows từ SRT có sẵn, bỏ hai bước nhận diện và dịch, xuất MP4 H.264/AAC. |
| 🧪 | Đối chứng bổ sung | Chưa chạy quy trình trên dữ liệu người dùng của Rinachi, chưa đối chiếu từng điểm ảnh khi đổi phông, chưa thử tải từng tập Huolong hoặc đăng mạng. Giữ AU03, AU04 và các phần còn lại của HT03, HT05 ở trạng thái riêng. |

<a id="ai04-224"></a>
### AI04 · AI MCP · 30/12/2026

| Phạm vi | Đối chiếu và kết quả |
|---|---|
| ✅ Rinachi 224 | Tạm bật và lưu AI MCP, giữ nguyên Tự thực hiện. Gõ bằng Enter khi chưa có khóa. “Mở Kho video” mở Kho trực tiếp, “Mở Kho” hiện yêu cầu thiết lập API. Đã tắt lại AI MCP, lưu và kiểm tra nút trên thanh công cụ về trạng thái ban đầu. |
| ✅ Mã 223 | Đọc mã lệnh Python trong `Desktop\dichnguoc\studio_223\features\ai_mcp`. Đối chiếu `dialog.AiMcpDialog.send/open_video_library_command/sync_shared_connection/update_busy_feedback/set_input_task`, `shared_sources.shared_source_order/load_shared_connection/request_shared`, `tools.McpGateway.handle/GuiTools._execute/safe_widget/inspect_ui`, `context_budget.initial_tools`, `agent.AgentWorker.execute_single/wait_for_input`, `privacy.public_data/scrub_text`, `reply_recovery.cacheable/saved_result_reply`. |
| ✅ Python Qt | Cửa sổ chat, biểu tượng, trạng thái API, nút Thiết lập AI, thời gian chờ, Nhật ký, hỏi bổ sung, xác nhận, Dừng. Giữ thêm lệnh tắt “Mở Kho” của SD. Chọn API chỉ định hoặc lần lượt nguồn API đang bật. Không tự đổi sang Gemini Web hoặc ChatGPT Web. |
| ✅ Công cụ | 54 công cụ đăng ký trong `mcp_gateway.py`, 47 lệnh nhanh trong `ai_agent.py`. JSON-RPC nội bộ, kiểm tham số và nhóm theo trang, yêu cầu thêm công cụ, thăm dò 30 ms, chặn phản hồi đến sau khi hủy, ghi nhận thao tác đã thực hiện để tránh lặp khi mất phản hồi. Che khóa, cookie, token và chữ ký trong dữ liệu có cấu trúc. Không mở cổng mạng điều khiển. |
| ✅ Release | Đối chiếu 56 module đóng gói với mã nguồn. 173 kiểm thử đạt, gồm 23 bài AI04. API mô phỏng qua localhost có lượt hỏi bổ sung và điền nháp TTS, kiểm thử gọi công cụ và quay về JSON. Không tính là gọi nhà cung cấp thật. |
| ✅ Thử tại máy | Chạy Qt từ mã đóng gói của Release bằng hồ sơ tạm, kiểm tra hai lệnh Kho qua Enter. MCP chọn WAV, bài thử bấm xác nhận STT, Whisper base nhận dạng WAV 6,06 giây thành SRT. Xuất nháp TTS bằng Piper được WAV 2,728 giây ở 22.050 Hz. Đổi nội dung phụ đề giữ mốc 100–960 ms. Mở mẫu Auto, thêm và sửa ghi chú. Fast Edit thêm MP4, chặn trùng và chọn Review tóm tắt. |
| ✅ Edit Video | Sửa lỗi chuyển đường dẫn chuỗi thành `Path` khi chèn MP4 từ Kho. Kiểm tra tiến trình Edit Video của EXE, nhập MP4 3 giây, thêm chữ, tua, cắt, di chuyển, chỉnh kiểu chữ, tắt tiếng, hoàn tác và làm lại, thêm lớp, lưu rồi đọc lại cả MP4 và chữ (bắt đầu 900 ms, dài 4.200 ms, màu #FFBB00). |
| ✅ Hội thoại và icon | So sánh 27/27 tệp .pyc AI MCP của 223 và 224 đều khớp. Đọc thêm `AiMcpDialog.disable/open_chat/clear_chat/stop/bubble/shutdown` và `ChatLauncher.set_unread/reposition`. Đã mở, đóng bằng Yes rồi mở lại trên 224. Bản Qt giữ cửa sổ, tin nhắn, giờ gửi, nút Thiết lập AI và trạng thái Nhật ký trong cùng phiên. Đóng dừng tác vụ của trợ lý. Thu nhỏ giữ tác vụ và hiện nút AI 62 px cùng số chưa đọc. Clear xóa hội thoại, nhật ký và kết quả tạm. Không ghi hội thoại ra đĩa. |
| ✅ Tác vụ theo mã | Đối chiếu `GuiTools.start_job/_execute/cancel_jobs`. Trả job_id, chờ tối đa 120 giây, kiểm tra kết quả, dừng và giới hạn 30 lượt. Nhận dạng trực tiếp bằng model đã cài, dịch nhiều câu, khớp số câu và nguồn khi áp dụng. Trên Edit Video dùng `format_subtitle_cues` theo chiều rộng dự án với 1–3 dòng, mặc định 1. Mã 223 dùng kết quả STT có mốc ở luồng này, không có công cụ OCR riêng trong danh sách AI MCP. |
| ✅ Auto và Fast Edit | Đối chiếu `validate_workflow` và `_execute`. Kiểm tra ID, kiểu dữ liệu, cổng, chu trình và giới hạn 200 khối/1.000 cạnh. Nạp đồ thị thử, nối TTS sau văn bản, sửa/xóa khối. Fast Edit đọc hàng đợi, sửa theo lô, chọn mẫu, mở ngăn, đặt lại và gọi luồng xử lý, xuất SRT/MP3 qua giao diện. Đã thử Review tóm tắt, 48 FPS, tốc độ 1,25 và ngăn Xuất với MP4 3 giây. |
| ✅ Timeline nâng cao | Hỗ trợ đặt mốc clip, thuộc tính hình, chữ, âm thanh, cắt, tách nền, đổi tên và âm lượng lớp, tách/xóa clip, gỡ lớp trống và gọi hộp chức năng. Đã thử đổi tên, gain 1,4, cắt trái 15%, opacity, căn phải, giãn dòng, chia chữ, chèn kết quả STT và đọc lại dự án. |
| 🧪 Còn kiểm chứng | Bản dịch thử tại localhost trả dữ liệu cố định, chia thành hai đoạn từ 500 đến 6.500 ms không chồng thời gian, cần khóa để kiểm chứng nhà cung cấp thật. Chưa thử xuất bản, hủy lượt tải thật, giá/hạn mức hoặc tất cả tùy chọn theo từng nhà cung cấp. SD giới hạn điều khiển Qt, tham số Auto và đường dẫn khả dụng theo danh sách cho phép, không cho AI truy cập tùy ý. Không tuyên bố đồng nhất mọi tham số hoặc từng pixel. |
| Minh chứng cục bộ | [Chat](bin/ai04/setup.png) · [Nhật ký](bin/ai04/events.png) · [Kiểm thử](bin/ai04/release-tests.log) · [Luồng Qt](bin/ai04/advanced.log) · [Sau khi mở lại](bin/ai04/reopen.png) · [Biểu tượng thu nhỏ](bin/ai04/launcher.png) · [Piper](bin/ai04/voice.log). Tệp trong bin chỉ có trên máy thử. |

<a id="ai03-224"></a>
### AI03 · API đám mây · 30/12/2026

| Phạm vi | Đối chiếu và kết quả |
|---|---|
| Giao diện | Đã mở Cấu hình AI trên Rinachi 224 và kiểm tra hộp Anthropic · Claude, các nút, URL, trạng thái đỏ khi tải model thiếu khóa. Không lưu thay đổi trên Rinachi. [Claude](bin/ai03/claude.png) · [Thiếu khóa](bin/ai03/missing.png) · [Gemini](bin/ai03/gemini.png) · [API tương thích](bin/ai03/compatible.png) |
| Mã 223 | `translation_api_dialog` (dán, hiện/ẩn, tải model, xác minh, hủy), `speech_to_text/llm_translation` (endpoint, _request_translation, _validated_translations), `ai_mcp/providers.routes`, `connection.validate_connection`, `catalog.fetch_models`, `http_client.headers/error_category`, `inference.normalize_reply` và `shared_sources.load_shared_connection`. |
| Nguồn | Claude dùng Messages. Gemini dùng danh mục riêng và Chat Completions cho dịch. DeepSeek tắt thinking. Groq và xAI Grok là hai dịch vụ riêng. Như danh sách thẻ 224, dùng thẻ API tương thích OpenAI cho Grok với `https://api.x.ai/v1/chat/completions`. Biến tùy chọn của SD là `SD_STUDIO_AI_API_KEY`, riêng địa chỉ Grok trên dùng `XAI_API_KEY`. Giữ khóa cũ đã lưu trong hồ sơ SD. |
| Kiểm tra | Lọc model không phù hợp, phân trang, chống lặp, hủy tải, kiểm tra câu dịch theo ID và loại phản hồi bị cắt. Lỗi HTTP không hiển thị nội dung thô của máy chủ. Không dùng khóa người dùng hoặc dữ liệu dự án. |
| Máy chủ thật | GET danh mục không khóa trên Anthropic và xAI đều trả HTTP 401. Qua thẻ API tương thích OpenAI, hộp Qt từ Release tải được [491 model công khai OpenRouter](bin/ai03/catalog.png) sau lọc. |
| Release | Đã đối chiếu 50 module đóng gói với mã nguồn, [148 bài hồi quy đạt](bin/ai03/release-tests.log). Hộp Qt 620 × 566 tải model và dịch thử qua HTTP localhost, lưu khóa giả bằng DPAPI, mở lại đúng cấu hình trong hồ sơ tạm. Chạy EXE trực tiếp với `--ai-inference` và `--translate-batch` qua localhost. Trả đúng “Xin chào”, “Cảm ơn” theo ID khi máy chủ đảo thứ tự. |
| Cần kiểm thử | Chưa có khóa Claude hoặc xAI. Chưa kiểm chứng sinh nội dung có xác thực trên đám mây. Phản hồi thành công của hai giao thức này mới được mô phỏng. Khi có khóa, kiểm tra danh mục theo quyền, dịch thử, dịch nhiều câu, Chat/MCP và xử lý hết hạn mức. Không ghi khóa vào backlog hay log. |

<a id="ai02-224"></a>
### AI02 · Phiên Web · 30/12/2026

| Phạm vi | Đối chiếu và kết quả |
|---|---|
| Chuẩn đối chiếu | Đã mở Thiết lập chung trên Rinachi 224, xem Cấu hình AI, hai tab tài khoản, biểu tượng và Cài đặt luồng. Dùng mã 223 theo chỉ định. Chưa kết luận thay đổi nội bộ 224. [Gemini](bin/ai02/gemini.png) · [ChatGPT](bin/ai02/chatgpt.png) · [Cài đặt luồng](bin/ai02/flow.png) |
| Mã đã đọc | `system_tools/account_dialog.WebProfilesDialog._refresh`, `WebConcurrencyDialog._update_summary`, `speech_to_text/online_profiles` (tạo, đổi tên, xóa, chọn và sao chép), `web_health.WebHealth`, `web_translation_browser` (phục hồi, tải ảnh), `web_attachments`, `persistent_web_process.BrowserLane`, `multi_web_service.MultiService`, `multi_web_process.BrowserGroup` và `chatgpt_chromium`. |
| Hồ sơ | SD dùng dữ liệu riêng. Chuyển hồ sơ, đăng xuất, xóa sau xác nhận, giữ tài khoản mặc định, đọc lại danh sách cũ. Kiểm tra đăng nhập bằng giao diện Web. Có thêm nút Mở phiên khách ChatGPT để người dùng tự xác minh. |
| Điều phối | Trình duyệt riêng theo nguồn, hồ sơ và làn khách. Mỗi yêu cầu mở tab mới. Giới hạn 8 tab đồng thời mỗi nguồn, mặc định 2 × 4. Tiến trình con dùng chung dịch vụ cho văn bản qua pipe cục bộ. Đóng khi ứng dụng thoát hoặc nhàn rỗi khoảng 10 phút. Hội thoại đầy hoặc phiên khách hết hạn thử lại một lần. Giữ kết quả thành công khi chuyển tài khoản. Dừng nếu cần xác minh. |
| Ảnh | Hỗ trợ tham số `image_paths` cho một yêu cầu Web chỉ định nguồn, kiểm tra dữ liệu tối đa 4 PNG/JPEG/WebP, mỗi ảnh tối đa 8 MiB. Ảnh xử lý tại tiến trình gọi, không chuyển đường dẫn qua pipe, không chuyển sang nhà cung cấp khác. |
| Thử Release | Đối chiếu 47 module trong EXE với mã nguồn. 54 bài chạy từ mã nguồn và 133 bài hồi quy nạp module từ Release đều đạt, có phần trùng nhau. Đã mở hai tab 730 × 650 và bảng luồng 520 × 534 trong bộ kiểm thử Qt. Không tràn ngang, không thay đổi khi chỉ xem. |
| Thử Web thật | Hai lần gọi `SD Studio.exe --ai-inference` qua dịch vụ dùng mã Release trong bộ kiểm thử. Gemini khách trả đúng 42 (9,1 giây) và 19 (8,2 giây), cùng PID 25432. ChatGPT khách yêu cầu xác minh (2,8 giây). Gemini khách khóa Files, yêu cầu đăng nhập (4,5 giây), không gửi câu hỏi thiếu ảnh. Dùng hồ sơ tạm. |
| Còn kiểm thử | Chưa kiểm chứng ChatGPT trả lời sau xác minh, gửi ảnh thành công hay chuyển tài khoản đã đăng nhập thật. Hết hạn mức, phục hồi và hội thoại đầy chỉ thử bằng mô phỏng. Chưa so câu trả lời trực tiếp trên Rinachi. |

<a id="su02-224"></a>
### SU02 · Xuất phụ đề · 30/12/2026

| Phạm vi | Đối chiếu và kết quả |
|---|---|
| Giao diện | Đã mở Phụ đề ở 223 và sau khi người dùng cập nhật lên 224. Bản mới giữ nguyên bốn đoạn của sd-guest-sample.wav và hiển thị Đã kết nối. Kiểm tra nút xuất, hộp chọn giọng 223, kiểu chữ, biểu tượng âm thanh và hộp lưu. [SD Studio](bin/su02test/page.png) · [Kiểu chữ](bin/su02test/style.png) |
| Mã gốc | Đọc bytecode trong `Desktop\dichnguoc\studio_223`, gồm `subtitle_editor/page.export`, `_is_reference_file`, `voice_dialog`, `document.write_subtitles/_publish/export_outputs/_render_audio`, `subtitles.export_srt`, `video_editor/subtitle_cues`, `auto_subtitles/dialog`, `voiceover/dialog`, hai `settings_ui`, `editor_v2` và `fast_edit/page`. Chưa có mã 224 tại thời điểm thử. |
| Tệp đích | Xác nhận trên tên đích sau đổi đuôi, mặc định Không, kiểm tra WAV riêng, bảo vệ cả liên kết cứng của media. Tệp cũ giữ nguyên nếu hủy hoặc tạo giọng thất bại. Kiểm thử khôi phục khi thay WAV lỗi và từ chối nếu tệp thay đổi trong lúc tạo giọng. Cập nhật Kho khi xuất. |
| Chia dòng | Tạo phụ đề và lồng tiếng cho chọn 1–3 dòng, mặc định 1. Đo theo 80% chiều rộng khung và giới hạn cột, chia mốc theo số ký tự không phải khoảng trắng. Cờ nối lưu trên clip phụ đề lồng tiếng. Loại logo, watermark, đồ họa sóng âm và chữ trống. SD chủ động bảo vệ định dạng đích và lọc thêm các lớp trang trí. |
| Bản đối chứng | [SRT gốc](bin/su02test/Rinachi224.srt) và [SRT SD](bin/su02test/sample.srt) giống từng byte, 241 byte. [ASS gốc](bin/su02test/Rinachi224.ass) và [ASS SD](bin/su02test/sample.ass) giống từng byte, 873 byte. Cùng 4 câu và kiểu chữ mặc định. FFmpeg đọc thành công cả SRT và ASS của SD. |
| Release | `bin/Release/SD Studio.exe` SHA-256 `593831B6BF3B47A710F56BB14A7B28C571FAA04421BAD39C50B55F7CEEB37520`. Kiểm 43 module trước triển khai. [123 kiểm thử đạt](bin/su02test/release-tests.log). Chạy EXE với --test-subtitle-editor để trích khung MP4 và xuất SRT mẫu. Nạp module từ EXE để chạy Qt, xuất thực [Fast Edit](bin/su02test/FastEdit.srt) 6 đoạn, [Edit Video](bin/su02test/EditVideo.srt) 12 đoạn với 6 cờ nối. Giả lập lựa chọn tệp và câu trả lời xác nhận khi thử ghi đè ở hai màn hình này. |
| Giọng đọc | Từ 6 câu ST04, xuất [SRT](bin/su02test/SU02.srt), [ASS](bin/su02test/SU02.ass) và [WAV Piper](bin/su02test/SU02.wav) PCM 16 bit mono 24 kHz, đúng 36 s, có tiếng đủ 6 câu, RMS bằng 0 giữa 5 khoảng nghỉ. [Số đo](bin/su02test/checked.json). Chưa so âm thanh với Rinachi cùng giọng. Chưa chạy lại từng nguồn trực tuyến ở bước này. |

<a id="st04-223"></a>
### ST04 · Dịch hội thoại dài · Rinachi 223

| Phạm vi | Thực hiện và đối chiếu |
|---|---|
| ✅ Màn STT | Đã mở Rinachi, kiểm tra bố cục, nguồn dịch riêng, icon mở tệp, phát, thêm và hộp hàng đợi 0/5. SD giữ chọn từ Kho qua chuột phải trên nút Chọn tệp hoặc ô đường dẫn. [Ảnh Qt SD](bin/st04test/page-release.png) |
| ✅ Mã tham chiếu | Đọc bytecode 223 trong `Desktop\dichnguoc\studio_223\features\speech_to_text`. Đã theo `page.build`, `session_options.task_translation_profile`, `jobs.transcribe.translate_pending`, `translate_texts`, `llm_translation.translate_with_online`, `DialogueReview.prepare/revise/_revise_part`, `direct_voiceover.translate_direct`, `translation_bounds`, `online_repairs.prefetch`, `dialogue_quality` và `long_jobs.cached_result`. |
| ✅ Dịch và kiểm tra | Giữ lựa chọn và ngữ cảnh của từng mục khi thêm. STT chia 50 câu, Web/API mặc định 20/50, giới hạn 3.000/4.500 ký tự và 1.200 ký tự mỗi mảnh. Dùng tối đa ba câu lân cận mỗi phía, tham chiếu tên, xưng hô và phong cách. Dịch STT bằng LLM có bước ghi chú, rà soát bản nháp, hoàn thiện lời thoại. Dịch lồng tiếng trực tiếp không dựng cốt truyện. |
| ✅ Xử lý gián đoạn | Chỉ chấp nhận câu gắn đúng mã, ghép mảnh về đúng vị trí, thử lại câu thiếu. Đổi nguồn chỉ khi tác vụ cho phép. Dữ liệu tạm lưu ở `Profile/.recovery` và dọn sau khi hoàn tất. Khi chạy lại cùng tệp thường, model, ngôn ngữ và đường dẫn đầu ra, dùng lại kết quả nhận dạng nếu tệp chưa đổi. Không lưu lại nhận dạng cho ghép ảo .rnv. |
| ✅ Lỗi phát hiện từ Gemini | Một lượt trả dạng cặp gốc và bản dịch ở dòng 21–40. Đã tách bản nháp khỏi dòng yêu cầu, kiểm tra nội dung thay vì chỉ đếm câu, số và tên. Chạy lại dữ liệu có lỗi thu được 20/20 câu đích. |
| ✅ Release | `bin/Release/SD Studio.exe` SHA-256 `D53BD56CB23C1F8DD1E2A2D1FE45D17749773B59553CD94878B82D2E8EBC55AE`. 66 bài trên các module trích từ EXE đạt. Trước lần sửa xử lý cặp Anh–Việt cuối cùng, 70 bài hồi quy Fast Edit và chọn Kho cũng đã qua. |
| ✅ Whisper và M2M100 | `bin/stt-test/repeated212.wav` nhận dạng Base, [SRT gốc](bin/st04test/ST04-base.srt) và [SRT tiếng Việt](bin/st04test/ST04-vi.srt) đều có 6 đoạn, 0 ms lệch đầu và cuối mỗi đoạn. Mẫu dài 102 câu chia 50 + 50 + 2. Khác lượt Whisper có thể ra 3 hoặc 6 đoạn trên mẫu lặp này. So mốc dịch phải lấy cùng lượt. |
| ✅ Gemini Web | Mẫu tự tạo 51 câu Anh → Việt qua EXE cuối. Hết 132 giây, tự thử lại lô 1–20. [Kết quả](bin/st04test/gem-checked.json) đủ 51 dòng, đúng tên Lan, Minh và số ở cả 51 vị trí, không lẫn cặp gốc và dịch. Ba mẫu thoại lặp lại 17 lần mỗi mẫu. |
| 🧪 Giới hạn kiểm tra | Đã mô phỏng lỗi mạng, câu thiếu, khóa tên thay đổi, chuyển nguồn và tiếp tục khi chạy lại. Chưa ngắt mạng máy thật, chưa chạy cùng 51 câu trong Rinachi. Rà soát từng nguồn và đánh giá chất lượng ngữ nghĩa trên phim dài thuộc ST03 đang hoãn. SD xử lý từng lô tuần tự để dùng câu trước, chưa đo tốc độ so với xử lý song song trong bản gốc. |

<a id="st02-223"></a>
### ST02 · Chọn phần cứng nhận dạng · Rinachi 223

**Đối chiếu.** Đã mở STT trên Rinachi 223. Giao diện cho chọn model Small, Base hoặc Medium. Phần cứng được chọn tự động. Đã đọc bytecode 223 trong `Desktop\dichnguoc\studio_223`, gồm `features.speech_to_text.execution` (options, _cuda_works, activate_gpu_libraries, retry_cuda_on_cpu), `gpu_runtime.directory`, `jobs.transcribe`, `model_selection` và `task_resources.budget/configure_process`. Thử đối chứng bằng Python 3.12.16, CTranslate2 4.8.4, Faster-Whisper 1.2.1 và trọng số của bản cài Rinachi. Không thao tác xuất ba lượt qua UI gốc. Bản SD dùng Python nhúng 3.14.3, CTranslate2 4.9.4, Faster-Whisper 1.2.1, ONNX Runtime 1.31.1 và hai DLL cuBLAS 12.9.2.10 có SHA-256 khớp manifest 223.

| Whisper | VRAM trống cần lớn hơn | Đã đo khi chạy hàng đợi | Thiết bị đã chọn | Đối chiếu cùng WAV tiếng Việt 4,96 giây |
|---|---:|---:|---|---|
| Base | 1.536 MiB | 1.577 MiB | CUDA FP32 | Hai câu 0–3 và 3–5 giây. Cả hai nhận sai một số từ |
| Small | 1.895,4 MiB | 1.583 MiB | CPU INT8 | Một câu 0–4,88 giây, khớp nội dung |
| Medium | 4.883,4 MiB | 1.582 MiB | CPU INT8 | Một câu 0–4,80 giây, khớp nội dung |
| Base khi thiếu VRAM | 1.536 MiB | 1.509 MiB | CPU INT8 | Khớp Base trên GPU, đã giải phóng bộ nhớ thử |

- Trọng số cả ba model trùng SHA-256. Nội dung và mốc khớp trên mẫu này sau khi chuẩn hóa xuống dòng SRT. Máy thử MX350 2 GiB, dùng 7/8 luồng CPU. Chưa kiểm thử trên GPU khác, Small/Medium trên CUDA, FP16 hoặc máy Windows khác.
- Ngưỡng MiB là `max(1024, 3 × sizeMiB) + max(512, tổng VRAM × 0,1)`. Kiểm tra lại mỗi lượt. Thiếu nvidia-smi vẫn thử CUDA bằng một giây âm thanh im lặng trong tiến trình con, giới hạn 45 giây. Ưu tiên FP16, INT8_FP16 rồi FP32. Chỉ ghi nhớ lần thử thành công trong cửa sổ 20 phút, theo model và runtime. Không mang theo driver GPU. Khi không có CUDA tương thích, dùng CPU INT8 với cùng model. Dự phòng khi gặp lỗi dở chừng dùng tệp tạm, giữ checkpoint và làm mới phần văn bản tạm.
- Luồng CPU dành lại 0 nếu ≤4 luồng, 1 nếu 5–19, 2 từ 20 trở lên. SD có thể giảm thêm theo giới hạn tác vụ. Probe dùng ưu tiên thấp từ 8 luồng. Chưa cố định affinity theo mask của bản gốc.
- Đã kiểm tra 18 module khớp mã nguồn và 37/37 kiểm thử hồi quy. EXE --stt-srt đã chạy trong thư mục mới chỉ chứa EXE, runtime, FFmpeg/FFprobe và ba model. PATH chỉ có thư mục hệ thống Windows. Ba tệp SRT khớp từng byte với lượt trước, VAD nhận được đoạn 0–4,96 giây. Thử ẩn CUDA bằng CUDA_VISIBLE_DEVICES và mô phỏng lỗi hết bộ nhớ giữa chừng đều chạy lại CPU thật. Không ép cạn VRAM vật lý.
- Chuẩn bị trên máy build bằng `tools/setup_whisper.ps1` rồi `qt_video/build_runtime.ps1`. Giữ nguyên `bin/Release/SDStudioRuntime/stt` và `bin/Release/HongguoBridge` có FFmpeg/FFprobe. Model nằm riêng ở `AI/models/whisper-*` theo cấu trúc dự án hoặc thư mục chọn trong Tài nguyên. Không đưa runtime, driver hoặc model lên Git.

<a id="portable-223"></a>
### Chuyển máy và tách ứng dụng · Rinachi 223

| Trạng thái | Phạm vi | Đối chiếu và kết quả |
|---|---|---|
| ✅ | Đóng gói | Đọc chỉ dẫn bytecode 223 của `app_paths`, `model_storage`, `launch_environment`, `features.tts.jobs`, `offline_models`, `speech_to_text.gpu_runtime`, `story_translation.manga_resources`, `processor`, `manga_download.runtime_client`, Auto và Fast Edit. SD dùng các bộ chạy riêng. Bản Portable đã kết thúc thử nghiệm và đã xóa. |
| ✅ | Hồ sơ độc lập | Dùng `%LOCALAPPDATA%\SD Studio\Profile`. Đã chuyển 1.081 tệp trên máy thử và sửa 3 tham chiếu Fast Edit. Không dò thư mục Rinachi, không tự chuyển tiếp EXE ngoài SD. Tên định dạng cũ để tương thích khi người dùng nhập dự án. |
| ✅ | Fast Edit, Auto và Kho | Python nhúng, FFmpeg, FFprobe. EXE di động xuất H.264 + AAC 8,023 s và 8,000 s, tạo và đọc lại .rnv hai nguồn. |
| ✅ | Giọng, dịch, OCR | Đã tạo tệp WAV bằng Piper và VieNeu, dịch Anh → Việt bằng M2M100 CT2, thử RapidOCR, kiểm tra Manga CPU. Whisper Base nhận được lời nhưng sai một số từ và OCR nhầm chữ O với số 0 trên mẫu. |
| ✅ | Kiểm tra | 56 bài trên module đóng gói, kiểm thử dịch vụ và kiểm thử Qt bảy trang trên bản di động. Thử hồ sơ trống, PATH chỉ có Windows, không dùng Python hệ thống cho tiến trình ứng dụng. |
| ✅ | WinForms | [HT03](#ht03-224) đã bỏ dịch vụ WinForms trong bản build mới. Không cần tiến trình C# để trao đổi trạng thái. |
| 🧪 | Chưa kiểm trên máy thứ hai | Windows x64 khác, driver NVIDIA/AMD/Intel, lịch Auto cũ, tài khoản thật, cơ chế đăng nhập lại, thiết bị ghi âm và bộ giọng Windows. Không mang theo tài khoản, khóa, driver hay dữ liệu dự án. |

**Hướng phát hành đã chốt** — Chỉ gửi một `SD Studio Setup.exe` khi ứng dụng hoàn thiện. Chưa cài trên máy khác. Không dựng lại bản Portable 14,17 GiB mặc định. Không đưa model, tài khoản, khóa hay các gói cài lên Git.

| Trạng thái | Hạng mục | Bằng chứng và việc còn lại |
|---|---|---|
| ✅ | Dọn bản thử | Đã xóa `bin/Portable/SD Studio` và các gói nén dở. Giữ Release cùng 13 thư mục model gốc. |
| 🧪 | Một EXE, cài theo nhu cầu | Đối chiếu mã 223 của `bootstrap_installer`, `bootstrap_release_manifest`, `features.collections.resources`. Mã thử ở `tools/setup`. Đóng gói từ Release, loại AI/models. Bốn tài nguyên đề xuất trong Trung tâm là Whisper Small, M2M100, VieNeu, RapidOCR. Tách riêng thư viện VieNeu, Python 3.12 cho giọng cục bộ, llama và CUDA. Cần đo lại dung lượng lõi, kiểm thử từng tính năng trên máy sạch. |
| 🧪 | Cập nhật độc lập | Thử bằng gói nhỏ trên HTTP loopback, ký Ed25519 và kiểm từng tệp bằng SHA-256. Có kiểm phiên bản, tải tiếp, chờ đóng ứng dụng khi cập nhật qua menu, lưu model, phát hiện bản hỏng và phục hồi chuyển phiên bản bị gián đoạn. Chạy `python -B tools/setup/test_release.py`. Chưa kiểm thử bộ phát hành thật. |
| ⬜ | Khi sẵn sàng phát hành | Chốt máy chủ HTTPS riêng, khóa ký chính thức, sao lưu khóa, ký EXE Windows và thử máy thứ hai. Dùng `tools/setup/build_setup.ps1 -Feed <URL HTTPS> -Version <x.x.x.x>` sau khi build Release. Chỉ đưa nội dung thư mục `bin/Setup223/feed` lên máy chủ, giữ gói cũ cho máy chưa cập nhật, đưa `release.signed` lên cuối cùng. Gửi mỗi EXE cho người dùng. Chưa phát hành. |

Khóa ký thử nằm trong `%LOCALAPPDATA%\SD Studio\BuildKeys` được Windows DPAPI bảo vệ. Khóa này tách biệt với khóa dự án. Chỉ nhúng khóa công khai vào trình cài.

<a id="tt03-223"></a>
### TT03 · Hồ sơ giọng clone · Rinachi 223

- Đã đối chiếu trực tiếp trang Giọng clone, icon, hộp Thu âm micro và Thiết lập chung → Giọng đọc → Cục bộ trên Rinachi 223. Đã đọc mã 223 trong `Desktop\dichnguoc` ở `features.voice_clone.recording` (_LiveMicCapture, _MicWaveform, _record_voice_sample), `profiles` (resolve_selection, snapshot_selection, configured_tts_selection), `page` (preview, set_source, refresh, update_actions), `features.tts.jobs` (create_voice_profile, _synthesize_clone, _text_chunks) và `studio_hub.show_preferences`.
- Python Qt dùng thiết bị mặc định hoặc thiết bị đã chọn, nhận PCM 8/16/32 bit và float, trộn mono, hiển thị 96 mức, báo lỗi micro và cho ghi tiếp. Bật “Dùng bản ghi” sau 3 giây âm thanh thực, giới hạn 10 giây. Khi đã đủ 10 giây, SD hiện “Ghi lại” để bắt đầu mẫu mới. Chỉ ghi WAV khi chấp nhận.
- Đã thử micro Realtek trên cả hai ứng dụng và hủy mẫu. Rinachi tự dừng ở 10 giây. SD nhận 466.560 mẫu ở 48 kHz trong 9,72 giây, mở nút lúc 3,01 giây. Không dùng tiếng micro làm hồ sơ. Chuyển hai thiết bị, rút micro và giới hạn tự dừng của SD được thử bằng dữ liệu mô phỏng.
- Đã sửa đường vào thiết lập, kiểm tra hồ sơ và giữ model, ngôn ngữ, tệp tham chiếu khi xếp hàng. Nghe thử dùng lại kết quả theo hồ sơ, thời điểm đổi mẫu, model và ngôn ngữ. Chatterbox v3 chạy cục bộ và giảm đỉnh trước khi chuyển PCM16. Riêng lời chào hồ sơ, chỉ kết thúc sớm nếu có khoảng lặng sau khi model đã đọc đến nhóm token cuối. Tác vụ TTS thông thường giữ nguyên độ dài.
- Đã kiểm tra 16 module đóng gói khớp mã nguồn, 29/29 bài kiểm thử qua. Chạy luồng Qt từ module trong EXE Release với hồ sơ tạm dùng mẫu VieNeu tổng hợp 4,96 giây. Chatterbox đọc lời chào tiếng Anh dài 2,42 giây (58.080 mẫu mono PCM16, 24 kHz, −20,0 LUFS, −0,8 dBTP, 0 mẫu chạm trần). Đã nghe kiểm tra và thử 20 lượt phát/dừng từ bộ nhớ đệm.
- Chưa đối chứng WAV Chatterbox với cùng mẫu trên Rinachi 223, chưa thử tự cài lại khi thiếu model hoặc chuyển giữa hai micro vật lý. Không thay đổi thiết lập đã lưu của Rinachi.

<a id="tt02-223"></a>
### TT02 · Chất lượng TTS · Rinachi 223

Đã mở trang TTS của Rinachi 223, so thanh chỉnh âm, icon, hộp xuất và tiến độ. Đã đọc mã 223 từ `Desktop\dichnguoc\studio_223\features\tts`, gồm `page._open_tuning_dialog/_synthesis_options/_preview_tts_sample/_export_progress/_submit_export`, `jobs.synthesize_speech/_synthesize_edge/_synthesize_vieneu/_synthesize_clone/_WavPreviewPublisher` và `offline_models.synthesize`. Giữ nút Từ Kho và Mở thư mục riêng của SD Studio. Đã trả công tắc chuẩn hóa Rinachi về tắt sau khi thử.

- [x] Tinh chỉnh 7 thanh, chuẩn hóa mặc định tắt. Khi bật dùng đích −16 LUFS, TP −1,5 dB, LRA 11. Hiệu ứng theo nguồn, tùy chọn giữ âm sắc bằng Rubber Band cho nơi gọi có yêu cầu. Thử lại câu lỗi, kiểm PCM, tách tệp tạm và ghép theo thứ tự. Đường xuất phục vụ công cụ khác vẫn dùng WAV mono 24 kHz.
- [x] Nghe sớm ở tầng xử lý khi nơi gọi yêu cầu. Edge có MP3 đầu ở 11,91/32,63 giây và VieNeu có WAV ở 9,03/19,01 giây. Cả hai giải mã được. Nút Nghe thử câu mẫu vẫn chờ đoạn mẫu hoàn tất như 223, không tự phát khi xuất.
- [x] Đã build Release và xác minh mã đóng gói. 17/17 kiểm thử TTS, hàng đợi và STT đạt. Chạy EXE trực tiếp bằng VieNeu được 119.040 mẫu mono 24 kHz. Các ca bên dưới nạp module từ EXE Release, dùng giọng mới. Đã chạy thêm luồng Qt → hàng đợi → CapCut.
- [x] Cùng ba câu `bin/tts-test/compare212.srt` với tốc độ 110%, âm lượng 80%, +2 bán âm, bass +3, treble −2, vang 20 và nén 30. Cả bốn tệp WAV stereo 44,1 kHz dài 9,500 giây. Có tiếng trong đủ 12/12 ô, không có mẫu âm ở ba khoảng trống của từng tệp.

| Nguồn | Đọc liền, bật chuẩn hóa | Có hiệu ứng và giữ âm sắc, đích −18 LUFS |
|---|---|---|
| CapCut BV074_streaming | 4,608 s · −15,8 LUFS | 4,236 s · −17,5 LUFS |
| Edge Hoài My | 7,368 s · −15,8 LUFS | 6,761 s · −17,8 LUFS |
| Google vi | 6,792 s · −16,4 LUFS | 6,241 s · −18,2 LUFS |
| VieNeu Adam bựa | 4,960 s · −16,2 LUFS | 4,585 s · −17,8 LUFS |

Đối chứng trực tiếp trên Rinachi 223 chỉ áp dụng cho dòng CapCut đọc liền. Cả bản gốc và hai lượt SD Studio cùng 110.592 mẫu mono 24 kHz, đỉnh −1,5 dBTP. Tương quan đường âm lượng theo cửa sổ 10 ms lần lượt 0,999941 và 0,999957. Sóng không giống từng mẫu giữa các lần tạo mới. Đã thử thêm CapCut văn bản dài 21 câu và phong cách VieNeu horror_story. Chưa nghe chấm điểm chủ quan từng giọng hoặc xuất lại ba nguồn khác trên Rinachi trong lượt này. Micro và hồ sơ clone ở TT03.

<a id="ma06-223"></a>
### MA06 · Sản xuất truyện · Rinachi 223

Đã mở Rinachi 223 với DESIRES221, kiểm tra bố cục, nút và biểu tượng, hai tab Cuộn dọc và Chuyển cảnh nhẹ, Review Manga. Đã đọc bytecode 223 trong `Desktop\dichnguoc\studio_223\features\story_translation` gồm `production_shell.build`, `production_layers.restore/persist/insert_speech`, `production_assets`, `production_timeline`, `production_properties.advanced`, `production_speech.write_review/render_speech`, `scroll_effect.plan` và `video_plan`. Đã kiểm tra chuỗi âm thanh của `video_editor.layer_exporter.run` ở tốc độ 1×.

| Kiểm tra | Kết quả |
|---|---|
| ✅ Nhập dự án | Bản sao R221.rcomic của DESIRES có 24 trang, 117 vùng thoại, 24 lời dẫn, 2 layer, 48 clip. Giữ vị trí cắt của từng đoạn WAV, lưu và mở lại đúng mốc. SHA-256 dự án gốc không đổi. |
| ✅ Giao diện sản xuất | Bốn ảnh mỗi hàng, thanh phát và tua, Về tranh, tab Lời thoại và Thuộc tính, hộp nâng cao, Review Manga. Đã bấm thử áp dụng cuộn, chuyển cảnh, hoàn tác, làm lại và trở về chỉnh lời thoại trên Qt. |
| ✅ Camera và chuyển cảnh | Thử hai chiều, phạm vi và khóa lớp. Gắn và gỡ lần lượt 8 kiểu trên 23 điểm nối. Đã sửa lỗi gỡ chuỗi chuyển cảnh và lệch đầu câu do vùng chồng hình. Đối chiếu 60 khung hình của đoạn cuộn 640×360 với preview SD, sai số tuyệt đối trung bình RGB 3,76/255. |
| ✅ SRT theo trang | Chức năng bổ sung của SD trong Thêm và Lời thoại. Ưu tiên kịch bản, sau đó dùng lời thoại. Cả 24 mốc đầu và cuối trên timeline gốc khớp âm lồng đến mili giây. |
| ✅ Xuất thật | Build Release 108421AAF5BC, kiểm tra 6 module khớp nguồn. Chạy giao diện Qt bằng module lấy từ EXE, kích hoạt nút xuất trong hộp thoại. MP4 H.264 1920×1080, 30 fps, AAC stereo 44,1 kHz. Direct 1-Pass 53 nhánh, libx264, 53,3 giây xử lý. |
| ✅ Đối soát | Giải mã đủ 4.532 khung hình, hình dài 151,067 giây. So khung giữa 24 trang với ảnh nguồn. Chênh RMS tối đa 0,0562 dB, tương quan đường bao 40 ms tối thiểu 0,9918. Tương quan với âm tham chiếu qua atempo và limiter tối thiểu 0,9904. |
| ✅ Hồi quy | 23 bài kiểm tra qua. Thử lại nhập DESIRES221, xem 24 trang, chỉnh lớp, lưu, mở lại, khôi phục, xuất CBZ. Xem `qt_video/test_ma06.py`, `qt_video/verify_ma06.py`, `qt_video/test_comic_scroll.py`. |

**Đối chứng MP4 mới ngày 30/12/2026** — Đã mở đúng R221 trong Rinachi 223 và xuất `work/preset-parity/original/R221-3.mp4` với thiết lập Cân bằng. So với `MA06-DESIRES.mp4` đã xuất từ các module Release của SD. Hai lượt dùng cùng lời dẫn, chạy khác thời điểm. Thời gian ghi trong nhật ký lần lượt là 117,5 và 53,3 giây.

| Phép đo | Rinachi 223 | SD Studio |
|---|---:|---:|
| Khung hình H.264, 1920×1080, 30 fps | 4.532 | 4.532 |
| Thời lượng MP4 | 151,079229 s | 151,079229 s |
| Đổi trang khớp đến từng khung | 23/23 | 23/23 |
| Âm lượng tích hợp, AAC stereo 44,1 kHz | −18,9 LUFS | −19,0 LUFS |
| Đỉnh thực | −4,0 dBTP | −4,0 dBTP |
| Bitrate hình | 406.113 bit/s | 245.128 bit/s |
| Dung lượng | 11.311.975 byte | 8.285.029 byte |

Đối chiếu 4.532 cặp khung hình, PSNR trung bình theo MSE khoảng 46,5 dB, thấp nhất 42,53 dB. Cả 24 đoạn âm thanh kênh trái có đỉnh tương quan chéo tại 0 mẫu, hệ số thấp nhất 0,99993. Có khác biệt nén hình. Báo cáo từng trang trong `Documents\Codex\2026-12-08\a\MA06-223-comparison.json`.

**Phạm vi đã kiểm tra** — Bản xuất toàn chương dùng ảnh và lời dẫn có sẵn của R221, giữ timeline gốc. Lượt R221 chưa tạo lại giọng. Lượt MA01 bên dưới đã tạo giọng mới. Chưa so từng pixel của mọi biểu tượng. Đã thử chuyển cảnh trên timeline và xuất MP4 cuộn riêng trên SD. Bộ nhập xử lý .rcomic JSON và phương tiện trong .assets, chưa xác minh dự án tham chiếu tệp ngoài.

<a id="ma01-capcut-223"></a>
### MA01 · DESIRES · Giọng CapCut mới trên Rinachi 223 và SD Studio · 30/12/2026

| Kiểm tra | Kết quả |
|---|---|
| ✅ Tạo giọng | Cùng kịch bản 24 trang, Cô Gái Hoạt Ngôn · vi-VN · BV074_streaming · 100%. Bật căn ảnh theo giọng, mỗi bên tạo WAV mới độc lập, 24 kHz mono 16 bit. |
| ✅ Timeline | Hai WAV dài 151,056 s. So cuts.json, .rcomic Rinachi và SRT cùng 48 clip SD. Sai lệch điểm đầu, thời lượng ảnh và lời 0 ms ở 24/24 trang. |
| ✅ MP4 | 1920 × 1080, 30 fps, H.264, AAC stereo 44,1 kHz. Luồng H.264 trùng SHA-256, 4.532/4.532 khung hình giải mã giống nhau. |
| ✅ Âm lượng | Cả hai −19,0 LUFS, đỉnh −4,0 dBTP. Chênh lớn nhất theo trang 0.0078 dB RMS trên WAV, 0.0291 dB RMS và 0.0 LU trên MP4 (đo LUFS tới 0,1 LU). |
| ✅ Tách nguyên nhân | Hai lượt CapCut không trùng từng mẫu. Đỉnh tương quan dạng sóng lệch tối đa 6.15 ms. Khi cấp cùng WAV cho hai bên, 24/24 đoạn có độ trễ 0 mẫu, chênh RMS tối đa dưới 0,00018 dB. |
| ✅ Mã và bản chạy | Đọc production_speech.render_speech, LayerExportWorker.run và task_resources.video_encoder của 223. Sửa hộp xuất gọn để tự chọn GPU nếu chưa có lựa chọn riêng, H.264 thử NVENC, QSV, AMF rồi CPU. Máy thử dùng h264_qsv. Xác minh 9 module Release và 25 bài kiểm tra đạt. Xuất từ các module Qt trong EXE bằng trình kiểm thử. |

Rinachi 223 gặp WinError 3 trên đường dẫn WAV tạm dài. Đã rút ngắn đường dẫn bằng liên kết tạm cho lượt này, lưu WAV vào .assets của bản thử và gỡ liên kết. SD chạy độc lập. Báo cáo từng trang ở `Documents\Codex\2026-12-08\a\MA06-CapCut-223\DESIRES-24-Release.csv`. Dùng `qt_video/verify_ma06.py` với `--source` và `--voice` để so đúng WAV từng lượt.

<a id="ma05-223"></a>
### MA05 · Đọc và sửa truyện · Rinachi 223

Đã mở DESIRES221 trong Rinachi 223, kiểm tra Biên tập và Chế độ xem. Đã đối chiếu bytecode Python 3.12 trong `Desktop\dichnguoc\studio_223\features\story_translation`. SD Studio dùng Python Qt, không gọi Rinachi.

| Phần | Mã 223 đã đọc | Kết quả |
|---|---|---|
| Đọc | reader_mode, workspace.refresh_page_icons, page_strip | Cuộn liên tục, nạp trang gần khung nhìn, ngăn Trang, vừa trang / chiều rộng, zoom và neo theo trang + tỷ lệ. Kiểm thử đủ 24 trang và giữ vị trí ở 25% trang 12. |
| Biên tập | workspace.combine, commit_panel, Bubble.paint, ImagePanel, canvas_selection, workspace_inspector | Ghép ngang/dọc giữ trang gốc, kéo/đổi cỡ lớp, vùng thoại đi theo ảnh, đổi thứ tự, phông/cỡ chữ/căn/xoay và tự co chữ. Chọn nhiều trang bằng Ctrl hoặc Shift. Bật Hiện lớp chữ / ảnh để thao tác với ảnh. |
| Cọ và bàn phím | retouch, brush_art, shortcuts | Tô, tẩy, lấy mẫu, nét mềm, sao chép/dán, hoàn tác/làm lại. |
| Tệp và Kho | project, workspace.open_path, project_loading, manga_picker | Nhập bản sao .rcomic JSON cùng .assets. Giữ tệp nguồn, kiểm tra đường dẫn, khôi phục bằng .autosave đã kiểm tra và giữ tệp hỏng .damaged. Thử hai thư mục Kho với ảnh DESIRES, chỉ nhận hai chương đủ trang. |

**Đối chứng DESIRES** — Dùng `bin/desires-221-full/DESIRES221.rcomic` (dự án cũ mở được trong 223). So RGB của 24 PNG trong CBZ ở kích thước gốc với 24 trường `output` của dự án. Đây là ảnh lưu trong dự án, chưa phải lượt xuất mới từ Rinachi 223. Kiểm tra băm tệp gốc trước và sau thử. Chạy `qt_video/test_ma05.py` với đường dẫn mô-đun `qt_video;editor`. Mọi chỉnh sửa và xuất thử dùng thư mục tạm.

**Release 30/12/2026 · 11:21:53 · SHA-256 4E6CA55F4C42…** — Đã chạy EXE và mở DESIRES · Chương 1 (24 trang). Bảy module trùng với mã nguồn khi so đối tượng mã đã biên dịch. Chạy bộ kiểm thử với các module nạp từ EXE qua trình kiểm thử Python.

- [x] 20/20 kiểm tra hồi quy, thêm bài thử cọ/tẩy/sao chép, khôi phục và kiểm tra lớp cọ khi tăng khổ trang.
- [x] Nhập 24 trang, 117 vùng chữ, đọc liên tục, chỉnh lớp ảnh và chữ, ghép ngang/dọc, lưu và mở lại, từ chối rồi đồng ý khôi phục tệp lỗi. SHA-256 tệp gốc không đổi.
- [x] Đọc lại đủ 24 PNG trong CBZ tạm 26.620.342 byte. Ba trang giống từng điểm ảnh. 232.584 trên 21.039.644 điểm ảnh khác nhau, tất cả nằm trong vùng chữ tính cả biên 2 px. Chênh lệch tuyệt đối trung bình mỗi kênh RGB là 1,0894 trên 255.

**Giới hạn và việc để sau**

- [ ] Còn khác nét chữ so với ảnh lưu. Ở trang 2, nền sạch và ảnh xuất Rinachi đều còn sót một phần chữ tiếng Anh. Bản nhập giữ nguyên nền này. Xem xét cải thiện phát hiện chữ sót riêng, không tự xóa hình vẽ.
- [ ] Đối chiếu thao tác quản lý dự án ở danh sách gần đây và Thùng rác. Phạm vi MA05 là đọc và biên tập trên trang.
- [x] Xem [MA06](#ma06-223) về nhập lớp video, âm thanh và camera.
- [ ] Rinachi 223 có lúc báo Trang 24 / 24 khi vẫn ở ảnh bìa. SD hiển thị số theo vị trí cuộn thực.

<a id="ma04-223"></a>
### MA04 · Tải manga và Kho manga · Rinachi 223

Đã mở Rinachi 223 và đối chiếu cả 5 tab, chế độ ngôn ngữ, chi tiết DESIRES, Kho và trình đọc. Đã đọc lệnh và hằng số trong `Desktop\dichnguoc\studio_223\features\manga_download\*.pyc` bằng Python 3.12. Thư mục `decompiled_223` chỉ chứa mã nguồn các module thay đổi.

| Phạm vi | Mã 223 đã đối chiếu | SD Studio |
|---|---|---|
| Điều hướng, chọn chương | source_tabs.sync, navigation.build, layout.build, presentation.compact, page.render_chapters, selected_chapters, download_chapters | Dùng 5 SVG điều hướng, bộ lọc ngôn ngữ MangaDex, bảng 2 cột, chọn nhiều chương đang hiện và bỏ qua chương đủ trang |
| Nguồn | weebcentral, creators, mangatown, providers._search, _md_latest, _chapters, pages, _katana_rows | Phân trang Creators, gom thông tin chương MangaDex, nhiều ảnh MangaTown, bìa lazy-src MangaKatana |
| Chạy nền | content_cache.read/write, runtime_client.call, library.download_chapter, image_ready | Tiến trình SD Studio riêng qua JSON, bộ nhớ đệm 180/120 giây giới hạn 24 mục và 8 MiB, 4 lượt tải đồng thời, ghi đúng thứ tự và tải tiếp |
| Kho và đọc | storage._roots, library.is_complete, offline_ui.reflow, reader_ui.image_width, refresh_visible, reading_anchor, page.save_position | Nhớ thư mục cũ, ưu tiên bản đủ trang, lưới tự giãn, nạp ảnh quanh vùng đọc, vừa trang hoặc chiều rộng, zoom 50–200%, danh sách chương, ảnh nhỏ, lưu vị trí theo chương, CBZ qua tệp tạm |

Vị trí đọc SD dùng QSettings theo thư mục chương và tỷ lệ trong trang, đọc lại khóa số trang cũ của SD. Rinachi dùng reader-state.json theo tỷ lệ cuộn toàn chương. Chưa thử chuyển lịch sử đọc giữa hai ứng dụng. Chưa kiểm từng kích cỡ màn hình hoặc mọi ngôn ngữ MangaDex.

**Để sau MA04** — Trên chính Rinachi, DESIRES hiện 1 → 2 → 3 khi chọn “Mới nhất trước”. SD giữ cách hiển thị này. Cân nhắc đổi nhãn hoặc sắp xếp theo số chương sau khi duyệt. Xem kết quả đọc và sửa truyện tại [MA05](#ma05-223).

### Kiểm thử MA04 trên Release · 30/12/2026

| Nguồn | Trang đầu Rinachi / SD | Truyện thử | Chương | Trang đã giải mã | CBZ |
|---|---:|---|---|---:|---|
| Weeb Central | 32 / 32 | One Piece | 1203 | 12 | ✅ |
| MangaDex | 20 / 20 | Blue Lock | 150 | 20 | ✅ |
| MANGA Plus Creators | 30 / 30 | DESIRES | 1 | 24 | ✅ |
| MangaTown | 30 / 30 | Anti-Gravity Boy | 1.5 | 17 | ✅ |
| MangaKatana | 35 / 35 | Bocchiman | 11 | 29 | ✅ sau khi chạy lại riêng |

- Đã xác minh 6 module đóng gói và 5 SVG. Mở EXE thật và kiểm tra điều hướng Tải manga, Kho manga. Chạy 12 kiểm thử hồi quy với các module của Release. Chạy lại bằng đường dẫn EXE thật sau khi bộ thử ban đầu nhận sai thư mục Python.
- `qt_video/test_ma04_release_live.py` gọi tiến trình EXE cho cả 5 nguồn. Đã giải mã đủ 102 trang và kiểm tra 5 CBZ. Dừng DESIRES, giữ nguyên 2 ảnh và tải tiếp đủ 24 trang. MangaKatana lần đầu hết thời gian chờ đọc, lần hai chạy riêng thành công. Đã sửa và thử ảnh bìa lazy-src.
- Kiểm thử Qt với mã từ EXE và Kho tạm đã tìm, chọn, tải DESIRES, mở từ Kho, đọc tiếp và xuất CBZ. Thử nhiều thư mục và đổi zoom trên dữ liệu mô phỏng. Kho SD mặc định trên máy đang trống. Không nhập lịch sử hoặc ảnh từ Kho Rinachi. Không tải lại 5 chương bằng Rinachi để so từng tệp.

<a id="thay-doi-224"></a>
### Thay đổi 224 · Đã triển khai và kiểm tra trong lượt FE và Web

Đối chiếu ngày 30/12/2026 với `Desktop\dichnguoc\analysis\224_vs_223_diff.txt`, `studio_224` và `decompiled_224\features\speech_to_text`. Tổng 634 module, 6 thay đổi, không thêm hoặc xóa. 27 tệp mã AI MCP giống hệt bản 223. Bảng này là hàng chờ bổ sung, chưa cộng vào 63 mục chính. Chưa triển khai các thay đổi STT dưới đây trong lượt AI04.

| Thứ tự | Trạng thái | Module | Phần cần làm và kiểm tra |
|---|---|---|---|
| 224-01 | ✅ Đã ghi nhận | `studio_hub` | Chỉ tăng phiên bản tham chiếu từ 1.0.0.223 lên 1.0.0.224. SD Studio dùng phiên bản riêng. |
| 224-02 | ✅ | web_health.WebHealth.failed | Lỗi thường liên tiếp của tài khoản chờ 0/90/180/300 giây. Phiên khách, hạn mức và yêu cầu xác minh có thời gian riêng. Kiểm thử với đồng hồ giả, xóa chuỗi lỗi sau thành công. |
| 224-03 | ✅ | direct_voiceover.translate_direct | Giữ câu đúng theo ID, thử lại phần sai, chuyển câu lỗi kéo dài sang cuối đợt. Không giảm cỡ lô lồng tiếng chỉ vì một câu sai ngôn ngữ. |
| 224-04 | ✅ | llm_translation | SD truyền phần đã nhận qua completed_prompts và nhật ký từng câu của Dialogue. Đã thử mất kết nối khi đang sửa và một tab hết hạn mức sau khi tab khác hoàn tất. Nguồn dự phòng chỉ nhận phần thiếu. |
| 224-05 | 🧪 | online_profiles | Chọn lại nguồn nếu vừa phải chờ, loại nguồn đã thử, khách sau cùng, dừng khi cần xác minh. Ghi lỗi trình duyệt kèm đường dẫn. Đã giả lập thay đổi nguồn, lỗi sao chép và hạn mức. Chưa thử nhiều tài khoản thật. |
| 224-06 | ✅ | online_parallel | Web bắt đầu ở min(4, trần), tăng 4 → 6 → 8, giảm khi lỗi kết nối chung. Lỗi cô lập không giảm toàn bộ. SD giãn thời điểm khởi chạy theo nhóm tab của từng trình duyệt. Chưa đo khoảng cách từng yêu cầu trên mạng. |

<a id="thay-doi-223"></a>
### Rinachi 223 · Bảng công cụ Fast Edit

Theo mô tả đối chiếu 222 → 223 người dùng cung cấp ngày 30/12/2026. Theo dõi riêng, chưa tính vào 63 mục. Không áp dụng các thay đổi dưới đây trong bản KH03.

| Mã | Trạng thái | Thay đổi cần đối chiếu và kiểm thử |
|---|---|---|
| 223-01 | ✅ | FastEditPage.layout_drawer. Bảng phải bằng max(270, min(340, round(body.width() × 0,24))), dự phòng 300 px. Đo 9 tab ở 5 kích thước, sửa tràn 7 px của Bộ lọc. |
| 223-02 | ✅ | Không ép preview sang trái. Đã đo tâm canvas và kiểm tra tọa độ sau khi kéo lớp video trên 10 tổ hợp khung ngang và dọc. |
| 223-03 | ⬜ | `studio_hub` đổi chuỗi phiên bản tham chiếu từ `1.0.0.222` sang `1.0.0.223`. Kiểm tra nhãn phiên bản khi nâng mốc đối chiếu, giữ số phiên bản phát hành của SD Studio độc lập. |

### Để đối chiếu sau do lỗi tương ứng trên Rinachi

| Mục | Chứng cứ và lý do tạm hoãn |
|---|---|
| EV01 và EV11 | Rinachi lỗi alphamerge khi xuất năm hiệu ứng riêng và bản 11 lớp chưa tách. SD đã xuất được. Giữ dự án gốc, chỉ đo lại khi có MP4 đối chứng hợp lệ. |
| 222-02 | Chatterbox trên Rinachi 222 lỗi t3_model ở cả hai trình. SD tạo được WAV. Chờ bản gốc xuất được cùng câu để đo. |

Các mục trên giữ trạng thái cần đối chứng, không chặn KH03.

### Ưu tiên đang mở

| Mã | Trạng thái | Công việc | Điều kiện hoàn tất |
|---|---|---|---|
| FE01 | ✅ | Xuất toàn phim với prompt mới, 11 phần giọng mới | Cả hai MP4 có 33.894 khung, 30 FPS, −12,1 LUFS. [So từng phần](bin/phase8/long219/chinese219/Compare-clockfinal221/Review-parts.csv) |
| FE11 | 🧪 | Độ dài lời Review | [Khớp hàm 225 trên 11 WAV](#deep225). [Chênh 48,041 s](#join224) chưa đủ dữ liệu để xác định nguyên nhân toàn bộ. |
| FE02 | 🧪 | Tên riêng và diễn giải sai | [OCR sửa được câu 62 giây khi tự nhận dạng](#deep225). SRT nhập chỉ sửa tên, họ thứ hai ở giây 9 chưa rõ. |
| FE03 | 🧪 | Khôi phục phiên AI thật | Kiểm tra đăng nhập lại, xoay tài khoản và chạy tiếp phần thiếu khi được phép [Lượt 17](#check17) |
| EV01 | 🧪 | Spin, Camera Roll, Snap Zoom, Spin Zoom và Blur In | [Khớp hàm gốc 225 và xuất 11 FXsolo](#deep225). Cần video gốc hợp lệ cho từng hiệu ứng để so từng khung [Lượt 17](#check17) |
| EV02 | 🧪 | Chuyển cảnh và lớp phủ | [Sửa giữ tỷ lệ ảnh và tâm xoay](#three224). MAE 0,958/255 trên 2.586 khung đối chứng 221. [Gốc 225 cũng lỗi alphamerge](#deep225). Cần MP4 gốc 11 lớp để đối chiếu trực tiếp. [Lượt 17](#check17) |
| EV03 | ✅ | Review hình ảnh không thoại | [Đối chứng trực tiếp 224](#ev03-224). 38 cảnh, 38 phần lời, 641 câu phụ đề. Tiếng cuối SD 18:45,11, Rinachi 18:39,60. Khớp phép ghép PCM trên 38/38 đoạn SD. |
| MA01 | ✅ | [Mốc giọng từng trang DESIRES](#ma01-capcut-223) | Tạo mới hai lượt CapCut BV074, 24/24 trang khớp lời, điểm đầu và thời lượng. Cả hai MP4 đạt −19,0 LUFS |

### Fast Edit và Edit Video

| Mã | Trạng thái | Hạng mục | Đã kiểm tra hoặc còn phải làm |
|---|---|---|---|
| FE04 | ✅ | Ba chế độ Fast Edit | Đã xuất thử cả ba và đo bảng phải theo chiều rộng vùng làm việc. [Lượt 224](#fe-web-224) |
| FE05 | ✅ | Hàng đợi và timeline | Giữ các kiểm tra hàng đợi, âm lồng và lớp chữ. Kiểm tra thêm căn giữa và kéo lớp video ở khung ngang, dọc. [Lượt 224](#fe-web-224) |
| FE06 | ✅ | Lưu tiến độ và xuất lại | Dùng lại kết quả hợp lệ, kiểm tra WAV hỏng, tiếp tục từ phần đã lưu |
| FE07 | ✅ | Tổng hàng đợi và nhật ký | Tính theo trọng số từng bước, log từng lượt viết và tạo giọng, thử hàng hai video |
| FE08 | ✅ | Phụ đề Lồng tiếng | Mốc từng từ, tách và ghép câu theo khoảng nghỉ, mốc cuối theo giọng thực |
| FE09 | 🧪 | Review phim | [Hộp chọn riêng và nhập nhiều tệp](#sel225). [Sửa danh sách và giọng văn 225](#deep225). [Gemini Web thật 11 phần](#live-review-224) với phim thoại. Còn duyệt nội dung theo thể loại. |
| FE10 | ✅ | So sánh cả ba chế độ sau mọi lần sửa | Thử ba chế độ trên cùng 32 câu và 125 giây với Gemini Web và CapCut TTS. Không đo lại STT bằng SRT có sẵn. [Lượt 17](#check17) |
| EV04 | ✅ | Nhập và lưu bản sao .rnc độc lập | [JSON v2 và RNCX dùng khóa riêng](#three224). Mở lại bản sao 11 lớp trên SD. Dự án RNCX cũ vẫn cần khóa của chủ dự án. |
| EV05 | ⏸ | Khóa riêng của SD Studio | Thiết kế khi chốt định dạng lưu. Không đóng gói khóa của ứng dụng khác |
| EV06 | ✅ | Keyframe và preview | Đường cong Bézier, đảo easing, proxy khi lỗi phát, lớp sóng âm |
| EV07 | ✅ | Che phụ đề và OCR | Dò dải chữ, lưu khoảng nguồn, quản lý giọng theo vai và lịch sử |
| EV08 | ✅ | Xuất video | Direct 1-Pass, chia đoạn dài, điểm khôi phục, nhật ký, thử QSV và ghép âm thanh |
| EV09 | 🧪 | Tình huống xuất lỗi | [Chia và phục hồi riêng đoạn lỗi ở 226](#audit226). [Đã thử dừng đột ngột và lỗi ghi trên Release](#deep225). Còn mất điện, đầy đĩa, GPU khác và Turbo. |
| EV10 | ✅ | Biên tập nhiều lớp | Đã thao tác trực tiếp trên bản sao 11 lớp cả hai ứng dụng. Sửa icon, tên nút, kiểm tra khóa, ẩn, tiếng, thứ tự, hoàn tác và làm lại. [Lượt 17](#check17) |
| EV11 | 🧪 | Nhập và xuất dự án phức tạp | [225 cũng lỗi alphamerge trên dự án 11 lớp](#deep225). SD giải mã đủ 68 khung và có tiếng. Chờ đối chứng gốc xuất được. |

### Kho, Tải video và Manga

| Mã | Trạng thái | Hạng mục | Đã kiểm tra hoặc còn phải làm |
|---|---|---|---|
| KH01 | ✅ | Kho video | Ảnh bìa, tìm kiếm giữ lựa chọn, chọn khoảng, menu chuột phải, quét và phát hiện tệp hỏng |
| KH02 | ✅ | Ghép và phát .rnv | Ghép ảo, lịch sử, trình phát Qt tích hợp, tốc độ, âm lượng và toàn màn hình |
| KH03 | ✅ | Bộ chọn Kho | Fast Edit, Edit Video, TTS, STT, chọn ảnh và Auto. [Chi tiết và ảnh](#kh03-bo-chon) |
| KH04 | ✅ | Trình phát nâng cao | Nạp trước, tự chuyển tập, kiểm tra mốc hình và tiếng, giao diện Kho. [Kết quả và giới hạn](#kh04-player) |
| TV01 | ✅ | Tải video và hàng đợi | Giữ chất lượng từng mục, chống trùng, tiến độ, cache, tải tiếp MP4 có ETag mạnh |
| TV02 | ✅ | Thử phiên khách và theo dõi | Đã thử TikTok, Facebook và mùa trung gian của 2 phim Hongguo. [Chi tiết](KHO-TAI-VIDEO-219.md) |
| TV03 | 🧪 | Nguồn bị giới hạn | [Tìm kiếm và tiến độ Mạn kịch](#six224). Cần link thật và phiên đăng nhập để đối chiếu. [Kết quả 223](#tv03-223) [Lượt 17](#check17) |
| TV04 | ✅ | Danh mục và tìm kiếm | 11 nguồn, 9 từ khóa, chủ đề và phân trang. [Kết quả và chênh lệch với 223](#tv04-223) |
| MA02 | ✅ | Review Manga 221 | Hộp thoại gộp, OCR khi thiếu chữ, viết theo lô, tạo giọng, xuất 24 trang DESIRES |
| MA03 | ✅ | Cuộn và chuyển cảnh | Cuộn liền hoặc từng trang, hai hướng, tốc độ, 8 chuyển cảnh và hoàn tác |
| MA04 | ✅ | [Tải manga và Kho manga](#ma04-223) | Đã tải 102 trang từ 5 nguồn. [MangaKatana trên EXE mới](#check20) đạt 3/3 lượt, mỗi lượt 29 trang. |
| MA05 | ✅ | [Đọc và sửa truyện](#ma05-223) | [Khớp 24/24 ảnh mới từ Rinachi 224](#check20) khi so từng điểm ảnh RGB trên DESIRES. |
| MA06 | ✅ | [Sản xuất truyện](#ma06-223) | DESIRES 24 trang, 48 clip, kiểm tra camera, SRT và xuất MP4 1080p từ Release |

### Giọng đọc, nhận dạng, phụ đề và AI

| Mã | Trạng thái | Hạng mục | Đã kiểm tra hoặc còn phải làm |
|---|---|---|---|
| TT01 | ✅ | TTS | Đã xuất thử Edge, Google, CapCut và VieNeu. Có kiểm PCM và thử lại câu lỗi |
| TT02 | ✅ | [Chất lượng TTS](#tt02-223) | 4 nguồn, WAV và SRT, giữ âm sắc, chuẩn hóa, nghe sớm ở tầng xử lý. Đối chứng trực tiếp CapCut 223 |
| TT03 | ✅ | [Hồ sơ giọng clone](#tt03-223) | Đã thử micro Realtek, dạng sóng và nghe thử Chatterbox trên SD. Đổi thiết bị được mô phỏng |
| ST01 | ✅ | Nhận dạng | Đồng bộ 16 kHz, chọn CUDA theo VRAM, dự phòng CPU, lọc lời hát theo thiết lập |
| ST02 | ✅ | [Phần cứng STT](#st02-223) | CUDA thật với Base, CPU với Small và Medium. Đã thử thiếu VRAM và chạy từ thư mục mới |
| ST03 | ⏸ | Dịch sau nhận dạng | Theo yêu cầu tạm hoãn. So nội dung và thời gian từng câu cho tất cả nguồn |
| ST04 | ✅ | [Dịch hội thoại dài](#st04-223) | Lượt cũ 51/51 Gemini Web và 102/102 M2M100. Lượt 224 giữ đúng vị trí, ghi từng câu đạt, thử lại riêng phần lỗi. [Phạm vi kiểm thử](#fe-web-224) |
| SU01 | ✅ | Phụ đề Qt | Đọc và chỉnh SRT, chuẩn hóa mốc thời gian, kiểm thử trang phụ đề |
| SU02 | ✅ | [Xuất phụ đề](#su02-224) | Đã thử ghi đè và thay đuôi, lọc logo, nối câu, 1–3 dòng. SRT và ASS mẫu trùng Rinachi 224 từng byte. Đã xuất WAV Piper |
| AI01 | 🧪 | Cấu hình AI | Đã cập nhật chờ, xoay nguồn và cửa sổ Web. Đã thử khách thật, còn thiếu đối chứng nhiều tài khoản đăng nhập thật. [Lượt 224](#fe-web-224) [Lượt 17](#check17) |
| AI02 | 🧪 | [Phiên Web 225](#web225-guest) · [Lượt 224](#ai02-224) | ChatGPT khách trả lời được trong lượt mới. Gemini khách nhận chữ, gửi ảnh cần đăng nhập. Chuyển tài khoản và phục hồi mới thử mô phỏng [Lượt 17](#check17) |
| AI03 | 🧪 | [API đám mây thật](#ai03-224) | Đã thử danh mục công khai, lỗi 401 và EXE qua localhost. Cần khóa Claude và xAI Grok để xác nhận sinh nội dung thật [Lượt 17](#check17) |
| AI04 | ✅ | [AI MCP](#ai04-224) | [Thao tác bảng phụ đề, cây chương, tab và danh sách](#three224) trong phạm vi điều khiển được cho phép. API thật theo AI03. |

### Auto, công cụ và hệ thống

| Mã | Trạng thái | Hạng mục | Đã kiểm tra hoặc còn phải làm |
|---|---|---|---|
| AU01 | ✅ | [Rà lại Auto 225](#auto225-final) · [Lịch và nhật ký Auto](#auto-audit224) | Lưu từng bước, kiểm tra cấu hình, tiếp tục và xử lý trạng thái đăng chưa rõ |
| AU02 | ✅ | [Auto nhiều nguồn](#ht-au224) | Chọn Kho và tập theo bộ, ghép phụ đề theo tên, đăng ký kết quả, theo dõi lời thoại và khóa thao tác khi chạy. Đăng mạng thuộc AU03 |
| AU03 | 🧪 | [Hộp kết nối 226](#audit226) · [Kết nối và đăng thử 225](#auto225-final) · [Đăng video](#anh-au03-224) · [Bố cục và thanh cuộn Auto](#auto-layout224) | Đã thử truyền tệp, bìa, chia khối và tiếp tục YouTube trên máy chủ thử. Còn xác thực và đăng thật trên tài khoản được phép. [Lượt 17](#check17) |
| AU04 | 🧪 | [Chạy máy khác](#portable-223) | [Đối chiếu CPU và GPU](#sel225). [1.176 tình huống lịch và hai lần chạy EXE](#deep225). Cần Windows thứ hai. |
| HT01 | ✅ | Khởi động và cấu hình | Cửa sổ chính Python Qt, Thiết lập chung, Trung tâm tài nguyên và dữ liệu đã có |
| HT02 | ✅ | Dung lượng build | Dọn bản build cũ, giữ bản sao gần nhất. Ngày 29/12 giảm từ 41,21 xuống 13,53 GiB |
| HT03 | ✅ | [Hoàn tất chuyển khung desktop sang Qt](#ht03-224) | Khởi động, thiết lập, số liệu, Cập nhật, Hỗ trợ và Account chạy không cần SDStudio.Services.exe. Máy chủ riêng thuộc HT06. |
| HT04 | ✅ | Công cụ sáng tạo | [Sửa ảnh](#anh-au03-224) và [Soạn lời thoại, biên tập SRT đa ngôn ngữ](#ht04-224) đã có trên Release. Nhấp phải Phụ đề để mở hai công cụ thủ công. |
| HT05 | 🧪 | Hỗ trợ và vận hành | [Chặn ở thư mục đầu tiên thiếu dung lượng](#audit226). [Một hộp thoại cho mỗi tác vụ đồng thời](#deep225). Đã thử lỗi ghi và tiếp tục, chưa thử ổ đầy vật lý. |
| HT06 | ⏸ | Dịch vụ máy chủ | Tài khoản, Credit, giá, ký bộ cài và cập nhật cần quyết định riêng cho SD Studio |

### Cải thiện sau TV04 · Đã xử lý trên bản 224

[Kết quả, giới hạn kiểm thử và ảnh SD Studio](#tv58). [Số liệu gốc để đối chiếu](#tv04-223).

| Mã | Trạng thái | Hạng mục | Việc cần làm và cách kiểm tra |
|---|---|---|---|
| TV05 | ✅ | Số tập trên thẻ phim | Phân biệt số mục tìm thấy, tập chính và ngoại truyện. Sau khi mở danh sách, cập nhật thẻ từ kết quả đã xác nhận. Thử MangoTV `以爱为营` với 64 mục và 36 tập chính, Hồng Quả 999/1000, WeTV 432 tập. Không ghi 0 tập khi nguồn chưa cung cấp số liệu. |
| TV06 | ✅ | Thứ tự và độ đầy đủ của phim | Đo lại Hỏa Long `开心锤锤` ở vị trí 7–8 và Hồng Quả `反转` ở vị trí 10. So ID, thời điểm, trạng thái lưu tạm và thứ tự qua nhiều lượt. Giữ kết quả hợp lệ, kiểm tra trùng hoặc mất phim khi sang trang. |
| TV07 | ✅ | Tốc độ và phục hồi tìm kiếm | Đo thời gian tìm MangoTV khi máy bận, kiểm tra dừng giữa chừng, trình duyệt thiếu hoặc đóng sớm. Thử mạng chậm, phân biệt lỗi nguồn với kết quả rỗng và kiểm tra thư mục phiên khách được dọn. |
| TV08 | ✅ | Phân trang và giao diện trên nhiều máy | Lưu vị trí đọc tiếp theo nguồn, thể loại, chủ đề và từ khóa để giảm tải lại khi xem trang sâu. Kiểm tra trang 1, 2, 5, 10 rồi quay lại. So thẻ, biểu tượng, bộ lọc và điều hướng bàn phím ở 1366×768, 1920×1080 và tỷ lệ hiển thị 125–150%. |

**Cách cập nhật** — Khi xử lý một mục, sửa ngay dòng có mã tương ứng và thêm bằng chứng vào nhật ký. Chỉ đánh ✅ khi đã kiểm tra đúng phạm vi. [Đối chiếu mã 219 và 221](AUDIT-219-LOGIC.md) · [Fast Edit](FAST-EDIT-219-AUDIT.md) · [Kho và Tải video](KHO-TAI-VIDEO-219.md)

---

<a id="kh03-bo-chon"></a>
### KH03 · Bộ chọn Kho · 30/12/2026

- Đối chiếu mã 222 trong `Desktop/dichnguoc` ở `media_library`, `media_picker_video`, `media_catalog`, `media_index`, `library_picker`, `library_sources` và các điểm gọi nhập tệp. Quan sát trực tiếp Nhập phương tiện → Từ kho của Edit Video trên Rinachi 223. Chưa đối chiếu từng điểm ảnh ở mọi cửa sổ.
- Fast Edit chọn video. Edit Video chọn nhiều video, âm thanh và ảnh, giữ lựa chọn khi lọc hoặc chuyển tab. Nhập nhiều SRT tại đầu phát và hoàn tác cùng lúc. TTS lấy một SRT, STT lấy một video hoặc âm thanh. Sửa ảnh chọn một ảnh rồi chuyển cho Paint. Trình chỉnh ảnh riêng thuộc hạng mục khác.
- Auto lưu danh sách theo thứ tự đã chọn hoặc lọc lại khi chạy theo loại, bộ, từ khóa và giới hạn số tệp. Kiểm tra tệp bị mất, sai loại và trùng lặp. FFmpeg xuất thật video lọc theo tập (1,021 giây) và video ghép ảo .rnv (2,005 giây). Tệp thử nằm trong thư mục tạm.
- Bản Release 08:05. Đối chiếu 10 mô-đun trong EXE với mã nguồn. [68/68 kiểm thử](bin/kh03/release.log) gồm 11 ca KH03, nạp mô-đun từ EXE bằng Python và chạy tiến trình Auto riêng. [Kiểm tra Kho quản lý](bin/kh03/management.log) gồm ghép thật, ghép ảo, kiểm khung đầu và tạo dự án. [Quét Kho tại máy](bin/kh03/real.json) có 4 video, 3 âm thanh, xem trước video thành công, không có ảnh trong thư mục đã quét. Kiểm tra chọn ảnh với PNG mẫu.
- Ảnh trên bộ dữ liệu thử gồm [Kho video](bin/kh03/release/Kho-video.png), [âm thanh](bin/kh03/release/Kho-1.png), [ảnh](bin/kh03/release/Kho-2.png), [SRT](bin/kh03/release/Kho-SRT.png) và [Auto](bin/kh03/release/Kho-auto.png).

<a id="kh04-player"></a>
### KH04 · Trình phát nâng cao · 30/12/2026

| Mục | Kiểm tra |
|---|---|
| Đối chứng | Trực tiếp Rinachi 223, Nhập phương tiện → Từ kho → Có video ghép → RNV Test 191. Quan sát tập 1 chuyển sang tập 2, phát lại từ đầu, tiêu đề, huy hiệu, thanh tua và các biểu tượng. Đọc mã 222 trong `features.collections.virtual_player`, `player_controls`, `video_library`, `media_picker_video`, `features.fast_edit.page`, `features.video_editor.media_cache` và `native_media`. |
| Giao diện Qt | Video đơn hoặc ghép trong Kho, bộ chọn và kết quả Fast Edit dùng chung trình phát. Thanh tua toàn bộ phim, kéo tua theo nhịp 35 ms, một lần bấm phát/dừng, bấm đúp toàn màn hình, cuộn tăng giảm âm lượng, tốc độ 0,5–2×, phím tắt, tự ẩn thanh điều khiển và báo thao tác. [Ảnh chuyển tập](bin/kh04/release/Clone2.png) · [Khi phát xong](bin/kh04/release/Clone-end.png) · [MP4](bin/kh04/release/Edit-2221.png) |
| Nạp trước | Hai bộ giải mã có đầu hình và tiếng riêng. Nạp và tắt tiếng tập sau, chỉ chuyển khi bộ phát chính kết thúc. Kiểm tra tua nhanh qua nhiều tập, nhảy khi tạm dừng, giữ tốc độ/âm lượng, phát lại, rút tệp sau khi mở rồi khôi phục, đóng khi đang chuẩn bị. |
| Bản so sánh | Tệp `RNV Test 191 - Ghép 2 tập.rnv` yêu cầu khóa khi đọc trực tiếp bằng SD Studio trên môi trường thử. Dùng `Clone.rnv` và kiểm tra SHA-256 từng MP4 trùng nguồn của bộ gốc. [Kết quả](bin/kh04/release/play.json) ghi hai tập đỏ → xanh, 2.500 ms và MP4 riêng 6.000 ms. Không gọi sang Rinachi khi chạy SD Studio. |
| Âm thanh | Thử nguồn HEVC + HE-AACv2 83 giây, tua và mở lần hai. Bộ nhớ đệm xem trước của SD giữ nguyên hình, chuyển âm thanh sang AAC-LC 160 kb/s. Dọn theo ngưỡng 2 GiB, bỏ qua tệp đang dùng. Mở tệp lần đầu 3,59 giây, lần hai 0,46 giây. [Kết quả so sánh](bin/kh04/audio.json). |
| Đo thời gian | [19/19 kiểm thử](bin/kh04/hub-regression.log) gồm 8 ca phát và 11 ca chọn Kho trên các module của bản Release 08:49. Trên clip 12 giây, tập sau đã sẵn sàng ở mốc 41 ms. Cả ba tập mẫu đều có 40 khung hình và 75 khối PCM, mốc đầu hình và tiếng bằng 0. Khoảng giữa khung cuối và khung đầu tập kế là 112,1 và 230,7 ms ở 25 fps. Trung vị độ lệch mốc khung hình so với đồng hồ phát Qt là 39–40 ms. |
| Giới hạn | Đo thời gian Qt giải mã và vẽ khung hình trong ứng dụng. Chưa đo trực tiếp màn hình vật lý hay tín hiệu ra loa. |
| Kiểm tra mã 222 và 223 | So từng byte của 6 module trong hai gói mã ở Desktop/dichnguoc. Cả `virtual_player`, `player_controls`, `video_library`, `virtual_video`, `native_media`, `media_cache` đều trùng. SHA-256 của virtual_player.pyc bản 223 là `289846c8b817305f5a635545d7db460a718cd2c024d72dc961386531a9a22b01`. |
| Chuyển tập | Trên ứng dụng 223, RNV Test 191 chạy từ tập 1 đến hết tập 2 (2.500 ms). Không dùng tần suất đọc giao diện để suy ra khoảng khựng. Trong mã gốc, `VirtualVideoPlayer._load` dòng 531 nạp trước, `_status` dòng 564 chờ EndOfMedia, `_advance_ended` dòng 586 kiểm tra tập và kênh, `seek` dòng 616 bật kênh đã nạp rồi đặt lại vị trí. SD dùng [Channel.status](editor/rnv_player.py#L148), [advance](editor/rnv_player.py#L158), [apply](editor/rnv_player.py#L171) và [Player.seek](editor/rnv_player.py#L583), tránh tua lại khi đã ở mốc 0. |
| So sánh cùng Qt 6.12.0 | Dùng riêng các hàm chuyển tập và đổi lớp hình gốc với tệp đã sẵn sàng, thay giao diện phụ và tra cứu bộ nhớ đệm bằng bộ thử. SD chạy mã nguồn trên cùng môi trường. Đảo thứ tự hai bên qua 4 lượt mỗi bộ. Khoảng đo tính từ lần vẽ đầu của khung cuối đến lần vẽ đầu của khung kế, có tính cả thời gian bình thường của một khung. Ở bộ 3 tập 25 fps, trung vị 8 điểm nối là 237,09 ms trên mã gốc và 233,99 ms trên SD. Bộ RNV Test 191 24 fps có trung vị 4 điểm nối lần lượt 267,32 và 271,36 ms. Có một lần phía gốc lên tới 574,71 ms. [24 điểm đo](bin/kh04/paint-ab.csv). |
| Kết luận KH04 | Khoảng chờ chủ yếu ở trước EndOfMedia. Chưa có bằng chứng bản gốc mượt hơn ổn định. Giữ nguyên logic phát. Bổ sung [test_visible_boundary](qt_video/test_kh04.py#L69) và chạy [20/20 ca đạt](bin/kh04/boundary-release.log) trên các module lấy từ EXE Release. Hai điểm nối của lần này là 239,0 và 241,5 ms. Số 112–231 ms trước đó là phép đo nhận khung theo bộ hẹn giờ, không phải thời gian vẽ. |
| Giao diện Kho | So trực tiếp bốn tab trên 223 và đọc mã 222 ở `library_hub`, `library_design`, `library_cards`, `video_library`, `library_icons`, `media_library`. Thanh trên 60 px, thanh tìm 56 px, chân cửa sổ 64 px. Hai mốc bố cục 1060 và 1360 px. Tìm theo video, bộ hoặc nền tảng. Các lệnh bổ sung của SD Studio “Mở video ghép ảo…” và “Thêm vào kho” ở menu chuột phải nút “Dự án từ tệp…” hoặc nền lưới. Chỉnh sửa ảnh vẫn dùng Paint. |
| Ảnh kiểm thử | Đã mở trực tiếp EXE → Kho → Đã xuất → nút trên ảnh bìa Mau - Fast Edit, thanh tua chạy từ 510 tới 6.000/6.000 ms. Kiểm tra riêng phông Segoe UI và ảnh chụp bằng Qt Windows với mã lấy từ EXE. Chế độ Qt offscreen trên máy thử không liệt kê phông nào nên tránh dùng cho ảnh đối chiếu. [Lưới](bin/kh04/release/Kho-video.png) · [Danh sách](bin/kh04/release/Kho-list.png) · [Cửa sổ hẹp](bin/kh04/release/Kho-compact.png) · [Âm thanh](bin/kh04/release/Kho-audio.png) · [Ảnh](bin/kh04/release/Kho-image.png) · [Phụ đề](bin/kh04/release/Kho-sub.png). Thẻ màu là các clip kiểm thử do FFmpeg tạo. |
| Kiểm thử | [Phím tắt](bin/kh04/hub-follow.log) · [Âm thanh hỗn hợp và HLS](bin/kh04/shelf.log) · [Ghép ảo và MP4](bin/kh04/hub-library.log) · [Bốn tab và nút phát](bin/kh04/hub-release.log) · [Bản đóng gói](bin/kh04/hub-regression.log). |

<a id="tv03-223"></a>
## TV03 · Nguồn bị giới hạn · Rinachi 223

| Phần | Đối chiếu và kết quả trên Release |
|---|---|
| ✅ Hỏa Long | Đọc `features/download/source_modules/huolong/source`, `catalog_page`, `catalog_paging` và `workspace` bản 223. Kiểm tra metadata HD của một tập đại diện mỗi bộ với tối đa 8 luồng. Chỉ ghi nhận lỗi vùng xác định. Lỗi mạng không đủ để kết luận bị chặn. Hết hạn cache sau một giờ để kiểm tra lại khi đổi mạng. |
| ✅ Danh mục | Tối đa 4 lượt bù trang, giữ vị trí và bỏ trùng. Trang đầu EXE và Rinachi 223 khớp thứ tự số tập của 16 bộ. Hai trang EXE có 32 mã bộ khác nhau. Trở về trang đầu vẫn đúng thứ tự. Rinachi vẫn hiển thị trang 1 sau hai lần bấm Trang sau nên chưa so trực tiếp được trang 2. |
| ✅ Tải thật | Nguồn trả 80.1 với tập r3302kq016n. EXE từ chối liên kết giới hạn khi kiểm tra và thêm hàng đợi thử. Tập công khai t3379pgfso6 tải được 54.422.610 byte, FFprobe đọc HEVC 1280×720 và AAC, 367,79 giây. Đã dọn tệp thử. |
| 🟨 Xiaohongshu | Đọc `source_session`, `source_module_client`, `runtime_link_client`. Khởi tạo lại phiên khách tối đa một lần cho lỗi phiên. Không thử lại nếu đã hủy hoặc có yêu cầu xác minh. EXE trả 16 video sau 70,41 giây. Lỗi hết phiên kiểm thử bằng mô phỏng. |
| 🟨 Hồ sơ | Đọc `cookie_profiles` và kiểm tra giao diện Tải qua link trên 223. Nút Cookie BiliBili bị ẩn. SD giữ lối vào qua Tải qua link → Gợi ý → Hồ sơ kết nối. Dùng danh sách theo nguồn, thêm, sửa, xóa, không dùng Cookie. Tệp Netscape giả đã kiểm tra lọc miền và hạn dùng. Chưa dùng tài khoản đăng nhập thật. |
| 🧪 Mạn kịch | Đọc `public_pages.kylin_info` và `manju_page`. Đã thử dữ liệu trang mẫu, tên, mã tập, độ cao, liên kết bị khóa, kiểm tra HTTPS, tải tuần tự, lỗi một phần, dừng tải. Chưa có liên kết chia sẻ công khai thật trên hainanyuyue.com để đối chiếu trọn luồng. |

Đã chạy 16 ca trong `test_tv03`, `test_shelf219`, `test_catalog_disk`, `test_queue_quality` cả trên mã nguồn và mã đóng gói. `test_download_flow.py` chạy EXE với máy chủ cục bộ, thử giới hạn, tải song song và thử lại sau lỗi. `test_manju210.py` và `test_follow219.py` đã qua kiểm thử hồi quy.

<a id="tv04-223"></a>
### TV04 · Danh mục và tìm kiếm theo Rinachi 223

| Nguồn | Kiểm tra danh mục | Từ khóa thử trên SD Studio |
|---|---|---|
| Hồng Quả | Mạn kịch, Phim người thật, Phim AI. Mạn kịch có 26 chủ đề, gồm `反转` theo nhãn phim | 公路求生榜一 |
| Hỏa Long | 6 lựa chọn, số tập trên thẻ và trạng thái lọc theo vùng | 开心锤锤 |
| MangoTV | 37 chủ đề. Mục Phim bộ trả 765 bộ trong lần thử | 以爱为营 |
| WeTV | 12 chủ đề sau khi gộp nhãn cùng nghĩa, giữ ID riêng từng thể loại | Tales of Demon and God |
| iQIYI | 35 chủ đề. Gõ `co trang` trên 223 tìm đúng Cổ trang | Luo Xiaohei |
| DramaBox | 5 thể loại và 27 chủ đề | Số Phận |
| Anime | Sub/Dub, khóa bộ lọc không được nguồn hỗ trợ | Bananya |
| Phim truyền hình | Giữ Phim bộ, khóa lọc chủ đề | Bluey |
| Douyin | 17 lựa chọn, không có nút tìm kiếm chung | Chỉ thử danh mục |
| BiliBili | 10 thể loại, nhận từ khóa, mã và liên kết | 猫咪 |
| Xiaohongshu | 10 thể loại, không có nút tìm kiếm chung | Chỉ thử danh mục |

Đối chiếu trực tiếp thanh nguồn, biểu tượng, nút tìm kiếm, các hộp thoại và bộ chọn trên Rinachi 223. Đọc mã bản 223 trong `Desktop/dichnguoc/studio_223/features/download`, gồm `workspace`, `catalog_page`, `manju_page`, `theme_picker`, `source_tab`, `source_symbols`, `empty_results`, `search_translation`, `expanded/page`, `catalog_paging` và các bộ xử lý nguồn. Giữ 11 tab và Tải qua link. Hôm nay, TMDB, Dramabos không xuất hiện trên thanh nguồn 223.

- MangoTV tìm trên trang công khai bằng trình duyệt khách riêng của SD Studio. Cùng từ khóa trên hai ứng dụng trả 5 bộ theo thứ tự 64, 36, 50, 36 và 0 tập. Số 0 là danh sách tìm kiếm không công bố tập. Để tìm MangoTV cần Chrome hoặc Edge trên máy.
- Hồng Quả có 25 liên kết chủ đề công khai. Với `反转`, SD đọc nhãn trên thẻ và lưu vị trí trang để đọc tiếp. Khi đối chiếu 16 bộ, có 15 bộ cùng thứ tự tương đối. SD có thêm `末世选择，从解析神明开始` (111 tập, nhãn chính `反转`) ở vị trí 10. Không loại thủ công một phim hợp lệ để khớp danh sách. Số tập hiển thị theo dữ liệu tại thời điểm truy vấn.
- Kiểm tra giao diện và mã không đồng nghĩa đã đối chiếu từng ID trên mọi trang, mọi chủ đề hay mọi phiên đăng nhập. TV03 vẫn theo dõi giới hạn truy cập và Mạn kịch qua link riêng.

**Kiểm tra bản Release 30/12/2026.** [Bài thử trực tuyến](qt_video/test_tv04_live.py) chạy 33 truy vấn trong phiên tách riêng, không lỗi ở [lượt cuối](bin/tv04-live-final.log). 11/11 danh mục có dữ liệu, Douyin trả 6, các nguồn khác trả 16. Đối chiếu trực tiếp 9 từ khóa theo thứ tự trong bảng trên. Số kết quả trang đầu trên hai ứng dụng bằng nhau, lần lượt là 5, 13, 5, 1, 16, 16, 5, 10, 16. Chưa khẳng định trùng mọi tiêu đề hoặc thứ tự. Hỏa Long đổi vị trí hai bộ 30 và 59 tập ở mục 7–8. Số tập vài phim trên trang chính Hồng Quả còn khác, ví dụ 999 và 1000.

| Kiểm tra | Kết quả |
|---|---|
| Phân trang | Không trùng ID trang 1–2 MangoTV, WeTV, iQIYI. iQIYI lấy 30 mục trước khi lọc, hai trang tìm kiếm trả 32 ID khác nhau. |
| Mở từ thẻ | WeTV đọc danh sách dài từ trang phát công khai, 432/432 địa chỉ khác nhau. iQIYI mở bộ 40 tập và video lẻ 1 tập. MangoTV trả 36 tập chính từ thẻ ghi 64 mục tìm kiếm. Không tải trọn phim. |
| Giao diện | Kiểm tra bằng bàn phím trên Windows, popup WeTV 300 × 375, hàng 35 px, lọc không dấu. Khi thử 223, chuyển giữa các nguồn mở rộng đặt lại thể loại. |
| Hồi quy | 30 ca đạt với mã trong EXE, gồm [test_tv04.py](qt_video/test_tv04.py). Đã thử tải đồng thời, lỗi và thử lại trên máy chủ cục bộ. Mạn kịch và Theo dõi phim đã qua bài thử hồi quy riêng. |
| Độ ổn định | Một lượt thử trước của MangoTV hết thời gian chờ. Đã thêm một lần nạp lại trang đầu khi hết thời gian, không thử lại nếu nguồn từ chối. |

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
- [x] Đã đối chiếu 24 mốc tự động trên Rinachi 223 và SD. Xem [MA01](#ma01-capcut-223).
- [ ] Còn kiểm tra từng hiệu ứng và lỗi OCR board/boar ở trang 7.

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

  - Đã cập nhật [TT02](#tt02-223) và [TT03](#tt03-223). Cần thử thêm tự cài khi thiếu model, hai micro vật lý và đối chứng âm thanh Chatterbox cùng mẫu trên Rinachi.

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

  Các mục còn lại thuộc auth/credit/pricing và bootstrap/update/protocol ký. Xem HT03 và [HT04](#ht04-224) để biết kết quả mới về WinForms và hai công cụ thủ công.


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
  - Cập nhật ST02 ngày 30/12. STT đã dùng Python nhúng và FFmpeg đóng gói. Xem [rà phụ thuộc](#portable-223) cho các luồng còn lại.
  - Ghi nhận cũ về đường dẫn FFmpeg/Python. speech_engine.py:84,127,152,221-237 gọi thẳng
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

<a id="kiem-tra-lop"></a>
### Đối chiếu 11 lớp và điểm cắt · Release 7A2B522DBA3F

| Phép thử | Kết quả |
|---|---|
| FX221H của Rinachi 221 · 320 × 180, 30 fps | Đối chiếu MP4 tham chiếu có sẵn với bản SD xuất mới khi bật khớp khung xoay. [Sai số RGB mỗi khung](bin/edit221/final-layers-1798556792227310400/errors.csv) tính từ 0. |
| Khung 1566, 1710, 1806, 1950 | Trước 52,30 / 116,27 / 124,62 / 31,67. Sau 2,126 / 1,285 / 0,13 / 1,41. FFmpeg tính t bằng PTS nhân time_base, giữ ảnh trước ở đúng mép cắt theo between. Không kéo dài mặt nạ đã kết thúc. |
| [Bản gốc 11 lớp](bin/edit221/whip221-1798551965224050200/SDOverlay11-Compare.rnc) | Rinachi 221 và 222 nạp đủ 9 mục. Direct 1-Pass 23 nhánh, thử giải mã QSV, giải mã CPU với mã hóa QSV, sau đó libx264. Cùng lỗi alphamerge 112 × 62 và 320 × 180. SD xuất được [đầy khung](bin/edit221/final-layers-1798556792227310400/Compare-full.mp4) và [khớp khung xoay](bin/edit221/final-layers-1798556792227310400/Compare-match.mp4). Không có MP4 Rinachi của bản gốc để so trực tiếp. |
| [Bản tách lớp](bin/edit221/whip221-1798551965224050200/SDOverlay11-Split.rnc) | Hai video thu nhỏ dùng hai lớp sẵn có. Giữ 11 lớp và 9 mục. Thay Crossfade bằng 2 điểm mờ tuyến tính 0–0,98 s, bỏ phần đệm khung của cặp này. Giữ Parallax và Whip Pan Left. Hai ứng dụng cùng dùng một tệp này. Rinachi 222 xuất 21 nhánh. [SD khớp 221](bin/edit221/final-layers-1798556792227310400/Split-match.mp4) |
| [Đo ảnh](bin/edit221/final-layers-1798556792227310400/overlay.csv) | 68 khung. MAE trung bình 1.6809/255, cao nhất 2.8258. Đã sửa giữ hình quá cuối nguồn, kéo logo dự án đến hết nội dung và cỡ chữ, viền, bóng của chữ nhập. |
| [Đo âm thanh](bin/edit221/final-layers-1798556792227310400/results.json) | Cùng AAC stereo 44,1 kHz. Đo sau khi chuyển mono, mỗi bên 99.328 mẫu, tương quan 0.999991, trễ 0 mẫu trong cửa sổ ±100. Cả hai −40,8 LUFS và −38,8 dBTP. |
| Kiểm thử | 140 bài đạt. Mở bản sao bằng EXE --editor và xuất bằng export_timeline nạp từ EXE. Dự án SD không cần gọi Rinachi. |

<a id="bo-sung-222"></a>
### Phần bổ sung 222 · theo dõi riêng ngoài bảng 59 mục của 221

Đối chiếu module_map và 222_vs_221_diff.txt. Bộ xuất layer_exporter trùng bytecode giữa 221 và 222. Bảng này theo dõi riêng năm thay đổi 222. Trạng thái phản ánh chức năng và phép thử ở dưới.

| Mã | Trạng thái | Hạng mục |
|---|---|---|
| 222-01 | ✅ | Hộp sửa phụ đề và lồng tiếng dùng chung, phát qua khoảng trống, tua theo mốc, phân trang và lọc câu sửa. |
| 222-02 | 🧪 | Tạo lại từng câu hoặc toàn bộ câu sửa qua các nguồn TTS. Chuẩn hóa WAV mono 24 kHz s16, căn thời lượng, âm lượng, nối và thay đoạn, lịch sử hoàn tác. |
| 222-03 | ✅ | Edit Video lưu hiện/ẩn phụ đề, tách media giọng, nút tạo lại âm lồng trong thuộc tính, thanh công cụ và timeline lớp giọng. |
| 222-04 | ✅ | Fast Edit có thanh công cụ cuộn ngang, camera, nút sửa Sub/Lồng, trạng thái phụ đề và màu timeline, đọc trường bool. |
| 222-05 | ✅ | Kiểm tra thay đổi giao diện Review phim và thiết lập lồng tiếng. |

#### Đối chiếu và kiểm thử phụ đề 222

| Mục | Kết quả |
|---|---|
| Đối chiếu gốc | Đã mở TestDub222.rnc với 2 câu trong Edit Video và dự án phim 11 câu trong Fast Edit của Rinachi 222. Đã kiểm tra điều kiện mở, thanh phát, thao tác từng câu và đọc bytecode của subtitle_dubbing_dialog, editor_shell, editor_v2, layer_timeline, fast_edit, film_review.dialog và voiceover.settings_ui. |
| Sửa và lưu | Hộp thoại dùng chung, 25 câu/trang. Có thể lọc, lưu chữ trước, đổi giọng và tốc độ, tạo lại một câu hoặc các câu đánh dấu. Lịch sử theo lớp hoặc video giữ bản gốc và tối đa 29 mốc tiếp theo. Các bản trước cần tệp âm thanh tương ứng để khôi phục. |
| Thử giọng | VieNeu chạy cục bộ. CapCut BV074_streaming, Edge Hoài My và Google trả về giọng thật với câu thử tự tạo. Đã thử một lô trộn CapCut và Edge, khoảng trống 600 ms có RMS bằng 0. Đã sửa suy hao mono ở lớp có gain 0,5 và đo lại tỉ lệ 0,50000006. |
| Kết quả Release | Đối chiếu 12 mô-đun trong EXE với mã nguồn. 152 bài đạt, gồm 12 bài cho đợt này. EXE mở bản sao .rnc trong Edit Video, 3 lớp, 4 đối tượng. Nút tạo giọng nhanh ở thuộc tính đã thử CapCut, Undo và Redo. |
| Tệp thử 6 giây | Sửa câu đầu trong Edit Video, câu sau trong Fast Edit bằng VieNeu. WAV của câu còn lại giữ nguyên từng mẫu PCM. Xuất Edit Video bằng bộ xuất nạp từ EXE, xuất Fast Edit bằng EXE --fast-edit-batch. Cả hai MP4 có H.264 640 × 360 và AAC 44,1 kHz. Bật và ẩn phụ đề trong Edit Video cho cùng dữ liệu âm thanh sau giải mã. Đã phân tích 180 khung ở mỗi bản. |
| Bằng chứng cục bộ | [Hộp thoại](bin/edit221/dub222/release/edited.png) · [Fast Edit](bin/edit221/dub222/release/fast.png) · [Edit Video](bin/edit221/dub222/release/editor.png) · [Phép đo](bin/edit221/dub222/release/verified.json) · [Kiểm thử](bin/edit221/verify-redub222.log). Các tệp trong bin chỉ có trên máy thử. |
| Phạm vi cần kiểm tiếp | Chưa có WAV Chatterbox từ Rinachi 222 để đối chiếu vì lỗi t3_model. Chỉ thử hồ sơ clone từ giọng tổng hợp. Chưa thử giọng cá nhân. Chưa đối chiếu từng điểm ảnh ở các mức DPI. Đã thử 2.000 câu giả lập và 33 lần sửa. |

#### 222-02 · Tạo lại câu thoại cục bộ ngày 29/12/2026

Thử hai dự án 6 giây. Sửa câu đầu từ 0 đến 4 giây, tốc độ 100%. Câu kế tiếp bắt đầu ở 4,5 giây. Đã thao tác trong cả hai giao diện Rinachi 222. SD Studio chạy hộp thoại Qt tự động với các mô-đun nạp từ EXE Release và bộ tạo giọng thật trên máy. Bảng ghi thời lượng (ms) và âm lượng tích hợp (LUFS) của riêng câu đầu trước khi bù khoảng trống.

| Giọng | Màn hình | Rinachi 222 | SD Studio | SD trừ Rinachi (ms / LU) |
|---|---|---:|---:|---:|
| Piper VAIS1000 | Fast Edit | 1695,08 / −11,60 | 1637,04 / −11,69 | −58,04 / −0,09 |
| Piper VAIS1000 | Edit Video | 1683,46 / −11,39 | 1637,04 / −11,41 | −46,42 / −0,02 |
| Kokoro Maple | Fast Edit | 2005,33 / −13,44 | 2009,58 / −13,49 | +4,25 / −0,05 |
| Kokoro Maple | Edit Video | 2008,21 / −13,41 | 2008,00 / −13,42 | −0,21 / −0,01 |
| VieNeu clone | Cả hai | 2040 / −12,63 | 2190 / −12,66 | +150 / −0,03 |

- Piper và VieNeu dùng “Xin chào, đây là bản thu mới.”. Kokoro và Chatterbox dùng “Hello, this is a new recording.”. Tên hồ sơ thử là SDTest222 Synthetic. Đã tắt clone trong Rinachi và lưu lại CapCut Cô Gái Hoạt Ngôn như ban đầu.
- Ba lần thử Piper 100% trên cùng bản phát triển cho 1579–1672 ms. Cả Piper và Kokoro đều đọc chậm hơn ở 80% và nhanh hơn ở 125%. Sherpa áp tốc độ một lần, hệ thống chỉ căn lại nếu vượt khoảng thời gian còn trống.
- Với VieNeu, hai bản WAV mẫu giống nhau nhưng đường dẫn tham gia tạo seed. Khi dùng cùng đường dẫn trong phép thử riêng, đo được 2040 ms và −12,63 LUFS ở cả hai, sai số đỉnh 3 đơn vị PCM s16. Trong sử dụng bình thường SD Studio dùng hồ sơ riêng.
- Chatterbox 0.1.7 của Rinachi 222 từ chối tham số `t3_model` trong cả hai cửa sổ. Mã `features.tts.jobs._synthesize_clone` truyền giá trị v3. SD nạp trọng số v3 cục bộ bằng các thành phần của thư viện. Máy thử dùng Python 3.12 tại `AI/runtime/local-tts312` với [gói phụ thuộc riêng](editor/requirements-local-tts312.txt). Mô hình và môi trường Python nằm ngoài Git.
- Đã kiểm tra 15 mô-đun trong EXE, 154 bài hồi quy và 4 bài trang TTS đạt. MP4 clone xuất từ bộ dựng Edit Video nạp từ EXE và Fast Edit qua EXE `--fast-edit-batch` đều có hình H.264 dài 6 giây, âm AAC stereo 44,1 kHz dài 6,023 giây, cùng âm lượng −14,13 LUFS. PCM giải mã từ hai MP4 có cùng SHA-256.
- SD đạt 10/10 lượt tạo lại câu trên hai màn hình. Mọi đoạn từ 4,5 giây trở đi giữ nguyên từng mẫu so với WAV đầu vào. Trên cả hai màn hình Chatterbox mặc định đo 1620 ms / −11,81 LUFS và Chatterbox dùng hồ sơ đo 1940 ms / −12,05 LUFS. Sau điều chỉnh nhiệt độ lấy mẫu, [Whisper kiểm tra lại](bin/edit221/dub222/voices/whisper-check.json) nhận đúng câu tiếng Anh ở cả bốn tệp. Đây là kiểm tra tự động trên câu thử.
- Bằng chứng cục bộ gồm [đo từng câu](bin/edit221/dub222/voices/metrics.json), [thử tốc độ](bin/edit221/dub222/voices/sherpa-rates.json), [đo MP4](bin/edit221/dub222/voices/video.json), [nhật ký Qt](bin/edit221/dub222/voices/packed.log) và [hồi quy](bin/edit221/verify-voice222.log).

<a id="kiem-tra-cuoi-222"></a>
#### Fast Edit và Edit Video · 30/12/2026

| Phạm vi | Kết quả thực đo |
|---|---|
| Mã đối chứng | So sánh [116 mô-đun](bin/edit221/audit222/module-delta.json) của hai nhóm với 221. Có 106 mô-đun giữ nguyên, 9 thay đổi và 1 mới. Đọc logic 222 về tua, phát, lịch sử, lớp âm thanh và nhập dự án. Dùng tệp dự án và MP4 đối chứng đã có trên máy. Không chạy lại giao diện Rinachi trong lượt này. |
| Release | [217/217 bài đạt](bin/edit221/audit222/verify-release.log). Đối chiếu 17 mô-đun nạp từ EXE với mã nguồn. Fast Edit vẫn cần Python và `editor/fast_worker.py` của SD Studio. |
| 222-01 và 222-04 | [Sửa Sub/Lồng](bin/edit221/audit222/final-dialogs/fast-dub.png) cho phép tua bằng dấu phẩy, nhảy đúng trang, nghe riêng và phát liên tục. Ở câu hết lúc 2,4 giây, trình phát dừng tại 2,474 giây. Khi phát liên tục đã qua khoảng im lặng đến 3,244 giây. |
| Lịch sử | [Mốc và nội dung đã sửa](bin/edit221/audit222/final-dialogs/history.png). Xóa lịch sử không ghi đè bản nháp. [Thử dữ liệu mô phỏng](bin/edit221/audit222/stress.log) 2.000 câu, 33 lần sửa, còn 30 mốc gồm bản gốc. Mở lại, tua đến câu cuối ở trang 80. |
| FE06 và EV04 | [FastVoice.rnc](bin/edit221/dub222/voices/FastVoice.rnc) có hai câu. Fast Edit dùng bộ đọc dự án và khóa đã cấu hình. Nhập bản sao .sdfast, lưu WAV và SRT riêng, khôi phục đủ bốn mốc và mở lại. Âm thanh PCM từng mốc trùng bản gốc. [EXE xuất lại MP4](bin/edit221/audit222/packimport/Mau%20-%20Fast%20Edit.mp4) chỉ dùng dữ liệu đã lưu. Cần có video và các WAV được tham chiếu khi nhập. Chưa hỗ trợ ghi ngược .rnc. |
| 222-02 và 222-03 | Tạo lại câu bằng VieNeu thật ở hai trình, kiểm tra PCM ngoài vùng thay không đổi. [Số liệu MP4](bin/edit221/audit222/final-dialogs/verified.json) từ hàng đợi EXE Fast Edit và bộ xuất Edit Video nạp từ EXE. Hai bản Edit Video bật và ẩn phụ đề có kết quả ảnh khác ở 180/180 khung, âm thanh giải mã giống nhau. |
| EV02 | Tính điểm kết thúc mặt nạ theo khung thực của FFmpeg. FXsolo9 có 158 khung. [CPU](bin/edit221/audit222/final/FXsolo9.csv) giảm sai số RGB trung bình từ 2,333 xuống 0,853/255. [QSV](bin/edit221/audit222/final-qsv/FXsolo9.csv) đạt 0,677/255. Khung 37 và 97 tính từ 0 còn 0,00047 và 0 trên QSV. FX221H có 2.586 khung, sai số trung bình 1,501/255. |
| EV10 và EV11 | Dự án 11 lớp tách đoạn, so 68 khung với video Rinachi 222. [QSV](bin/edit221/audit222/gpu.log) sai số trung bình 1,681/255, [CPU](bin/edit221/audit222/frames.log) 1,960/255. [Âm thanh QSV](bin/edit221/audit222/split-audio-qsv.json) giải mã mono 48 kHz, 108.113 mẫu mỗi bên, tương quan 0,999990, chênh RMS 0,0011 dB. |
| Chưa đủ đối chứng | Bản 11 lớp chưa tách và năm hiệu ứng EV01 xuất được trên SD nhưng thiếu MP4 đối chứng hợp lệ do lỗi alphamerge ở bản gốc. Chưa có WAV Chatterbox từ Rinachi. Chưa thử phiên đăng nhập cá nhân, không chạy lại phim dài cả ba chế độ trong lượt này. Giữ mở các hàng tương ứng trước khi chuyển sang KH03. |
