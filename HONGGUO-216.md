# Hongguo · đối chiếu Rinachi 216

Bản chuẩn từ 24/12/2026 là 216. Gói studio_216_decrypted.zip trong Desktop/dichnguoc có 633 mục đọc được. Các tệp dưới đây nằm riêng trong bản cài, có dấu RINACHI-PAK. Không cần thêm tệp để chạy bản sửa. Nếu muốn đối chiếu mã gốc sau này, cần bản mã nguồn được phép đọc.

Thư mục gốc là %LOCALAPPDATA%\Programs\Rinachi\versions\ddc46feaef32aac8\desktop\runtime\.engine\_internal\hongguo

- authorization.cjs
- series-cache.cjs
- transfer.cjs
- worker.impl.cjs
- src\server\native\app-source.js
- src\server\native\argus.js
- src\server\native\download-quality.js
- src\server\native\hongguo-app-catalog.js
- src\server\native\hongguo-app-search.js
- src\server\native\mobile-v5-constants.cjs
- src\server\native\mobile-v5.cjs
- src\server\native\playback-device.js
- src\server\native\playback-profile.cjs
- src\server\native\playback-v5.js
- src\server\native\runtime-settings.cjs
- src\server\native\search-relevance.js
- src\server\native\sm3.js
- src\server\native\transport.js
- src\server\services\logger.js

## Kết quả tập 7 Đường Sinh Tồn Mùa 4

Bộ 7717682679008742424, tập 7717682690203339800. Tập 1 đến 6 đã có trong kho Rinachi nên chọn tập 7 để tránh dùng lại kết quả cũ. Đã bấm Tải ngay cho đúng một tập, kết quả 1 thành công, 0 lỗi, 0 lưu ý. Trước khi sửa, Tải video Qt và Auto đều báo EMPTY_RESPONSE trên cùng tập.

Đã nâng thư viện dùng chung cho tải và liệt kê tập. Giữ nguyên tìm kiếm. Cấu hình cao nhất có sẵn. Mỗi luồng SD chạy với thư mục đầu ra riêng, không dùng kho Rinachi.

| Luồng | Hình HEVC | Giây hình | Giây AAC |
| --- | --- | --- | --- |
| Rinachi 216 | 1280×720 | 60,666667 | 60,673991 |
| SD VideoPage Qt | 1920×1080 | 60,666667 | 60,673991 |
| SD Auto download-episodes → save | 1920×1080 | 60,666667 | 60,673991 |

Hai tệp SD cùng SHA-256 852BCB6E57DA5D62F85154B12C54183C454D43522E3FB15C8B76896EFC148BA3. SSIM với Rinachi 0,983175 khi lấy một hình mỗi giây và thu về 480×270. Kết quả chỉ áp dụng cho lượt thử này. Không khẳng định bản 1080p có nhiều chi tiết hơn.

## Tái tạo gói tải

Dùng jackotom/hongguo-drama v10.2.9, commit 010de08bc0d02fd6f2f2200a0ce451bdaac46f8b. Trong thư mục dựng riêng đặt hongguo-bridge.source.cjs cạnh thư mục hongguo-drama. Chạy npm ci --omit=dev --ignore-scripts trong hongguo-drama rồi từ thư mục cha chạy

    npx --yes esbuild@0.25.12 hongguo-bridge.source.cjs --bundle --platform=node --format=cjs --external:openhongguo --outfile=hongguo-bridge.cjs

Đặt gói đã dựng trong src/Tools/HongguoBridge, chạy build.ps1. Phụ thuộc openhongguo 0.4.1 được ghim trong tools/Hongguo/package-lock.json. Không đưa node_modules vào Git.

## Thử lại tập 1 qua Auto

Cả ba lượt dùng thư mục mới trong bin/autotest, trả done và có HEVC 1920×1080 cùng AAC. Xem retest-<mã bộ>.log để tìm đường dẫn.

| Mã bộ | Thời lượng âm thanh (giây) |
| --- | --- |
| 7717682679008742424 | 140,272 |
| 7719756167643155480 | 109,062 |
| 7717711678774709310 | 148,724 |

Cần đối chiếu thêm tập 1 bộ 7717682679008742424. Danh sách SD trả 140 giây, tệp cũ trong kho Rinachi 142,325 giây. Ảnh mẫu tại 10 và 60 giây gần khớp cùng thời điểm, tại 120, 136, 139,4 và 140 giây gần khớp với tệp cũ muộn hơn 2 giây. Chưa xác nhận lý do. Không dùng tệp cũ này làm bằng chứng cho lượt tải mới của 216.
