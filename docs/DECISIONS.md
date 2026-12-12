# Các quyết định đã chốt

Muốn đổi một quyết định ở đây thì thêm một dòng vào mục "Lịch sử thay đổi" kèm lý do. Không đổi ngầm trong code.

## Kỹ thuật

| Hạng mục | Lựa chọn | Lý do |
| --- | --- | --- |
| Backend | Python 3.12 + FastAPI | yt-dlp là thư viện Python, gọi trực tiếp |
| Database | SQLite (WAL) + SQLAlchemy 2 + Alembic (`render_as_batch`) | Một file, dễ backup; migration từ ngày đầu |
| Tải video | Worker chạy container riêng, lấy việc từ bảng `download_jobs` | API không bị nghẽn khi tải |
| Định dạng lưu | MP4 (H.264 + AAC) | Phát trực tiếp trên iPhone, Safari, AVPlayer; không phải chuyển mã lại |
| Chất lượng | Mặc định 720p, đổi được trong Cài đặt và khi thêm từng video; gốc thấp hơn thì lấy mức cao nhất có sẵn | Cân bằng dung lượng và chất lượng |
| Cách lưu file | `media/videos/{youtube_id}/video.mp4`, `thumb.jpg`, `info.json` | Đổi tiêu đề, danh mục không phải di chuyển file |
| Phát video | HTTP Range trên MP4 (chưa dùng HLS ở v1) | Đơn giản; `<video>` và AVPlayer đều tua được |
| Xác thực | JWT Bearer; link media dùng token ký ngắn hạn `?t=` | `<video>` và AVPlayer khó gắn header |
| Web | React + Vite + TypeScript + Tailwind, client sinh từ OpenAPI | Kiểu dữ liệu khớp backend |
| iOS | SwiftUI, iOS 15+, XcodeGen, GitHub Actions (macOS) build IPA chưa ký, ký bằng eSign | Làm việc từ Windows |
| Vai trò app iOS | Chỉ để xem; quản trị chỉ trên web | Thu nhỏ phạm vi |
| Người dùng | Cả gia đình, mỗi người một hồ sơ; hồ sơ người lớn bật "Xem tất cả danh mục" | Bố mẹ không phải gán từng danh mục; danh mục mới tự hiện |
| Tự phát video kế tiếp | Cài đặt riêng từng hồ sơ, mặc định tắt; chỉ trong cùng danh mục, hết danh sách thì dừng | Tránh xem liên tục không ngừng như YouTube |
| Lối vào quản trị | Nút "Quản trị" luôn hiện trên web, bấm vào phải nhập mật khẩu admin | Thuận tiện cho bố mẹ, con vẫn không vào được |
| Truy cập | LAN + ngoài nhà qua Tailscale (`tailscale serve`, HTTPS), chỉ trong tailnet, không dùng Funnel | Không mở cổng router; HTTPS tránh lỗi ATS; không ai ngoài gia đình vào được |
| PWA | Manifest + icon TV riêng, không dùng service worker | Cài lên màn hình chính; không cache để tránh chạy bản web cũ sau khi cập nhật |
| API v1 | Khóa theo `docs/api-v1.json`, chỉ được thêm | App iOS đã cài không bị hỏng khi server cập nhật |
| Triển khai | Docker Compose trên PC Windows: container `api` + `worker` cùng image, `restart: unless-stopped` | Giống Immich đang chạy, tự chạy khi bật PC |
| Vị trí database trong Docker | Volume Docker `yvm-db`; sao lưu hằng ngày ra `C:\YVM\data\backups` (14 bản) | SQLite WAL không ổn định trên thư mục Windows chia sẻ vào container Linux |
| yt-dlp | Cài `yt-dlp[default]` (kèm `yt-dlp-ejs`), luôn bản mới nhất khi build image | YouTube cần Deno + EJS; YouTube đổi thường xuyên |
| JS runtime cho yt-dlp | Deno trong Docker image | yt-dlp từ 2025.11 cần JS runtime để tải YouTube ổn định |
| Khóa chính | Số nguyên tự tăng cho mọi bảng; `youtube_id` là khóa duy nhất của video | Đơn giản, URL ngắn |
| Thời gian | Lưu UTC, API luôn trả về có `Z` | Không lệch múi giờ giữa server và app |
| Token | Admin 7 ngày (đổi mật khẩu là thu hồi), hồ sơ 90 ngày, media 12 giờ; khóa 5 lần sai / 5 phút | Con không phải đăng nhập lại thường xuyên |

