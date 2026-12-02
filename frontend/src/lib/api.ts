/**
 * API client for CloakBrowser Manager backend.
 */

export type HostOS = "windows" | "macos" | "linux";
export type RuntimeMode = "native" | "docker";
export type ViewerMode = "native-window" | "vnc";

export interface ProfileFile {
  id: string;
  profile_id: string;
  name: string;
  size: number;
  kind: string;
  state: string;
  content_type: string | null;
  created_at: string;
  /** Where the browser process sees the file, for CDP calls that take a path. */
  container_path: string;
}

export interface Profile {
  id: string;
  name: string;
  fingerprint_seed: number;
  proxy: string | null;
  timezone: string | null;
  locale: string | null;
  screen_width: number;
  screen_height: number;
  gpu_family: "auto" | "nvidia" | "intel";
  humanize: boolean;
  human_preset: string;
  geoip: boolean;
  clipboard_sync: boolean;
  auto_launch: boolean;
  color_scheme: string | null;
  launch_args: string[];
  extension_paths: string[];
  allow_3p_cookies: boolean;
  search_engine: "google" | "bing" | "duckduckgo" | "none";
  capture_preview: boolean;
  restore_session: boolean;
  transparent_proxy: boolean;
  portable_cookies: boolean;
  notes: string | null;
  user_data_dir: string;
  created_at: string;
  updated_at: string;
  sort_order: number;
  archived_at: string | null;
  tags: { tag: string; color: string | null }[];
  status: "running" | "stopped";
  runtime_mode: RuntimeMode;
  viewer_mode: ViewerMode;
  vnc_ws_port: number | null;
  cdp_url: string | null;
  // Set when the last launch closed on a license denial (out of seats / bad
  // key). Cleared on the next launch. Shown under the Launch button.
  last_error: LaunchDenial | null;
  trava?: { mac: string; desde: string } | null;
  novo?: boolean;
  criado_em_mac?: string | null;
  nome_repetido?: boolean;
  aguardando_envio?: boolean;
}

export interface LaunchDenial {
  message: string;
  reason: "seat_limit" | "license";
  upgrade_url?: string;
}

export interface ProfileCreateData {
  name: string;
  fingerprint_seed?: number | null;
  proxy?: string | null;
  timezone?: string | null;
  locale?: string | null;
  screen_width?: number;
  screen_height?: number;
  gpu_family?: "auto" | "nvidia" | "intel";
  humanize?: boolean;
  human_preset?: string;
  geoip?: boolean;
  clipboard_sync?: boolean;
  auto_launch?: boolean;
  color_scheme?: string | null;
  launch_args?: string[];
  extension_paths?: string[];
  allow_3p_cookies?: boolean;
  search_engine?: "google" | "bing" | "duckduckgo" | "none";
  capture_preview?: boolean;
  restore_session?: boolean;
  transparent_proxy?: boolean;
  portable_cookies?: boolean;
  notes?: string | null;
  tags?: { tag: string; color: string | null }[];
  extension_copy_from?: string | null;
  extension_folders?: string[];
}

export interface ExtensionItem {
  entry: string;
  ext_id: string | null;
  name: string;
  version: string;
  missing: boolean;
  managed: boolean;
  also_in: string[];
  newer_elsewhere: string | null;
}

export interface ExtensionAdded {
  entry: string;
  ext_id: string | null;
  name: string;
  version: string;
  key_created: boolean;
}

export interface ResultadoNoPerfil {
  profile_id: string;
  result: string;
  mensagem: string;
  mac: string | null;
  extensao: ExtensionAdded | null;
}

export interface LaunchResult {
  profile_id: string;
  status: string;
  runtime_mode: RuntimeMode;
  viewer_mode: ViewerMode;
  vnc_ws_port: number | null;
  display: string | null;
  cdp_url: string | null;
}

export interface ProxyTestResult {
  ok: boolean;
  ip?: string | null;
  country?: string | null;
  city?: string | null;
  timezone?: string | null;
  latency_ms?: number | null;
  error?: string | null;
}

export interface SystemStatus {
  running_count: number;
  binary_version: string;
  license_tier: string; // "pro" | "free" | "none"
  profiles_total: number;
  host_os: HostOS;
  runtime_mode: RuntimeMode;
  viewer_mode: ViewerMode;
  windows_fonts_present: number | null;
  windows_fonts_required: number | null;
  windows_fonts_complete: boolean | null;
}

