# SD Studio

**Chuẩn đối chiếu UI và logic từ nay là Rinachi 1.0.0.210.**

Mã nguồn chính nằm trong src, giao diện tải video Qt trong qt_video, trình biên tập trong editor. Giữ nguyên cấu trúc assets, AI và tools để ứng dụng tìm thấy tài nguyên.

## Kiểm thử 12 nguồn · 23/12/2026

Xem [đối chiếu 12 nguồn với Rinachi 210](LINKS-210.md) để biết link thử, kết quả quét kênh, bộ phim và chất lượng video. Đã sửa tải trực tiếp Hongguo để dùng bản đầy đủ và thêm trình đọc danh sách Facebook công khai trong HongguoBridge. Quét trang cá nhân Douyin và Xiaohongshu vẫn phụ thuộc nội dung hiển thị với khách. Các số đo bên dưới về lần thử đầu chỉ áp dụng cho lần đó.

## Tải qua link · Qt · 23/12/2026

- Dùng chung `qt_video/link_dialog.py` cho tất cả các tab. Gợi ý mở kênh TikTok @street_food619. Nguồn hỗ trợ liệt kê 12 website. Nhập TXT UTF-8 có hoặc không có BOM, tối đa 2 MB. Quét một kênh hoặc bộ mỗi lần, riêng Xiaohongshu vẫn nhận nhiều URL bài đầy đủ.
- `link-page` đọc danh sách công khai. Qt giữ các trang, mỗi trang 16 video. BiliBili, Douyin, Xiaohongshu và các nguồn phim có luồng riêng. `links-plan` ghi lượt tải trực tiếp vào direct-links.json, tách khỏi 5 vị trí hàng đợi. Tệp đã hoàn thành còn trên ổ đĩa được bỏ qua khi lập lại danh sách theo URL.
- Build bằng `./build.ps1` rồi `./qt_video/build_runtime.ps1`. Chạy `python qt_video/test_links_qt_live.py` để quét, chuyển trang, thêm/bỏ hàng đợi và tải video đầu kênh bằng dữ liệu thử riêng. Cần mạng và ít nhất 100 video công khai cho bài thử này.
- Lần đối chiếu với Rinachi 210, hai ứng dụng đều quét được 100 video, 7 trang. Video 7692898768588541207 có hình HEVC 1080×1920 và tiếng MP3, thời lượng 152,16 giây. SD Studio lưu MP4, Rinachi lưu MKV. FFmpeg streamhash cho cùng SHA-256 ở từng luồng hình và tiếng. Nhật ký thử nằm trong bin/link-win.log, bin/multi.log, bin/link-bili.log và bin/album.log. TXT có 2 URL TikTok và 1 dòng lặp tải được 2 video. Thử thêm BiliBili BV1qL4y1e7yM thành công, bộ WeTV le1lbx64do19qal mở danh sách 41 tập. Chưa xác nhận mọi định dạng URL, trang yêu cầu đăng nhập hay tải thật cả 12 nguồn qua hộp mới.

## Đối chiếu quét kênh với Rinachi 210 · 23/12/2026

- Tải qua link → Quét kênh / bộ trên Rinachi 210 trả 0 video cho trang Xiaohongshu 60f59b14000000002002eb65. Cả hai tên miền chuyển đến Rednote, 21 thẻ không có mã bài khi xem với tư cách khách. SD Studio giải thích lý do và hỗ trợ quét danh sách link bài trực tiếp.
- Douyin thử liên kết thứ hai trong bin/dyprofile.log. Rinachi báo chưa trả danh sách công khai. SD Studio quét được 4 video, tải 7707650009692750927 dài 31,53 giây tại bin/checkdy32. Kết quả có thể thay đổi theo phiên.
- Kênh BiliBili 2 báo không đọc được trên Rinachi. SD Studio quét theo đợt, giữ các trang trong Qt và dùng trình đọc danh sách dự phòng khi cần. Kiểm thử python qt_video/test_bili_channel_live.py trả 44 mã khác nhau, xem bin/profile-qt.log. Tải BV1hy4y1Y7Qs thành công sau khi xử lý thời lượng làm tròn lên theo giây riêng cho BiliBili, xem bin/profiledownload2.log. HTTP 412 vẫn có thể xảy ra.

## Bàn giao Xiaohongshu · Qt · 23/12/2026

