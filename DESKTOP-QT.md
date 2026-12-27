# SD Studio · Khung ứng dụng Python Qt

Chuẩn tham chiếu hiện tại là Rinachi 219. Giai đoạn 1 chuyển điểm khởi động, cửa sổ chính và chuyển trang. Chưa chuyển toàn bộ ứng dụng khỏi .NET.

## Lộ trình 9 giai đoạn theo kế hoạch ban đầu

1. EXE, cửa sổ chính và điều hướng Python Qt.
2. Cấu hình, lưu trữ và Trung tâm tài nguyên.
3. Nhà cung cấp AI, Gemini Web, ChatGPT Web và AI MCP.
4. TTS, STT, Giọng clone và Phụ đề. Kiểm tra cả hồ sơ clone dùng trong TTS.
5. Xử lý Tải video, hàng đợi, tìm kiếm và Kho video.
6. Tải manga, Kho manga và Dịch truyện.
7. Phụ thuộc C# còn lại của Auto và Edit Video.
8. Fast Edit và Review tóm tắt.
9. Tiện ích hệ thống, bỏ C# và build Python độc lập.

## Khởi động

- Chạy `bin/Release/SD Studio.exe`. Đây là ứng dụng Python/PySide6 được PyInstaller đóng gói từ `qt_video/desktop_main.py`. Cần giữ thư mục `SDStudioRuntime`, tệp `SDStudio.Services.exe` và tài nguyên đi kèm trong Release.
- Python tạo cửa sổ chính, quản lý thanh tiêu đề, phóng to, thu nhỏ, kéo, đổi kích thước, thu gọn thanh bên và chọn trang trong `studio_workspace.py`. Các trang dùng lại cùng đối tượng khi chuyển qua lại. Fast Edit có trang dự án riêng từ giai đoạn 8.
- `SDStudio.Services.exe --desktop-service` nhận lệnh và gửi trạng thái qua hai luồng chuẩn. Tiến trình .NET chạy vòng lặp xử lý sự kiện ẩn cho các dịch vụ và hộp thoại cũ. Cửa sổ Qt không nằm trong cửa sổ WinForms. Cơ chế nhúng cũ chỉ còn cho lệnh thử riêng `--qt-video-embed-test`.
- Trình biên tập video vẫn là tiến trình Python riêng. Dịch vụ quản lý việc mở, đóng và chuyển thông tin kích thước vùng hiển thị do Qt cung cấp. Khi đóng, cửa sổ chính chờ dịch vụ xác nhận để trình biên tập và các hàng đợi giọng nói có cơ hội xử lý yêu cầu đóng.
- `--open-project <đường dẫn tuyệt đối tới .rncclone>` đi vào cửa sổ Qt. Các lệnh dòng lệnh cũ được chuyển tiếp sang dịch vụ. Các thành phần nội bộ gọi trực tiếp dịch vụ để tránh khởi động giao diện cho mỗi truy vấn.

## Build và kiểm tra

Chạy từ thư mục dự án. Đóng ứng dụng trước khi thay bản Release.

```powershell
.\build.ps1 -Configuration Release
python -X utf8 qt_video/test_desktop_live.py
```

Dùng `-ServicesOnly` để dựng lại phần dịch vụ mà không thay EXE Qt. Khi chỉ thay tài nguyên hoặc cần đóng gói lại thủ công, dùng `qt_video/build_runtime.ps1` sau khi đã có đủ dịch vụ và tài nguyên. Thư mục `bin/QtRuntimeBuild/previous-*` chứa bản trước khi thay EXE Qt. Nếu khôi phục cần dùng đúng cặp EXE và thư mục runtime tương ứng.

## Phần còn lại

- Chuyển tiếp quản lý phiên AI Web, định tuyến dịch, TTS/STT, phụ đề, tải video và các hộp thoại cũ. Kho video, Hỗ trợ, Cập nhật, Giao diện, Account và Dọn rác vẫn dùng WinForms.
- Kiểm thử thêm chuyển màn hình có tỉ lệ hiển thị khác nhau, đóng trong khi tải hoặc khi có thay đổi chưa lưu, cài mới trên máy khác. Chưa kiểm thử lại toàn bộ nguồn, tác vụ dài hoặc xuất bản trong đợt đổi khung này.

## Kiểm tra bản chuyển giai đoạn 1

- Build thành công. EXE chính mở trang Dự án trực tiếp, không cần SDVideoQt.exe cũ. Thử --timeline-voices trả JSON hai giọng. Mở dự án mẫu bằng --open-project trên Release thấy timeline và lớp âm thanh.
- Bài thử tích hợp chạy với dịch vụ thật qua các trang TTS, STT, Phụ đề, Auto, Dịch truyện, Giọng clone, Edit Video, mở Thiết lập chung, gập thanh bên, thay trạng thái cửa sổ và đóng dịch vụ. Chạy thêm luồng chuyển từ dự án sang TTS và quay lại Edit, sau đó thoát với mã 0.
- Tải video hiện Đang tham chiếu Hongguo và trả 16 phim. Tải manga, Kho manga chuyển đúng trang. Trên Release mở được Thiết lập chung và Kho. Công cụ Windows nhận nhầm định danh tiến trình hộp thoại Kho thành services.msc nên chưa tự kiểm tra được nút Đóng Kho.
- Nhật ký cục bộ trong bin gồm desktop-release.log, desktop-final-test.log, editor-host.log và testdesktopmedia.log.

## Giai đoạn 2 · Thiết lập chung và Trung tâm tài nguyên

- Đã đối chiếu nội dung 5 mô-đun preferences, preferences_dialog, resources, resources_page và manga_resources trong hai gói do người dùng cung cấp. Bản 216 trùng bản 212 ở các mô-đun này. Đây là đối chiếu mã và hành vi đã biết, chưa kiểm tra từng pixel trên cửa sổ 216.
- Desktop Python nhận thay đổi trong Thiết lập chung. profile_store.py kiểm tra giá trị và lưu preferences/profile bằng QSettings tại %LOCALAPPDATA%/SD Studio/preferences.ini khi người dùng bấm lưu. Các tệp cũ tại %LOCALAPPDATA%/Rinachi Studio-clone vẫn cần cho bộ xử lý hiện có. Tệp riêng được ưu tiên khi còn tồn tại. Khóa API dùng DPAPI theo người dùng, không đưa vào INI. Không đổi hoặc xóa thư mục dữ liệu cũ.
- model_store.py và resource_catalog.json quản lý 16 mục, phát hiện cài đặt cũ, kiểm tra mã băm khi tải, dùng vùng tạm, giữ lại thư mục thiếu tệp khi cài lại. Trung tâm tài nguyên không gỡ tài nguyên dùng chung. Các bộ xử lý cũ trong dịch vụ đọc cùng danh mục qua bản sao bin/Release/qt_video. Phải build cả dịch vụ và Qt bằng build.ps1. Không đưa model, hồ sơ người dùng hoặc tệp bin lên Git.
- Bản Release đã bỏ trình cài C# và hộp WinForms của tác vụ chờ. Đường gọi cũ đi qua --task-resources trong EXE Qt. Riêng tác vụ cũ đòi model cục bộ có thể hỏi cài bản riêng khi chỉ có bản dùng chung. Chưa thử cài trọn bộ Manga/PyTorch qua hộp này. C# còn phục vụ động cơ xử lý, thông tin nguồn AI và giọng, kiểm tra kết nối, làm mới thiết lập và các kho riêng của từng tính năng.
- Khắc phục thoát khi luồng GPU đang chạy và dừng đọc ảnh đại diện khi đóng cửa sổ. test_desktop_live.py đã kiểm tra cả bản nháp, mở trung tâm, lưu và đọc lại trong hồ sơ tạm. test_phase2.py gồm 7 phép thử lưu trữ, lỗi và hoàn tác, bảo vệ khóa, cài đặt và gỡ.
- Bộ kiểm thử 65 bài đạt. Tải thật RapidOCR vào thư mục riêng, tải lần hai bỏ qua rồi gỡ. Kiểm tra 29 tệp AI/models và 26.902 tệp Manga dùng chung theo tên, kích thước, thời điểm ghi không thấy thay đổi. Đối chiếu SHA-256 của 5 tệp txt ban đầu chỉ có video-download-log.txt thay đổi.
- Whisper xuất SRT giống từng byte, VieNeu 100% và 130% ra WAV 24 kHz, OCR trang 2 DESIRES (9 nhóm RapidOCR và 10 nhóm Manga), mở lại dự án Edit, Auto tải Hongguo tập 7, Review cục bộ, thử lại tệp lỗi và nhận kết quả tải qua link đều chạy được. Nhật ký máy này nằm trong bin/phase2-suite.log, phase2-save.log, phase2-real.log, phase2-ocr.log, phase2-release-tests3.log và phase2-final.log.
- Cần tiếp tục thử cài mới từng gói lớn, mất mạng giữa chừng, máy sạch, dịch vụ có tài khoản, toàn bộ nguồn trực tuyến và tác vụ dài. Không đăng nội dung thật lên nền tảng bên ngoài.

## Giai đoạn 3 · AI MCP và kết nối API

