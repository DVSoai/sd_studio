# SD Studio

**Chuẩn đối chiếu UI và logic từ nay là Rinachi 1.0.0.210.**

Mã nguồn chính nằm trong src, giao diện tải video Qt trong qt_video, trình biên tập trong editor. Giữ nguyên cấu trúc assets, AI và tools để ứng dụng tìm thấy tài nguyên.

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