- Rinachi 210 ẩn tìm từ khóa trên Xiaohongshu. Đã kiểm tra 10 thể loại, mỗi trang đầu 16 video. Tải qua link cho phép quét một bài, nhiều link bài đầy đủ hoặc một trang cá nhân. Khi trang cá nhân ẩn mã bài với khách, dùng danh sách link bài công khai. Chưa xác nhận quét thành công trang cá nhân bị giới hạn hoặc mọi link rút gọn.
- `python qt_video/test_xhs_qt_live.py` kiểm tra với hàng đợi riêng. Xem bin/x-final-test.log và bin/xhs-qt-_nkdel77. Đã thử quét 2 link, thêm/bỏ hàng đợi và tải thật. Video 69fffd03000000000f03ac00 ở bin/xramen/result.mp4 trùng SHA-256 với tệp Rinachi, H.264/AAC 720×1280, 1.016.475 byte. Biểu tượng thời trang và du lịch dựng lại.
- BiliBili dùng trang kênh công khai khi trình đọc danh sách thất bại. Kênh 2 trả 16 mục trang 1, 12 mục trang 3. HTTP 412 vẫn có thể xảy ra. Mở rộng trường hợp thử lại bằng MP4 của trình phát HTML5 nếu tải chính lỗi, có thể thấp hơn chất lượng đã chọn. Thử riêng phương thức tải dự phòng trên BV1qL4y1e7yM được 640×360 H.264/AAC 78,715 giây. Chưa ép lỗi để xác nhận mọi nhánh.
- Douyin chọn tab đang hiển thị khi trang tạo hai nút cùng mã. Khi có bảng đăng nhập che nút, báo lỗi thay vì lấy nhầm chủ đề khác. Đã thử lại Ẩm thực, 12 video. Khi luồng tải thiếu byte, thử địa chỉ dự phòng.

## Bàn giao BiliBili · Qt · 23/12/2026

Mở `bin/Release/SD Studio.exe` → Tải video → BiliBili. Mục Tất cả lấy danh sách phổ biến. Chín nhóm còn lại dùng bảng xếp hạng công khai. Tìm kiếm theo từ khóa trên BiliBili, dịch từ khóa sang tiếng Trung, xóa lọc và phân trang 16 video. Nhập mã BV, av hoặc link video trong Tìm / Quét sẽ tải trực tiếp. Muốn xem trước danh sách hãy dùng Tải qua link → Quét kênh / bộ.

- Kiểm thử thật bằng `python qt_video/test_bili_qt_live.py` với hàng đợi riêng. Lần thử với 猫咪 và BV1qL4y1e7yM có ảnh và tệp trong `bin/bi-qt-uim_8v70`. SD Studio lưu 1080p H.264/AAC, Rinachi 210 lưu 480p H.264/AAC. Thời lượng đều khoảng 78,715 giây.
- Kênh công khai có thể gặp HTTP 412. Thử space.bilibili.com/2 đọc được 16 video trên SD Studio, Rinachi không lấy được danh sách trong lần thử. Chưa xác nhận mọi link rút gọn, bộ nhiều phần hoặc kênh bị giới hạn. Sáu biểu tượng thể loại được vẽ lại trong thư mục assets/studio/desktop/assets/icons.
- BiliBili đã quét BV13gU6zzE7K thành 2 phần 01:45 và 01:30. Douyin thử Ẩm thực trong 17 chủ đề, lần cuối qua Qt hiện 12 video (bin/dyfoodqt6.log, bin/dy-qt-edf1epq1/food.png). Một số lần trước nguồn trả rỗng khi truy cập công khai.
- TV có thêm Supervideo khi Dropload không trả danh sách phát phù hợp. Bluey S01E01 có hai tuyến công khai. Đã thử cả hai, đối chiếu SHA-256 trùng nhau tại bin/bi-drop và bin/bi-super. Các phim thiếu IMDb vẫn báo lỗi như bản 210.
- Chạy build.ps1 và qt_video/build_runtime.ps1 để cập nhật cả EXE chính lẫn Qt. Giữ cấu trúc thư mục tools và bin/Release.

## Bàn giao Douyin và Phim truyền hình · 23/12/2026

Mở `bin/Release/SD Studio.exe` → Tải video → Douyin. Giao diện dùng Qt. Chọn một trong 17 chủ đề, bấm tiêu đề danh sách hoặc Ctrl+F để lọc theo từ khóa trong video đã quét. Dùng Tải qua link → Quét kênh / bộ để nhập một video hoặc trang cá nhân công khai. Chọn Tải trên thẻ để mở tiến độ và kết quả, hoặc thêm vào hàng đợi chung. Đường dẫn video được lấy lại khi bắt đầu tải. Edge dùng phiên khách, không cần hồ sơ trình duyệt của người dùng.

