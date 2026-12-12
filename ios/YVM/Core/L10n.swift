import Foundation

/// Vietnamese / English strings. The language is a server setting (Admin > Settings),
/// read from GET /api/v1/config and cached so the app starts in the right language offline.
/// Every key used with L("...") must exist in both tables: scripts/check_ios_l10n.py checks this in CI.
enum L10n {
    static let supported = ["vi", "en"]
    private static let storageKey = "yvm.lang"

    static var lang: String = {
        let saved = UserDefaults.standard.string(forKey: storageKey) ?? "vi"
        return supported.contains(saved) ? saved : "vi"
    }() {
        didSet { UserDefaults.standard.set(lang, forKey: storageKey) }
    }

    static func has(_ key: String) -> Bool { vi[key] != nil }

    static func text(_ key: String, _ vars: [String: Any] = [:]) -> String {
        var text = (lang == "en" ? en[key] : vi[key]) ?? vi[key] ?? key
        for (name, value) in vars { text = text.replacingOccurrences(of: "{\(name)}", with: "\(value)") }
        return text
    }

    static let vi: [String: String] = [
        "common.ok": "OK",
        "common.retry": "Thử lại",
        "common.cancel": "Hủy",
        "common.close": "Đóng",
        "common.admin": "Quản trị",
        "common.seeAll": "Xem tất cả",
        "common.seeMore": "Xem thêm",
        "common.collapse": "Thu gọn",
        "alert.title": "Thông báo",

        "err.badServerURL": "Địa chỉ máy chủ chưa đúng. Ví dụ: http://192.168.1.23:8080",
        "err.unauthorized": "Phiên đăng nhập đã hết hạn. Chọn lại hồ sơ.",
        "err.unreachable": "Không thể truy cập máy chủ",
        "err.status": "Máy chủ báo lỗi {status}.",
        "err.offline": "Điện thoại chưa có mạng.",
        "err.network": "Không kết nối được máy chủ. Kiểm tra PC đang bật, cùng Wi-Fi, hoặc đã bật Tailscale.",
        "err.decoding": "Máy chủ trả dữ liệu không đúng. Có thể app hoặc máy chủ cần cập nhật.",
        "err.invalid_pin": "Mã PIN chưa đúng.",
        "err.too_many_attempts": "Nhập sai quá nhiều lần. Đợi 5 phút rồi thử lại.",
        "err.profile_not_found": "Hồ sơ không còn tồn tại.",
        "err.video_not_found": "Không tìm thấy video này.",
        "err.internal_error": "Máy chủ gặp lỗi. Thử lại sau.",

        "server.intro": "Nhập địa chỉ máy chủ YVM. Nhập cả hai thì app tự chọn máy chủ dùng được.",
        "server.home": "Máy chủ ở nhà",
        "server.homeHint": "Dùng trong Wi-Fi nhà, ví dụ http://192.168.1.23:8080",
        "server.remote": "Máy chủ Tailscale",
        "server.remoteHint": "Dùng khi ra ngoài (bật Tailscale), ví dụ https://<tên máy>.<mạng>.ts.net",
        "server.preferred": "Máy chủ ưu tiên",
        "server.preferredHint": "App thử máy chủ ưu tiên trước, không được thì chuyển sang máy chủ còn lại.",
        "server.preferHome": "Ở nhà",
        "server.preferRemote": "Tailscale",
        "server.save": "Lưu và kết nối",
        "server.needOne": "Nhập ít nhất một địa chỉ máy chủ.",
        "server.ok": "Kết nối được",
        "server.fail": "Không kết nối được",
        "server.settings": "Cài đặt máy chủ",
        "server.using": "Đang dùng: {name}",
        "server.connecting": "Đang kết nối máy chủ...",
        "unreachable.message": "Đã thử {servers} nhưng không có máy chủ nào trả lời. Kiểm tra PC đang bật, điện thoại đang dùng Wi-Fi nhà hoặc đã bật Tailscale.",

        "picker.title": "Ai đang xem?",
        "picker.empty": "Chưa có hồ sơ nào. Bấm \"Quản trị\" để tạo hồ sơ cho từng thành viên.",

        "tab.home": "Trang chủ",
        "tab.search": "Tìm kiếm",
        "tab.history": "Đã xem",
        "menu.switchProfile": "Đổi hồ sơ",
        "menu.profile": "Hồ sơ {name}",

        "home.continue": "Xem tiếp",
        "home.empty": "Chưa có video nào",
        "home.emptyHint": "Bố mẹ có thể thêm video và gán danh mục cho hồ sơ này trong trang Quản trị.",

        "pin.title": "Mã PIN của {name}",
        "pin.entered": "Đã nhập {n} số",

        "list.categoryEmpty": "Danh mục này chưa có video",
        "search.prompt": "Tìm video",
        "search.hint": "Gõ tên video hoặc tên kênh, có dấu hay không dấu đều được.",
        "search.results": "{n} video cho “{q}”",
        "search.empty": "Không tìm thấy video nào",
        "history.empty": "Chưa xem video nào",

        "watch.sameCategory": "Cùng danh mục: {name}",
        "watch.autoplay": "Tự phát kế tiếp",
        "watch.nextIn": "Video tiếp theo sau {n} giây",
        "watch.playNow": "Phát ngay",
        "watch.upNext": "TIẾP THEO",
        "watch.endOfList": "Đã xem hết danh sách này.",
        "watch.replay": "Xem lại",
        "watch.moreVideos": "Video khác",
        "adminLogin.hint": "Nhập mật khẩu quản trị để mở trang quản trị ngay trong app.",
        "adminLogin.password": "Mật khẩu quản trị",
        "adminLogin.open": "Mở quản trị",
        "err.screen_time_up": "Hôm nay đã hết giờ xem.",
        "err.outside_allowed_hours": "Bây giờ không phải giờ được xem video.",
        "err.offline_not_allowed": "Hồ sơ này chưa được phép tải video về máy.",
        "err.playlist_not_found": "Không tìm thấy playlist này.",
        "err.invalid_password": "Mật khẩu chưa đúng.",
        "st.left": "Còn {min} phút hôm nay",
        "st.timeUpTitle": "Hết giờ xem rồi",
        "st.timeUpBody": "Hôm nay đã xem đủ thời gian cho phép. Hẹn gặp lại ngày mai nhé!",
        "st.outsideTitle": "Chưa đến giờ xem",
        "st.outsideBody": "Được xem video từ {start} đến {end}.",
        "st.askParent": "Muốn xem thêm thì nhờ bố mẹ cộng giờ trong trang Quản trị.",
        "watch.inPlaylist": "Playlist: {name}",
        "list.playlistEmpty": "Playlist này chưa có video",
        "tab.downloads": "Đã tải",
        "off.save": "Tải về máy",
        "off.saving": "Đang tải {pct}%",
        "off.saved": "Đã tải về",
        "off.deleteTitle": "Xóa video đã tải khỏi iPhone?",
        "off.delete": "Xóa khỏi máy",
        "off.inProgress": "Đang tải",
        "off.total": "{n} video · {size}",
        "off.empty": "Chưa có video nào được tải về",
        "off.emptyHint": "Mở một video và bấm “Tải về máy” để xem khi không có mạng.",
        "off.playingSaved": "Đang phát bản đã tải về máy",
        "off.banner": "Không có kết nối, đang xem video đã tải",
        "off.reconnected": "Đã kết nối lại máy chủ",
        "off.backOnline": "Vào ứng dụng",
        "off.watchSaved": "Xem video đã tải",
        "off.otherSaved": "Video đã tải khác",
        "app.version": "Phiên bản {v}",
    ]

