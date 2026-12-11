# Kế hoạch triển khai

Bản đầy đủ (kiến trúc, mô hình dữ liệu, hợp đồng API, rủi ro) nằm trong tài liệu
"YVM - Kế hoạch triển khai chi tiết". File này theo dõi tiến độ.

Quy tắc: mỗi phase một nhánh `phase-N-ten`, đạt hết "Xong khi" mới merge vào `main` và gắn tag `phase-N`.

| Phase | Nội dung | Nhánh | Trạng thái |
| --- | --- | --- | --- |
| 0 | Khung repo, CI | `phase-0-skeleton` | Xong |
| 1 | Backend: config, DB, models, migration, `/health`, khởi tạo admin | `phase-1-backend-core` | Xong |
| 2 | Luồng tải video (preview, worker, yt-dlp) | `phase-2-downloader` | Xong |
| 3 | API thư viện, phát video, xác thực | `phase-3-api` | Xong |
| 3.1 | Bổ sung: hồ sơ gia đình, tự phát kế tiếp (API) | `main` | Xong |
| 4 | Web cho gia đình (chọn hồ sơ, xem, tự phát kế tiếp, nút Quản trị) | `phase-4-web` | Xong |
| 5 | Web quản trị + Cài đặt | `phase-5-admin` | Xong |
| 6 | Docker trên PC Windows | `phase-6-docker` | Xong |
| 7 | Tailscale, PWA, chạy thử, đóng băng API v1 | `phase-7-stabilize` | Đang chạy thử |
| 8 | App iOS (eSign) | `phase-8-ios` | Xong (chờ thử trên iPhone) |

## Xong khi

- **Phase 0:** repo có đủ khung thư mục, CI chạy xanh.
- **Phase 1:** `uvicorn` chạy được, `/api/v1/health` trả 200, `alembic upgrade head` trên DB trống không lỗi, test xanh.
- **Phase 2:** preview video và playlist; tải MP4 H.264/AAC qua worker; job bị ngắt được chạy lại; dừng khi ổ đầy. Kiểm tra tải thật trên PC (YouTube bị chặn trong môi trường CI).
- **Phase 3:** toàn bộ test xanh; con không thấy video ngoài danh mục được gán; token hồ sơ bị chặn ở `/admin`; `docs/openapi.json` khớp với code.
- **Phase 4:** chọn hồ sơ (PIN), trang chủ (Xem tiếp + hàng theo danh mục), danh mục, tìm kiếm, đã xem, trang xem (xem tiếp từ vị trí cũ, lưu tiến độ, tự phát kế tiếp có đếm ngược 5 giây, dừng ở cuối danh sách), nút Quản trị có mật khẩu. Đã kiểm tra bằng ảnh chụp ở kích thước máy tính và iPhone.
- **Phase 5:** Tổng quan, Thêm video (xem trước, chọn từng video trong playlist, tạo danh mục nhanh, chất lượng), Hàng đợi tải (tự cập nhật, thử lại, hủy), Thư viện (tìm, lọc, sửa, ẩn, xóa), Danh mục (màu, thứ tự), Hồ sơ (avatar, PIN, xem tất cả, danh mục, tự phát), Cài đặt (chất lượng, ngưỡng ổ đĩa, đổi mật khẩu). Đã chạy trọn quy trình duyệt, tải, gán hồ sơ ở kích thước iPhone. Sửa lỗi Phase 3: link ảnh và video trong trang quản trị bị từ chối.
- **Phase 6:** image một khối (web + API + worker, ffmpeg, Deno, yt-dlp-ejs); `docker compose up -d --build`; tự chuyển database cũ vào volume; sao lưu hằng ngày; `scripts/update.ps1`; trang Cài đặt báo tình trạng ffmpeg/Deno/EJS.
- **Phase 7:** PWA (icon TV, cài lên màn hình chính), API v1 khóa theo `docs/api-v1.json`, mẫu báo lỗi GitHub, hướng dẫn chạy thử `docs/TRIAL.md`, Tailscale + HTTPS (`tailscale serve`).
- **Phase 8:** app SwiftUI iOS 15+ (máy chủ, hồ sơ + PIN, trang chủ, danh mục, tìm kiếm, đã xem, trình phát AVPlayer có PiP, tiến độ, tự phát kế tiếp, nút Quản trị); build IPA không ký trên GitHub Actions và tự đăng lên release `ios-latest`. Hướng dẫn: `docs/IOS.md`.
