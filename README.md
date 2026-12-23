# SD Studio

Mã nguồn chính nằm trong src, giao diện tải video Qt trong qt_video, trình biên tập trong editor. Giữ nguyên cấu trúc assets, AI và tools để ứng dụng tìm thấy tài nguyên.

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

## iQIYI trong Tải video Qt

- Giao diện dùng qt_video/video_page.py và transfer_dialog.py. Danh mục và tập lấy từ src/Tools/HongguoBridge/iqiyi.cjs qua ExpandedCatalog trong WeTvCatalog.cs.
- Giữ tools/yt-dlp.exe, tools/phantomjs.exe và tools/LICENSE.BSD khi chuyển dự án. PhantomJS 2.1.1 là phụ thuộc cũ của trình đọc iQIYI, chỉ thêm vào PATH của tiến trình con cho nguồn này. Gói phantomjs-2.1.1-windows.zip từ GitHub Medium/phantomjs có SHA-256 d9fb05623d6b26d3654d008eab3adafd1f6350433dfd16138c46161f42c7dcc8.
- Sau khi build, chạy `python qt_video/test_iqiyi_live.py` để kiểm tra danh mục, tập, tìm kiếm và hàng đợi. Chạy `python qt_video/test_iqiyi_qt_live.py` để tải thật tập 1 Luo Xiaohei vào thư mục thử riêng bin/iqiyi-qt-*. Cả hai cần mạng và nội dung có thể thay đổi theo khu vực.

## Tiến độ và kết quả tải video Qt

- Tải ngay từ thẻ, chọn tập, theo dõi, video lẻ và liên kết đi qua VideoPage.begin_direct. Tập đã hoàn tất không cộng vào số video mới. Khi ẩn, nút nổi trên trang tải mở lại hộp tiến độ.
- Thêm hàng đợi chỉ lưu lựa chọn. Khi chạy hàng đợi, QueueDialog thu kết quả từng đợt rồi đọc lại các nhóm chưa hoàn tất và mở bảng tổng kết. Thử lại chỉ xử lý các đường dẫn lỗi đã chọn.
- Đối chiếu mã 1.9.7 trong features/download. Xem manju_page.py (632, 811, 1575), catalog_page.py (697, 754), workspace.py (506, 656), anime_tv/page.py (400), shared_queue.py (646), progress_dialog.py và result_dialog.py. Bản nguồn tham chiếu có đoạn khôi phục chưa đầy đủ. Nhánh liên kết riêng Mạn kịch ghi thông báo và nhật ký, còn SD Studio dùng hộp kết quả chung cho liên kết.
- Kiểm tra bản Release bằng `python qt_video/test_transfer_feedback.py`, `python qt_video/test_download_flow.py` và `python qt_video/test_queue_groups.py`. Kiểm thử mạng `python qt_video/test_hongguo_qt_live.py` hoặc thêm `--huolong` để tải hai tập thật trong thư mục riêng, giữ tập 3 ở trạng thái chờ.