- Chuẩn 216 có thay đổi ở agent, context_budget, inference và tools. SD Studio giữ 46 lệnh sẵn có. Chạy bằng Python Qt trong qt_video/ai_agent.py. Lịch sử giới hạn 12 mục, mỗi mục 1.600 ký tự, riêng yêu cầu mới tối đa 16.000 ký tự. Lệnh trực tiếp hoạt động khi chưa có khóa. Lệnh do model đề xuất đi qua danh sách cho phép và chế độ xác nhận hoặc Tự làm.
- Với yêu cầu chuyển nhiều trang, model có thể trả more=true. Sau 30 ms kiểm tra trang, đưa kết quả chuyển trang và trạng thái hộp cài đặt vào bước kế tiếp. Giới hạn 100 bước và tối đa 6 lần nhắc tiếp khi phản hồi chỉ hứa thực hiện. Dừng yêu cầu sẽ loại phản hồi muộn. Máy chủ từ xa vẫn có thể tiếp tục xử lý yêu cầu đã gửi.
- ai_api.py xử lý danh sách model, kiểm tra kết nối, đọc khóa DPAPI và gọi API. Các bộ xử lý dịch và Review cũ gọi EXE chính qua --ai-inference bằng stdin/stdout. Cần giữ đúng cặp EXE. Không nhập khóa hoặc prompt trên dòng lệnh.
- mcp_tools.py thay McpPage.cs. Kết nối JSON-RPC qua HTTP cục bộ hoặc HTTPS, hỗ trợ phiên, SSE, phân trang, xem mô tả và xác nhận trước khi gọi công cụ. Không lưu token vào tệp URL. Lệnh --test-mcp của EXE chính được giữ lại.
- AssistantWindow.cs chỉ còn cầu nối lấy trạng thái hàng đợi, dự án và Kho. Đã chuyển quản lý phiên và bộ dịch sang Python ở bước tiếp theo. Chưa có đủ bộ công cụ chuyên sâu của 216, chưa thử tài khoản hoặc nguồn API tính phí. Cần đối chiếu thêm thao tác nhiều bước với hộp thoại, tác vụ dài và trực tiếp trên giao diện Rinachi 216.
- Kiểm tra bằng SD_TEST_RELEASE=1 và python -X utf8 qt_video/test_ai_phase3.py -v. Dùng máy chủ HTTP thử cục bộ để kiểm tra giao thức, không cần khóa thật. Xem bin/phase3-release.log, phase3-desktop-final.log, phase3-live.log, phase3-suite-final.log và phase3-final.log.

## Giai đoạn 3 tiếp theo · AI Web và dịch · đối chiếu 216

- Chạy bin/Release/SD Studio.exe cùng SDStudio.Services.exe và SDGeminiQt trong cùng bản Release. Máy build cần PySide6, PyInstaller và websocket-client. Hồ sơ thật vẫn ở %LOCALAPPDATA%/Rinachi Studio-clone/AI-Web. Không đổi tên thư mục, không chép hồ sơ Chrome cá nhân. Khóa liên tiến trình QLockFile và trạng thái xoay riêng trong %LOCALAPPDATA%/SD Studio. Giữ nguyên phiên cũ khi tài khoản hết hạn mức.
- qt_video/web_sessions.py xử lý đăng nhập, kiểm tra trạng thái, xoay tài khoản đang dùng, bỏ qua tài khoản tạm ngưng, chờ 15 phút sau báo hết hạn mức rồi kiểm tra lại khi có tác vụ. Dùng khách cuối cùng. Khi có yêu cầu xác minh thì dừng. Khoảng chờ 15 phút là thiết lập tương thích SD, chưa xác nhận bằng tài khoản thật trên 216.
- qt_video/translation_engine.py xử lý --translate-batch, gọi API hoặc Web, chia nhóm, kiểm tra số câu, đổi nguồn, M2M100, Google, thuật ngữ và rà soát lồng tiếng. C# vẫn giữ đầu vào dịch vụ, lọc cấu hình và tìm model, tích hợp STT, phụ đề, truyện, lồng tiếng, Review và cache tiêu đề. Chưa chuyển toàn bộ SDStudio.Services sang Python.
- Đã đối chiếu các module liên quan trong hai bản xuất 212 và 216. Chưa kiểm chứng trực tiếp mọi tình huống trên giao diện 216. Chỉ thử tài khoản giả lập và khách thật. Chrome với máy chủ thử chạy bằng tools/AIWeb/web_sim.py và web_recovery.py. Chạy tools/AIWeb/web_live.py gemini-web sample để thử ba câu trên bản đóng gói trong thư mục khách tạm.
- Kiểm thử Release có log trong bin/web-*-final.log. Google Dịch và M2M100 chạy phụ đề, truyện, lồng tiếng. Bài thử M2M100 đặt RINACHI_M2M100_DIR riêng trỏ vào bản model có sẵn của Rinachi và RINACHI_M2M100_PYTHON trỏ vào bin/web-m2m/Scripts/python.exe với ctranslate2 và sentencepiece. Không đổi thiết lập mặc định, chưa kiểm tra tự tìm M2M100 trên máy sạch.
- Gemini Web khách dịch được ba câu ở lần cuối, trước đó có lần không sẵn sàng. ChatGPT khách vẫn yêu cầu xác minh. Tạm hoãn API đám mây bằng khóa thật theo yêu cầu. Không đưa khóa, hồ sơ hoặc model vào Git.

## Giai đoạn 4 · TTS, STT và Phụ đề

- desktop_main.py chuyển lệnh trực tiếp tới speech_jobs.py. speech_catalog.py đọc hồ sơ và tùy chọn hiện có. speech_engine.py dùng FFmpeg, editor/studio_tts.py, Whisper và Silero. Đã bỏ bộ xử lý C# cũ của ba trang. Các điểm gọi từ trình biên tập cũ vẫn qua SDStudio.Services.exe rồi chuyển lệnh sang EXE Qt. Các chức năng khác còn dùng C#.
- Chạy python qt_video/test_speech_jobs.py để thử giới hạn hàng đợi, bỏ qua mục đã xong, thử lại, dừng, tên trùng và bảo toàn mốc khi dịch. Trên máy phát triển, bin/p4-jobs-final.log ghi kết quả tạo giọng có hiệu ứng, nhận dạng bằng ba model, tạo và đọc phụ đề, dò khoảng thoại. Kiểm tra từ tệp, chưa thử micro. Whisper Base nghe sai câu thứ hai trên mẫu, Medium nhận đúng. VAD dùng AI/voice-runtime và mô hình Silero có sẵn, không cần nạp PyAV.
- Đối chiếu 62 module theo tên trong module_map.json giữa hai gói người dùng cung cấp 212 và 216. Có 60 tệp giống nhau. Cần kiểm tra thêm direct_voiceover và video_editor.auto_subtitles.pipeline đã thay đổi. So sánh tệp chưa xác nhận tương đương hoạt động với 216.
- Chưa thử lại Piper, Kokoro, Chatterbox, toàn bộ hiệu ứng và tất cả nhà cung cấp dịch sau nhận dạng. Xem AI-212.md về ChatGPT khách và API đám mây.

- Release đã build, 85 bài qua trong bin/p4-suite-final.log và 1 bài mở trang Qt trong bin/p4-ui-final.log. Đã kiểm tra cầu nối SDStudio.Services với --test-subtitle-editor, --timeline-voices và --timeline-speak cho David, Zira. Google và M2M100 chạy được ba tuyến trong bin/p4-translate.log, M2M100 dùng đường dẫn riêng như giai đoạn 3.
- Kết quả EXE trong bin/p4-1798254933277652000. Cả năm WAV dài 9,5 giây, 44,1 kHz. So với bin/tts-test/final212 của SD trước chuyển đổi, đo theo khung 10 ms ở ngưỡng -50 dBFS cho Edge, Google, CapCut, VieNeu thấy lệch cuối câu tối đa 10 ms, RMS lệch tối đa 0,04 dB. Không đo trực tiếp Rinachi 216. STT trên google.wav nhận đúng ý cả ba câu nhưng câu 2 bắt đầu 2 giây thay vì 4 giây theo SRT đầu vào. Cần kiểm tra lại căn thời gian theo từ trước khi kết luận tương đương.

## Chuẩn hiện tại · Rinachi 1.0.0.217

Đã cập nhật launcher lên 217. Dùng 217 cho các lần đối chiếu tiếp theo. Kết quả STT trong bin/stt217/compare217.csv lấy từ bộ Faster-Whisper 1.2.1 đi kèm 217 và luồng STT SD, CPU int8, tiếng Việt, beam 5, không lọc VAD. Hai tệp bin/p4-1798254933277652000/google.wav và bin/p4-qt-1798254772018452700/q.wav, ba model Base, Small và Medium, 18 cặp câu khớp lời và thời gian. Đây là phép thử bộ nhận dạng, tách riêng kết quả trên giao diện. Với google.wav, FFmpeg -45 dB phát hiện câu hai ở 4,065 giây. Small xuất từ giây 2, căn theo từ của Phụ đề từ 4,05 giây. Bản q.wav có hiệu ứng khiến Small nghe sai từ “sẽ”. Base sai trên cả hai tệp.
Công cụ so từng câu là tools/compare_stt_srt.py. Đã sửa tools/test_speech_timing.ps1 để dùng tools/check_cue_mix.py thay cho hai lớp C# không còn tồn tại. Bài thử mẫu tiếng Anh và mẫu nén thời lượng đã qua.

