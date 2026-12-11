# YVM - Your Video Manager

Thư viện video gia đình tự host: bố mẹ chọn lọc video YouTube, tải về PC ở nhà, phân loại,
và các con chỉ xem được những video đã duyệt (qua trình duyệt hoặc app iOS).

- Kế hoạch: [docs/PLAN.md](docs/PLAN.md)
- Quyết định kỹ thuật đã chốt: [docs/DECISIONS.md](docs/DECISIONS.md)

## Cấu trúc

```
backend/   FastAPI + SQLite + yt-dlp (API, worker tải video)
web/       Giao diện web React (Phase 4-5)
ios/       App iOS SwiftUI, cài bằng eSign (Phase 8)
docs/      Kế hoạch, quyết định, mô tả API
```

## Chạy backend khi phát triển (Windows PowerShell)

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
copy ..\.env.example .env        # rồi sửa YVM_SECRET_KEY, YVM_ADMIN_PASSWORD_INITIAL
alembic upgrade head             # tạo hoặc nâng cấp database
uvicorn app.main:app --reload --port 8080
```

Mở http://localhost:8080/api/v1/health để kiểm tra, và http://localhost:8080/docs để xem API.

## Chạy test

```powershell
cd backend
pytest
```

## Chạy worker tải video (Phase 2)

Worker cần `ffmpeg` và `deno` (yt-dlp dùng Deno để vượt kiểm tra JavaScript của YouTube).
Trên Windows: `winget install Gyan.FFmpeg DenoLand.Deno`, mở lại PowerShell, rồi:

```powershell
cd backend
.\.venv\Scripts\Activate.ps1
python -m app.worker
```

Nếu YouTube đòi đăng nhập, xuất cookies của trình duyệt thành `cookies.txt` và đặt vào thư mục `YVM_DATA_DIR`.
