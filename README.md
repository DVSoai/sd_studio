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