### Xác nhận trực tiếp giao diện STT 217

Đã nhập google.wav vào Rinachi Studio 1.0.0.217, chọn tiếng Việt, giữ nguyên ngôn ngữ nhận dạng và xuất SRT riêng cho từng model. CPU int8. Cả 9 cặp câu của Small, Base, Medium trùng lời và lệch 0 ms ở cả hai đầu so với SD (Small chạy EXE Release, Base và Medium chạy bộ xử lý Python SD). Xem bin/stt217/compare-ui217.csv và ui-google-*.srt. Câu hai bắt đầu ở giây 2 với Small, giây 3 với Base và Medium, giọng thực khoảng 4,065 giây. Base nhận sai trên cả hai. Không thay đổi STT mặc định. Nếu cần thời gian sát lời hơn, kiểm thử riêng chế độ căn theo từ ở Phụ đề. q.wav mới so ở cấp bộ nhận dạng.

### Bổ sung giai đoạn 4 · Giọng clone

Thư viện và phần chuẩn hóa mẫu đã ở qt_video/voice_profiles.py. TTS lấy hồ sơ qua speech_catalog.py và speech_jobs.py. Đã chạy qt_video/test_clone_live.py với google.wav tổng hợp trong thư mục tạm, tạo và đổi tên hồ sơ, nạp trong TTS rồi xuất giọng VieNeu ra bin/p4-clone-217.wav (1,76 giây). Không sửa hồ sơ thật. Chưa thử micro và Chatterbox. Lệnh điều hướng Giọng clone vẫn đi qua thông báo trang chung của dịch vụ.

## Giai đoạn 5 · Tải video và Kho · Rinachi 217

- Khởi chạy bằng bin/Release/SD Studio.exe. desktop_main.py nhận --qt-video-query trực tiếp bằng video_worker.py. Auto chuyển đường dẫn cũ sang EXE chính tại editor/auto_sources.py. Giữ dịch vụ .NET cho các tính năng khác. Mã cũ QtVideoBridge và MediaStudio trong src chưa bị xóa.
- video_sources.py và video_constants.py xử lý danh mục, tìm, tập, quét kênh, dịch tên, tải và kiểm tra thời lượng. Vẫn cần HongguoBridge, Node, yt-dlp, plugin WeTV và FFmpeg/FFprobe. Bộ đọc Hongguo dùng thư mục trạng thái chung để giữ con trỏ phân trang. Không thay đường dẫn cấu hình cũ.
- Hàng đợi dùng lại film-queue.json, hongguo-series-queue.json, direct-links.json, các tệp theo dõi và khóa film-queue.lock. Tải vào thư mục tạm trước khi xuất MP4. Mở lại tiếp tục theo tập. Chưa có cam kết tiếp tục từng byte của tệp dở.
- Kho Python Qt tại video_library.py. Nút Kho, Xem kho video và AI MCP đi qua Desktop.dispatch. Có tìm kiếm, nhóm bộ, tệp rời, lưới, danh sách, xem trước, chọn khoảng, ghép ảo hoặc thật và tạo dự án qua editor/shelf_project.py.
- Thử bằng dữ liệu cách ly, không ghi đè hồ sơ người dùng. test_queue_groups.py xác nhận 176 tập chiếm 1 vị trí và chặn bộ thứ 6. test_download_flow.py xác nhận khôi phục, lỗi HTTP 404, thử lại đúng tập lỗi và tải song song. test_transfer_feedback.py xác nhận tiến độ, ẩn, mở lại và kết quả. test_video_library.py tạo hai clip, thử ảnh xem trước, lọc, ghép, tạo dự án.
- Đối chiếu trực tiếp cửa sổ Kho, danh sách nguồn, hộp tìm Hongguo và hàng đợi của Rinachi 217. Chưa đối chiếu từng pixel và mọi tổ hợp nguồn, chất lượng, tài khoản. Quét trang cá nhân Xiaohongshu có thể bị ẩn với khách, BiliBili có lượt trả HTTP 412. Không thay đổi quyền truy cập nguồn.

### Kiểm thử giai đoạn 5

- Bản Release đã tải MP4 thật từ 12 nguồn Tải qua link, FFprobe đọc được video và âm thanh. Xem bin/p5-all.log (chỉ trên máy này). Tìm theo từ khóa, ID, link và quay lại trang tìm đã qua test_search_live.py. Có thể chạy lại bằng python -X utf8 qt_video/test_links_matrix_live.py Hongguo Huolong trong thư mục dự án. Kiểm thử mạng có tải dữ liệu và tạo thư mục riêng trong bin.
- Hongguo đã thử 2 tập qua Qt, tập thứ ba giữ nguyên trong hàng đợi. Anime kiểm tra danh sách Sub/Dub và tải thật một tập Bananya. TV kiểm tra mùa, danh sách, tập và theo dõi. DramaBox thử tập khóa VIP và xác nhận không tạo tệp giả.
- test_video_state.py kiểm tra JSON có BOM, đọc khi khóa đang giữ, khôi phục trạng thái khi có hoặc không có tệp, chọn thêm tập, tránh tải trùng. test_video_shell.py mở trang Tải video, Kho từ cửa sổ chính và lệnh AI MCP bằng hồ sơ video tạm. Không đặt tên hàm xử lý tệp là open vì sẽ che QDialog.open.
- Kiểm tra tiến trình trước khi thay bản Release. build_runtime.ps1 dùng phép đổi tên thư mục trên cùng ổ, tránh di chuyển một phần khi có DLL đang chạy. Không xóa thư mục người dùng. Các EXE cũ lưu ở bin/QtRuntimeBuild/previous-*.
- TV tải thật Bluey S01E01, kiểm tra tiêu đề theo mùa, chọn khoảng và tiến độ tại bin/p5-final-tvqt.log. Anime và TV có bài thử giao diện riêng, ngoài 12 nguồn Tải qua link. Các tệp thử và nhật ký bin không đưa lên Git.

#### Kết quả FFprobe của mẫu Tải qua link

Mỗi nguồn một liên kết trong test_links_matrix_live.py. Các kích thước này chỉ áp dụng cho mẫu đã tải. Chưa so chất lượng cùng tập trên từng nguồn với Rinachi.

| Nguồn | Khung hình | Hình / âm thanh | Giây |
|---|---|---|---:|
| YouTube | 1920×1080 | h264 / aac | 29.88 |
| TikTok | 1080×1920 | hevc / mp3 | 152.16 |
| Hongguo | 1920×1080 | hevc / aac | 140.27 |
| Facebook | 1080×1080 | vp9 / aac | 44.48 |
| Huolong | 1280×720 | hevc / aac | 130.90 |
| WeTV | 1280×720 | h264 / aac | 475.22 |
| iQIYI | 1280×720 | h264 / aac | 304.60 |
| MangoTV | 1280×532 | h264 / aac | 1129.79 |
| DramaBox | 720×1280 | h264 / aac | 278.40 |
| Xiaohongshu | 720×1280 | h264 / aac | 3.73 |
| BiliBili | 1920×1080 | h264 / aac | 78.71 |
| Douyin | 3840×2160 | hevc / aac | 83.01 |

### Xác nhận bản Release cuối giai đoạn 5

- Đã thay EXE và runtime trong bin/Release. Kiểm tra sau khi cài đạt cả ba bài trong bin/p5-installed-*.log. Danh mục 16 mục, Kho mở từ cửa sổ chính và AI MCP, tải thật 2 tập Hongguo qua Qt. Ma trận 12 nguồn chạy trước lần đóng gói cuối. TV đã tải thật Bluey S01E01.
- Chuẩn giao diện vẫn là Rinachi 217. Đã tham khảo thêm Desktop/dichnguoc/decompiled_212/features, gồm shared_queue (5 bộ), search_translation và collections/video_library. Kho SD Studio có ghép thật và ảo, chưa có đổi thứ tự clip thủ công và chọn tệp đầu ra khi ghép như mã 212. Cần đối chiếu hai thao tác trên 217.
- Chú ý quét kênh BiliBili có lúc trả HTTP 412 và Xiaohongshu có hồ sơ ẩn danh sách với khách. Tải bằng liên kết đơn đã qua kiểm thử.

### Đối chiếu trực tiếp Rinachi 217 ngày 26/12 – cập nhật thay cho ghi chú ghép ở trên

