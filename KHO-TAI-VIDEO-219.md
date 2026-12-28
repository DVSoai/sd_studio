# Kho và Tải video · đối chiếu 219

## Kiểm tra trực tiếp mã 219 ngày 28/12

Nguồn chính là Desktop/dichnguoc/studio_219_decrypted.zip và module_map_219.json. Đọc lệnh bytecode Python 3.12, không chạy các mô-đun tham khảo. Mốc dòng là co_firstlineno và mã ngắn là 12 ký tự đầu SHA-256 của mục trong ZIP. Các ghi chú lịch sử phía dưới mô tả các lượt trước.

| Mô-đun 219 | Điểm kiểm tra | Kết quả |
|---|---|---|
| features.download.public_pages f84c5318039e | safe_media 25, embedded_data 50, kylin_info 130 | Đọc trạng thái nhúng, giữ nguyên chuỗi chứa undefined, chuẩn hóa HTTPS, kiểm trạng thái và mã tập trước khi tải. |
| features.download.manju_page ea21bdab2091 và public_series_client 63d6de430061 | _download_public_links 643, download_link 93 | Link HTTPS đúng nguồn, từng link riêng. SD chạy cục bộ, không mô phỏng dịch vụ cấp quyền, thanh toán của Rinachi. SD vẫn dùng tên tệp tự tạo. Chưa có link thật để đo độ phân giải. |
| features.collections.virtual_player 289846c8b817 | Bảng phím dòng 305–319 | Đã bổ sung Home, End, PgUp, PgDown cùng các phím tua, âm lượng, phát và chuyển tập. Đã thử Qt trên RNV hai đoạn, gồm cả bốn phím bổ sung. |
| features.download.virtual_audio 30f1fb805a45 | _span 33, extract 64 | 219 ghép theo khoảng và có nhánh khôi phục, f32le. SD giải mã từng tập sang WAV s16le, cùng 16 kHz mono và bù im lặng theo số mẫu. Chưa kiểm chứng khôi phục nguồn hỏng tương đương. |
| features.download.followed_seasons 61ce1a2012fd | _search_query_for 517, sync_followed_film 533 | 219 ưu tiên tên gốc và gộp kết quả tìm kiếm với thông tin chi tiết. |
| features.download.facebook_channel 1ee667eee962 và source_modules.facebook.facebook_channel 5205f0e1600a | scan_channel 162 | Phân biệt lời mời đóng được với trang yêu cầu đăng nhập, giới hạn cùng kênh. SD dùng Edge riêng, chỉ nạp cookie do người dùng chọn. Chưa thử tài khoản thật. |

Bản Release SHA-256 1BA6B44F1263368F8028DB7B81F272EE102BB46C9F5B6866427C6E9E954BA5D7. Trên EXE này, Hongguo 7718655454674439230 mùa 11 có 200 tập, tìm được mùa 1–10. Tải tập 1 mùa 9 qua hàng đợi, 7.285.269 byte, HEVC 1920×1080, AAC, 85,008 giây và quét Kho đúng nguồn. Thử HLS cục bộ gây lỗi HTTP 404 ở movie2.ts, chạy lại chỉ lấy các mảnh 2–5. Tệp thử nằm trong thư mục tạm tự dọn.

14 nhóm kiểm thử đạt trong lượt sửa. Tên test manju210 là tên cũ của bài thử giao diện. Các ca mới trong test_follow219.py dùng dữ liệu mẫu, gồm ba cách gán trạng thái, thiếu mã, khóa, mã lỗi và tên miền giả. Chưa tìm được liên kết chia sẻ Mạn kịch thật. Kiểm thử RNV ba đoạn 44,1 kHz / im / 48 kHz cho đúng 48.000 mẫu sau 3 giây. Đã thử Whisper Base với hai đoạn tiếng Anh ngăn bằng một giây im lặng. Đã nối trình chọn Kho vào Editor và menu ảnh, phần chỉnh ảnh còn gọi Paint. HLS chỉ tiếp tục theo mảnh với playlist VOD trực tiếp không đổi. Không suy rộng sang master, live và mọi nguồn. PhantomJS có tại tools/phantomjs.exe.

## Mốc so sánh cũ

Đã mở Kho từ màn kết quả Fast Edit và xem trang Tải video trên Rinachi 219. Đã đọc thêm các module storage_layout, video_library, media_index, cookie_profiles, followed_seasons, workspace, page, huolong trong Desktop/dichnguoc/decompiled_212. Đây là mã tham khảo cũ có chỗ khôi phục không đầy đủ. Không quy mọi chức năng nằm trong mã cũ thành tab có mặt trong bản 219.

