# API v1

Hợp đồng chính thức là [`openapi.json`](openapi.json), được sinh từ code bằng `python -m app.export_openapi`.

**API v1 đã khóa** theo mốc [`api-v1.json`](api-v1.json): chỉ được thêm endpoint, tham số tùy chọn hoặc trường mới;
không xóa, đổi tên, đổi kiểu, hay thêm tham số bắt buộc (test `test_api_v1_compat.py` kiểm tra).
Cần thay đổi phá vỡ thì làm endpoint mới hoặc `/api/v2`.
Khi server đang chạy, xem và thử trực tiếp tại `/docs` (Swagger).

Tiền tố: `/api/v1`. Mọi thời gian đều là UTC (ISO 8601, có `Z`). Lỗi trả về `{"detail": "<mã_lỗi>"}`
hoặc `{"detail": {"code": "<mã_lỗi>", ...}}` để app tự dịch sang tiếng Việt.

## Xác thực

| Loại token | Lấy ở đâu | Gửi thế nào | Hạn |
| --- | --- | --- | --- |
| Admin | `POST /auth/admin` `{password}` | `Authorization: Bearer ...` | 7 ngày; đổi mật khẩu thì mọi token admin cũ hết hiệu lực |
| Hồ sơ (thành viên gia đình) | `POST /auth/profile/{id}` `{pin?}` | `Authorization: Bearer ...` | 90 ngày; xóa hồ sơ thì token hết hiệu lực |
| Media | Có sẵn trong `stream_url`, `thumb_url` | Tham số `?t=` | 12 giờ; tải lại danh sách để có link mới |

Đăng nhập sai 5 lần trong 5 phút thì bị chặn tạm (`429 too_many_attempts`).
`stream_url` và `thumb_url` là đường dẫn tương đối: client ghép với địa chỉ máy chủ.

## Dành cho từng hồ sơ (token hồ sơ)

Mỗi thành viên gia đình có một hồ sơ. Hồ sơ có `all_categories = true` (thường là bố mẹ) thấy mọi danh mục,
kể cả danh mục tạo sau. Hồ sơ còn lại (các con) chỉ thấy danh mục được gán. Video bị ẩn thì không ai thấy.

| Endpoint | Mô tả |
| --- | --- |
| `GET /profiles` | Danh sách hồ sơ để chọn (không cần đăng nhập) |
| `GET /me` | Hồ sơ đang đăng nhập, kèm `all_categories`, `autoplay_next` |
| `PATCH /me/preferences` `{autoplay_next}` | Tự bật hoặc tắt "Tự phát video kế tiếp" |
| `GET /me/categories` | Danh mục được xem, kèm số video |
| `GET /me/videos?category_id=&q=&page=&page_size=` | Video được xem, mới nhất trước; tìm kiếm không phân biệt dấu |
| `GET /me/videos/{id}` | Chi tiết + `stream_url` |
| `GET /me/videos/{id}/next?category_id=` | Video kế tiếp trong cùng danh mục; `{"next": null}` khi hết danh sách (không quay vòng) |
| `GET /me/mix?video_id=&category_id=&seed=&limit=` | Danh sách kết hợp (Mix): `{seed, items}`, `items[0]` là video bắt đầu, rồi video cùng danh mục, rồi phần còn lại, trộn theo `seed` (cùng seed cùng thứ tự; bỏ trống thì máy chủ chọn). `limit` tối đa 200 |
| `GET /me/continue` | Video đang xem dở |
| `GET /me/history` | Lịch sử xem |
| `PUT /me/progress/{id}` `{position_sec, completed?}` | Lưu vị trí; tự đánh dấu xem xong khi đạt 95% |

## Media (token `?t=`)

| Endpoint | Mô tả |
| --- | --- |
| `GET /media/{id}/video` | MP4, hỗ trợ `Range` (206) để tua |
| `GET /media/{id}/thumb` | Ảnh JPEG |

## Quản trị (token admin)

| Endpoint | Mô tả |
| --- | --- |
| `POST /admin/preview` `{url}` | Xem trước video hoặc playlist, không tải; đánh dấu video đã có |
| `POST /admin/downloads` `{items, category_ids, quality?}` | Thêm vào hàng đợi; trùng thì gộp |
| `GET /admin/downloads?status=` | Hàng đợi và tiến độ |
| `POST /admin/downloads/{id}/retry` | Thử lại job lỗi |
| `DELETE /admin/downloads/{id}` | Xóa job (không xóa được job đang chạy) |
| `GET /admin/videos?q=&category_id=&hidden=` | Toàn bộ thư viện |
| `GET`, `PATCH`, `DELETE /admin/videos/{id}` | Xem, sửa (tiêu đề, ẩn, danh mục), xóa cả file |
| `GET`, `POST /admin/categories` · `PATCH`, `DELETE /admin/categories/{id}` | Danh mục |
| `GET`, `POST /admin/profiles` · `PATCH`, `DELETE /admin/profiles/{id}` | Hồ sơ thành viên: PIN, xem tất cả hoặc danh mục được gán, tự phát kế tiếp |
| `GET /admin/system` | Dung lượng đĩa, phiên bản yt-dlp, số job |
| `GET`, `PATCH /admin/settings` | Chất lượng mặc định, ngưỡng dung lượng |
| `POST /admin/password` | Đổi mật khẩu admin |
