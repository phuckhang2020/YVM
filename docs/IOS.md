# App YVM cho iPhone (cài bằng eSign)

App để cả nhà xem: chọn hồ sơ, trang chủ theo danh mục và playlist, tìm kiếm, đã xem, trình phát của iOS
(Picture in Picture, AirPlay, xoay ngang), xem tiếp từ vị trí cũ, tự phát kế tiếp, giới hạn thời gian xem,
tải video về máy để xem khi không có mạng.
Nút **Quản trị** hỏi mật khẩu ngay trong app rồi mở trang quản trị trong app (không chuyển sang Safari);
mật khẩu chỉ được nhớ đến khi tắt app. Yêu cầu iOS 15 trở lên.

## Xem offline

1. Trong Quản trị → Hồ sơ → Sửa, bật **Cho tải video về iPhone để xem offline** cho hồ sơ đó.
2. Trong app, mở video → **Tải về máy**. Để app mở cho tới khi tải xong (chạy nền được vài phút; bản cài bằng eSign không tải được khi app đã đóng). Danh sách nằm ở tab **Đã tải**
   (vuốt sang trái để xóa).
3. Khi không vào được máy chủ hoặc điện thoại mất mạng, app tự chuyển sang danh sách video đã tải của hồ sơ đang dùng.
   Lúc mở app mà đang chờ kết nối, bấm **Xem video đã tải** để vào luôn. Có mạng lại thì app tự quay về
   trang chủ; nếu đang xem dở một video đã tải, thanh trên cùng hiện **Vào ứng dụng** để chuyển khi muốn
   (không cắt ngang video). Đang xem online mà mất mạng thì video đã nạp vẫn chạy, rời màn xem mới chuyển.
4. Mỗi lần kết nối lại, app hỏi máy chủ: video bị ẩn, bỏ khỏi danh mục hoặc hồ sơ bị tắt quyền tải sẽ tự xóa khỏi iPhone.
   Vị trí đang xem và thời gian xem lúc offline được gửi lên máy chủ.
5. Giới hạn thời gian xem vẫn áp dụng khi offline, theo con số máy chủ gửi lần cuối.

## Màn xem video

Trình phát nằm cố định ở trên, phần dưới (tiêu đề, mô tả, cùng danh mục hoặc playlist, rồi **Video khác**)
cuộn riêng nên video vẫn chạy khi cuộn, giống app YouTube. Cuộn tới cuối thì tải thêm video. Chạm video
khác để chuyển ngay. Màn xem video đã tải cũng vậy, phía dưới là **Video đã tải khác**.

## Cài lần đầu

1. Trên iPhone, mở Safari và tải file:
   `https://github.com/phuckhang2020/YVM/releases/download/ios-latest/YVM.ipa`
2. Bấm biểu tượng tải xuống → mở file → **Chia sẻ** → chọn **eSign** (hoặc trong eSign: Tải xuống → dán link trên).
3. Trong eSign: chọn YVM → **Ký** bằng chứng chỉ của bạn → **Cài đặt**.
4. Mở app YVM, nhập một hoặc cả hai địa chỉ máy chủ:
   - **Máy chủ ở nhà**: `http://<IP của PC>:8080`
   - **Máy chủ Tailscale**: `https://<tên máy>.<mạng>.ts.net`
   - **Máy chủ ưu tiên**: app thử máy chủ này trước (chờ tối đa 3 giây), không được thì chuyển sang máy chủ còn lại.
     Cả hai đều không trả lời thì app báo "Không thể truy cập máy chủ".
   App chọn lại máy chủ mỗi lần mở app, mỗi lần quay lại app và khi gặp lỗi mạng.
   Lần đầu iOS hỏi quyền "Mạng cục bộ": chọn **Cho phép**.

Ngôn ngữ của app (Tiếng Việt hoặc English) đi theo **Quản trị → Cài đặt → Ngôn ngữ**, giống trang web.

## Cập nhật app

Mỗi khi code trong `ios/` trên nhánh `main` thay đổi, GitHub Actions tự build và thay file ở link trên.
Tải lại, ký lại bằng eSign và cài đè: hồ sơ đang đăng nhập và địa chỉ máy chủ vẫn giữ nguyên
(địa chỉ duy nhất của bản cũ được chuyển sang ô "ở nhà" hoặc "Tailscale" tùy theo địa chỉ).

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
| Video dừng và hiện "Hết giờ xem rồi" | Hồ sơ đã dùng hết số phút hôm nay: Quản trị → Hồ sơ → +15 phút hoặc +30 phút |
| Nút "Tải về máy" không hiện | Quản trị → Hồ sơ → Sửa → bật "Cho tải video về iPhone" |
| "Không thể truy cập máy chủ" | Cả hai máy chủ đều không trả lời: bấm Thử lại, hoặc Cài đặt máy chủ để sửa địa chỉ |
| Muốn đổi máy chủ | Màn chọn hồ sơ → nút `…` → Cài đặt máy chủ (hoặc ảnh đại diện → Cài đặt máy chủ) |
| Biết đang dùng máy chủ nào | Bấm ảnh đại diện: dòng "Đang dùng: Ở nhà / Tailscale" |

## Phiên bản và báo lỗi

- Mỗi bản build có số riêng, hiện ở cuối màn chọn hồ sơ: "Phiên bản 1.2.1 (số build)". Số build là
  số lần chạy GitHub Actions, ghi trong mô tả của release `ios-latest`. Nếu số trong app nhỏ hơn số trên release
  thì iPhone vẫn đang chạy bản cũ: xóa app, tải lại IPA, ký và cài lại.
- Máy chủ ghi phiên bản app của từng thiết bị vào `C:\YVM\data\logs\api.log` (dòng `Client ios ...`).
- Khi app văng: Cài đặt → Quyền riêng tư & Bảo mật → Phân tích & Cải tiến → Dữ liệu phân tích → mở mục
  bắt đầu bằng `YVM-` → nút Chia sẻ → gửi nội dung cho người sửa lỗi.
- CI chạy app trên trình giả lập iPhone SE (iOS mới nhất: cài máy chủ, PIN, đổi hồ sơ, xem đến khi hết giờ;
  iOS 16.4: mở app và vào trang chủ). iOS 15 không còn trình giả lập trên CI.