- Tải qua link → Quét kênh / bộ. Với https://space.bilibili.com/2 Rinachi báo không tìm thấy video công khai, SD Studio trả 32 video trong lần chạy bin/p5-compare217.log. Với https://www.xiaohongshu.com/user/profile/60f59b14000000002002eb65 Rinachi trả 0 video sau hơn 2 phút, SD Studio báo ẩn mã bài với khách. Hai link lẻ tải được. Không thay logic nguồn chỉ vì lỗi quét xảy ra phía dịch vụ.
- Đã mở Ghép tập trong Kho 217 với 8 video, kiểm tra hai chế độ rồi hủy. SD Studio đã có hộp ghép Python Qt, đổi thứ tự kéo thả hoặc Lên/Xuống, chọn nơi lưu, chặn trùng tên, nhận tệp ngoài thư mục mặc định ở mục Đã ghép. Thử bằng hai clip màu và hai tập Hongguo. Chạy python -X utf8 qt_video/test_video_library.py hoặc truyền thêm hai đường dẫn MP4 có hình đầu khác nhau và cùng thông số. Kiểm tra HEVC/AAC, thời lượng, khung hình đầu và thứ tự nguồn .rnv. Chưa kiểm tra ghép các tệp khác codec hoặc khác kích thước.

### Ghép video không tương thích · Rinachi 217

- Đã thử 3 bộ SDMix217A/B/C (mỗi bộ 2 clip MP4 có màu và tần số âm khác nhau) trực tiếp trong Kho Rinachi 217. A khác codec H.264/HEVC, B khác kích thước 640×360 và 480×360, C khác cả hai. Rinachi hỏi trước khi chuyển mã và xuất H.264 640×360 24 fps, AAC stereo 48 kHz. 96 khung hình, điểm chuyển tại khung 48. Thời lượng container Rinachi 4,021333 giây và SD Studio 4,000 giây.
- qt_video/video_merge.py kiểm tra thông số từng tập, đợi xác nhận, chuyển mã theo kích thước và fps của tập đầu, giữ tỉ lệ bằng đệm viền, bù im lặng khi thiếu audio. Tệp tương thích dùng stream copy. Kết quả qua kiểm tra trước khi đổi tên. Đã thử hủy ở bước chờ, kiểm tra không ghi tệp. Ghép ảo không đi qua bước chuyển mã.
- Chạy python -X utf8 qt_video/test_merge217.py với thư mục mẫu SDMergeTest217 trong Output của Rinachi để đối chiếu, hoặc không truyền đường dẫn để tự tạo clip trong thư mục tạm. Đã thử thêm Hongguo HEVC 1080p + H.264 720p và clip dọc 24 fps không tiếng. Khác biệt triển khai là chuyển mã CPU theo từng tập với tệp trung gian tạm, cần dung lượng trống. Chưa kiểm thử các container khác MP4 hoặc ghép bộ dài hàng trăm tập.

### GPU và hộp tiến độ ghép · thay thế ghi chú CPU và tệp trung gian ở trên

- Đối chiếu Rinachi 217 trong Kho với bộ SDGPU217 và SDCheck217. Chi tiết và metadata FFprobe xác nhận h264_qsv, Intel Iris Xe. GeForce MX350 từ chối NVENC. Quan sát thư mục đầu ra của Rinachi thấy 00000.txt, 00001.txt và merged.mp4 trong thư mục tạm .rinachi-*, không thấy video trung gian riêng từng tập.
- SD Studio thử mã hóa thật theo thứ tự NVENC, QSV, AMF cho H.264, dự phòng libx264. Luồng hình và âm thanh từng tập đi vào cùng bộ mã hóa qua đường ống Windows. Không còn MOV/PCM theo tập trên đĩa. Còn tệp kết quả tạm trước khi kiểm tra và đổi tên, nhật ký tạm và danh sách nối khi ghép nguyên bản. Ghép ảo không chuyển mã.
- So sánh giao diện chờ, tiến độ, Chi tiết và hoàn tất. Xem bin/gpu217-{confirm,progress,details,done}.png. qt_video/test_merge_gpu217.py dùng mẫu SDGPU217 và SDMix217A trong LocalAppData/Rinachi Studio/Output/SDMergeTest217. Thử 28 giây 1280×720, 840 khung hình. Kiểm tra mất GPU mô phỏng, hủy và dọn tệp, chưa thử thành công trên máy có NVENC/AMD. Tác vụ giải mã và đổi kích thước vẫn dùng CPU.

### Giai đoạn 6 · Manga và Dịch truyện · 26/12/2026

- Giai đoạn 5 không còn vướng mắc ngăn chuyển manga. Vẫn theo dõi BiliBili 412, XHS quét hồ sơ khách, NVENC/AMD, ghép hàng trăm tập và các container chưa thử.
- Rinachi 217 đối chiếu trực tiếp trang khám phá 5 nguồn, Kho theo bộ → chương → trạng thái và trang dự án Dịch truyện. SD Studio dùng Python Qt cho ba màn. Kho giữ chương phẳng, thư mục cũ, vị trí đọc, CBZ và nhập vào dự án. Có bìa nguồn nếu đã lưu khi tải, nếu thiếu dùng trang đầu. Chưa đối chiếu từng mục menu phụ và từng pixel.
- Chuyển tiếp tục tải chương cũ sang manga_library (Windows DPAPI cho clone_links của tài khoản hiện tại), từ chối liên kết đổi thứ tự. comic_engine dịch trực tiếp qua translation_engine, giữ thứ tự ưu tiên, ngữ cảnh, thuật ngữ và nhận diện ngôn ngữ M2M100. desktop_main xử lý --manga, --manga-ocr, --manga-page, --comic-translate. Host chung vẫn nhận thông báo điều hướng. Chưa gỡ dịch vụ C# chung và lệnh chẩn đoán cũ --test-*.
- Build cuối bin/p6-final-build.log. Kiểm tra EXE tải hai trang và dịch Google thật, dùng module Qt đóng gói để mở Kho → Dịch truyện đủ 24 trang (bin/p6verify.log). Bài thử tải dừng sau trang 1 rồi tiếp tục, xác nhận mtime và đọc ảnh cho Weeb Central 20, MangaDex 20, MANGA Plus Creators 24, MangaTown 9, MangaKatana 29 (bin/p6manga.log). Dự án mẫu bin/manga-frame-otora67g/test.rcomic, test.cbz xuất 2×, 24 ảnh đọc được. RapidOCR, Google, sửa lời thoại, mở lại, timeline (bin/p6comic.log). Trang 2 RapidOCR 9 nhóm và Manga OCR 48px 10 nhóm (bin/p6-ocr.log).
- Chạy riêng các test trong qt_video/test_manga_phase6.py, test_manga_legacy.py, test_comic_layers.py, test_comic_brush.py, test_manga_qt_live.py. Dùng LOCALAPPDATA thử riêng cho test_comic_live.py, đặt ai-online-order và comic-online-source thành google. Chưa thử hết dịch vụ AI, đường --manga-page với đủ model độc lập, sản xuất video nhiều lớp hoặc soát thủ công từng lời dịch. Không commit bin, tài nguyên AI, dữ liệu truyện.

### Giai đoạn 6 — Sản xuất video Dịch truyện, đối chiếu Rinachi 217
- Python Qt comic_production.py dùng timeline chung, lưu .assets/production/timeline.sd. Bổ sung ghép ngang/dọc, xuất ảnh, menu sản xuất MP4, lớp ảnh/chữ/âm thanh, hiệu ứng, tạo giọng và Review theo trang. Build bin/Release/SD Studio.exe (bin/p6-video-build.log).
- qt_video/test_comic_production_live.py chạy với bản sao bin/manga-frame-otora67g/test.rcomic. --release nạp 4 module trong EXE, kiểm tra menu, ghép và hoàn tác, timeline, căn thoại mô phỏng, lưu lại và mở lại PASS (bin/p6prod-release.log). --export --voice chạy từ mã nguồn Qt, xuất bin/comic-video-blvlvm_6/DESIRES.mp4 24 trang 120s 1080p30 H264 AAC, giải mã đủ. Giữ cả DESIRES.rcomic và thư mục assets bên cạnh. Bản thử ẩn vùng dịch bìa, thêm tiêu đề 3s và 2 câu mẫu Google TTS ở trang 1–2. Trang 23 ảnh đầu vào 62×83 gần trống, giữ nguyên.
- Cần kiểm tra tiếp các popup chưa đọc được trên 217, giao diện hiệu ứng và các mục bổ sung, đối chiếu file xuất từ 217, Review tự viết bằng AI và đọc toàn chương. Không đưa dữ liệu thử vào Git.

### Giai đoạn 6 — Kiểm thử Review và hiệu ứng DESIRES
- Launcher 217 tự tải bản 218, đã dừng. EXE riêng 217 không hiện cửa sổ qua Computer Use. Dùng quan sát 217 trước đó và mã tham khảo 212 trong Desktop/dichnguoc, chưa xác minh trực tiếp mọi popup hoặc đầu ra Review của 217.
- Python Qt comic_production.py bổ sung menu Chuyển động / Hình ảnh / Chuyển cảnh, chỉnh hiệu ứng, ngữ cảnh Review theo trang, tiến độ, giữ kết quả từng trang, kiểm tra trang thiếu lời dẫn. Build bin/p6fx-build.log. Test module Release qua qt_video/test_comic_production_live.py --release --review thành công với Gemini Web khách hai trang, thử mẫu đầu của từng nhóm và undo, bin/p6fxrelease.log. Chưa thử hết 75 mẫu hoặc nhập timeline cũ.
- Test thật từ mã Qt, Gemini Web khách 19 trang (bin/p6review_full.log), biên tập và bổ sung lời cho 1, 15, 16, 23, 24. Google TTS 24 đoạn khớp ảnh, fade-in bìa, tiêu đề và âm thanh, giữ bìa gốc trong bản sao. Trang 23 ảnh đầu vào 62×83 gần trống. Xuất bin/comic-video-7t7b00av/DESIRES.mp4 và DESIRES.vi.srt theo trang. 152,1s H264 1080p30 AAC, 4563 khung, kiểm tra âm thanh 24/24 và giải mã toàn tệp PASS (bin/p6checks.log). Giữ cả .rcomic và .assets. Không commit dữ liệu thử.

