# Kiểm tra logic 219 trước Edit Video

Đọc bytecode Python 3.12 từ studio_219_decrypted.zip và module_map_219.json do người dùng cung cấp. Chỉ mục cục bộ bin/phase8/219-index.csv ghi SHA-256 và tên hàm của 633 mục. 626 mục có tên mô-đun. Việc lập chỉ mục không chứng minh đã đối chiếu từng nhánh.

| Khu vực | Hàm tham chiếu 219 | Thay đổi và giới hạn |
|---|---|---|
| Fast Edit | fast_edit.pipeline.export_readiness, run_batch, fast_edit.history.merge, encode, trim | Xuất lại bắt buộc có kết quả hợp lệ nếu dùng giọng hoặc phụ đề. Kiểm WAV và mốc SRT. Lịch sử nén zlib cấp 1, tính chung hai ngăn 50 bước và 8 MiB, gộp cùng thao tác dưới 0,5 giây. Chưa đối chiếu toàn bộ xử lý phiên Web, định dạng dự án và thuật toán chia Review. |
| TTS | tts.retry dòng 7, 25, 42 và audio_validation.pcm_info dòng 8 | Đọc thân WAV, kiểm tệp rỗng hoặc cắt cụt. Thử lại riêng câu lỗi tạm thời cho Google, CapCut, Edge. Bỏ qua nghe thử. Bản trước giới hạn 3 lần thử lại và chưa dùng chung bộ điều tiết giữa các tác vụ như 219. Lưu mã giọng cục bộ riêng. |
| STT | speech_to_text.execution.options dòng 102 và retry_cuda_on_cpu dòng 16 | Ngưỡng VRAM trống lớn hơn max(1024 MiB, 3 lần kích thước model) cộng max(512 MiB, 10% VRAM). Chạy nhận dạng CUDA trong tiến trình riêng và trở về CPU khi thất bại. Chưa xác minh tăng tốc thật, cache 1200 giây hay hỗ trợ tất cả CUDA DLL. Cập nhật đuôi tệp và thư mục. |
| Phụ đề | subtitle_editor.document dòng 23, 49, 61 | Chấp nhận phần giây từ 0 đến 3 chữ số, chuẩn hóa mốc nhập ngắn lên 20 ms và chặn chỉnh ngắn hơn 20 ms. |
| Auto | automation.v2.scheduling.due, mark và v2.engine._cached | Cho chọn lần chạy đầu cho lịch lặp. Giữ lịch cũ. Chưa đồng nhất toàn bộ cơ chế bù lịch bị lỡ, nhật ký, khóa và đăng nhiều tài khoản. |
| AI MCP | ai_mcp.agent._tool_result_is_pending dòng 89 | Kiểm JSON trong content, state, scheduled, kết quả lỗi và trạng thái kết thúc. Còn khác bộ công cụ, dịch vụ và quyền tài khoản. |
| Giọng clone | voice_clone.page.preview dòng 239 và profiles.resolve_selection dòng 78 | Chọn model và câu nghe thử theo ngôn ngữ đã lưu. Chưa thử model Chatterbox thật. |
| Manga | story_translation.production_speech.page_dialogue, manga_download.runtime_client._close_idle | Mốc 219 dùng vùng thoại, có quản lý vòng đời worker. Xem đợt 221 bên dưới. |

Kho và Tải video có báo cáo KHO-TAI-VIDEO-219.md. Chưa kết luận khớp hoàn toàn các tính năng còn lại, đặc biệt dịch sau STT, đồng bộ hồ sơ Web thật, Auto đăng thật, bảo mật tài khoản và dịch vụ máy chủ. Chưa bắt đầu đợt Edit Video.

## Kiểm thử bản 219 trước đợt cập nhật 221

- EXE Release SHA-256 4AA643D88FCCD116CE5415E3D8FCF5C8ACBD529F5A5A182D879E223871143C89. Kiểm tra gói có preview_selection, trim_history, sync_extension và take.
- 64 bài test_fast_edit và 89 bài trong 15 bộ còn lại đạt. Log ở bin/test_fast_edit-219.log và bin/phase8/audit219-suite.log. Bài AI API dùng máy chủ thử cục bộ. Bài Auto dùng video mẫu, có chạy hàng đợi, chuyển mã, lịch một lần, lỗi, hủy. Ca lịch lặp kiểm bằng thời gian giả lập.
- Trên EXE cuối dùng video ngắn tạo từ testsrc2 và sd-guest-sample.wav. Gỡ đường dẫn FFmpeg hệ thống khỏi môi trường thử. STT tiếng Anh trả ba câu từ 0–1,5, 1,5–4 và 4–5 giây. TTS Windows từ hai câu cho 264600 mẫu stereo 44100 Hz. Phụ đề xuất SRT và ảnh 126731 byte. Fast Edit lồng tiếng Windows từ SRT, không dịch. Đổi độ sáng và chạy lại với fast-ai.json báo dùng phụ đề và âm lồng đã lưu. FFmpeg giải mã hết hai MP4 không lỗi. Chưa chạy lại hai chế độ Review trên phim dài ở lượt này.
- Thử riêng thư viện clone bằng giọng mẫu tổng hợp, VieNeu cho WAV 2,24 giây. Thử Chatterbox ở mức chọn engine và ngôn ngữ. Không có bộ model Chatterbox trong AI/models. Bài Qt thao tác cọ, lưu, mở, phục hồi và xuất ảnh đạt khi chạy trực tiếp.
- Đã dọn mẫu video và âm thanh tạo riêng cho lượt kiểm thử, giữ dữ liệu gốc. Chưa đối chiếu nghe từng giọng trực tuyến hoặc chạy song song giao diện Rinachi trong lượt này.