export interface RuntimeConfig {
  sidebar_width: string;
}

export interface ManagerSettings {
  license_key_set: boolean;
  license_key_masked: string | null;
  mac_name: string;
  mac_name_default: string;
  data_dir: string;
}

export interface DataFolder {
  path: string;
  standard_path: string;
  blocked: boolean;
  reason: string | null;
  message: string | null;
  pinned_by_env: boolean;
  next_path: string | null;
  moving: boolean;
}

export interface DataFolderMove {
  from_path: string;
  to_path: string;
  files: number;
  needs_restart: boolean;
  message: string;
}

export interface SettingsUpdate {
  license_key?: string | null; // omit = unchanged; "" = clear
  mac_name?: string | null;
}

export class ApiError extends Error {
  constructor(
    public status: number,
    message: string,
    // Set when the backend returns a structured detail (e.g. a launch blocked
    // by a license/seat problem): "seat_limit" | "license", plus an upgrade URL.
    public reason?: string,
    public upgradeUrl?: string,
    public archivedProfile?: { id: string; name: string } | null,
  ) {
    super(message);
  }
}

// Global 401 callback — set by App to trigger login page on auth failure
let _onUnauthorized: (() => void) | null = null;
export function setOnUnauthorized(cb: (() => void) | null) {
  _onUnauthorized = cb;
}