### Chuẩn mới — Rinachi Studio 1.0.0.218
- Đã cập nhật bằng launcher. Xác nhận installed.json 1.0.0.218 và cửa sổ đang chạy trong versions/16a31ee382b83a44. Mở Dịch truyện → Truyện mới (24 trang) → Sản xuất video. Review trang 001 trống báo cần thoại dịch. Chọn 002 từ thư viện, viết Review thật Gemini Web thành công. Để nguyên cửa sổ Rinachi có thay đổi chưa lưu, không lưu đè.
- Đối chiếu menu Thêm, Hiệu ứng, nút Thêm / chỉnh hiệu ứng, hộp cuộn và các mẫu Fade In, VHS Scan, Crossfade. SD Studio thêm comic_scroll.py, hộp cuộn cả layer hoặc từng ảnh, hai hướng, thời gian/tốc độ, nhập cấu hình video cũ, chọn theo trang, Review hai cột, thiết lập giọng và hiệu ứng có xem trước + hủy. SD vẫn cho đổi nguồn giọng trực tiếp. Cuộn liên tục dùng thêm layer xen kẽ để tránh clip đè nhau. Chưa hỗ trợ camera_keys cũ hoặc tự suy thời gian theo nội dung như bản gốc. Dự án SD dùng định dạng sd-comic.
- Test qt_video/test_comic_scroll.py, 75 mẫu dựng được khung thử, kiểm tra điểm nối hai màu, khóa layer, SRT. bin/test218_scroll_video.py kiểm tra nhập 24 trang với SRT và WAV. Video thực từ mã Qt, dùng lời dẫn đã biên tập bin/p6chapter.txt, Google TTS mới. bin/comic-video-ijvs727p/DESIRES.mp4, DESIRES.vi.srt, DESIRES.rcomic, DESIRES.assets, DESIRES-scroll.mp4. bin/p218-outputcheck.log PASS, 24/24 có tiếng, 1080p30 H264/AAC, 4562 khung. Trang 23 nguồn nhỏ như trước. Không đưa bin vào Git.
- Build Release cuối bin/p218-pyz.log. Đã đối chiếu bytecode, tên và hằng của comic_production, comic_scroll, studio_workspace, transition_ui, visual_effects_ui trong EXE. Test --release --review PASS (bin/p218-release.log) với Gemini Web thực trang 2 và 3, thử trang trống, lưu, mở lại timeline, thêm/hủy hiệu ứng. Đã chạy 8 bài test lớp ảnh và cuộn. Phiên kiểm thử nạp module từ EXE, không thao tác toàn bộ qua giao diện EXE.


## Giai đoạn 6 · Đối chiếu DESIRES với Rinachi 218 · 26/12/2026

- Hai lượt Gemini Web độc lập trên cùng lời thoại trang 002–022, giữ 24 trang hình. Trang 001, 023 và 024 không có thoại. SD kiểm tra cả trường hợp chọn lẫn trang trống. Cập nhật Gemini Qt cho cả hai giao diện đang gặp.
- Kịch bản mới của Rinachi 4.291 ký tự, SD 4.279. Khác cách kể và phân bổ thời lượng. Bảng so sánh từng trang nằm trong bin/fresh218/comparison.md.
- Rinachi báo '# channels not specified' với CapCut, Google, Edge và cả CapCut riêng trang 013. Bốn WAV tạm đều 0 byte. Đã trả cài đặt về CapCut. File DESIRES218-picture-only.mp4 xuất bằng Rinachi dài 120 giây, kênh AAC im lặng. Còn phải thử lại tạo giọng gốc khi Rinachi hoạt động.
- SD Studio đọc mỗi kịch bản bằng CapCut Cô Gái Hoạt Ngôn 100%. bin/fresh218/capcut/aligned.mp4 dùng lời SD, reference/aligned.mp4 dùng lời Rinachi. Phần hình giữa 24 trang khớp thứ tự video Rinachi. Bỏ atempo ở 1× cho WAV. Đã giải mã lại, đo một mẫu nổi bật mỗi đoạn trong 42 đoạn, độ lệch lớn nhất 0 ms. Không dùng lại kịch bản cũ.
- Bước kế tiếp theo kế hoạch là giai đoạn 7. Giữ nguyên các ghi chú chưa kiểm thử từ giai đoạn trước.


## Giai đoạn 7 · Auto và Edit Video · Rinachi 219

- Đối chiếu trực tiếp danh sách dự án, tiến trình mở dự án và bốn tab Auto. Dùng tín hiệu từ trình biên tập để cập nhật tiến độ. Lịch tự động có công tắc riêng, giữ trạng thái lịch cũ và không khóa hàng đợi thủ công.
- Qt quản lý danh sách dự án, phiên trình biên tập, điều hướng và thông tin dự án cho MCP. Các lệnh --auto, --trim, --test-video-project, --timeline-dub-translate và --timeline-review-write do EXE Python nhận. Auto dùng cùng đường dịch lồng tiếng với Edit Video.
- Giữ thư mục editor, Python/PySide6, FFmpeg, các tệp Release và SDStudio.Services.exe. Khung vẫn khởi chạy dịch vụ dùng chung. Không xóa dữ liệu AI, thiết lập hay dự án cũ.
- Kiểm thử bằng mẫu bin/phase7/sample.mp4 và hồ sơ tạm. Đặt SD_AUTO_SAMPLE trỏ tới mẫu khi chạy qt_video/test_automation_page.py. Chạy editor/test_auto_extensions.py, qt_video/test_desktop_live.py và python -X utf8 qt_video/test_phase7_live.py bin/phase7/sample.mp4 sau khi build.
- Chưa xác nhận mọi tổ hợp hiệu ứng, model và tài khoản API. Mốc tiếp theo là Fast Edit và Review tóm tắt (8), sau đó tiện ích và bỏ phụ thuộc .NET (9).
- Bản Release 27/12/2026 kiểm thử đạt 10 bài và tích hợp mở dự án cũ, bỏ qua tệp hỏng, Auto → Edit → xuất video. Nhật ký bin/phase7/{build,live,cli,final,queue,desk,ext}219.log. Mẫu lồng tiếng và Review AI tại bin/phase7/tmpezmyn9ls, mẫu từ dự án đang mở tại bin/phase7/tmpltqw1bft/output. Ba MP4 H.264/AAC dài 6,03 giây giải mã hết bằng FFmpeg. CLI dịch Google, viết lời dẫn Gemini Web, cắt và nhận dạng tại bin/phase7/tmp9yxnka68.

## Cập nhật trước giai đoạn 8 · đối chiếu 212 → 216 → 219

- Đã đọc các báo cáo trong Desktop/dichnguoc/analysis. Đây là thay đổi trên SD Studio, không phải xác nhận tương đương 32/32 module.
- Cấu hình dịch mặc định 20 câu Web, 50 API, 2 trình duyệt × 4 tab, tối đa 8 yêu cầu mỗi nguồn Web. Di chuyển các mặc định cũ một lần khi mở cửa sổ chính, dùng tệp translation-batch-revision.txt. Giữ giá trị tùy chỉnh khác và hồ sơ người dùng. Thử giảm nhóm sau hai phản hồi sai định dạng/số câu, tăng sau ba nhóm thành công, giữ phần đã dịch. Mốc sàn Web 8 và API 10, không vượt lựa chọn nhỏ hơn của người dùng.
- MCP cập nhật trạng thái hàng đợi và trang mỗi bước, lọc công cụ theo trang, xử lý câu dang dở, giữ 100 bước và 6 lần nhắc. Claude thử bằng phản hồi giả lập gồm tool_use, thinking và lỗi signature. Chưa có khóa thật. SD Studio khóa hồ sơ trình duyệt riêng, không sao chép Chrome cá nhân. Nguồn tải model dùng urlopen có xác thực HTTPS mặc định. Không có chức năng QR Credit của Rinachi hoặc MCP gateway tương ứng để thay chu kỳ poll.
- Review trong Edit Video và Auto có lựa chọn đầy đủ/tóm tắt, gom 7 kiểu phim vào hồ sơ tự nhận thể loại, dọn lời trước TTS, tối đa 8 phần theo thứ tự, cache tốc độ theo giọng trong tiến trình. Bỏ lời ♪/♫ khi tắt dịch lời hát. Mở rộng keyframe xoay và hiện dần bằng QPainter, trộn âm thanh PCM 16-bit, giải mã CPU nhiều luồng và giữ đường encode phần cứng sẵn có. Kiểm tra số dòng phụ đề và mặc định chuyển cảnh 1,5 giây đã có trước.
- Release bin/Release/SD Studio.exe và thư mục editor. Kết quả bin/update219/full.log (46 đạt), live.log (Auto → Edit → render), latest.log (Gemini Web, Google TTS, review tóm tắt). Mẫu bin/update219/tmp8cgcz2hu/review-ai, tmp3zrq9ox7/dub, tmpnjthqnku/layers.mp4. Mẫu dài 6,03 giây. Bài 8 phần dùng mô phỏng, chưa thử phim dài 8 phần trực tuyến. Chưa xác nhận tốc độ GPU hay hiệu ứng khớp từng khung với 219. SD dùng QPainter và FFmpeg, chưa có đầy đủ đường filter mask, shift fade và tối ưu tĩnh của layer_exporter gốc.
- Ghi chú trước giai đoạn 8, đã được cập nhật ở cuối tệp. Khi làm giai đoạn 8 cần giao diện ba chế độ, kiểm tra nguồn audio/video, tiến độ, nhịp đọc phim dài và so trực tiếp với Rinachi. Giữ dịch vụ dùng chung đến giai đoạn 9.

