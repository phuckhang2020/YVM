# Kiểm tra thực tế trên PC Windows (trước Phase 4)

Mục tiêu: tải một video YouTube thật, con đăng nhập thấy video, và iPhone phát, tua được video qua mạng nhà.
Thời gian: khoảng 20 đến 30 phút lần đầu.

## Bước 1. Cài công cụ (một lần)

Mở PowerShell **thường** (không cần quyền Admin):

```powershell
winget install Python.Python.3.12 Git.Git Gyan.FFmpeg DenoLand.Deno
```

Đóng PowerShell rồi mở lại, kiểm tra:

```powershell
python --version    # Python 3.12.x
ffmpeg -version     # dòng đầu có "ffmpeg version"
deno --version
```

## Bước 2. Lấy code và cài thư viện

```powershell
mkdir C:\YVM -Force
cd C:\YVM
git clone https://github.com/phuckhang2020/YVM.git app
cd C:\YVM\app\backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
```

Nếu `Activate.ps1` báo lỗi "running scripts is disabled", chạy một lần:
`Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`, rồi chạy lại lệnh Activate.

Chạy test để chắc mọi thứ cài đúng:

```powershell
pytest -q          # kết quả mong đợi: 64 passed
```

## Bước 3. Tạo file `.env`

```powershell
copy ..\.env.example .env
python -c "import secrets; print(secrets.token_urlsafe(48))"
notepad .env
```

Sửa các dòng sau trong Notepad (dùng dấu `/` cho đường dẫn), rồi lưu:

```
YVM_DATA_DIR=C:/YVM/data
YVM_MEDIA_DIR=C:/YVM/media
YVM_SECRET_KEY=<dán chuỗi ngẫu nhiên vừa in ra>
YVM_ADMIN_PASSWORD_INITIAL=<mật khẩu admin bạn muốn>
```

Tạo database:

```powershell
alembic upgrade head
```

## Bước 4. Mở 3 cửa sổ PowerShell

Mỗi cửa sổ đều chạy trước: `cd C:\YVM\app\backend; .\.venv\Scripts\Activate.ps1`

| Cửa sổ | Lệnh | Để làm gì |
| --- | --- | --- |
| 1 | `uvicorn app.main:app --host 0.0.0.0 --port 8080` | API. Khi Windows Firewall hỏi, chọn **Private networks** rồi Allow |
| 2 | `python -m app.worker` | Tải video |
| 3 | lệnh ở Bước 5 | Chạy kiểm tra |

Kiểm tra nhanh: mở http://localhost:8080/docs trên trình duyệt PC, phải thấy trang Swagger.

## Bước 5. Chạy script kiểm tra

Chọn một video YouTube **ngắn** (2 đến 5 phút), lấy link (link có thêm `&list=...` cũng được, chỉ video đó được lấy), rồi ở cửa sổ 3:

```powershell
cd C:\YVM\app
powershell -ExecutionPolicy Bypass -File scripts\smoke-test.ps1 -Video "https://www.youtube.com/watch?v=XXXXXXXXXXX"
```

Script hỏi mật khẩu admin, rồi tự làm và báo `[OK]` hoặc `[LOI]` cho từng bước:

1. API đang chạy, có `ffmpeg` và `deno`
2. Đăng nhập admin
3. Tạo danh mục "YVM Test"
4. Xem trước video (tiêu đề, kênh, thời lượng)
5. Tải video, hiện tiến độ
6. Tạo hồ sơ con "YVM Test" và đăng nhập
7. Con thấy video; tua được (206); có thumbnail
8. Lưu tiến độ, video vào mục "Xem tiếp"
9. In link để mở trên iPhone

Kết thúc phải là `KET QUA: TAT CA DEU DAT`. Thêm `-Cleanup` nếu muốn xóa danh mục và hồ sơ test sau khi chạy.

## Bước 6. Kiểm tra trên iPhone

1. iPhone kết nối cùng Wi-Fi với PC.
2. Mở link màu vàng mà script in ra (dạng `http://192.168.x.x:8080/api/v1/media/...`) bằng Safari.
3. Kiểm tra: video phát có tiếng; kéo thanh thời gian để tua được; xoay ngang và phóng toàn màn hình được.

Nếu script in nhiều địa chỉ IP, thử địa chỉ bắt đầu bằng `192.168.` trước.

## Kiểm tra thêm (tùy chọn)

- **Video đã nằm đúng chỗ:** `C:\YVM\media\videos\<youtube_id>\` có `video.mp4`, `thumb.jpg`, `info.json`.
- **Khôi phục khi tắt đột ngột:** đang tải một video dài thì nhấn Ctrl+C ở cửa sổ worker, chạy lại `python -m app.worker`. Job phải tự tải lại từ đầu và hoàn tất.
- **Thử API bằng tay:** trong http://localhost:8080/docs, bấm **Authorize**, dán token từ `POST /api/v1/auth/admin`.

## Lỗi thường gặp

| Hiện tượng | Cách xử lý |
| --- | --- |
| `Sign in to confirm you're not a bot` hoặc lỗi 403 khi tải | Cập nhật yt-dlp: `pip install -U yt-dlp`. Nếu vẫn lỗi, xuất cookies YouTube từ trình duyệt thành `C:\YVM\data\cookies.txt` |
| `No supported JavaScript runtime` | Chưa có `deno` trong PATH: mở lại PowerShell sau khi cài |
| `Video không có bản MP4 H.264` | Video đó chỉ có định dạng không phát được trên iPhone; chọn video khác |
| iPhone không mở được link | Kiểm tra uvicorn chạy với `--host 0.0.0.0`; cho phép Python trong Windows Firewall (Private) |
| Script báo không gọi được `/health` | Cửa sổ 1 (uvicorn) chưa chạy hoặc đã tắt |
| Lỗi khác | Xem log trong `C:\YVM\data\logs\api.log` và `worker.log` |

Gửi lại toàn bộ output của script nếu có dòng `[LOI]`.