export async function request<T>(
  path: string,
  options?: RequestInit,
): Promise<T> {
  const res = await fetch(path, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  if (!res.ok) {
    if (res.status === 401 && _onUnauthorized) {
      _onUnauthorized();
      throw new ApiError(401, "Unauthorized");
    }
    const body = await res.json().catch(() => ({ detail: res.statusText }));
    const detail = body.detail;
    // FastAPI detail is usually a string, but license/seat denials return an
    // object {message, reason, upgrade_url} so the UI can show a CTA.
    if (detail && typeof detail === "object") {
      throw new ApiError(
        res.status,
        detail.message || res.statusText,
        detail.reason,
        detail.upgrade_url,
        detail.archived_profile,
      );
    }
    throw new ApiError(res.status, detail || res.statusText);
  }
  return res.json();
}

export const api = {
  authStatus: () =>
    request<{ auth_required: boolean; authenticated: boolean }>("/api/auth/status"),

  login: (token: string) =>
    request<{ ok: boolean }>("/api/auth/login", {
      method: "POST",
      body: JSON.stringify({ token }),
    }),

  logout: () =>
    request<{ ok: boolean }>("/api/auth/logout", { method: "POST" }),

  listProfiles: () => request<Profile[]>("/api/profiles"),

  reorderProfiles: (ids: string[]) =>
    request<{ ok: boolean }>("/api/profiles/reorder", {
      method: "POST",
      body: JSON.stringify({ ordered_ids: ids }),
    }),

  getProfile: (id: string) => request<Profile>(`/api/profiles/${id}`),

  createProfile: (data: ProfileCreateData) =>
    request<Profile>("/api/profiles", {
      method: "POST",
      body: JSON.stringify(data),
    }),

  testProxy: (proxy: string) =>
    request<ProxyTestResult>("/api/profiles/test-proxy", {
      method: "POST",
      body: JSON.stringify({ proxy }),
    }),

  updateProfile: (id: string, data: Partial<ProfileCreateData>) =>
    request<Profile>(`/api/profiles/${id}`, {
      method: "PUT",
      body: JSON.stringify(data),
    }),

  archiveProfile: (id: string) =>
    request<Profile>(`/api/profiles/${id}/archive`, { method: "POST" }),

  unarchiveProfile: (id: string) =>
    request<Profile>(`/api/profiles/${id}/unarchive`, { method: "POST" }),

  resetProfile: (id: string) =>
    request<Profile>(`/api/profiles/${id}/reset`, { method: "POST" }),

  duplicateProfile: (id: string, includeBrowserState = false) =>
    request<Profile>(`/api/profiles/${id}/duplicate`, {
      method: "POST",
      body: JSON.stringify({ include_browser_state: includeBrowserState }),
    }),

  pickExtensionFolder: () =>
    request<{ path: string | null }>("/api/extensions/pick-folder", { method: "POST" }),

  listExtensions: (id: string) => request<ExtensionItem[]>(`/api/profiles/${id}/extensions`),

  addExtension: (id: string, folder: string) =>
    request<ExtensionAdded>(`/api/profiles/${id}/extensions`, {
      method: "POST",
      body: JSON.stringify({ folder }),
    }),

  updateExtension: (id: string, entry: string, folder: string) =>
    request<ExtensionAdded>(`/api/profiles/${id}/extensions/update`, {
      method: "POST",
      body: JSON.stringify({ entry, folder }),
    }),

  removeExtension: (id: string, entry: string) =>
    request<{ ok: boolean }>(`/api/profiles/${id}/extensions/remove`, {
      method: "POST",
      body: JSON.stringify({ entry }),
    }),

  addExtensionToProfiles: (folder: string, profileIds: string[]) =>
    request<ResultadoNoPerfil[]>("/api/extensions/add", {
      method: "POST",
      body: JSON.stringify({ folder, profile_ids: profileIds }),
    }),

  updateExtensionInProfiles: (entry: string, folder: string, profileIds: string[]) =>
    request<ResultadoNoPerfil[]>("/api/extensions/update", {
      method: "POST",
      body: JSON.stringify({ entry, folder, profile_ids: profileIds }),
    }),

  copyExtension: (id: string, entry: string, profileIds: string[]) =>
    request<ResultadoNoPerfil[]>(`/api/profiles/${id}/extensions/copy`, {
      method: "POST",
      body: JSON.stringify({ entry, profile_ids: profileIds }),
    }),

  listProfileFiles: (id: string) =>
    request<ProfileFile[]>(`/api/profiles/${id}/files`),

  uploadProfileFile: async (id: string, file: File): Promise<ProfileFile> => {
    // The file is the body itself, streamed as-is. Its name travels in a header, URL-encoded,
    // because header values cannot carry arbitrary Unicode.
    const res = await fetch(`/api/profiles/${id}/files`, {
      method: "POST",
      body: file,
      headers: {
        "X-File-Name": encodeURIComponent(file.name),
        "Content-Type": file.type || "application/octet-stream",
      },
    });
    if (!res.ok) {
      if (res.status === 401 && _onUnauthorized) {
        _onUnauthorized();
        throw new ApiError(401, "Unauthorized");
      }
      const body = await res.json().catch(() => ({ detail: res.statusText }));
      const detail = typeof body.detail === "string" ? body.detail : res.statusText;
      throw new ApiError(res.status, detail);
    }
    return res.json();
  },

  deleteProfileFile: (id: string, fileId: string) =>
    request<{ ok: boolean }>(`/api/profiles/${id}/files/${fileId}`, { method: "DELETE" }),

  profileFileUrl: (id: string, fileId: string) => `/api/profiles/${id}/files/${fileId}`,

  launchProfile: (id: string) =>
    request<LaunchResult>(`/api/profiles/${id}/launch`, { method: "POST" }),

  stopProfile: (id: string) =>
    request<{ ok: boolean }>(`/api/profiles/${id}/stop`, { method: "POST" }),

  getStatus: () => request<SystemStatus>("/api/status"),

  getConfig: () => request<RuntimeConfig>("/api/config"),

  openExternal: (url: string) =>
    request<{ ok: boolean }>("/api/open-external", {
      method: "POST",
      body: JSON.stringify({ url }),
    }),

  shutdown: () =>
    request<{ ok: boolean; message?: string; enviando?: number }>("/api/shutdown", { method: "POST" }),

  getSettings: () => request<ManagerSettings>("/api/settings"),

  getDataFolder: () => request<DataFolder>("/api/data-folder"),

  moveDataFolder: (destination?: string) =>
    request<DataFolderMove>("/api/data-folder/move", {
      method: "POST",
      body: JSON.stringify(destination ? { destination } : {}),
    }),

  updateSettings: (data: SettingsUpdate) =>
    request<SystemStatus>("/api/settings", {
      method: "PUT",
      body: JSON.stringify(data),
    }),

  setClipboard: (id: string, text: string) =>
    request<{ ok: boolean }>(`/api/profiles/${id}/clipboard`, {
      method: "POST",
      body: JSON.stringify({ text }),
    }),

  getClipboard: (id: string) =>
    request<{ text: string }>(`/api/profiles/${id}/clipboard`),
};