- Đối chiếu Rinachi 210 bằng video Douyin 7721169081240215461. Tệp 66.165.803 byte, HEVC 3840 × 2160, AAC. Kiểm thử thật dùng `python qt_video/test_douyin_qt_live.py` với hàng đợi riêng trong bin.
- Đã kiểm tra trang chủ, Ẩm thực, lọc, liên kết, trang cá nhân công khai, thêm và bỏ hàng đợi. Cần kiểm tra thêm các chủ đề khác, phân trang khi nguồn thay đổi và liên kết rút gọn. Douyin có thể không trả dữ liệu cho khách. Không coi tệp tải dở là hoàn tất.
- Phim truyền hình vẫn cần IMDb giống 210. Đã thử Bluey Minisodes S01E01 thiếu mã và tải Bluey S01E01. SD Studio nhận danh sách phát trực tiếp hoặc thử chất lượng khác khi danh sách con không sử dụng được trên máy chủ công khai hiện hỗ trợ. Chưa bao phủ mọi tuyến phát của 210.

## Build trên Windows

Cần .NET Framework 4.8, Windows PowerShell và Python. Chạy từ thư mục dự án.

```powershell
python -m pip install -r editor/requirements.txt pyinstaller
.\build.ps1 -Configuration Release
.\qt_video\build_runtime.ps1 -Configuration Release
python -B qt_video/test_download_flow.py
```

Mở bin/Release/SD Studio.exe sau khi build. Giọng đọc cục bộ có các phụ thuộc riêng trong requirements-tts-local.txt. Môi trường Python, mô hình tải riêng và dữ liệu người dùng không nằm trong bộ mã nguồn.

"# sd_studio" 

## Phim truyền hình trong Tải video Qt

Mốc bàn giao ngày 23/12/2026 là Phim truyền hình. Mở `bin/Release/SD Studio.exe` → Tải video → Phim truyền hình. Theo Rinachi 1.0.0.210, Phim bộ được chọn cố định và nguồn chưa có bộ lọc chủ đề. Có tìm kiếm TVmaze, liên kết bộ, theo dõi, chọn phần và tải thêm 50 tập mỗi lần. Mỗi bộ chiếm một vị trí trong hàng đợi. Dùng P1 · T1 trong bảng cho vừa cột, S01E01 trong tên tệp và tiến độ.

- Cần Edge và bộ công cụ đã đóng gói cùng Anime. Chỉ xử lý danh sách phát HLS công khai không mã hóa dạng MPEG-TS có đủ đoạn. Phim thiếu IMDb hoặc thiếu luồng tương thích sẽ báo lỗi. Thời lượng kiểm tra theo danh sách phát vì TVmaze ghi số phút làm tròn.
- `python qt_video/test_tv_queue.py` kiểm tra liên kết, theo dõi, hai trang và nhóm tập qua nhiều phần. `python qt_video/test_tv_qt_live.py` tải thật Bluey S01E01 qua Qt. Dữ liệu thử riêng trong bin. Phim có 153 tập ở thời điểm kiểm tra.
- Đã dùng 10 Credit cho một lần tải trên Rinachi. Bản SD và Rinachi cùng 52.299.877 byte, 1280×720, 438 giây, SHA-256 hai luồng H.264 và AAC khớp. Xem bin/tv-final.log và bin/tvq2.log.

## Anime trong Tải video Qt

Đã triển khai Anime. Mở `bin/Release/SD Studio.exe` và chọn Tải video → Anime. Sau khi sửa Qt, chạy cả `./build.ps1` và `./qt_video/build_runtime.ps1`.

- Danh mục, tìm kiếm và danh sách tập lấy từ HiAnime. Trong bản 210, Anime có lựa chọn Sub/Dub, các bộ lọc chủ đề và thể loại bị vô hiệu hóa. Đã đối chiếu tìm kiếm One Piece và số tập. Hai trang đầu bên SD có 32 mã phim khác nhau.
- Khi tải, ứng dụng dùng Microsoft Edge với hồ sơ tạm để đọc danh sách phát công khai của ZokoAnime. Cần cài Edge. Lần build đầu cần npm để cài playwright-core theo tools/Anime/package-lock.json. Không cam kết mọi tập đều có cả hai phiên bản. Không tải tệp phụ đề riêng.
- Chạy `python qt_video/test_anime_queue.py` để thử phân trang, liên kết, theo dõi và nhóm tập. Chạy `python qt_video/test_anime_qt_live.py` và chạy lại với `--dub` để thử tải thật Bananya tập 1 trong thư mục tạm. Đã giải mã kiểm tra cả hai tệp 1080p có hình và tiếng. Đã đối chiếu tệp với Rinachi 1.0.0.210 ngày 23/12/2026.
- Bananya tập 1 ở mức cao nhất, Sub 31.162.758 byte và Dub 28.544.989 byte. Cả hai là H.264 1920×1080, 24000/1001 fps, AAC stereo. Mỗi bản có SHA-256 luồng video và âm thanh trùng với bản tương ứng của Rinachi. MP4 chỉ khác chuỗi phiên bản Lavf61.7.100 và Lavf62.3.100. Rinachi không tạo phụ đề rời hoặc luồng phụ đề trong MP4 của tập này. Hai lượt thử dùng 20 Credit. Bộ chọn Sub/Dub bên phải, trước Chủ đề. Thể loại Anime được đánh dấu cố định.