## Kiểm tra Release 219 ngày 27/12/2026 lúc 12h44

- Đã sửa lỗi thiếu title_presets.json và music_presets.json trong SDStudioRuntime. Script build kiểm tra 4 tệp JSON của editor trước khi thay bản chạy. Chạy qt_video/test_release_boot.ps1 sau mỗi lần build. Bài test dùng EXE trực tiếp từ thư mục trống, tách hồ sơ và bỏ PYTHONPATH. Xem bin/update219/final-boot.log và final-build.log.
- 49 bài đạt trong bin/update219/after.log. Kiểm tra riêng mở lại Review tóm tắt, cache tốc độ đọc từ tiến trình mới, làm sạch Unicode và giữ ghi chú tự viết. Chỉ xóa nội dung trùng mẫu cũ theo dấu vân tay. Cache nằm ở LOCALAPPDATA/SD Studio/review-pace.ini.
- MCP đã bổ sung request_tools theo trang, xử lý trạng thái đang chờ. Tải model qua model_store sử dụng SSL context mặc định tường minh. Hồ sơ web vẫn dùng khóa thư mục riêng, có thử lại khi xóa DevToolsActivePort, chưa sao chép hồ sơ nguyên tử.
- Chưa hoàn tất đường xuất FFmpeg mask, rotate native, shift fade, đo GPU, kiểm thử Claude thật và phim dài nhiều phần. Fast Edit và bỏ dịch vụ .NET vẫn thuộc giai đoạn 8 và 9.

## 219 · Xuất video và hồ sơ Web · 27/12/2026

- Đọc báo cáo 219_vs_216_diff.txt, 219_vs_212_diff.txt và mã tham chiếu 212 trong Desktop/dichnguoc. Đã build Release, kiểm tra trực tiếp mở và đóng EXE thành công. Nhật ký bin/update219/gpu-build.log và gpu-tests.log (52 bài đạt).
- editor/native_layers.py dùng FFmpeg filter_complex cho tối đa 16 lớp video SDR phù hợp, giải mã CPU, dùng bộ mã hóa phần cứng khi chọn GPU, dự phòng libx264 với H.264. Mặt nạ hiện dần và độ mờ theo keyframe, dịch mốc fade theo thời gian clip, xoay native 90 độ ở swirl=1 trên khoảng hoạt động. Preview Qt cùng góc. Clip có transition, bộ lọc hình ảnh đặc biệt, keyframe cong, chữ, ảnh, crop hoặc đổi tốc độ vẫn dùng Qt để giữ chức năng, có thể mã hóa bằng GPU. Không khẳng định đã khớp từng khung Rinachi.
- MX350 báo NVENC unsupported device. Intel Quick Sync h264_qsv xuất thật 181 khung 640x360, AAC, 6,03 giây. bin/update219/tmpr7dtacjb có native.mp4, original.mp4 (Qt), cpu.mp4. SSIM trung bình 0,9683 so với Qt cùng GPU, thấp nhất 0,8782. Thời gian 4,74 / 4,68 / 1,39 giây, đo lại 5,05 / 5,29 / 1,65 giây. CPU nhanh hơn ở mẫu ngắn. Có kiểm thử bộ mã hóa lỗi và dự phòng CPU. Chạy lại từ gốc dự án bằng python -X utf8 editor/test_native_layers.py bin/phase7/sample.mp4.
- qt_video/web_sessions.py tạo bản sao tạm theo từng phiên xử lý có tài khoản của SD Studio, khóa nguồn, bỏ cache/lock/liên kết, thử lại tối đa 3 lần khi tệp bận, không ghi ngược bản sao. Đăng nhập và kiểm tra thủ công giữ hồ sơ chính, phiên khách không sao chép. Đã thử lỗi tệp khóa và Chrome thật với hồ sơ giả lập trống. Chưa xác minh phiên đăng nhập thật. Claude API tiếp tục để sau.

## Đối chiếu báo cáo 626 module · chuẩn 1.0.0.219

Nguồn chi tiết ở ../dichnguoc/analysis/SD-Studio-vs-Rinachi-219-full-review.md. Có 626 tên trong 633 module, 7 chưa xác định. Đây là kiểm kê, không dùng tỷ lệ tên module để tính tỷ lệ hoàn thành. Bản Release đối chiếu ngày 27/12/2026 12:54:17. Chưa chạy lại toàn bộ Rinachi trong lần kiểm kê này.

- Sửa nhận định cũ về xuất video. editor/timeline_render.py gọi editor/native_layers.py cho các lớp phù hợp. Đã có filter_complex, mặt nạ, xoay và dịch mốc fade. Qt vẫn xử lý các hiệu ứng ngoài phạm vi đó. SSIM đã đo giữa hai đường xuất SD, chưa so với Rinachi.
- Sửa nhận định cũ về Web. qt_video/web_sessions.py gọi worker_profile cho phiên xử lý có tài khoản. Còn thiếu thử đăng nhập thật và dịch vụ Web duy trì nhiều phiên. Claude API hoãn.
- Mốc 8 chưa bắt đầu. qt_video/studio_workspace.py vẫn chuyển Fast Edit sang Edit Video. Nghiệm thu riêng màn ba chế độ, cấu hình theo video, danh sách nhiều video, lưu/mở preset, lịch sử, chạy hàng loạt, tiến độ, hủy và thử lại. Thử đầu vào video/audio/SRT phù hợp cho từng chế độ và kiểm tra tệp đầu ra, tránh ảnh hưởng Edit Video.
- Mốc 9 vẫn cần thay dịch vụ khởi động và tiện ích WinForms, kiểm tra máy Windows sạch, đường dẫn Python, FFmpeg, GPU, tài nguyên và cập nhật. Chưa coi Release là portable.
- Ngoài hai mốc chuyển đổi còn thiếu trình chỉnh ảnh (đang mở Paint), Soạn lời thoại, SRT đa ngôn ngữ. Các nhóm P1 trong báo cáo cần theo dõi riêng cho Kho, nguồn video, editor, truyện, AI/giọng, Auto và hệ thống. Chưa có quyết định tích hợp tài khoản thương mại, Credit, thanh toán hay hạ tầng ký phát hành.


## Giai đoạn 8 · Fast Edit · 27/12/2026 · Release 13:31:39

- Đã mở Rinachi 219, tạo dự án thử SD doi chieu Fast Edit 219, xem ba chế độ và các bảng Video, Bộ lọc, Xuất. Tham khảo features/fast_edit trong decompiled_212 và diff 216/219. Chưa đối chiếu MP4 do Rinachi xuất trên cùng mẫu.
- qt_video/fast_edit.py mở từ thanh bên, tách khỏi Edit Video. Dự án .sdfast, mẫu .sdtemplate, lịch sử gần đây, cấu hình từng video hoặc toàn hàng, hoàn tác, Kho, bộ lọc, phụ đề, chữ, logo, nhạc, xuất và tiến độ. Bấm chuột phải vào hàng để thử lại, xuất lại với giọng đã lưu hoặc mở dự án trong Edit Video.
- editor/fast_worker.py chạy qua Python hệ thống giống Auto. Cần giữ editor, assets, môi trường Python, AI và FFmpeg bên cạnh bản Release. Chưa phải bản portable độc lập. Giữ SDStudio.Services.exe tới giai đoạn 9.
- Đã thử mở và đóng EXE, bấm Fast Edit trực tiếp, test_fast_edit.py 2/2 và test_update219.py 9/9. bin/phase8/packed.py render chạy lớp Qt lấy từ EXE với hồ sơ tạm, Whisper Base, Google dịch, Gemini Web cho Review và Google TTS. Kết quả bin/phase8/tmpl1l6sjcg, 3 MP4 640×360 H.264/AAC 6,03 giây. Tệp thiếu cố ý ở vị trí 2, hàng sau tiếp tục. bin/phase8/retry.py đã thử chỉ chạy lại mục lỗi và xuất lại từ giọng đã lưu. Đã chặn mốc STT 8,24 giây vượt chiều dài video.
- Còn thiếu so với 219 gồm kéo trực tiếp lớp trên preview, timeline dạng đối tượng với thumbnail và waveform, tùy chỉnh sâu kiểu phụ đề, khôi phục giữa bước AI và tương thích .rnc. Chưa kiểm thử phim dài, chuyển đoạn .rnv trong preview, mọi giọng, hủy giữa chừng và máy khác. Qt báo lỗi khởi tạo D3D11 khi xem thử trên máy này, MP4 vẫn giải mã được. Claude API vẫn để sau.
- Theo ghi chú người dùng, 7 module hash đã xác định chức năng. Cần theo dõi camera plan comic và manga JSON worker, các script đóng gói và demo không phải chức năng người dùng. Tiếp theo rà công cụ sáng tạo, Kho và các mục P1 trong báo cáo trước khi loại phụ thuộc dịch vụ ở giai đoạn 9.