## Đã sửa trong SD Studio

- Kho có bốn loại tệp, thẻ dọc với dấu chọn, danh sách, tìm kiếm giữ lựa chọn, chọn khoảng theo tập, menu chuột phải, lọc nền tảng theo dữ liệu, xem trước và chọn tệp cho Fast Edit. Ảnh thu nhỏ chỉ nạp khi hiển thị và được lưu theo đường dẫn, dung lượng và thời điểm sửa.
- Quét lại sau 20 giây, giới hạn 20.000 tệp, kiểm tra cấu trúc MP4 và RNV. Đọc thêm lịch sử và hàng đợi cũ. Dọn tham chiếu khi chuyển vào Thùng rác, chặn khi hàng đợi đang khóa hoặc tệp đang xử lý trong Fast Edit. Không thử xóa trên dữ liệu thật.
- Ghép ảo báo hoàn tất riêng, lỗi lưu lịch sử được tách khỏi kết quả tạo tệp. Đuôi tệp ghép cập nhật theo thứ tự. Mở RNV độc lập và phát ở tiến trình riêng, thêm tốc độ, âm lượng và toàn màn hình.
- Lưu tập mới theo nền tảng và thư mục bộ có mã. Không di chuyển tệp cũ. Bổ sung xử lý liên kết MangoTV, chống kết quả cũ khi đổi nguồn, sửa chọn tất cả theo hàng hiển thị và bỏ tích ngoài mùa đang chọn.
- Tính tiến độ theo tập đang tải, cộng tốc độ, hiển thị chi tiết lỗi và nút mở lại khi ẩn. Chặn URL trùng khi thêm vào hàng, giới hạn đọc cuối nhật ký, kiểm tra chất lượng theo cạnh ngắn. Cache danh mục có giới hạn dung lượng. Dùng lại cơ chế giữ chất lượng riêng từng mục và tải tiếp MP4 có ETag mạnh.
- Tải qua link có tìm kiếm YouTube, Internet Archive, Wikimedia Commons. Hồ sơ Netscape tự chọn cho bảy nguồn dùng yt-dlp, tách theo nền tảng, mặc định khách. Không lấy dữ liệu từ trình duyệt cá nhân. PATH của yt-dlp có thêm thư mục tools nếu có phantomjs.exe.
- Theo dõi có tìm theo tên gốc, bỏ theo dõi hàng loạt, nút kiểm tra tập mới từng phim, thông báo chưa xem và lịch sử. Dùng cặp số mùa và số tập để so khi nguồn trả đủ hai trường.

## Lượt rà lại trực tiếp trên Rinachi 219

Đã mở lại Kho và Theo dõi phim. Bản gốc có thẻ dọc 221 × 295 px, năm cột ở 1220 × 740, điểm, trạng thái phát hành, bộ lọc và thao tác “Chọn xóa” / “Xóa tất cả”. Đã thay danh sách ngang bằng thẻ, tự đồng bộ tuần tự lúc mở, cập nhật lại sau 10 phút khi còn mở và cho phép thử lại khi lỗi. Kho đã tách chế độ ghép, xóa, tạo dự án. Trình phát RNV chuẩn bị trước một tập, khi chuyển vẫn xác minh tệp và giữ tốc độ/âm lượng. Đã nối Kho với Fast Edit, nhập SRT vào TTS và chọn video hoặc âm thanh cho STT.

Đối chiếu thêm các mô-đun tham khảo trong Desktop/dichnguoc gồm manifest, workspace, jobs, public_pages, followed_movies, followed_seasons, manju_page và collections/video_library. Mã workspace ẩn nút Today và nút thông báo. Trong SD có thể mở thông báo từ Theo dõi phim. Bản 219 đang chạy không hiện Today, TMDB hoặc Dramabos trong thanh nguồn. Không tự thêm ba tab này. Mã jobs có ytsearch cho YouTube, không có trình tìm từ khóa tương đương cho TikTok/Facebook.

### Giới hạn đã xác nhận

