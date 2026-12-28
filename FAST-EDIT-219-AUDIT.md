# Fast Edit · đối chiếu 219 ngày 28/12/2026

## Phạm vi

Chạy bản Release bằng hàng đợi Qt trên film.mp4, 480 × 200, 18 phút 49 giây. Chọn zh thủ công, Whisper small, Gemini Web khách, CapCut BV074_streaming 100%, xuất H.264/AAC 30 fps. Mở giao diện Rinachi 219 và kiểm tra mã 219 trong bộ tài liệu người dùng cung cấp. Các mốc đối chứng là những lượt Rinachi đã xuất trên cùng phim trước đó, không phải lượt chạy đồng thời. Phim có luồng hình 1129,750 s và tiếng 1129,790 s. SD xuất 33893 khung hình, ít hơn đối chứng một khung.

Dữ liệu thử nằm trong [thư mục đối chiếu](file:///C:/Users/MarshalDev/Documents/Codex/2026-12-08/a/work/review-repeat219/). Mỗi thư mục release219-* có batch.log và thư mục check-* chứa CSV, metrics.json. Lấy mốc từ spoken.srt cho Lồng tiếng, đối chiếu thêm WAV, mốc từng phần và bản phối cuối cho Review. CSV so chữ chỉ ghép một đối một theo thứ tự, chênh đầu tối đa 3 giây, độ giống từ ít nhất 0,55. Không suy rộng trung vị ra những câu không ghép được.

## Kết quả EXE và công cụ Python

- 54 kiểm thử Qt qua. Dự án kiểm tra timeline hiển thị 11 câu, giọng 13:36 và 7 ảnh mẫu. Kiểm tra tua tại 25% và chọn lớp âm lồng. Chưa so từng pixel, từng hộp thoại hay mọi nhánh tương tác.
- Lồng tiếng tự động có 209 mốc nhận dạng, 86 câu đã đọc và 169 đoạn hiển thị. Rinachi có 84 câu. Có 57 cặp đạt tiêu chí, trung vị tuyệt đối đầu/cuối 20/196 ms. Câu “Theo kịp.” cùng bắt đầu ở 104600 ms và kết thúc ở 105220 ms. Bản phối −14,0 so với −13,8 LUFS. Bản thử trước bị kẹt ở câu còn chữ Hán. Bản cuối lưu từng câu dịch đạt yêu cầu, thử lại các câu còn lỗi và đã xuất đủ phim.
- Review đầy đủ mở tiếp từ phụ đề và các phần viết hợp lệ. Đã tạo giọng mới cho 11 phần. Lời đọc 4258 từ, 854,405 giây, −12,1 LUFS. Hai lượt Rinachi được 3879 và 5204 từ, 815,692 và 1057,998 giây, −12,2 và −12,0 LUFS. Cuối phần 10 lệch +34,689 và −194,631 giây so với hai lượt. Chưa thể quy chênh lệch chỉ cho Gemini. Bản nhận dạng cũng thay đổi giữa các lần chạy.
- Review tóm tắt dùng thư mục clean219-review_summary, 9 phần, 4723 từ, 946,368 giây có giọng, −12,1 LUFS. Đối chứng 4195 từ, 874,592 giây, −12,1 LUFS. Lời dài hơn 71,776 giây. Bản dựng thử khác của SD là 871,8 giây. Không chọn kết quả gần nhất làm đại diện.
- Bản cuối sửa nhãn trợ lý, từ 8 lần đọc nhầm xuống 0. Đã thử khôi phục kịch bản, thay các đoạn giọng bị ảnh hưởng và nghe đầu cả 9 phần. Lồng tiếng và Review đầy đủ xuất từ bản liền trước sửa nhãn, không chạy lại hai phim đó sau sửa nhãn. Cả hai lượt Review có đủ ba hook.
- Tùy chọn chuẩn hóa hai lượt với đích −16 LUFS trên đoạn thử 23 giây cho −16,1 LUFS. Không ép bật với mọi dự án.
- Đã nghe mẫu. Nguồn nghe nhầm ở 01:19–01:31. Chữ hiện trong phim ghi 霍雪年, 焚香礼佛 và 但做事却杀伐果断. Bản tự động vẫn có câu sai. Thư mục hieu-dinh là bản nhập SRT sửa thủ công ba câu đầu, đã xuất MP4 và nghe lại câu 3. Không dùng bản này tính kết quả tự động.

## Điều chỉnh sau khi đọc bản 219

- Mốc từng từ, tách khoảng nghỉ 450 ms, gộp hội thoại, giữ thời lượng tiếng đọc. Lọc ký hiệu và nốt kéo dài với kiểm tra tiếng nói trước dịch. Nếu không dùng được VAD, giữ câu. Tăng phiên bản bộ nhận dạng lên 9.
- Bản 219 chỉ tìm im lặng đầu trong giây thứ nhất. Dùng khoảng liên tục, gộp khoảng cách tối đa 2 ms. Review đầy đủ dùng khoảng mục tiêu 55–105 s, tóm tắt 75–140 s. Trừ phần nghỉ, dùng tốc độ đo với hệ số 0,95. Không áp ngược công thức 212 hoặc bật lại bảy phong cách đã bỏ.
- Gói Review có lời đọc, caption và ba câu mở đầu. Chỉ lời đọc đi vào TTS. Khi dài, thử viết ngắn lại rồi lấy trọn câu, ưu tiên giữ kết luận. Không tăng tốc tự động cho đoạn này. Giữ cả kế hoạch và mốc thực. Kiểm tra lặp, dùng lời hai phần trước nếu đã viết xong. Khi chạy song song có thể chưa có lời phần trước.
- Đã tái hiện Gemini trả kèm khối mã và số thứ tự danh sách bị lặp. Yêu cầu văn bản với nhãn tiếng Việt, có dấu nhận diện yêu cầu, xét nhiều khối trả lời, loại phần mã, chấp nhận ba hook đánh số liên tiếp 4–6. Giữ khả năng đọc gói JSON. Phiên khách SD vẫn có kiến trúc riêng, chưa xác minh mọi luồng của Rinachi.

## Chưa chốt

Cần duyệt tên riêng và nội dung toàn bộ, nhiều phim và nhiều ngôn ngữ, các trường hợp giọng clone, dịch cục bộ, nhận dạng giọng hát xen thoại, phiên đăng nhập thật hết hạn và các dự án nhiều lớp thực. Chỉ kiểm thử các phiên khách theo yêu cầu. RNCX được bảo vệ chưa hỗ trợ. Chỉ thử nhập JSON rõ. Tên được liệt kê trong kiem-tra-ten.csv là gợi ý kiểm tra, không phải kết luận sai. Chưa xác nhận toàn bộ Auto và Edit Video. Không có thay đổi sang nhóm tính năng tiếp theo.

## 28/12/2026 · Tên riêng theo từng video

Video → Thiết lập giọng và lời thoại → Tên riêng và lời thoại. Nhập UTF-8, mỗi dòng tên gốc | biến thể ASR => tên dịch | biến thể dịch. Dòng chỉ có vế trái sửa ASR. @cue a b nội dung thay câu có trung điểm trong [a,b) và bổ sung khi thiếu. @end n giới hạn lời nguồn. Tất cả mốc tính bằng giây trước cắt và đổi tốc độ. Không tự OCR. Bảng không lan qua mẫu hay áp dụng tất cả. Thay bảng làm mất hiệu lực cache sinh giọng.

57 test đạt. Release xác minh mã đã đóng gói, chạy film.mp4 zh small, Gemini Web khách, CapCut BV074_streaming, 31 khoảng đã kiểm tra và @end 1040. Bản đối chiếu dùng kết quả Rinachi 219 r1/r2/full-r đã lưu. SD Lồng tiếng 92 câu, -14,4 LUFS, 7 lần Hoắc Tuyết Niên. Review đầy đủ 4017 từ, 808,541 giây lời, -12,1 LUFS, 11 lần Hoắc Tuyết Niên. Cả hai MP4 dài 1129,767 giây. Mẫu tên và CSV nằm trong work/review-repeat219. Còn câu nghi nhận nhầm tiếng tụng ở 12:35,480 và chưa nghe thủ công toàn bộ phim. Chưa có suy luận tên tự động khi không nhập bảng.