## Đợt đối chiếu 219 và 221

Đã so từng mục của studio_219_decrypted.zip và studio_221_decrypted.zip theo module_map_221.json. Có 625/633 mục giống hệt. Sáu mục đổi thuộc story_translation gồm production_speech, production_shell, production_layers, production_properties, scroll_effect và workspace_layout. Hai mục khác là studio_hub và runtime.runtime_authorization. SD giữ tên, phiên bản và chế độ cục bộ riêng. Chưa áp dụng dung sai đồng hồ của dịch vụ cấp quyền Rinachi.

| Mảng | Điểm đã sửa |
|---|---|
| Fast Edit | Kiểm tra đoạn WAV trước khi tiếp tục, bỏ đoạn hỏng. Nhận diện gián đoạn Web và chờ theo thời gian nhà cung cấp yêu cầu. Lưu SRT qua tệp tạm. |
| TTS | Tham chiếu tts.retry.recover_speech. Hàng đợi thử lại lỗi tạm thời theo 10, 20, 40, 60 giây cộng độ trễ ngẫu nhiên, tôn trọng thời gian chờ riêng và cho dừng. Chạy trực tiếp giới hạn ba lần thử lại. Nghe thử không lặp ở tầng hàng đợi. |
| STT và Phụ đề | speech_to_text.page.start_transcription và jobs.transcribe. Đồng bộ âm thanh 16 kHz, bỏ lời hát khi dịch theo thiết lập, nhận thêm mục vào hàng đợi trong lúc chạy. |
| Auto | automation.v2.storage.workflow_signature và RunJournal. Lưu trạng thái từng bước vào run.json, kiểm tra cấu hình, bỏ qua thay đổi vị trí và ghi chú. Tránh đăng lại khi còn bản ghi thành công hoặc chưa rõ kết quả. Giữ khóa ứng dụng Qt và ưu tiên Python trong môi trường dự án. |
| Review Manga | production_speech dòng 103, 113, 130, 236, 264. Ưu tiên bản dịch, OCR sẵn có, sau đó RapidOCR. Lô 8 trang, 2.600 ký tự, 1.200 mỗi trang. Thử lại một lần với lô không đủ câu. Dùng một narration.wav 24 kHz mono, cắt theo số mẫu, giữ đoạn tạo dở khi bị gián đoạn. |
| Cuộn và chuyển cảnh | scroll_effect.plan, apply_project, clear_scroll và ComicEffectsDialog. Cuộn cả dự án, lớp hoặc ảnh theo tốc độ, thời gian cố định hay giữ thời lượng. Có 8 chuyển cảnh cho dự án hoặc ảnh. SD dùng các lớp phụ cho phần ảnh chồng khi cuộn liền mạch. |

### Bằng chứng đợt 221

- SHA-256 của bin/Release/SD Studio.exe là 1940F2DD917C574CC7990466C4176F956F1E0AA1F989834AD0263F0E57AA2A06.
- 64 bài Fast Edit và 98 bài còn lại đạt. Log bin/phase8/audit221-fast.log và audit221-suite.log. Auto có xử lý video thật. Việc thử lại lô, chống đăng lặp và chờ khi lỗi mạng kiểm bằng mô phỏng. Không đăng lên kênh.
- EXE cuối nhận dạng 3 câu tiếng Anh, TTS Windows 6 giây, xuất SRT và PNG, xuất 2 MP4 Fast Edit từ SRT với thay đổi độ sáng. Lượt hai dùng lại phụ đề và âm lồng. FFmpeg giải mã hết hai video. Trước lần đóng gói cuối đã chạy CapCut BV074_streaming, Google và Edge Hoài My với cùng SRT hai câu tiếng Việt. Cả ba xuất 264.600 mẫu stereo 44,1 kHz, có tín hiệu ở cả hai nửa. Lần đóng gói cuối thay đổi khôi phục lời dẫn truyện và Auto.
- Chạy Qt ẩn với mô-đun sản xuất trong EXE cuối, bản sao DESIRES 24 trang 120 giây. Thử 23 chuyển cảnh, cuộn, hoàn tác, cắt, chỉnh thuộc tính, lưu và nạp lại. Tám kiểu chuyển cảnh đã kiểm cấu trúc. Chưa so từng khung cùng Rinachi.
- RapidOCR đọc hai tệp desires-2.png, desires-3.png (192 và 154 ký tự, có mất dấu). TTS Windows đọc đoạn trích, ghép 15,077 giây. Thử riêng Gemini Web khách với hai câu tự viết về bờ biển. Một lượt đầu không thu đủ kết quả hợp lệ. Đã bổ sung thử lại đúng lô lỗi. Lượt EXE cuối chạy hàm Review Manga trong gói với Gemini Web thật và VieNeu, ghép 2,960 + 3,040 giây, xuất MP4 vertical_push với ảnh trang 2 và 3, giải mã cả hình tiếng thành công. Đây là kiểm thử kỹ thuật với lời giả định, chưa đánh giá nội dung toàn chương.
- Chưa xác nhận tương đương 100% về giao diện, chất lượng nghe, đồng bộ giữa nhiều nguồn TTS, CUDA thật, phiên Web đã đăng nhập, dự án RNCX và dịch sau STT. Đợt này chưa chạy lại Review phim dài hoặc đối chiếu song song với cửa sổ Rinachi. Chưa sang Edit Video.

