# Tải qua link · SD Studio và Rinachi 1.0.0.210

Bản Windows ngày 23/12/2026. Chọn chất lượng cao nhất. Mỗi hàng dùng cùng URL video cho hai ứng dụng. Cột quét dùng mẫu kênh hoặc bộ riêng, có thể khác chủ kênh của video lẻ. Bấm vào số đo để mở URL mẫu.

| Nguồn | Quét trên Rinachi | Quét trên SD | Video Rinachi | Video SD | Thời lượng SD |
|---|---|---|---|---|---|
| Facebook | [15](https://www.facebook.com/facebook/videos/) | 16 | [1080x1080](https://www.facebook.com/cnn/videos/10155529876156509/) | 1080x1080 | 44.477 s |
| YouTube | [100](https://www.youtube.com/@youtube/videos) | 100 | [1920x1080](https://www.youtube.com/watch?v=qAyZIVQrC_Y) | 1920x1080 | 29.884 s |
| TikTok | [100](https://www.tiktok.com/@street_food619) | 100 | [1080x1920](https://www.tiktok.com/@street_food619/video/7692898768588541207) | 1080x1920 | 152.163 s |
| Hongguo | [Lỗi kết nối cấu hình](https://hongguoduanju.com/detail?series_id=7717682679008742424) | 191 tập | [640x360](https://hongguoduanju.com/player/7717682679008742424/7717682688408177688) | 1920x1080 | 140.272 s |
| Huolong | [Tencent không trả video](https://v.qq.com/x/cover/mzc003ihfxlx0oz/d3521p5sop8.html) | 800 tập | [1280x720](https://v.qq.com/x/cover/mzc003ihfxlx0oz/d3521p5sop8.html) | 1280x720 | 130.901 s |
| MangoTV | [Báo không hỗ trợ](https://www.mgtv.com/b/912602/24871825.html) | 24 tập | [1280x532](https://www.mgtv.com/b/912602/24840147.html) | 1280x532 | 1129.79 s |
| WeTV | [Báo không hỗ trợ](https://wetv.vip/en/play/mzwnvdwrdjm05df) | 30 tập | [864x486](https://wetv.vip/en/play/mzwnvdwrdjm05df/e00461c7hkv) | 1280x720 | 475.221 s |
| iQIYI | [Báo không hỗ trợ](https://www.iq.com/album/19rrk2kkw5) | 40 tập | [1280x720](https://www.iq.com/play/19rrk2ca5w?r_series=19rrk2kkw5) | 1280x720 | 304.599 s |
| DramaBox | [74](https://www.dramaboxdb.com/vi/movie/41000116609/watch) | 74 tập | [720x1280](https://www.dramaboxdb.com/vi/ep/41000116609_watch/594170292_Episode-1) | 720x1280 | 278.4 s |
| Douyin | [Không có danh sách](https://www.douyin.com/user/MS4wLjABAAAAQg2r8OJ-mdJAzO4fJNynuDmAKjpPh3SO3CXfJLblyNg) | Không có danh sách | [3840x2160](https://www.douyin.com/video/7721169081240215461) | 3840x2160 | 83.011 s |
| BiliBili | [Không có danh sách](https://space.bilibili.com/2) | 44 | [852x480](https://www.bilibili.com/video/BV1qL4y1e7yM) | 1920x1080 | 78.715 s |
| Xiaohongshu | [0 video](https://www.xiaohongshu.com/user/profile/60f59b14000000002002eb65) | Trang ẩn mã bài | [720x1280](https://www.rednote.com/discovery/item/69fffd03000000000f03ac00) | 720x1280 | 3.733 s |

## Kiểm thử chung qua Qt

Nhập TXT chứa 12 URL, tải đồng thời tối đa 3 video. Kết quả 12 tệp, 0 lỗi, 0 cảnh báo. Đo lại 12 tệp trong bin/check-profiles-link-cvrgozjs/Output, khớp lượt thử riêng. Xem bin/verify-mixed.log.

## Các điểm cần lưu ý

- Rinachi đã trừ 110 Credit trong lần thử này. Ứng dụng bỏ qua TikTok đã có từ lượt trước. Các tệp được giữ lại trong Kho nên kết quả đối chiếu dùng cả tệp trùng mã đã có. Mẫu Facebook ban đầu lỗi ở cả hai ứng dụng, mẫu CNN trong bảng tải được ở cả hai.
- Hongguo qua link trên Rinachi ra đoạn 10,067 giây. SD dùng luồng tải tập đầy đủ, danh sách tập ghi 140 giây. Đây là thay đổi có chủ đích.
- Facebook trên SD đọc cả thẻ Video và Reels cùng trang, gộp mã trùng và áp dụng giới hạn cấu hình. Tệp Facebook của Rinachi dài 44,331 giây. Chênh lệch 0,146 giây. Số lượng video công khai thay đổi theo thời điểm.
- So sánh bằng ffprobe và đọc cả hai luồng bằng FFmpeg. Độ phân giải cao hơn không tự chứng minh chất lượng hình ảnh cao hơn. Không đánh giá chi tiết từng khung hình.
- Nhật ký trong bin gồm matrix12.log, matrix2.log, matrix3.log, album12.log, verify12.log và mixed12.log. Các bài thử trong qt_video/test_links_matrix_live.py và qt_video/test_mixed_links_live.py thực hiện tải thật vào thư mục riêng dưới bin.