### Cập nhật giai đoạn 8 · Timeline và phụ đề Fast Edit 219

- Đã đối chiếu trực tiếp lựa chọn CC, khung 4 góc và bảng 10 mẫu trên dự án thử Rinachi 219. Đọc thêm page, media_art, ui, config và logic xóa đối tượng trong tài liệu khôi phục 212. Không có mã đầy đủ 219.
- qt_video/fast_canvas.py liên kết timeline với preview, 7 ảnh, dạng sóng, Ctrl chọn nhiều, Delete ẩn hình hoặc bỏ lớp, kéo, co giãn và Alt kéo cắt video. editor/fast_style.py dùng chung giữa preview, MP4 và SRT. Nhấp đúp hàng Phụ đề hoặc bấm chữ trên preview để chỉnh chi tiết. Đã mở rộng kiểm tra thuộc tính và nền chữ trong timeline_project và timeline_render.
- Bản Release mới đã qua test_release_boot. 5 test Fast Edit và 9 test update219 OK. bin/phase8/packedadv.py dùng các module Fast Edit từ EXE, kéo 4 lớp, co giãn, cắt, tua, undo, lưu mở lại, xuất video và SRT. Xem packedadv.log và advanced.png. bin/phase8/replay.py đã xuất lại cả ba chế độ từ giọng cũ trong tmp4u4cqy2g, FFmpeg đọc được cả 3 MP4 H.264/AAC 6,03 giây.
- Còn giới hạn ở nhiều đối tượng Text độc lập, ảnh timeline .rnv lấy từ đoạn đầu, chưa thử phim dài, chưa so từng khung với Rinachi. D3D11 còn báo lỗi khởi tạo trong lần kiểm thử Qt, cần rà thêm máy khác. Các ghi chú giai đoạn 8 trước đó về kéo trực tiếp và phụ đề đã được thay thế bởi phần này.

### Giai đoạn 8 · Fast Edit, Text và ảnh .rnv
- Thay thế hai giới hạn Text đơn và ảnh .rnv ở ghi chú trước. Đã mở Rinachi 219, thử mẫu Ánh kim, kiểm tra giao diện và đối chiếu thêm project_text, page, media_art trong bản khôi phục 212 ở Desktop/dichnguoc. Chưa đối chiếu từng pixel với 219.
- Tối đa 24 lớp Text riêng theo dự án, dùng cho mọi video kể cả khi bỏ chọn áp dụng tất cả. Giữ tương thích Text cũ. Chọn ở kho chữ, timeline hoặc preview để chỉnh từng lớp. Timeline lấy 7 ảnh theo thời gian cục bộ từng đoạn, kể cả sau khi cắt. Đã sửa tua qua đoạn khi tạm dừng.
- Release boot OK. 8 test trong qt_video/test_fast_edit.py OK. bin/phase8/test_rnv.py --packed chạy module lấy từ EXE, kéo chữ, xóa, hoàn tác, lưu mở lại, kiểm tra 7 ảnh và 3 khung MP4. Log test-rnv-packed.log, ảnh tmpcral9__h/timeline.png, video tmpcral9__h/mix-voiceover-mg43q399/Fast Edit.mp4 trong bin/phase8.
- replay_text.py xuất lại 3 chế độ với hai Text và giọng đã lưu, kết quả bin/phase8/tmp6ocm6u_c, FFmpeg giải mã hết 3 MP4. Chưa thử phim dài. Qt báo D3D11 khởi tạo thất bại khi xem trước nhưng vẫn giải mã được khung hình đúng.

- [Danh sách công việc bổ sung theo bản rà soát của người dùng](BACKLOG-219.md) · giữ nguyên toàn bộ nội dung để hai không gian cùng theo dõi.

### 27/12/2026 · Fast Edit 219, phim dài và tiến độ

- Mã chính ở Desktop/sd_studio. Giao diện Qt nằm trong qt_video/fast_edit.py, fast_tools.py, fast_canvas.py, desktop_main.py. Worker chạy riêng bằng python.exe từ PATH tại editor/fast_worker.py và các module trong editor. Giữ cả thư mục dự án khi chuyển máy.
- Đối chiếu Rinachi 219 đã mở film.mp4 ở Review tóm tắt. Đã quan sát trực tiếp nhận dạng CPU, viết qua Gemini Web, tạo CapCut TTS 9 phần, xuất QSV 30 FPS, 480×200, H.264/AAC, 1129,8 giây. Bản gốc lưu trong Documents/Codex/2026-12-08/a/work/preset-parity/original/film - Fast Edit.mp4. Số dư hiển thị giảm 30 credit trong lần đối chiếu. Chưa chạy cả ba chế độ trên Rinachi.
- Đối chiếu thêm progress.py của 212 và số thực trên 219. Tiến độ các mốc 2/22/42/69/70/99/100, xuất lại 1/2/99/100. Thử mức nhận dạng 41% → tổng 10,2% và 89% → 19,8%. Nhật ký thu gọn, nút ẩn/mở, đích xuất, thời gian, hiển thị lại tiến độ ở chân trang. Whisper đã phát sự kiện thật ở bài thử 40 giây.
- Bổ sung lưu theo từng video, tái dùng phụ đề và âm lồng khi chỉ thay kiểu trình bày. Tiếp tục từ nhận dạng, dịch, kịch bản Review, âm thanh hoàn chỉnh. Đã sửa lỗi mở trùng aligned.srt. Thử ép lỗi trước TTS, lần sau chặn viết lại kịch bản và xuất thành công. Kiểm tra lời dẫn theo khoảng thời gian bằng hai câu mẫu và Google TTS thật, câu 2 bắt đầu 75,084 giây trên video 150 giây. Xem bin/phase8/tmpddh_thea. Kiểm thử dùng lời mẫu cố định cho riêng bài ngắt TTS.
- Đã bổ sung kho mẫu, tự lưu, ảnh và metadata hàng đợi, chọn từng video, chống trùng, logo, watermark, che sub, thông số xuất, âm thanh xem trước, kết quả, splash SD Studio. Tắt giải mã phần cứng cho đường xem trước Qt đọc QImage trên Windows, vẫn giữ khả năng mã hóa GPU. Đã thử mở tệp dài từ khung đầu, tua .rnv và 2 lớp Text.
- Lần đầu chạy ba chế độ trên SD với 277 câu Whisper chung, tạo lại ba giọng Google TTS và giải mã hết ba MP4 12 FPS, 1129,75 giây trong bin/phase8/long219. Các tệp này chạy trong lúc sửa, trước khi hoàn thiện cách đặt giọng theo từng khoảng. 11 kiểm thử qt_video/test_fast_edit.py đã qua. Xem log và bài kiểm tra bin/phase8/verify219.py, test_rnv.py, long219/.
- Còn khác hoặc cần kiểm tra thêm gồm màu và icon từng trạng thái, chính xác từng cảnh Review, ngắt giữa từng yêu cầu AI, Review không lời dùng visual_scenes, xóa watermark nguồn, bộ lọc tham số chi tiết, định dạng .rnc, mở snapshot trong trình ảnh, chờ duyệt trước render, giới hạn lịch sử, đối chiếu cả ba chế độ cùng giọng và hiệu năng GPU. Không coi giai đoạn 8 đã khớp hoàn toàn. Xem thêm BACKLOG-219.md.


## 27/12/2026 15:05 · Fast Edit 219 · Release Python Qt

- Đã build bin/Release/SD Studio.exe, thử khởi động, 15 test Fast Edit, kiểm tra các module trong PYZ qua bin/phase8/verify219.py --packed, test_rnv.py --packed, test_results219.py --packed. Mẫu ngắn có TTS thật, xuất 3 lần, đổi bộ lọc giữ âm, ghép ảo và hai lớp chữ. Ảnh bin/phase8/tmpzvji8xaq/result.png và graph.png (tiến độ mô phỏng 41%), tmp6r797hn6/mixed.png (lỗi mô phỏng). Đã thử đổi tên rồi lưu và bỏ tích, 2/3 video tổng 17 giây.
- Đã sửa hộp kết quả gồm cả mục lỗi, tiến độ 6 bước, lưu dự án và mẫu, chọn nhiều video từ Kho, tên đầu ra chống trùng, bộ lọc tùy biến, biến đổi, logo và từng watermark, vùng che dấu gốc, ảnh chụp sửa cơ bản, phục hồi từng đoạn giọng, tùy chọn giọng và khởi động. Dùng lại nội dung AI khi chỉ sửa hình. Kiểm tra gián đoạn bằng lời dẫn mẫu, TTS thật.
- Phim dài trong bin/phase8/long219. Đã xuất 3 chế độ với giọng Google mới trong quá trình phát triển. Sau chỉnh nhịp Review đã chạy lại riêng Review tóm tắt 9 phần ở 30 FPS, film-review_summary-wjl_c51w/film - Fast Edit.mp4, 1129,767 giây. Rinachi 219 cùng phim dùng CapCut, 1129,800 giây, tiêu hao 30 Credit. Chưa đối chiếu trực tiếp hai chế độ dài khác hoặc chạy lại cả ba từ EXE cuối.
- Còn mở theo BACKLOG-219.md. Claude API để sau. Tài nguyên AI và phim thử giữ cục bộ.