## DramaBox trong Tải video Qt

Đã sửa tìm kiếm để giữ riêng các phiên bản có mã phim khác nhau. Với từ khóa “Số Phận”, 16 tiêu đề đầu khớp thứ tự trong Rinachi 1.0.0.210.

- Danh mục tiếng Việt và tập dùng src/Tools/HongguoBridge/dramabox.cjs. Không lưu địa chỉ media tạm trong hàng đợi. Khi tải, ứng dụng lấy lại luồng công khai và kiểm tra thời lượng bằng ffprobe. Tập cần mở khóa báo VIP khi nguồn không cấp luồng công khai.
- Chạy python qt_video/test_dramabox_queue.py để thử phân trang, theo dõi, nhóm hàng đợi và lỗi VIP. Chạy python qt_video/test_dramabox_qt_live.py để thử cả 5 mục, chủ đề, tìm kiếm, chọn tập và tải thật. Cả hai dùng dữ liệu thử riêng. Kết quả tìm kiếm và số chủ đề có thể thay đổi theo nguồn.
- Lượt thử Windows đã tải tập 1 Số Phận Bị Tráo Đổi, H.264 720 × 1280, AAC, 278,4 giây. Xem bin/dbfinal.log và bin/dbqueue.log. Chưa thử riêng trường hợp nguồn chỉ cấp HLS và chưa kiểm tra từng chủ đề.
- Bản phát hành cần chạy cả build.ps1 và qt_video/build_runtime.ps1. Các kiểm thử trên dùng mã Qt của Release với SD Studio.exe.

## iQIYI trong Tải video Qt

- Giao diện dùng qt_video/video_page.py và transfer_dialog.py. Danh mục và tập lấy từ src/Tools/HongguoBridge/iqiyi.cjs qua ExpandedCatalog trong WeTvCatalog.cs.
- Giữ tools/yt-dlp.exe, tools/phantomjs.exe và tools/LICENSE.BSD khi chuyển dự án. PhantomJS 2.1.1 là phụ thuộc cũ của trình đọc iQIYI, chỉ thêm vào PATH của tiến trình con cho nguồn này. Gói phantomjs-2.1.1-windows.zip từ GitHub Medium/phantomjs có SHA-256 d9fb05623d6b26d3654d008eab3adafd1f6350433dfd16138c46161f42c7dcc8.
- Sau khi build, chạy `python qt_video/test_iqiyi_live.py` để kiểm tra danh mục, tập, tìm kiếm và hàng đợi. Chạy `python qt_video/test_iqiyi_qt_live.py` để tải thật tập 1 Luo Xiaohei vào thư mục thử riêng bin/iqiyi-qt-*. Cả hai cần mạng và nội dung có thể thay đổi theo khu vực.

## Tiến độ và kết quả tải video Qt

- Tải ngay từ thẻ, chọn tập, theo dõi, video lẻ và liên kết đi qua VideoPage.begin_direct. Tập đã hoàn tất không cộng vào số video mới. Khi ẩn, nút nổi trên trang tải mở lại hộp tiến độ.
- Thêm hàng đợi chỉ lưu lựa chọn. Khi chạy hàng đợi, QueueDialog thu kết quả từng đợt rồi đọc lại các nhóm chưa hoàn tất và mở bảng tổng kết. Thử lại chỉ xử lý các đường dẫn lỗi đã chọn.
- Đối chiếu Rinachi 1.0.0.210 bằng CPython 3.12. Khớp toàn bộ progress_dialog, result_dialog, transfer_metrics, shared_queue và 30 hàm ở 6 mô-đun khác. Xem [báo cáo](file:///C:/Users/MarshalDev/Documents/Codex/2026-12-08/a/progress210/DOI-CHIEU.md). Mạn kịch tải liên kết công khai tuần tự, kết thúc bằng thông báo và nhật ký. Đã build Qt và thử tải thật 2 tập Hongguo, xem bin/test-210-hg.log.
- Kiểm tra bản Release bằng `python qt_video/test_transfer_feedback.py`, `python qt_video/test_download_flow.py` và `python qt_video/test_queue_groups.py`. Kiểm thử mạng `python qt_video/test_hongguo_qt_live.py` hoặc thêm `--huolong` để tải hai tập thật trong thư mục riêng, giữ tập 3 ở trạng thái chờ.
