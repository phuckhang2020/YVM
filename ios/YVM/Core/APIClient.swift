import Foundation

enum APIError: LocalizedError {
    case badServerURL
    case unauthorized
    case server(status: Int, code: String)
    case network(Error)
    case decoding(Error)

    var errorDescription: String? {
        switch self {
        case .badServerURL:
            return "Địa chỉ máy chủ chưa đúng. Ví dụ: http://192.168.1.23:8080"
        case .unauthorized:
            return "Phiên đăng nhập đã hết hạn. Chọn lại hồ sơ."
        case let .server(status, code):
            return Self.messages[code] ?? "Máy chủ báo lỗi \(status)."
        case let .network(error):
            if (error as? URLError)?.code == .notConnectedToInternet {
                return "Điện thoại chưa có mạng."
            }
            return "Không kết nối được máy chủ. Kiểm tra PC đang bật, cùng Wi-Fi, hoặc đã bật Tailscale."
        case .decoding:
            return "Máy chủ trả dữ liệu không đúng. Có thể app hoặc máy chủ cần cập nhật."
        }
    }

    private static let messages: [String: String] = [
        "invalid_pin": "Mã PIN chưa đúng.",
        "too_many_attempts": "Nhập sai quá nhiều lần. Đợi 5 phút rồi thử lại.",
        "profile_not_found": "Hồ sơ không còn tồn tại.",
        "video_not_found": "Không tìm thấy video này.",
        "internal_error": "Máy chủ gặp lỗi. Thử lại sau.",
    ]
}

/// Talks to the YVM server (API v1). Stateless apart from base URL and token.
struct APIClient {
    let baseURL: URL
    var token: String?

    private static let session: URLSession = {
        let config = URLSessionConfiguration.default
        config.timeoutIntervalForRequest = 20
        config.waitsForConnectivity = false
        return URLSession(configuration: config)
    }()

    private static let decoder: JSONDecoder = {
        let d = JSONDecoder()
        d.keyDecodingStrategy = .convertFromSnakeCase
        return d
    }()

    /// "http://192.168.1.23:8080/" or "admin.x.ts.net" -> normalized URL without trailing slash.
    static func normalize(_ raw: String) -> URL? {
        var text = raw.trimmingCharacters(in: .whitespacesAndNewlines)
        if text.isEmpty { return nil }
        if !text.lowercased().hasPrefix("http://") && !text.lowercased().hasPrefix("https://") {
            text = (text.hasSuffix(".ts.net") ? "https://" : "http://") + text
        }
        while text.hasSuffix("/") { text.removeLast() }
        guard let url = URL(string: text), url.host != nil else { return nil }
        return url
    }

    /// Server returns media links like "/api/v1/media/3/video?t=..." (relative).
    func absolute(_ path: String) -> URL? {
        if path.hasPrefix("http") { return URL(string: path) }
        return URL(string: baseURL.absoluteString + path)
    }

    func get<T: Decodable>(_ path: String, query: [String: String?] = [:]) async throws -> T {
        try await send("GET", path, query: query, body: Optional<[String: String]>.none)
    }

    func send<T: Decodable, B: Encodable>(
        _ method: String, _ path: String, query: [String: String?] = [:], body: B?
    ) async throws -> T {
        guard var components = URLComponents(string: baseURL.absoluteString + "/api/v1" + path) else {
            throw APIError.badServerURL
        }
        let items = query.compactMap { key, value in value.map { URLQueryItem(name: key, value: $0) } }
        if !items.isEmpty { components.queryItems = items }
        guard let url = components.url else { throw APIError.badServerURL }

        var request = URLRequest(url: url)
        request.httpMethod = method
        request.setValue("application/json", forHTTPHeaderField: "Accept")
        if let token { request.setValue("Bearer \(token)", forHTTPHeaderField: "Authorization") }
        if let body {
            request.setValue("application/json", forHTTPHeaderField: "Content-Type")
            request.httpBody = try JSONEncoder().encode(body)
        }

        let data: Data
        let response: URLResponse
        do {
            (data, response) = try await Self.session.data(for: request)
        } catch {
            throw APIError.network(error)
        }
        let status = (response as? HTTPURLResponse)?.statusCode ?? 0
        if status == 401 && token != nil && !path.hasPrefix("/auth/") { throw APIError.unauthorized }
        guard (200..<300).contains(status) else {
            throw APIError.server(status: status, code: Self.errorCode(data))
        }
        do {
            return try Self.decoder.decode(T.self, from: data)
        } catch {
            throw APIError.decoding(error)
        }
    }

    private static func errorCode(_ data: Data) -> String {
        guard let obj = try? JSONSerialization.jsonObject(with: data) as? [String: Any] else { return "unknown" }
        if let s = obj["detail"] as? String { return s }
        if let d = obj["detail"] as? [String: Any], let c = d["code"] as? String { return c }
        return "unknown"
    }
}

// Request bodies
struct PinBody: Encodable { let pin: String? }
struct PreferencesBody: Encodable { let autoplay_next: Bool }
struct ProgressBody: Encodable { let position_sec: Int; let completed: Bool }
