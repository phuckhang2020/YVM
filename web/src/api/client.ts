/**
 * Typed API access, generated from docs/openapi.json (npm run gen:api).
 *
 * Tokens:
 * - profile token: localStorage, so each family member stays signed in on their device.
 * - admin token:   sessionStorage only, so closing the tab signs the admin out.
 */
import createClient, { type Middleware } from "openapi-fetch";
import type { components, paths } from "./schema";

export type Schemas = components["schemas"];
export type VideoCard = Schemas["VideoCard"];
export type VideoDetail = Schemas["VideoDetail"];
export type VideoPage = Schemas["VideoPage"];
export type Category = Schemas["CategoryWithCount"];
export type Me = Schemas["MeOut"];
export type ProfilePublic = Schemas["ProfilePublic"];
export type SystemInfo = Schemas["SystemOut"];
export type Job = Schemas["JobOut"];
export type AdminVideo = Schemas["AdminVideo"];
export type AdminProfile = Schemas["AdminProfile"];
export type Preview = Schemas["PreviewOut"];
export type PreviewItem = Schemas["PreviewItemOut"];
export type AppSettings = Schemas["SettingsOut"];

const PROFILE_TOKEN = "yvm.profileToken";
const ADMIN_TOKEN = "yvm.adminToken";

function read(storage: Storage, key: string): string | null {
  try {
    return storage.getItem(key);
  } catch {
    return null;
  }
}

function write(storage: Storage, key: string, value: string | null) {
  try {
    if (value === null) storage.removeItem(key);
    else storage.setItem(key, value);
  } catch {
    /* private mode: keep working without persistence */
  }
}

export const tokens = {
  profile: () => read(localStorage, PROFILE_TOKEN),
  setProfile: (t: string | null) => write(localStorage, PROFILE_TOKEN, t),
  admin: () => read(sessionStorage, ADMIN_TOKEN),
  setAdmin: (t: string | null) => write(sessionStorage, ADMIN_TOKEN, t),
};

export const AUTH_EXPIRED_EVENT = "yvm:auth-expired";

function authMiddleware(kind: "profile" | "admin"): Middleware {
  return {
    onRequest({ request }) {
      const token = kind === "profile" ? tokens.profile() : tokens.admin();
      if (token) request.headers.set("Authorization", `Bearer ${token}`);
      return request;
    },
    onResponse({ response }) {
      if (response.status === 401) {
        if (kind === "profile") tokens.setProfile(null);
        else tokens.setAdmin(null);
        window.dispatchEvent(new CustomEvent(AUTH_EXPIRED_EVENT, { detail: kind }));
      }
      return response;
    },
  };
}

/** No token: profile list, logins, health. */
export const publicApi = createClient<paths>({ baseUrl: "" });

/** Signed in as a family member. */
export const api = createClient<paths>({ baseUrl: "" });
api.use(authMiddleware("profile"));

/** Signed in as admin. */
export const adminApi = createClient<paths>({ baseUrl: "" });
adminApi.use(authMiddleware("admin"));

// ------------------------------------------------------------------ errors

const MESSAGES: Record<string, string> = {
  invalid_pin: "Mã PIN chưa đúng.",
  invalid_password: "Mật khẩu chưa đúng.",
  too_many_attempts: "Nhập sai quá nhiều lần. Đợi 5 phút rồi thử lại.",
  admin_password_not_set: "Chưa đặt mật khẩu quản trị trên máy chủ.",
  profile_not_found: "Hồ sơ không còn tồn tại.",
  video_not_found: "Không tìm thấy video này.",
  not_authenticated: "Cần đăng nhập lại.",
  invalid_token: "Phiên đăng nhập đã hết hạn.",
  token_revoked: "Phiên đăng nhập đã hết hạn.",
  internal_error: "Máy chủ gặp lỗi. Thử lại sau.",
  preview_failed: "Không đọc được video từ link này.",
  invalid_items: "Có link không phải video YouTube.",
  unknown_categories: "Danh mục không còn tồn tại, tải lại trang.",
  slug_already_exists: "Đã có danh mục trùng tên.",
  only_failed_jobs_can_retry: "Chỉ thử lại được video tải lỗi.",
  job_is_running: "Video đang tải, chưa xóa được.",
  job_not_found: "Không tìm thấy mục tải này.",
  category_not_found: "Danh mục không còn tồn tại.",
};

export class ApiError extends Error {
  constructor(
    public status: number,
    public code: string,
    message: string,
  ) {
    super(message);
  }
}

export function errorMessage(err: unknown): string {
  if (err instanceof ApiError) return err.message;
  if (err instanceof TypeError) return "Không kết nối được máy chủ. Kiểm tra PC đang bật và cùng mạng.";
  return "Có lỗi xảy ra. Thử lại sau.";
}

/** Turn an openapi-fetch result into data or a friendly ApiError. */
export function unwrap<T>(result: { data?: T; error?: unknown; response: Response }): T {
  if (result.data !== undefined && result.response.ok) return result.data;
  const detail = (result.error as { detail?: unknown } | undefined)?.detail;
  let code = "unknown";
  let message: string | undefined;
  if (typeof detail === "string") code = detail;
  else if (detail && typeof detail === "object" && "code" in detail) {
    code = String((detail as { code: unknown }).code);
    const m = (detail as { message?: unknown }).message;
    if (typeof m === "string") message = m;
  }
  let text = MESSAGES[code] ?? message ?? `Lỗi ${result.response.status}`;
  if (code === "preview_failed" && message) text = `${text} (${message})`;
  if (result.response.status === 422 && code === "unknown") text = "Dữ liệu nhập chưa hợp lệ.";
  throw new ApiError(result.response.status, code, text);
}
