# Kế hoạch triển khai

Bản đầy đủ (kiến trúc, mô hình dữ liệu, hợp đồng API, rủi ro) nằm trong tài liệu
"YVM - Kế hoạch triển khai chi tiết". File này theo dõi tiến độ.

Quy tắc: mỗi phase một nhánh `phase-N-ten`, đạt hết "Xong khi" mới merge vào `main` và gắn tag `phase-N`.

| Phase | Nội dung | Nhánh | Trạng thái |
| --- | --- | --- | --- |
| 0 | Khung repo, CI | `phase-0-skeleton` | Xong |
| 1 | Backend: config, DB, models, migration, `/health`, khởi tạo admin | `phase-1-backend-core` | Xong |
| 2 | Luồng tải video (preview, worker, yt-dlp) | `phase-2-downloader` | Chưa |
| 3 | API thư viện, phát video, xác thực | `phase-3-api` | Chưa |
| 4 | Web cho con | `phase-4-web-kid` | Chưa |
| 5 | Web quản trị + Cài đặt | `phase-5-web-admin` | Chưa |
| 6 | Docker trên PC Windows | `phase-6-docker` | Chưa |
| 7 | Tailscale, PWA, chạy thử, đóng băng API v1 | `phase-7-stabilize` | Chưa |
| 8 | App iOS (eSign) | `phase-8-ios` | Chưa |

## Xong khi

- **Phase 0:** repo có đủ khung thư mục, CI chạy xanh.
- **Phase 1:** `uvicorn` chạy được, `/api/v1/health` trả 200, `alembic upgrade head` trên DB trống không lỗi, test xanh.
