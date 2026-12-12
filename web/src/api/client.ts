/**
 * Typed API access, generated from docs/openapi.json (npm run gen:api).
 *
 * Tokens:
 * - profile token: localStorage, so each family member stays signed in on their device.
 * - admin token:   sessionStorage only, so closing the tab signs the admin out.
 */
import createClient, { type Middleware } from "openapi-fetch";
import { translate, type MessageKey } from "../i18n";
import type { components, paths } from "./schema";

export type Schemas = components["schemas"];
export type VideoCard = Schemas["VideoCard"];
export type VideoDetail = Schemas["VideoDetail"];
export type VideoPage = Schemas["VideoPage"];
export type Mix = Schemas["MixOut"];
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
export type PlaylistSummary = Schemas["PlaylistSummary"];
export type PlaylistDetail = Schemas["PlaylistDetail"];
export type ScreenTime = Schemas["ScreenTimeOut"];
export type AdminPlaylist = Schemas["AdminPlaylist"];
export type Channel = Schemas["ChannelOut"];
export type ChannelItem = Schemas["ChannelItemOut"];
export type YtDlpStatus = Schemas["YtDlpOut"];

/** Codes the server uses when the daily limit or allowed hours say "not now". */
export const SCREEN_TIME_CODES = ["screen_time_up", "outside_allowed_hours"];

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

function knownError(code: string): string | undefined {
  const key = `err.${code}` as MessageKey;
  const text = translate(key);
  return text === key ? undefined : text;
}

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
  if (err instanceof TypeError) return translate("err.network");
  return translate("err.generic");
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
  let text = knownError(code) ?? message ?? translate("err.status", { status: result.response.status });
  if (code === "preview_failed" && message) text = `${text} (${message})`;
  if (result.response.status === 422 && code === "unknown") text = translate("err.invalidInput");
  throw new ApiError(result.response.status, code, text);
}
