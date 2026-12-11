# Chạy thử 1 đến 2 tuần (Phase 7)

Mục tiêu: cả nhà dùng YVM thật, tìm lỗi trước khi làm app iOS. Trong thời gian này **chỉ sửa lỗi, không thêm tính năng**.
Ý tưởng mới ghi vào mục "Để sau" của kế hoạch.

## Ghi lỗi

GitHub → repo YVM → Issues → New issue → **Báo lỗi**. Mỗi lỗi một issue, có ảnh chụp càng tốt.

## Danh sách nên thử

Ở nhà (Wi-Fi):

- [ ] Thêm YVM vào Màn hình chính trên iPhone (Safari → Chia sẻ → Thêm vào MH chính) và mở từ icon
- [ ] Mỗi thành viên đăng nhập hồ sơ của mình; hồ sơ có PIN nhập đúng, nhập sai
- [ ] Con chỉ thấy đúng danh mục được gán; tìm kiếm không ra video ngoài danh mục
- [ ] Xem một video, thoát giữa chừng, mở lại: xem tiếp đúng chỗ
- [ ] Bật, tắt "Tự phát kế tiếp"; hết danh mục thì dừng
- [ ] Xoay ngang, toàn màn hình, AirPlay (nếu có TV)
- [ ] Bố mẹ thêm video từ link YouTube trên điện thoại, cả link playlist
- [ ] Ẩn một video: biến mất với mọi hồ sơ; hiện lại
- [ ] Tắt PC, bật lại, đăng nhập Windows: YVM tự chạy

Ngoài nhà (4G, qua Tailscale):

- [ ] Mở YVM bằng địa chỉ `https://...ts.net`, xem video, tua
- [ ] Thêm video từ ngoài nhà

## Kết thúc chạy thử

Khi một tuần liền không có lỗi nghiêm trọng:

1. Đóng các issue đã sửa.
2. Gắn tag `api-v1` trên GitHub cho commit hiện tại của `main` (Releases → Draft a new release → tag `api-v1`).
3. Bắt đầu Phase 8 (app iOS). Từ đây `docs/api-v1.json` là mốc: test `test_api_v1_compat.py` chặn mọi thay đổi làm hỏng app đã cài.