- TikTok và Facebook không trả thẻ video công khai khi thử “NASA” ở phiên khách. Có bộ đọc trang công khai và nút mở tìm kiếm trên trang chính thức, vẫn có thể phải dán liên kết. Không tự lấy phiên trình duyệt.
- Mạn kịch có thêm bộ đọc dữ liệu công khai trên trang chia sẻ. Luồng nhiều liên kết và bộ đọc đã thử bằng dữ liệu mô phỏng. Chưa có đối chứng một bộ thật trên hainanyuyue.com. Không xác nhận tương đương engine riêng của Rinachi.
- Quan hệ giữa các phần khác ID dựa trên tên gốc và số phần, có thể bỏ sót khi đổi tên hoặc nguồn thiếu metadata. Chỉ xác nhận tự đồng bộ trên các mẫu ghi dưới đây. Thiết lập hẹn giờ đã có, chưa đo đủ chu kỳ 10 phút.
- Chưa kiểm thử đăng nhập bằng hồ sơ thật, nội dung giới hạn khu vực và toàn bộ nguồn. Chưa phủ bộ chọn vào mọi trình biên tập. Bài thử xóa chỉ dùng hồ sơ tạm. Không cam kết khớp từng pixel.

### Đối chiếu phiên khách và mùa phim ngày 28/12/2026

Bản Release có SHA-256 `B8D6DA5382137DD9B3B7D54636CA97FC370F711A2C07E46EF627B2719E5272EA`. Đã xác nhận Rinachi đang chạy bản 1.0.0.219. Các kết quả dưới đây thay cho nhận xét thiếu mùa ở các lượt cũ.

| Phép thử | Rinachi 219 | SD Studio Release |
|---|---|---|
| Quét TikTok @street_food619 | 100 video | 100 cả hai lượt |
| Quét facebook.com/facebook/videos/ | 21 video | 59 và 69, trước sửa 15 |
| Theo dõi 废土黑作坊：从造一级弹开始, mã 7722558818290256921 | P1 và P4 | P1–P4, lần lượt 179, 171, 119, 124 tập |
| Theo dõi 凡人百世书, mã 7718655454674439230 | P1–P6 và P11 | P1–P11, lần lượt 81, 94, 103, 108, 109, 130, 174, 112, 117, 173, 200 tập |

SD đọc relatedDramas, đối chiếu tên gốc và dò thêm tối đa năm mùa khuyết mỗi lượt. Đã mở danh sách tập thật của 15 mùa, đồng bộ lần hai chỉ đổi URL bìa, không báo trùng. Đã bỏ đúng hai mục thử ở Rinachi, giữ nguyên hai mục cũ. Qt thử chuyển dãy nút và chọn P8. Không tải lại từng tập trong phép thử này.

Facebook dùng cửa sổ riêng, đóng lời mời tùy chọn trên danh sách công khai và dừng khi bắt buộc đăng nhập. Số video thay đổi theo lượt. Quét kênh khác với tìm từ khóa NASA. SD vẫn không trả thẻ cho từ khóa này, còn màn Tải qua link của 219 chỉ nhận link.

### Lượt rà trước khi bổ sung phím RNV và kiểm tra mã 219

Chưa chốt tương đương toàn bộ. Đã có lịch sử ghép JSON, ba chế độ chọn Kho, bộ nhớ đệm, quét lại, nạp trước RNV, chất lượng riêng theo mục. Còn thiếu phím K, J/L và trái/phải trong trình phát RNV so với virtual_player.py tham khảo. Cần đối chiếu trích âm thanh liên đoạn ở 16 kHz khi nguồn thiếu âm hoặc lệch thời gian, kiểm tra trình chọn ở các trình biên tập còn lại, xác thực Mạn kịch thật, phiên đăng nhập và tải tiếp ngoài MP4 trực tiếp. PATH có hỗ trợ PhantomJS nếu cài, chưa thấy tệp trong Release/tools. Chưa kết luận 219 yêu cầu PhantomJS. Mã tham khảo 212 không đủ xác nhận hành vi 219.

#### Bằng chứng rà soát mã và kiểm thử lại

