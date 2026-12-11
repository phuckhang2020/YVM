# YVM - Your Video Manager

Thư viện video gia đình tự host: bố mẹ chọn lọc video YouTube, tải về PC ở nhà, phân loại,
và các con chỉ xem được những video đã duyệt (qua trình duyệt hoặc app iOS).

- Kế hoạch: [docs/PLAN.md](docs/PLAN.md)
- Quyết định kỹ thuật đã chốt: [docs/DECISIONS.md](docs/DECISIONS.md)
- Kiểm tra thực tế trên PC: [docs/TEST-ON-PC.md](docs/TEST-ON-PC.md)
- App iPhone (eSign): [docs/IOS.md](docs/IOS.md)
- API: [docs/API.md](docs/API.md) (hợp đồng: [docs/openapi.json](docs/openapi.json))

## Cấu trúc

```
backend/   FastAPI + SQLite + yt-dlp (API, worker tải video)
web/       Giao diện web React cho cả gia đình (Phase 4) và trang quản trị (Phase 5)
ios/       App iOS SwiftUI, cài bằng eSign (Phase 8)
docs/      Kế hoạch, quyết định, mô tả API
```

## Chạy trên PC bằng Docker (cách dùng hằng ngày)

Cần Docker Desktop (bật "Start Docker Desktop when you sign in") và file `backend/.env`
(xem [docs/TEST-ON-PC.md](docs/TEST-ON-PC.md), Bước 3).

```powershell
cd C:\YVM\app
docker compose up -d --build        # lần đầu hoặc sau khi sửa code
```

- Mở `http://<IP-của-PC>:8080`. Hai container `api` và `worker` tự chạy lại khi bật PC (sau khi đăng nhập Windows).
- Cập nhật code và yt-dlp: `powershell -ExecutionPolicy Bypass -File scripts\update.ps1`
- Xem log: `docker compose logs -f`, hoặc file trong `C:\YVM\data\logs`.
- Video nằm ở `C:\YVM\media`. Database nằm trong volume Docker `yvm_yvm-db`; bản sao lưu hằng ngày (giữ 14 bản)
  ở `C:\YVM\data\backups`.

## Chạy backend khi phát triển (Windows PowerShell)

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
copy ..\.env.example .env        # rồi sửa YVM_SECRET_KEY, YVM_ADMIN_PASSWORD_INITIAL
alembic upgrade head             # tạo hoặc nâng cấp database
uvicorn app.main:app --reload --host 0.0.0.0 --port 8080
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

## Khi sửa API

Sau khi đổi endpoint hoặc schema, chạy `python -m app.export_openapi` (trong `backend/`) và commit `docs/openapi.json`.
Test `test_openapi.py` sẽ báo đỏ nếu quên.

## Giao diện web

Cần Node.js 22 (`winget install OpenJS.NodeJS.LTS`).

```powershell
cd web
npm ci
npm run build        # tạo web/dist; API (cổng 8080) tự phục vụ trang web khi thư mục này có
```

Mở `http://<IP-của-PC>:8080` trên điện thoại hoặc máy tính trong mạng nhà.

Khi đang sửa giao diện: chạy API như trên, rồi `npm run dev` trong `web/` và mở http://localhost:5173
(tự tải lại khi sửa code, `/api` được chuyển sang cổng 8080).

Sau khi API đổi (đã chạy `python -m app.export_openapi`), chạy `npm run gen:api` trong `web/` và commit
`web/src/api/schema.d.ts`. CI báo đỏ nếu quên.
