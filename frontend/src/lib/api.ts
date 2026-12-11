/**
 * API client for CloakBrowser Manager backend.
 */
import type { DraftAttachment } from "./anexosDoPerfil";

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
  default_folder?: boolean;
  /** Where the browser process sees the file, for CDP calls that take a path. */
  container_path: string;
}

export interface ProfileFolderEntry {
  name: string;
  path: string;
  directory: boolean;
  report?: boolean;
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
  creator_ip?: string | null;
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

export const categoriasContingencia = [
  ["shopify", "Shopify"], ["stripe", "Stripe"], ["facebook", "Facebook"], ["tiktok", "TikTok"], ["google", "Google"],
] as const;

export type CategoriaContingencia = typeof categoriasContingencia[number][0];

export interface ProfileCreateData {
  contingencia_categoria?: CategoriaContingencia;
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
  region?: string | null;
  city?: string | null;
  timezone?: string | null;
  locale?: string | null;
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

async function checkedResponse(
  path: string,
  options?: RequestInit,
): Promise<Response> {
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
  return res;
}

export async function request<T>(path: string, options?: RequestInit): Promise<T> {
  return (await checkedResponse(path, options)).json();
}

export const userInfoFields = [
  ["address_country", "Country", "text"],
  ["address", "Address", "text"],
  ["address_complement", "Address Line 2", "text"],
  ["city", "City", "text"],
  ["address_region", "State / Region", "text"],
  ["postal_code", "ZIP Code", "text"],
  ["first_name", "First Name", "text"],
  ["last_name", "Last Name", "text"],
  ["birth", "Birth", "date"],
  ["ssn", "SSN", "password"],
  ["company_name", "Company Name", "text"],
  ["ein", "EIN", "password"],
  ["number", "Number", "tel"],
  ["email", "Email", "email"],
] as const;

export const loginServices = [
  ["gmail", "Gmail"],
  ["outlook", "Outlook"],
  ["shopify", "Shopify"],
  ["stripe", "Stripe"],
  ["facebook", "Facebook"],
  ["instagram", "Instagram"],
  ["tiktok", "TikTok"],
] as const;

export const loginFields = [
  ["email", "E-mail", "email"],
  ["password", "Senha", "password"],
  ["recovery_email", "E-mail de recuperação", "email"],
  ["recovery_number", "Número de recuperação", "tel"],
  ["two_factor", "2FA", "password"],
] as const;

type Service = typeof loginServices[number][0];
type Login = Partial<Record<typeof loginFields[number][0], string>>;

export const shopifyApps = [
  ["online_store", "Loja online"],
  ["redirect", "Redirect"],
] as const;

export const shopifyAppFields = [
  ["domain", "Domínio", "text"],
  ["client_id", "Client ID", "text"],
  ["client_secret", "Client Secret", "password"],
] as const;

type ShopifyApps = Partial<Record<
  typeof shopifyApps[number][0],
  Partial<Record<typeof shopifyAppFields[number][0], string>> | null
>>;

export type DadosUsuario = Partial<Record<typeof userInfoFields[number][0], string>> & {
  drive_link?: string;
};

export const storeInfoFields = [
  ["language", "Idioma"],
  ["currency", "Moeda"],
  ["market", "Mercado"],
  ["timezone", "Fuso horário"],
] as const;

export const storeMarketingFields = [
  ["domain", "Domínio", "text"],
  ["email", "E-mail", "email"],
  ["facebook", "Facebook", "text"],
  ["instagram", "Instagram", "text"],
  ["whatsapp", "WhatsApp", "tel"],
  ["tiktok", "TikTok", "text"],
  ["sms", "SMS", "tel"],
  ["twitter", "Twitter", "text"],
] as const;

export type StoreProduct = {
  id: string;
  name: string;
  kind: string;
  price: string;
  quantity: number | null;
};

export const storeBrandingGroups = [
  ["Posicionamento", [
    ["alternate_names", "Nomes alternativos", "text"],
    ["subniche", "Subnicho", "text"],
    ["audience", "Público-alvo", "text"],
    ["product_categories", "Categorias de produtos", "text"],
    ["value_proposition", "Proposta de valor", "textarea"],
    ["archetype", "Arquétipo da marca", "text"],
    ["voice", "Tom de voz", "text"],
    ["approved_claims", "O que a marca pode afirmar", "textarea"],
    ["words_to_avoid", "Palavras e abordagens a evitar", "textarea"],
  ]],
  ["Textos da marca", [
    ["slogan", "Slogan principal", "text"],
    ["alternate_slogans", "Slogans alternativos", "textarea"],
    ["short_description", "Descrição curta", "textarea"],
    ["long_description", "Descrição longa", "textarea"],
    ["about", "Sobre nós", "textarea"],
  ]],
  ["Identidade visual", [
    ["heading_font", "Fonte dos títulos", "text"],
    ["body_font", "Fonte do corpo do texto", "text"],
    ["logo_brief", "Briefing do logo", "textarea"],
  ]],
  ["SEO", [
    ["seo_title", "Título SEO", "text"],
    ["seo_description", "Meta descrição", "textarea"],
  ]],
] as const;

export const storeBrandingColors = [
  ["primary_color", "Primária"],
  ["accent_color", "Destaque"],
  ["background_color", "Fundo"],
  ["text_color", "Texto"],
] as const;

type BrandingField = typeof storeBrandingGroups[number][1][number][0] | typeof storeBrandingColors[number][0];
export type CampoGeravelBranding = BrandingField | "secondary_colors";

export const camposGeraveisBranding: CampoGeravelBranding[] = [
  ...storeBrandingGroups.flatMap(([, campos]) => campos.map(([campo]) => campo)),
  ...storeBrandingColors.map(([campo]) => campo),
  "secondary_colors",
];

export type StoreBranding = Partial<Record<BrandingField, string>> & {
  logo_url?: string;
  secondary_colors?: string[];
  generated_brand?: string;
  generated_niche?: string;
};

export const imagensDeBranding = [
  ["logo", "Logo principal"],
  ["logo-horizontal", "Logo horizontal"],
  ["icone", "Ícone da marca"],
  ["logo-preto", "Logo em preto"],
  ["logo-branco", "Logo em branco"],
  ["hero-desktop", "Banner principal · desktop"],
  ["colecao", "Banner de coleção"],
  ["faixa", "Faixa neutra"],
  ["hero-mobile", "Banner principal · mobile"],
] as const;

export type ImagemBranding = typeof imagensDeBranding[number][0];
export type ModoImagem = "auto" | "manual";
export type ModosImagemBranding = Partial<Record<ImagemBranding, ModoImagem>>;
export type VersoesImagemBranding = Partial<Record<ImagemBranding, Partial<Record<ModoImagem, string>>>>;
export type IdentidadeVisual = {
  brand: string;
  niche: string;
  subniche?: string;
  categories?: string;
  audience?: string;
  logo_brief?: string;
  primary?: string;
  secondary?: string;
  accent?: string;
  background?: string;
  text?: string;
};

export function urlImagemBranding(profileId: string, imagem: ImagemBranding, modo: ModoImagem) {
  return `/api/profiles/${encodeURIComponent(profileId)}/branding-images/${imagem}/${modo}`;
}

export type StoreInfo = Partial<Record<typeof storeInfoFields[number][0], string>> & {
  use_defaults?: boolean;
  products?: string;
  use_default_products?: boolean;
  product_catalog?: StoreProduct[] | null;
  product_types?: string[];
  niche?: string;
  random_niche?: boolean | null;
  brand?: string;
  random_brand?: boolean | null;
  marketing?: string;
  use_store_marketing?: boolean;
  branding?: StoreBranding | null;
  branding_image_modes?: ModosImagemBranding;
  use_auto_branding?: boolean;
  branding_manual_fields?: CampoGeravelBranding[] | null;
  marketing_channels?: Partial<Record<typeof storeMarketingFields[number][0], string | null>> | null;
};

export type StoreGeneration = {
  enabled: boolean;
  platform: "shopify" | "web";
  category: "info" | "nutra" | "fisico";
  format: "vitrine" | "checkout";
  use_profile_info?: boolean;
  manual_info?: DadosUsuario | null;
  store_info?: StoreInfo | null;
};

export type UserInfo = DadosUsuario & {
  store_generation?: StoreGeneration | null;
  logins?: Partial<Record<Exclude<Service, "shopify">, Login | null>> & {
    shopify?: (Login & { apps?: ShopifyApps | null }) | null;
  };
};

export type GeracaoLoja = {
  etapa: "idle" | "running" | "ready" | "error";
  fase?: string;
  erro?: string;
  pacote?: boolean;
  marca?: string;
  nicho?: string;
  produtos?: { titulo: string; handle: string }[];
  shopify?: "sem_conexao" | "rascunhos" | "pronto";
  tema_url?: string;
};

export function urlGeracaoLoja(id: string, sufixo = "") {
  return `/api/profiles/${encodeURIComponent(id)}/store-generation${sufixo}`;
}

export const api = {
  statusGeracaoLoja: (id: string, signal?: AbortSignal) => request<GeracaoLoja>(urlGeracaoLoja(id), { signal, cache: "no-store" }),
  gerarLoja: (id: string) => request<GeracaoLoja>(urlGeracaoLoja(id), { method: "POST" }),
  listarImagensBranding: (id: string, signal?: AbortSignal) =>
    request<VersoesImagemBranding>(`/api/profiles/${encodeURIComponent(id)}/branding-images`, { signal, cache: "no-store" }),
  gerarImagemBranding: (id: string, imagem: ImagemBranding, dados: IdentidadeVisual) =>
    request<{ versao: string }>(urlImagemBranding(id, imagem, "auto"), {
      method: "POST", body: JSON.stringify(dados),
    }),
  enviarImagemBranding: (id: string, imagem: ImagemBranding, arquivo: File) =>
    request<{ versao: string }>(urlImagemBranding(id, imagem, "manual"), {
      method: "PUT", headers: { "Content-Type": arquivo.type || "application/octet-stream" }, body: arquivo,
    }),

  gerarBranding: (
    id: string,
    contexto: {
      brand: string; niche: string; language: string; market: string; currency: string;
      manual_fields?: Partial<Record<CampoGeravelBranding, string | string[]>>;
    },
    signal?: AbortSignal,
  ) => request<{ branding: StoreBranding }>(`/api/assistente/branding/${encodeURIComponent(id)}`, {
    method: "POST",
    signal,
    body: JSON.stringify(contexto),
  }),

  getUserInfo: (id: string) =>
    request<UserInfo>(`/api/profiles/${id}/user-info`, { cache: "no-store" }),

  saveUserInfo: (id: string, data: UserInfo) =>
    request<{ ok: boolean }>(`/api/profiles/${id}/user-info`, {
      method: "PUT",
      body: JSON.stringify(data),
    }),

  authStatus: () =>
    request<{ auth_required: boolean; authenticated: boolean }>("/api/auth/status"),

  login: (token: string) =>
    request<{ ok: boolean }>("/api/auth/login", {
      method: "POST",
      body: JSON.stringify({ token }),
    }),

  logout: () =>
    request<{ ok: boolean }>("/api/auth/logout", { method: "POST" }),

  directIp: () => request<{ ip: string | null }>("/api/profiles/ip-direto"),

  listProfiles: () => request<Profile[]>("/api/profiles"),

  reorderProfiles: (ids: string[]) =>
    request<{ ok: boolean }>("/api/profiles/reorder", {
      method: "POST",
      body: JSON.stringify({ ordered_ids: ids }),
    }),

  getProfile: (id: string) => request<Profile>(`/api/profiles/${id}`),

  sugerirNomeContingencia: (categoria: CategoriaContingencia, signal: AbortSignal) =>
    request<{ nome: string }>(`/api/profiles/contingencia/${encodeURIComponent(categoria)}/nome`, { signal, cache: "no-store" }),

  createProfile: (data: ProfileCreateData) =>
    request<Profile>("/api/profiles", {
      method: "POST",
      body: JSON.stringify(data),
    }),

  pushProxyEvomi: (localizacao: { country: string; city: string; region: string }) =>
    request<{ proxy: string }>("/api/credenciais/evomi/proxies/push", {
      method: "POST", body: JSON.stringify(localizacao),
    }),
  testProxy: (proxy: string, signal?: AbortSignal) =>
    request<ProxyTestResult>("/api/profiles/test-proxy", {
      method: "POST",
      body: JSON.stringify({ proxy }),
      signal,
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

  listProfileFiles: (id: string, includeDefaultFolders = false) =>
    request<ProfileFile[]>(`/api/profiles/${id}/files${includeDefaultFolders ? "?include_default_folders=true" : ""}`),

  pickProfileFiles: (id: string, destination?: { folderId: string; path: string }) =>
    request<{ files: ProfileFile[]; errors: string[] }>(
      `/api/profiles/${id}/files/pick${destination ? `?folder_id=${encodeURIComponent(destination.folderId)}&path=${encodeURIComponent(destination.path)}` : ""}`,
      { method: "POST" },
    ),

  pickDraftFiles: async (): Promise<{ files: DraftAttachment[]; errors: string[] }> => {
    const response = await checkedResponse("/api/profiles/attachments/pick-draft", { method: "POST" });
    const parts = await response.formData();
    const manifest = parts.get("manifest");
    if (typeof manifest !== "string") throw new Error("Não foi possível ler os anexos selecionados.");
    const { items, errors }: {
      items: { field: string; name: string; folder: boolean }[];
      errors: string[];
    } = JSON.parse(manifest);
    const files = items.map(({ field, name, folder }): DraftAttachment => {
      const part = parts.get(field);
      if (!(part instanceof Blob)) throw new Error(`Não foi possível ler “${name}”.`);
      return { file: new File([part], name, { type: part.type }), kind: folder ? "folder" : undefined };
    });
    return { files, errors };
  },

  getProfileFileFolder: (id: string) =>
    request<{ name: string }>(`/api/profiles/${id}/file-folder`),

  renameProfileFileFolder: (id: string, name: string) =>
    request<{ name: string }>(`/api/profiles/${id}/file-folder`, {
      method: "PATCH",
      body: JSON.stringify({ name }),
    }),

  profileFileFolderUrl: (id: string) => `/api/profiles/${id}/file-folder/download`,

  uploadProfileFile: async (
    id: string, file: File, kind?: "folder", destination?: { folderId: string; path: string },
  ): Promise<ProfileFile> => {
    // The file is the body itself, streamed as-is. Its name travels in a header, URL-encoded,
    // because header values cannot carry arbitrary Unicode.
    const query = destination ? `?folder_id=${encodeURIComponent(destination.folderId)}&path=${encodeURIComponent(destination.path)}` : "";
    const res = await fetch(`/api/profiles/${id}/files${query}`, {
      method: "POST",
      body: file,
      headers: {
        "X-File-Name": encodeURIComponent(file.name),
        "Content-Type": file.type || "application/octet-stream",
        ...(kind && { "X-Attachment-Kind": kind }),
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

  renameProfileFile: (id: string, fileId: string, name: string) =>
    request<ProfileFile>(`/api/profiles/${id}/files/${fileId}`, {
      method: "PATCH",
      body: JSON.stringify({ name }),
    }),

  deleteProfileFile: (id: string, fileId: string, recoverable = false) =>
    request<{ ok: boolean }>(`/api/profiles/${id}/files/${fileId}${recoverable ? "?recoverable=true" : ""}`, { method: "DELETE" }),

  profileFileUrl: (id: string, fileId: string) => `/api/profiles/${id}/files/${fileId}`,

  listAttachmentFolder: (id: string, fileId: string, path: string) =>
    request<ProfileFolderEntry[]>(`/api/profiles/${id}/files/${fileId}/contents?path=${encodeURIComponent(path)}`),

  profileReportUrl: (id: string, fileId: string) =>
    `/api/profiles/${id}/files/${fileId}/report`,

  attachmentEntryUrl: (id: string, fileId: string, path: string) =>
    `/api/profiles/${id}/files/${fileId}/entry?path=${encodeURIComponent(path)}`,

  renameAttachmentEntry: (id: string, fileId: string, path: string, name: string) =>
    request<ProfileFolderEntry>(`/api/profiles/${id}/files/${fileId}/entry?path=${encodeURIComponent(path)}`, {
      method: "PATCH", body: JSON.stringify({ name }),
    }),

  trashAttachmentEntry: (id: string, fileId: string, path: string) =>
    request<{ ok: boolean }>(`/api/profiles/${id}/files/${fileId}/entry?path=${encodeURIComponent(path)}`, {
      method: "DELETE",
    }),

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
