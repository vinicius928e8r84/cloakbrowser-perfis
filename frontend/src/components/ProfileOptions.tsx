import type { ReactNode } from "react";
import type { HostOS, ProfileCreateData, ViewerMode } from "../lib/api";

const RESOLUTION_PRESETS: Record<string, { width: number; height: number }> = {
  "1920 × 1080 (Full HD)": { width: 1920, height: 1080 },
  "2560 × 1440 (QHD)": { width: 2560, height: 1440 },
  "1366 × 768 (HD)": { width: 1366, height: 768 },
  "1440 × 900": { width: 1440, height: 900 },
  "1536 × 864": { width: 1536, height: 864 },
  "1280 × 720 (720p)": { width: 1280, height: 720 },
};

export function ProfileOptions({ form, set, hostOs, viewerMode, identificador }: {
  identificador?: ReactNode;
  form: ProfileCreateData;
  set: <K extends keyof ProfileCreateData>(key: K, value: ProfileCreateData[K]) => void;
  hostOs: HostOS | null;
  viewerMode: ViewerMode | null;
}) {
  const currentResolution = Object.entries(RESOLUTION_PRESETS).find(
    ([, v]) => v.width === form.screen_width && v.height === form.screen_height,
  )?.[0] ?? "custom";

  return <>
    <section>
      <h3 className="text-xs font-semibold text-gray-400 uppercase tracking-wider mb-3">Hardware</h3>
      <div className="grade-hardware">
        <div>
          <label className="label">Resolução</label>
          <select
            aria-label="Resolução" className="input"
            value={currentResolution}
            onChange={(e) => {
              const preset = RESOLUTION_PRESETS[e.target.value];
              if (preset) {
                set("screen_width", preset.width);
                set("screen_height", preset.height);
              }
            }}
          >
            {Object.keys(RESOLUTION_PRESETS).map((name) => (
              <option key={name} value={name}>{name}</option>
            ))}
            <option value="custom">Personalizada</option>
          </select>
        </div>
        {currentResolution === "custom" && (
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="label">Largura</label>
              <input
                aria-label="Largura" className="input"
                type="number"
                value={form.screen_width ?? 1920}
                onChange={(e) => set("screen_width", Number(e.target.value))}
              />
            </div>
            <div>
              <label className="label">Altura</label>
              <input
                aria-label="Altura" className="input"
                type="number"
                value={form.screen_height ?? 1080}
                onChange={(e) => set("screen_height", Number(e.target.value))}
              />
            </div>
          </div>
        )}
        {identificador}
        <label className="label block">Modo de cor
          <select className="input mt-1" value={form.color_scheme ?? ""} onChange={e => set("color_scheme", e.target.value || null)}>
            <option value="">Sistema</option>
            <option value="light">Claro</option>
            <option value="dark">Escuro</option>
            <option value="no-preference">Sem preferência</option>
          </select>
        </label>
        <div>
          <label className="label">GPU</label>
          {hostOs === "macos" ? (
            <select aria-label="GPU" className="input" value="auto" disabled>
              <option value="auto">Apple Silicon (automática)</option>
            </select>
          ) : hostOs === null ? (
            <select aria-label="GPU" className="input" value="auto" disabled>
              <option value="auto">Automática (detectando sistema…)</option>
            </select>
          ) : (
            <select
              aria-label="GPU" className="input"
              value={form.gpu_family ?? "auto"}
              onChange={(e) => set("gpu_family", e.target.value as "auto" | "nvidia" | "intel")}
            >
              <option value="auto">Automática</option>
              <option value="nvidia">NVIDIA</option>
              <option value="intel">Intel</option>
            </select>
          )}
          <p className="text-xs text-gray-500 mt-1">
            {hostOs === "macos"
              ? "Modelo de hardware definido pelo sistema."
              : "Configuração de hardware definida pelo sistema."}
          </p>
        </div>
      </div>
    </section>

    <section>
      <h3 className="text-xs font-semibold text-gray-400 uppercase tracking-wider mb-3">Comportamento</h3>
      <div className="space-y-3">
        <label className="flex items-center gap-2 text-sm text-gray-300 cursor-pointer">
          <input
            type="checkbox" role="switch"
            checked={form.humanize ?? false}
            onChange={(e) => set("humanize", e.target.checked)}
            className="rounded border-border bg-surface-2"
          />
          Movimentos do mouse, teclado e rolagem
        </label>
        {form.humanize && (
          <div>
            <label className="label">Predefinição</label>
            <select
              aria-label="Predefinição" className="input"
              value={form.human_preset}
              onChange={(e) => set("human_preset", e.target.value)}
            >
              <option value="default">Default (normal speed)</option>
              <option value="careful">Careful (slower, deliberate)</option>
            </select>
          </div>
        )}
        {viewerMode === "vnc" && (
          <label className="flex items-center gap-2 text-sm text-gray-300 cursor-pointer">
            <input
              type="checkbox" role="switch"
              checked={form.clipboard_sync ?? true}
              onChange={(e) => set("clipboard_sync", e.target.checked)}
              className="rounded border-border bg-surface-2"
            />
            Sincronizar área de transferência na sessão remota
          </label>
        )}
        <label className="flex items-center gap-2 text-sm text-gray-300 cursor-pointer">
          <input
            type="checkbox" role="switch"
            checked={form.auto_launch ?? false}
            onChange={(e) => set("auto_launch", e.target.checked)}
            className="rounded border-border bg-surface-2"
          />
          Abrir ao iniciar o Clocap
        </label>
        <label className="flex items-start gap-2 text-sm text-gray-300 cursor-pointer">
          <input
            type="checkbox" role="switch"
            checked={form.capture_preview ?? true}
            onChange={(e) => set("capture_preview", e.target.checked)}
            className="rounded border-border bg-surface-2 mt-0.5"
          />
          <span>
            Salvar a última prévia
            <span className="block text-xs text-gray-500">
              A prévia é atualizada periodicamente enquanto o perfil está aberto.
            </span>
          </span>
        </label>
        <label className="flex items-start gap-2 text-sm text-gray-300 cursor-pointer">
          <input
            type="checkbox" role="switch"
            checked={form.restore_session ?? true}
            onChange={(e) => set("restore_session", e.target.checked)}
            className="rounded border-border bg-surface-2 mt-0.5"
          />
          <span>
            Restaurar a sessão anterior
            <span className="block text-xs text-gray-500">
              Reabre as abas usadas pela última vez.
            </span>
          </span>
        </label>
      </div>
    </section>

    <section>
      <h3 className="text-xs font-semibold text-gray-400 uppercase tracking-wider mb-3">Compatibilidade</h3>
      <label className="flex items-center gap-2 text-sm text-gray-300 cursor-pointer">
        <input
          type="checkbox" role="switch"
          checked={form.allow_3p_cookies ?? false}
          onChange={(e) => set("allow_3p_cookies", e.target.checked)}
          className="rounded border-border bg-surface-2"
        />
        Permitir cookies de terceiros
      </label>
      <label className="flex items-start gap-2 text-sm text-gray-300 cursor-pointer mt-3">
        <input
          type="checkbox" role="switch"
          checked={form.transparent_proxy ?? false}
          onChange={(e) => set("transparent_proxy", e.target.checked)}
          className="rounded border-border bg-surface-2 mt-0.5"
        />
        <span>
          Conexão transparente
          <span className="block text-xs text-gray-500">
            Requer um proxy HTTP com usuário e senha.
          </span>
        </span>
      </label>
      <label className="flex items-start gap-2 text-sm text-gray-300 cursor-pointer mt-3">
        <input
          type="checkbox" role="switch"
          checked={form.portable_cookies ?? false}
          onChange={(e) => set("portable_cookies", e.target.checked)}
          className="rounded border-border bg-surface-2 mt-0.5"
        />
        <span>
          Cookies portáteis
          <span className="block text-xs text-gray-500">
            Somente os cookies salvos com esta opção ativa podem acompanhar o perfil em outro computador.
          </span>
        </span>
      </label>
      <div className="mt-3">
        <label className="label">Mecanismo de busca</label>
        <select
          aria-label="Mecanismo de busca" className="input"
          value={form.search_engine ?? "google"}
          onChange={(e) => set("search_engine", e.target.value as "google" | "bing" | "duckduckgo" | "none")}
        >
          <option value="google">Google</option>
          <option value="bing">Bing</option>
          <option value="duckduckgo">DuckDuckGo</option>
          <option value="none">Nenhum</option>
        </select>
        <p className="text-xs text-gray-500 mt-1">
          O mecanismo selecionado no próprio navegador tem preferência.
        </p>
      </div>
    </section>

  </>;
}