## Review Manga 221 — DESIRES, 24 trang

Đọc mã 221 từ studio_221_decrypted.zip. Đối chiếu production_speech.page_dialogue, _chunk_pages, write_review, generate_audio và render_speech, production_layers.insert_speech, production_shell.build, video_editor.editor_v2.export_video và export_preferences. Dùng bản sao dự án, không thay truyện nguồn.

- 21 trang có thoại. Trang 1, 23 và 24 cần OCR. Chia tối đa 8 trang và 2.600 ký tự mỗi lô, tối đa 1.200 ký tự mỗi trang. Lô đầu cấp ngữ cảnh cho các lô sau. Khi tạo giọng giữ lời sửa tay và chỉ sinh phần thiếu.
- SD lấy mốc từ số mẫu WAV, đặt giọng từ vị trí phát và chờ mốc ảnh có sẵn nếu mốc này muộn hơn. 24 cặp ảnh và âm thanh trùng mốc. Lời trang đầu 3,144 giây, trang hai bắt đầu ở giây 5. Khoảng chờ 1,856 giây.
- Hai kịch bản Gemini Web tạo riêng có 719 và 644 từ (đếm theo khoảng trắng). OCR sai board thành boar ở trang 7 ảnh hưởng cả hai. Không tự sửa bằng bảng riêng cho truyện.
- Nút tạo giọng trực tiếp Rinachi lỗi WinError 3 hai lần. Dùng tab TTS Rinachi đọc kịch bản Rinachi và đặt WAV trong bản sao R221 dựa trên mốc SD đọc cùng lời. Cả hai WAV cùng lời dài 151,056 giây, mono 24 kHz, −18,9 LUFS. Dạng sóng khác nhau. Không xem đây là xác nhận độc lập các mốc cắt của Rinachi.
- Xuất R221.mp4 qua giao diện Rinachi. Video SD dùng cùng ảnh đã dựng và giọng riêng trên timeline SD. Kiểm tra 24 khung giữa trang bằng ảnh xám 96 × 54, không thay thế kiểm thử chuyển cảnh hay duyệt toàn bộ nội dung.
- Hộp xuất gọn có tốc độ nhanh, cân bằng và chất lượng, lưu tốc độ và FPS khi xác nhận. Cửa sổ tiến độ có ba bước, nhật ký, nút hủy và mở vị trí tệp. Giữ logo SD và tiêu đề hoàn tất rõ ràng. Tệp đo cục bộ nằm trong bin/desires-221-full.

### Kiểm tra bản Release A17DE90D

- 27 bài kiểm thử đạt. Kiểm tra Qt trên bản sao 24 trang đạt. Nạp các module hộp thoại, tiến độ và kết xuất từ EXE qua PYZ để chụp ảnh Qt và xuất end/DESIRES.mp4 từ timeline có sẵn. Không chạy lại Gemini/TTS ở lượt chỉnh UI. 4.041 khung H.264 1080p30, AAC 44,1 kHz stereo, 134,700 giây, −18,9 LUFS. Giải mã toàn bộ không lỗi. R221.mp4 dài 151,067 giây, −18,9 LUFS. Đúng thứ tự 24/24 trang mẫu.
- Đối chiếu ExportProgressDialog.update_progress, _update_steps và _append_log. Nhật ký giờ hệ thống, ghi khi đổi thông báo hoặc thêm 10 điểm phần trăm. Tệp journal.txt ghi 60 giây, Qt libx264 CPU. Nội dung phụ thuộc bộ mã hóa. Đã thử xuất lại clip ngắn sau lỗi tệp đích đã tồn tại, giữ nguyên tệp cũ. Còn khác giao diện logo, trạng thái thành công và nội dung chẩn đoán của worker.