- 11/11 nhóm đạt khi chạy lại bằng Qt offscreen và các ca tích hợp Release. Gồm follow219, shelf219, video_library, catalog_disk, queue_quality, manju210, transfer_feedback, download_flow, queue_groups, video_state và video_shell. Nhật ký cục bộ nằm trong bin/test_*-219.log. Lượt này không tải phim mới.
- editor/rnv_player.py có Space, F và Esc. Mã tham khảo features/collections/virtual_player.py dòng 242 có thêm K, trái/phải ±5 giây và J/L ±10 giây. Đây là khác biệt mã tham khảo, chưa xác nhận trực tiếp các phím này trên EXE 219.
- editor/review_transcribe.py có aresample 16 kHz khi precise hoặc fast. Điều này chưa chứng minh khớp xử lý khoảng trống giữa nhiều đoạn của features/download/virtual_audio.py. Ca kiểm tiếp theo cần ghép đoạn có tiếng, đoạn im và đoạn có tiếng khác tần số, rồi đo mốc nối.
- qt_video/video_library.py lưu shelf-merged.json, vẫn đọc lịch sử video dạng dòng. Đã thấy pick_media ở fast_edit.py, tts_page.py và stt_page.py. Chưa thấy Edit Video và trình sửa ảnh gọi trực tiếp bộ chọn này.
- qt_video/video_sources.py đưa cookie theo nguồn vào yt-dlp. Quét kênh Facebook dùng cầu nối riêng ở phiên khách. Không coi việc có hộp nhập cookie là đã kiểm thử quét bằng tài khoản thật.

### Kiểm thử bản trước

- SHA-256 của SD Studio.exe là `B1BFAE32F76D7118D49207E01E747FD0F033B06E6081957C955BFB3D62541962`. Đã kiểm tra module Theo dõi phim, tìm phần liên quan, tìm công khai, Kho, STT và TTS trong gói.
- EXE tải lại tập 1 Cảng không bao giờ ngủ bằng dữ liệu thử riêng. Quét được 24 tập, tập 1 dài 1129,790 giây, 110.747.544 byte, H.264 1280 × 532 và AAC. Kho nhận đúng MangoTV. Đã dọn tệp thử.
- EXE và giao diện Qt đồng bộ hai phim Hongguo có 124 và 200 tập. Từ phần 4 và phần 11, tìm thấy mỗi phim một phần gốc khác ID. Chưa thu được trọn bộ các mùa trung gian. Ảnh thử nằm ở bin/phase8/follow219.png.
- 13 nhóm kiểm thử qua gồm follow219, shelf219, video_library, catalog_disk, queue_quality, tts_page, stt_page, manju210, transfer_feedback, download_flow, queue_groups, video_state và video_shell. Các nhóm Qt chạy với mã Python và các bài tích hợp dùng EXE Release. Kiểm tra thêm thao tác lấy SRT và WAV từ Kho. RNV thử hai tệp H.264, nạp trước, chuyển tiếp, giữ tốc độ 1,25× và âm lượng 35%, tua về tập trước. Phát RNV trên Windows ưu tiên giải mã phần mềm để tránh lỗi D3D11.

## Kiểm thử bản Release trước đó

- SD Studio.exe SHA-256 `B3A629F741BA95961F29A8E277CA7F28A92AC25B66C07B7EC13CCE696FE491A3`. Đã kiểm tra gói cuối chứa các thay đổi worker, UI, Kho, hồ sơ và cache.
- EXE thực tế với dữ liệu tạm riêng. Dán link MangoTV 912602, đọc được 24 tập, mô phỏng trước đó chỉ theo dõi 1 tập, nhận 23 mục mới trong một thông báo, đánh dấu đã xem và bỏ theo dõi. Tải tập 1 thành công, 110.747.544 byte, H.264 1280×532 + AAC, 1129,790 giây. Kho nhận là MangoTV. Không dùng số 23 làm bằng chứng về lịch phát hành thực.
- EXE tải clip Flower CC0 từ MDN, 1.128.375 byte, H.264 960×540 + AAC, 5,055 giây. Đã kiểm tra chặn trùng và hàng đợi rỗng. Tìm YouTube với “NASA Perseverance” trả 4 kết quả theo giới hạn thử.
- Qt dùng hai đoạn thực từ film.mp4 dài 4 giây mỗi đoạn. Đảo thứ tự, kiểm tra khung hình đầu, ghép ảo, ghép MP4 8,023 giây H.264 480×200 + AAC, tạo dự án. Clip thử nằm trong thư mục tự dọn. Ảnh giao diện thử nằm ở bin/phase8/kho-qt219.png.
- 9 nhóm qua kiểm thử gồm test_shelf219, test_catalog_disk, test_queue_quality, test_video_library, test_download_flow, test_transfer_feedback, test_queue_groups, test_video_state, test_video_shell. Gồm Qt chạy trực tiếp với Python và các lệnh gọi EXE. Các ca kiểm thử kết nối cookie chỉ dùng dữ liệu giả. Kiểm tra mở Kho qua AI MCP, tải song song, lỗi 404, thử lại, hàng đợi 176 tập, đọc cấu hình cũ, tải tiếp và sáu trạng thái kết quả.