## Thiết lập của gia đình

| Hạng mục | Đã chốt |
| --- | --- |
| Ổ lưu trữ | `C:\YVM\media` (video), `C:\YVM\data` (DB, cookies) |
| Ngưỡng dung lượng | Ngừng tải khi ổ còn dưới 30 GB (ổ C là ổ hệ thống) |
| Hồ sơ | Tạo sau trong trang quản trị (Phase 5), cho cả bố mẹ và các con |
| Truy cập | Cả LAN và ngoài nhà (Phase 7); app iPhone lưu cả hai địa chỉ, có máy chủ ưu tiên (Phase 9) |
| Ngôn ngữ | Tiếng Việt mặc định, đổi sang English trong Quản trị → Cài đặt; áp dụng cho web, quản trị và app |
| Múi giờ | `Asia/Ho_Chi_Minh` (dùng cho giới hạn giờ xem và lịch kiểm tra kênh) |
| Quản trị trong app iPhone | Đăng nhập native, trang quản trị web trong WKWebView (một bộ giao diện quản trị duy nhất) |
| Playlist | Gán cho hồ sơ; hồ sơ được gán thấy video trong playlist thuộc danh mục được xem và video chưa có danh mục; danh mục bị tắt thắng playlist (ẩn ở mọi nơi, kể cả Đã xem, Xem tiếp); video ẩn vẫn ẩn |
| Danh sách kết hợp (Mix) | Như YouTube: video bắt đầu, rồi video cùng danh mục trộn ngẫu nhiên, rồi phần còn lại; cùng `seed` thì cùng thứ tự, lưu trong URL |
| Giới hạn giờ xem | Phút riêng cho ngày thường và cuối tuần + khung giờ; máy chủ chặn cả file video; bố mẹ cộng thêm phút trong ngày |
| Theo dõi kênh | Chỉ đưa vào danh sách chờ, tải khi bố mẹ duyệt; lần đầu 10 video, kiểm tra mỗi 6 giờ |
| yt-dlp | Tự cập nhật mỗi đêm (3–5 giờ) vào `data/pyext`, dùng chung cho hai container |
| Xem offline | Bật riêng cho từng hồ sơ; video bị thu hồi tự xóa khi app kết nối lại |

## Lịch sử thay đổi

- 2026-12-11: Tạo tài liệu.
- 2026-12-11: Phase 6: database chuyển vào volume Docker, sao lưu hằng ngày.
- 2026-12-11: Mở rộng thành web cho cả gia đình (hồ sơ "Xem tất cả danh mục"), thêm tự phát video kế tiếp và nút lối tắt vào quản trị. Migration 0003.
- 2026-12-12: Phase 9: song ngữ Việt/Anh (từ điển ở `web/src/i18n`, `ios/YVM/Core/L10n.swift`), cài đặt ngôn ngữ và múi giờ, `GET /api/v1/config`; app iPhone có hai máy chủ (ở nhà, Tailscale) với máy chủ ưu tiên; sửa lỗi video tự dừng khi phóng to toàn màn hình.
- 2026-12-12: Phase 10–14: quản trị trong app iPhone, playlist do bố mẹ tạo, giới hạn thời gian xem, theo dõi kênh có duyệt, tự cập nhật yt-dlp, tải video về iPhone xem offline. Migration 0005. Sửa lỗi video tạm dừng sau khi thoát toàn màn hình trên iPhone.
- 2026-12-12: Danh mục bị tắt ẩn video ở mọi nơi, kể cả trong playlist được gán (playlist chỉ còn mở thêm video chưa có danh mục). Ô khung giờ xem nhập tay và xóa được (thay time picker của iOS). Danh sách kết hợp (Mix) trên web, `GET /me/mix`.
