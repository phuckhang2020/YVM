# App YVM cho iPhone (cài bằng eSign)

App chỉ để xem: chọn hồ sơ, trang chủ theo danh mục, tìm kiếm, đã xem, trình phát của iOS
(Picture in Picture, AirPlay, xoay ngang), xem tiếp từ vị trí cũ, tự phát kế tiếp.
Nút **Quản trị** mở trang quản trị web ngay trong app (cần mật khẩu quản trị). Yêu cầu iOS 15 trở lên.

## Cài lần đầu

1. Trên iPhone, mở Safari và tải file:
   `https://github.com/phuckhang2020/YVM/releases/download/ios-latest/YVM.ipa`
2. Bấm biểu tượng tải xuống → mở file → **Chia sẻ** → chọn **eSign** (hoặc trong eSign: Tải xuống → dán link trên).
3. Trong eSign: chọn YVM → **Ký** bằng chứng chỉ của bạn → **Cài đặt**.
4. Mở app YVM, nhập địa chỉ máy chủ:
   - Có Tailscale (dùng được cả ở nhà và ngoài nhà): `https://<tên máy>.<mạng>.ts.net`
   - Chỉ ở nhà: `http://<IP của PC>:8080`
   Lần đầu iOS hỏi quyền "Mạng cục bộ": chọn **Cho phép**.

## Cập nhật app

Mỗi khi code trong `ios/` trên nhánh `main` thay đổi, GitHub Actions tự build và thay file ở link trên.
Tải lại, ký lại bằng eSign và cài đè: hồ sơ đang đăng nhập và địa chỉ máy chủ vẫn giữ nguyên.

## Build

Không cần máy Mac: workflow `.github/workflows/ios-build.yml` chạy trên macOS của GitHub
(XcodeGen tạo project từ `ios/project.yml`, `xcodebuild` build bản Release không ký, đóng gói `YVM.ipa`).
Bản build của mọi nhánh cũng có trong tab Actions → ios-build → Artifacts.

## Lỗi thường gặp

| Hiện tượng | Cách xử lý |
| --- | --- |
| "Không kết nối được máy chủ" | PC bật chưa; điện thoại cùng Wi-Fi; hoặc app Tailscale đang bật khi dùng địa chỉ `ts.net` |
| Ở nhà dùng địa chỉ `192.168...` không được | Cài đặt → Quyền riêng tư → Mạng cục bộ → bật YVM |
| App không mở được sau vài ngày | Chứng chỉ trong eSign hết hạn hoặc bị thu hồi: ký lại và cài lại |
| Muốn đổi máy chủ | Màn chọn hồ sơ → nút `…` → Đổi máy chủ |