    static let en: [String: String] = [
        "common.ok": "OK",
        "common.retry": "Try again",
        "common.cancel": "Cancel",
        "common.close": "Close",
        "common.admin": "Admin",
        "common.seeAll": "See all",
        "common.seeMore": "Show more",
        "common.collapse": "Show less",
        "alert.title": "Notice",

        "err.badServerURL": "The server address isn't valid. Example: http://192.168.1.23:8080",
        "err.unauthorized": "Your session has expired. Pick your profile again.",
        "err.unreachable": "Can't reach the server",
        "err.status": "The server returned error {status}.",
        "err.offline": "The phone has no internet connection.",
        "err.network": "Can't connect to the server. Check the PC is on, you're on the same Wi-Fi, or Tailscale is on.",
        "err.decoding": "The server sent unexpected data. The app or the server may need an update.",
        "err.invalid_pin": "Wrong PIN.",
        "err.too_many_attempts": "Too many wrong tries. Wait 5 minutes and try again.",
        "err.profile_not_found": "This profile no longer exists.",
        "err.video_not_found": "Video not found.",
        "err.internal_error": "The server hit an error. Try again later.",

        "server.intro": "Enter the address of your YVM server. Enter both and the app picks the one that works.",
        "server.home": "Home server",
        "server.homeHint": "Used on your home Wi-Fi, e.g. http://192.168.1.23:8080",
        "server.remote": "Tailscale server",
        "server.remoteHint": "Used away from home (Tailscale on), e.g. https://<machine>.<tailnet>.ts.net",
        "server.preferred": "Preferred server",
        "server.preferredHint": "The app tries the preferred server first and falls back to the other one.",
        "server.preferHome": "Home",
        "server.preferRemote": "Tailscale",
        "server.save": "Save and connect",
        "server.needOne": "Enter at least one server address.",
        "server.ok": "Reachable",
        "server.fail": "Not reachable",
        "server.settings": "Server settings",
        "server.using": "Using: {name}",
        "server.connecting": "Connecting to the server...",
        "unreachable.message": "Tried {servers} but no server answered. Check the PC is on and the phone is on your home Wi-Fi or Tailscale is on.",

        "picker.title": "Who's watching?",
        "picker.empty": "No profiles yet. Tap \"Admin\" to create one for each family member.",

        "tab.home": "Home",
        "tab.search": "Search",
        "tab.history": "Watched",
        "menu.switchProfile": "Switch profile",
        "menu.profile": "Profile {name}",

        "home.continue": "Continue watching",
        "home.empty": "No videos yet",
        "home.emptyHint": "Parents can add videos and assign categories to this profile in Admin.",

        "pin.title": "{name}'s PIN",
        "pin.entered": "{n} digits entered",

        "list.categoryEmpty": "No videos in this category yet",
        "search.prompt": "Search videos",
        "search.hint": "Type a video or channel name, with or without Vietnamese accents.",
        "search.results": "{n} videos for “{q}”",
        "search.empty": "No videos found",
        "history.empty": "Nothing watched yet",

        "watch.sameCategory": "More in {name}",
        "watch.autoplay": "Autoplay next",
        "watch.nextIn": "Next video in {n} s",
        "watch.playNow": "Play now",
        "watch.upNext": "UP NEXT",
        "watch.endOfList": "You've reached the end of this list.",
        "watch.replay": "Replay",
        "watch.moreVideos": "More videos",
        "adminLogin.hint": "Enter the admin password to open the admin pages in the app.",
        "adminLogin.password": "Admin password",
        "adminLogin.open": "Open admin",
        "err.screen_time_up": "Watch time for today is used up.",
        "err.outside_allowed_hours": "It's not video time right now.",
        "err.offline_not_allowed": "This profile may not save videos to the phone.",
        "err.playlist_not_found": "Playlist not found.",
        "err.invalid_password": "Wrong password.",
        "st.left": "{min} min left today",
        "st.timeUpTitle": "Time's up for today",
        "st.timeUpBody": "You've watched all your time for today. See you tomorrow!",
        "st.outsideTitle": "Not video time yet",
        "st.outsideBody": "Videos are allowed from {start} to {end}.",
        "st.askParent": "Ask a parent to add time in Admin.",
        "watch.inPlaylist": "Playlist: {name}",
        "list.playlistEmpty": "This playlist has no videos yet",
        "tab.downloads": "Saved",
        "off.save": "Save to phone",
        "off.saving": "Saving {pct}%",
        "off.saved": "Saved",
        "off.deleteTitle": "Remove this saved video from the iPhone?",
        "off.delete": "Remove from phone",
        "off.inProgress": "Saving",
        "off.total": "{n} videos · {size}",
        "off.empty": "No saved videos yet",
        "off.emptyHint": "Open a video and tap “Save to phone” to watch it without a connection.",
        "off.playingSaved": "Playing the copy saved on this phone",
        "off.banner": "No connection: showing saved videos",
        "off.reconnected": "Connected to the server again",
        "off.backOnline": "Back to the app",
        "off.watchSaved": "Watch saved videos",
        "off.otherSaved": "Other saved videos",
        "app.version": "Version {v}",
    ]
}

/// Shorthand used by the views.
func L(_ key: String, _ vars: [String: Any] = [:]) -> String { L10n.text(key, vars) }