## 27/12/2026 16:10 · Dừng chờ review Fast Edit 219

- Chưa chuyển sang xử lý các mảng còn lại. Đã thêm nguyên văn phần nội dung báo cáo 203 dòng vào BACKLOG-219.md, gồm 8 P0. Các nhận xét tĩnh cần tái hiện trước khi sửa.
- Release Python Qt SHA256 444B43AB26DCC60D4C3D77BE0CFEF96367C4478CBFC5A2C0C001A5022277AC51. Bản chạy thử bin/FastReview có cùng hash với bin/Release và dùng chung editor/fast_worker.py bên ngoài. Đã kiểm tra khởi động, 23 bài test module đóng gói qua bin/phase8/regress_final.py, kiểm tra thực tế 1080p qua bin/phase8/quality_release.py. PyInstaller cần --clean để không tái sử dụng module cũ khi đang sửa song song.
- P0 liên quan Fast Edit đã sửa trong phạm vi chung của trình xuất. Không thu nhỏ còn 480 khi lọc lúc xuất, tránh đường native bỏ qua xóa dấu, đọc review-rate và bổ sung gap/pause vào khóa cache. Chưa đối chiếu đầy đủ nhánh pace của Auto/Edit Video. Video sọc 1920×1080 sau lọc còn độ tương phản pixel 250, che giữa khung còn 0, ngoài vùng 250. Đã sửa lỗi gán volume cho clip không có tiếng. Đã kiểm tra kéo logo và hai mark Qt, 120 fps, xoay và đổi tỷ lệ, STT tiếp từ câu cũ bằng đoạn ngắn. Đọc cảnh SmolVLM thử 3 khung thật, chưa đánh giá chất lượng nội dung.
- Kết quả cuối tại bin/phase8/long219. Phim 480×200 30 fps 1129,767 giây, 33893 khung, H264/AAC cả 3. Whisper Base zh trong lượt EXE trước tạo 293 câu trên toàn phim, bản build sạch chạy --fast-edit-batch dùng chung SRT đó, tạo mới giọng CapCut BV074_streaming từng chế độ. Chạy bằng hàng đợi Qt qua lệnh, không bấm tay toàn quy trình. Google Dịch cho Lồng tiếng, Gemini Web viết 9 phần mỗi kiểu Review. Xem verification-final.log và check-release.py. Đã giải mã FFmpeg -xerror hết cả ba.
  - releaseVerified/voiceover/film - Fast Edit.mp4 · 319 đoạn phụ đề
  - releaseVerified/review/film - Fast Edit.mp4 · 163 đoạn phụ đề
  - cleanSummary/review_summary/film - Fast Edit.mp4 · 128 đoạn phụ đề
- Chỉ so trực tiếp được bản tóm tắt Rinachi 219 đã có tại work/preset-parity/original. Rinachi 1129,800 giây, dài hơn một khung và to hơn 12 LU (-12,1 LUFS so với -24,1). Âm lượng, giọng, nội dung và thời điểm câu chưa tương đương. Đã dừng lượt Review Rinachi theo trao đổi với người dùng. Chưa có bản gốc Lồng tiếng cùng phim. Whisper Small của SD thử đồng thời với Rinachi bị chậm, đã dừng. Không tự động tăng mức tiếng toàn cục. Cần kiểm tra đăng nhập thật, .rnc và các mục còn mở trong backlog sau review. Không có hỗ trợ RNCX.

## 27/12/2026 16:30 · Fast Edit tiếp tục chờ review
Đã cập nhật Release theo ảnh 219, gồm nút phát tròn 34 px, nhóm chế độ, thanh công cụ, hàng đợi, thu gọn Nhạc nền và Đầu ra, timeline và bộ lọc. Menu nốt nhạc chọn lớp âm thanh. Tích tất cả trong menu chuột phải và chế độ chọn xóa. Giữ mặc định áp dụng tất cả. 24 test qua với mô-đun lấy từ EXE. bin/phase8/ui219.py --release kiểm tra tương tác Qt, phát film.mp4 và đọc metadata. Ảnh screen.png, controls.png, loaded219.png. Chưa chạy lại xuất phim dài sau chỉnh UI. Chờ người dùng review trước backlog.

## 27/12/2026 17:07 · Fast Edit 219 · Kiểm tra lại thành phẩm
- Bỏ dùng kết quả cũ có lỗi AI. Đã chuyển 4 fragment và WAV lỗi của cleanSummary/releaseVerified vào rejected. Thêm lọc trình duyệt, kiểm tra lời dẫn trước khi lưu, khi phục hồi, trước TTS và trước render, thử viết lại, cân âm theo RMS khối 20 ms, nén và giới hạn đỉnh. Không ép loudnorm toàn phim.
- Release EXE SHA256 0501F23D4C754D4EBF276E703D1D190FCAD51B1EEBA6DE7380C4AB908F964AE9. Fast Edit dùng worker Python ngoài EXE. Lồng tiếng chạy từ GuardStage cùng hash, Google Dịch và CapCut 293 câu. Hai Review chạy --fast-edit-batch trên Release, Gemini Qt khách và CapCut mới. Chung speech.srt cũ Whisper Base zh. Dùng ô ngữ cảnh chỉ cho phim thử để thống nhất Hứa Niên theo báo cáo, chưa tự giải quyết tên riêng sai từ STT.
- Chỉ dùng bin/phase8/long219/editorial219/{review,review_summary} và bin/phase8/long219/master219/voiceover. Các bản thử khác không dùng để duyệt. Mỗi MP4 1129,767 giây, 480×200 30 fps. Lồng tiếng 319 cue -13,6 LUFS. Review 2994 từ 501 cue -12,4 LUFS. Tóm tắt 1256 từ 207 cue -14,3 LUFS, thấp hơn bản tóm tắt Rinachi 2,2 LU. Phụ đề phủ lần lượt 607 s và 254 s trên 9 khoảng Review, vẫn còn khoảng nghỉ. Chưa đối chứng bản gốc hai chế độ còn lại.
- Log editorial219/regression.log 30 test, source-tests.log 27 test (có trùng). Ba tệp *-check.json do tools/verify_fast_export.py kiểm tra toàn bộ giải mã, EBU, phụ đề và WAV. Chưa duyệt thủ công toàn bộ lời thoại. Vẫn chờ review Fast Edit.

## Fast Edit đối chiếu trực tiếp Rinachi 1.0.0.219 ngày 27/12/2026

- Phim bin/phase8/long219/film.mp4, CapCut BV074_streaming 100%, Gemini Web khách. Rinachi đã xuất cả hai, dùng 100 Credit. Whisper Small auto của Rinachi nhận ru cả hai lượt dù lời thoại tiếng Trung. SD trước sửa cũng nhận ru (0,195). Kiểm tra nhiều cửa sổ phát hiện zh (0,998). SD dùng chung clean.srt từ lần chạy Small mới cho hai chế độ.
- Kết quả tại bin/phase8/long219/compareR219. MP4 chuẩn dub.mp4 và original-review.mp4. Bản SD new-voiceover và final-review. CSV Dub-metrics và Review-metrics, lấy mốc thực từ document.json. Ghép theo thời gian giao nhau, không coi là trùng nghĩa. SD xuất thử toàn phim bằng bản CompareStage và worker Python, ghép lại Review bằng worker từ 11 giọng vừa tạo. Release đóng gói thêm xử lý timeout từng tab, chạy riêng 35 giây cả hai chế độ. 29 + 3 test đạt.
- Lồng tiếng 185/250 câu, 127 câu Rinachi có giao thời gian, 99 câu giao đúng một câu SD có trung vị lệch tuyệt đối đầu/cuối 400/454 ms. 1 câu trùng nguyên văn sau chuẩn hóa. Mức tổng −15,1/−13,7 LUFS. Giọng riêng đo trung vị RMS trên khối 20 ms > −35 dBFS là −11,08/−11,00 dBFS, có tiếng 178,3/245,9 s. Giữ gain gốc.
- Review 11/11 đoạn, 5099/4585 tiếng, −12,1/−12,1 LUFS. Khoảng phụ đề 1042,488/915,823 s. Mốc cuối 1043,538/916,873 s. Khác kịch bản. Rinachi không lưu timestamp từng câu nhỏ trong đoạn. Chưa nghe duyệt thủ công hết, không ép khớp phần nhận sai. Cần đối chứng bằng lời thoại chuẩn hoặc đặt zh ở nguồn trong lần sau.
