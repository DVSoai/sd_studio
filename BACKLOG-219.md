# SD Studio · Backlog 219 và đối chiếu Rinachi 221–224

## Quy tắc đối chiếu cho mọi hạng mục

**Lấy hành vi, giao diện và icon của bản Rinachi được chỉ định làm chuẩn. Nếu có ý tưởng cải thiện khác bản gốc, chỉ ghi vào mục đề xuất riêng để duyệt sau. Không tự áp dụng vào bản đang làm.**

- [ ] Đọc sâu mã Rinachi trong Desktop\dichnguoc đúng bản đang dùng (giao diện hiện là 224, đối chiếu mã 224 khi có và ghi rõ nếu dùng mã 223). Lần theo từng thao tác từ giao diện đến dữ liệu, xử lý nền, lưu trạng thái, lỗi và khôi phục. Chỉ tra bản cũ khi bản hiện tại thiếu mã và ghi rõ giới hạn.
- [ ] Mở bản gốc đối chiếu bố cục, icon, menu và hành vi từng nguồn với SD Studio. Giữ ứng dụng Python Qt hoạt động độc lập.
- [ ] Ghi lại module và hàm đã đối chiếu, kết quả build, dữ liệu thử thật trên Release, phần chỉ kiểm tra qua mã và sai khác còn lại. Đề xuất cải tiến thêm đưa vào hàng chờ theo thứ tự.

## Bảng kiểm SD Studio theo Rinachi 221–224

**Cập nhật 31/12/2026.** Xem cột trạng thái trước khi đọc nhật ký cũ. Dấu tích chỉ áp dụng cho phạm vi ghi trên từng dòng. Các nhận xét cũ ở dưới có thể đã được xử lý ở lần build sau.

✅ Đã xử lý · 🟨 Đã làm một phần · 🧪 Cần kiểm thử hoặc đối chứng · ⬜ Chưa xử lý · ⏸ Tạm hoãn

| Tổng mục | ✅ Đã xử lý | 🟨 Một phần | 🧪 Cần kiểm tra | ⬜ Chưa xử lý | ⏸ Tạm hoãn |
|---:|---:|---:|---:|---:|---:|
| 63 | 34 | 7 | 15 | 4 | 3 |

[Kết quả FE và Web 224](#fe-web-224) · [Rà soát trước HT04](#ra-soat-ht04) · [Kết quả 11 lớp và 4 khung hình](#kiem-tra-lop) · [Hạng mục bổ sung 222](#bo-sung-222) · [Kết quả rà soát cuối](#kiem-tra-cuoi-222) · [Bộ chọn Kho](#kh03-bo-chon) · [Kho và trình phát](#kh04-player) · [Drawer 223](#thay-doi-223) · [Thay đổi 224](#thay-doi-224)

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
| Hàng chờ | 223-01…03 và 224-02…06 chưa triển khai đầy đủ. TV05…08 là đề xuất sau TV04. Giữ các mục thử thực tế và mục tạm hoãn theo bảng bên dưới. |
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
| FE11 | 🧪 | Độ dài lời Review | Đã sửa phép đo WAV, rút lời, tổng hợp lại và căn giọng. Cần đối chứng phim dài 11 phần với bản 224 sau thay đổi. [Lượt 224](#fe-web-224) |
| FE02 | 🟨 | Tên riêng và diễn giải sai | Soát tên theo OCR, nghe lại đoạn nghi ngờ, kiểm tra trên phim khác |
| FE03 | 🧪 | Khôi phục phiên AI thật | Kiểm tra đăng nhập lại, xoay tài khoản và chạy tiếp phần thiếu khi được phép |
| EV01 | 🧪 | Spin, Camera Roll, Snap Zoom, Spin Zoom và Blur In | SD đã xuất được. Cần video gốc hợp lệ cho từng hiệu ứng để so từng khung |
| EV02 | 🟨 | Chuyển cảnh và lớp phủ còn lệch | FX221H đủ 2.586 khung. Sửa 4 khung tại điểm cắt, sai số RGB trung bình 1,501/255, cao nhất 6,351 khi bật khớp 221. Đã sửa khung 37 và 97 của FXsolo9. Còn chênh màu nhỏ. [Đo CPU và QSV](#kiem-tra-cuoi-222) |
| EV03 | 🧪 | Review hình ảnh không thoại | Đã thử đọc cảnh 8 giây. Cần thử tiếp viết lời, tạo giọng và xuất phim dài |
| MA01 | ✅ | [Mốc giọng từng trang DESIRES](#ma01-capcut-223) | Tạo mới hai lượt CapCut BV074, 24/24 trang khớp lời, điểm đầu và thời lượng. Cả hai MP4 đạt −19,0 LUFS |

### Fast Edit và Edit Video

| Mã | Trạng thái | Hạng mục | Đã kiểm tra hoặc còn phải làm |
|---|---|---|---|
| FE04 | ✅ | Ba chế độ Fast Edit | Đã xuất thử cả ba và đo bảng phải theo chiều rộng vùng làm việc. [Lượt 224](#fe-web-224) |
| FE05 | ✅ | Hàng đợi và timeline | Giữ các kiểm tra hàng đợi, âm lồng và lớp chữ. Kiểm tra thêm căn giữa và kéo lớp video ở khung ngang, dọc. [Lượt 224](#fe-web-224) |
| FE06 | ✅ | Lưu tiến độ và xuất lại | Dùng lại kết quả hợp lệ, kiểm tra WAV hỏng, tiếp tục từ phần đã lưu |
| FE07 | ✅ | Tổng hàng đợi và nhật ký | Tính theo trọng số từng bước, log từng lượt viết và tạo giọng, thử hàng hai video |
| FE08 | ✅ | Phụ đề Lồng tiếng | Mốc từng từ, tách và ghép câu theo khoảng nghỉ, mốc cuối theo giọng thực |
| FE09 | 🧪 | Review phim | Đã sửa hướng dẫn theo hồ sơ và phân nhánh dữ liệu hình ảnh, thống nhất hai ID. Cần duyệt thêm nội dung nhiều phần theo từng thể loại. [Lượt 224](#fe-web-224) |
| FE10 | 🧪 | So sánh cả ba chế độ sau mọi lần sửa | Cần đồng nhất phụ đề đầu vào, nguồn AI và cấu hình giọng. Không dùng thời gian chạy lại để so tốc độ nhận dạng |
| EV04 | 🟨 | Nhập .rnc độc lập | JSON mở trực tiếp. RNCX cần khóa hợp lệ do chủ dự án cung cấp. Máy sạch chưa có khóa sẽ hỏi lại. Chưa ghi ngược .rnc. [Rà soát](#ra-soat-ht04) |
| EV05 | ⏸ | Khóa riêng của SD Studio | Thiết kế khi chốt định dạng lưu. Không đóng gói khóa của ứng dụng khác |
| EV06 | ✅ | Keyframe và preview | Đường cong Bézier, đảo easing, proxy khi lỗi phát, lớp sóng âm |
| EV07 | ✅ | Che phụ đề và OCR | Dò dải chữ, lưu khoảng nguồn, quản lý giọng theo vai và lịch sử |
| EV08 | ✅ | Xuất video | Direct 1-Pass, chia đoạn dài, điểm khôi phục, nhật ký, thử QSV và ghép âm thanh |
| EV09 | 🧪 | Tình huống xuất lỗi | Đã mô phỏng 3 ngưỡng treo và theo dõi tệp tăng dung lượng. Còn mất điện, đầy đĩa, GPU khác và Turbo |
| EV10 | 🧪 | Biên tập nhiều lớp | Đã mở 11 lớp trên Rinachi 221, 222 và SD. Đã đo hình và âm thanh bản tách video sang hai lớp trên 222 và SD. Cần đối chiếu thêm thao tác thủ công trên nhiều lớp. |
| EV11 | 🧪 | Nhập và xuất dự án phức tạp | Đã xuất từ SD dự án .rnc 11 lớp có 3 chuyển cảnh và bản tách lớp. Rinachi 221 và 222 lỗi alphamerge trên bản gốc. Cần thêm mẫu gain, kiểu chữ, hiệu ứng khác và xuất ngược .rnc. |

### Kho, Tải video và Manga

| Mã | Trạng thái | Hạng mục | Đã kiểm tra hoặc còn phải làm |
|---|---|---|---|
| KH01 | ✅ | Kho video | Ảnh bìa, tìm kiếm giữ lựa chọn, chọn khoảng, menu chuột phải, quét và phát hiện tệp hỏng |
| KH02 | ✅ | Ghép và phát .rnv | Ghép ảo, lịch sử, trình phát Qt tích hợp, tốc độ, âm lượng và toàn màn hình |
| KH03 | ✅ | Bộ chọn Kho | Fast Edit, Edit Video, TTS, STT, chọn ảnh và Auto. [Chi tiết và ảnh](#kh03-bo-chon) |
| KH04 | ✅ | Trình phát nâng cao | Nạp trước, tự chuyển tập, kiểm tra mốc hình và tiếng, giao diện Kho. [Kết quả và giới hạn](#kh04-player) |
| TV01 | ✅ | Tải video và hàng đợi | Giữ chất lượng từng mục, chống trùng, tiến độ, cache, tải tiếp MP4 có ETag mạnh |
| TV02 | ✅ | Thử phiên khách và theo dõi | Đã thử TikTok, Facebook và mùa trung gian của 2 phim Hongguo. [Chi tiết](KHO-TAI-VIDEO-219.md) |
| TV03 | 🟨 | Nguồn bị giới hạn | Đã thử giới hạn Hỏa Long và phiên khách Xiaohongshu. Còn thiếu link Mạn kịch và phiên đăng nhập thật. [Kết quả 223](#tv03-223) |
| TV04 | ✅ | Danh mục và tìm kiếm | 11 nguồn, 9 từ khóa, chủ đề và phân trang. [Kết quả và chênh lệch với 223](#tv04-223) |
| MA02 | ✅ | Review Manga 221 | Hộp thoại gộp, OCR khi thiếu chữ, viết theo lô, tạo giọng, xuất 24 trang DESIRES |
| MA03 | ✅ | Cuộn và chuyển cảnh | Cuộn liền hoặc từng trang, hai hướng, tốc độ, 8 chuyển cảnh và hoàn tác |
| MA04 | 🧪 | [Tải manga và Kho manga](#ma04-223) | Đã tải 102 trang từ 5 nguồn. Cần kiểm tra lại tính ổn định của MangaKatana vì đã phải thử lại. [Rà soát](#ra-soat-ht04) |
| MA05 | 🟨 | [Đọc và sửa truyện](#ma05-223) | Đã thử 24 trang DESIRES, 117 vùng thoại. Còn chênh nét chữ trong vùng thoại. [Rà soát](#ra-soat-ht04) |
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
| AI01 | 🧪 | Cấu hình AI | Đã cập nhật chờ, xoay nguồn và cửa sổ Web. Đã thử khách thật, còn thiếu đối chứng nhiều tài khoản đăng nhập thật. [Lượt 224](#fe-web-224) |
| AI02 | 🧪 | [Phiên Web](#ai02-224) | Gemini khách dùng chung trình duyệt đạt. ChatGPT cần xác minh, gửi ảnh cần đăng nhập. Chuyển tài khoản và phục hồi mới thử mô phỏng |
| AI03 | 🧪 | [API đám mây thật](#ai03-224) | Đã thử danh mục công khai, lỗi 401 và EXE qua localhost. Cần khóa Claude và xAI Grok để xác nhận sinh nội dung thật |
| AI04 | 🟨 | [AI MCP](#ai04-224) | Đã giữ hội thoại trong phiên, thêm tác vụ theo ID, áp phụ đề, sửa lớp, đồ thị Auto và Fast Edit. 173 bài đạt. Còn API thật và các thao tác ngoài phạm vi cho phép |

### Auto, công cụ và hệ thống

| Mã | Trạng thái | Hạng mục | Đã kiểm tra hoặc còn phải làm |
|---|---|---|---|
| AU01 | ✅ | [Lịch và nhật ký Auto](#auto-audit224) | Lưu từng bước, kiểm tra cấu hình, tiếp tục và xử lý trạng thái đăng chưa rõ |
| AU02 | ✅ | [Auto nhiều nguồn](#ht-au224) | Chọn Kho và tập theo bộ, ghép phụ đề theo tên, đăng ký kết quả, theo dõi lời thoại và khóa thao tác khi chạy. Đăng mạng thuộc AU03 |
| AU03 | 🧪 | [Đăng video](#anh-au03-224) · [Bố cục và thanh cuộn Auto](#auto-layout224) | Đã thử truyền tệp, bìa, chia khối và tiếp tục YouTube trên máy chủ thử. Còn xác thực và đăng thật trên tài khoản được phép. |
| AU04 | 🧪 | [Chạy máy khác](#portable-223) | Đã thử bản di động không có Python trên PATH. Còn kiểm tra lịch cũ và Windows máy thứ hai |
| HT01 | ✅ | Khởi động và cấu hình | Cửa sổ chính Python Qt, Thiết lập chung, Trung tâm tài nguyên và dữ liệu đã có |
| HT02 | ✅ | Dung lượng build | Dọn bản build cũ, giữ bản sao gần nhất. Ngày 29/12 giảm từ 41,21 xuống 13,53 GiB |
| HT03 | ✅ | [Hoàn tất chuyển khung desktop sang Qt](#ht03-224) | Khởi động, thiết lập, số liệu, Cập nhật, Hỗ trợ và Account chạy không cần SDStudio.Services.exe. Máy chủ riêng thuộc HT06. |
| HT04 | ✅ | Công cụ sáng tạo | [Sửa ảnh](#anh-au03-224) và [Soạn lời thoại, biên tập SRT đa ngôn ngữ](#ht04-224) đã có trên Release. Nhấp phải Phụ đề để mở hai công cụ thủ công. |
| HT05 | 🟨 | Hỗ trợ và vận hành | [Chủ đề và dọn theo nhóm đã làm](#ht-au224). Còn kiểm tra mạng, cảnh báo dung lượng, TLS, CPU và hộp thoại |
| HT06 | ⏸ | Dịch vụ máy chủ | Tài khoản, Credit, giá, ký bộ cài và cập nhật cần quyết định riêng cho SD Studio |

### Cải thiện sau TV04 · Chờ đến lượt

Giữ thứ tự các mục trước. Khi đến nhóm này, làm lần lượt từ TV05 đến TV08. [Số liệu gốc để đối chiếu](#tv04-223).

| Mã | Trạng thái | Hạng mục | Việc cần làm và cách kiểm tra |
|---|---|---|---|
| TV05 | ⬜ | Số tập trên thẻ phim | Phân biệt số mục tìm thấy, tập chính và ngoại truyện. Sau khi mở danh sách, cập nhật thẻ từ kết quả đã xác nhận. Thử MangoTV `以爱为营` với 64 mục và 36 tập chính, Hồng Quả 999/1000, WeTV 432 tập. Không ghi 0 tập khi nguồn chưa cung cấp số liệu. |
| TV06 | ⬜ | Thứ tự và độ đầy đủ của phim | Đo lại Hỏa Long `开心锤锤` ở vị trí 7–8 và Hồng Quả `反转` ở vị trí 10. So ID, thời điểm, trạng thái lưu tạm và thứ tự qua nhiều lượt. Giữ kết quả hợp lệ, kiểm tra trùng hoặc mất phim khi sang trang. |
| TV07 | ⬜ | Tốc độ và phục hồi tìm kiếm | Đo thời gian tìm MangoTV khi máy bận, kiểm tra dừng giữa chừng, trình duyệt thiếu hoặc đóng sớm. Thử mạng chậm, phân biệt lỗi nguồn với kết quả rỗng và kiểm tra thư mục phiên khách được dọn. |
| TV08 | ⬜ | Phân trang và giao diện trên nhiều máy | Lưu vị trí đọc tiếp theo nguồn, thể loại, chủ đề và từ khóa để giảm tải lại khi xem trang sâu. Kiểm tra trang 1, 2, 5, 10 rồi quay lại. So thẻ, biểu tượng, bộ lọc và điều hướng bàn phím ở 1366×768, 1920×1080 và tỷ lệ hiển thị 125–150%. |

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
