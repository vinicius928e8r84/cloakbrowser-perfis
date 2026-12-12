import type { HostOS, ProfileCreateData, ViewerMode } from "../lib/api";

const RESOLUTION_PRESETS: Record<string, { width: number; height: number }> = {
  "1920 × 1080 (Full HD)": { width: 1920, height: 1080 },
  "2560 × 1440 (QHD)": { width: 2560, height: 1440 },
  "1366 × 768 (HD)": { width: 1366, height: 768 },
  "1440 × 900": { width: 1440, height: 900 },
  "1536 × 864": { width: 1536, height: 864 },
  "1280 × 720 (720p)": { width: 1280, height: 720 },
};

export function ProfileOptions({ form, set, hostOs, viewerMode }: {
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
      <div className="space-y-3">
        <div>
          <label className="label">Screen Resolution</label>
          <select
            className="input"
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
            <option value="custom">Custom</option>
          </select>
        </div>
        {currentResolution === "custom" && (
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="label">Width</label>
              <input
                className="input"
                type="number"
                value={form.screen_width ?? 1920}
                onChange={(e) => set("screen_width", Number(e.target.value))}
              />
            </div>
            <div>
              <label className="label">Height</label>
              <input
                className="input"
                type="number"
                value={form.screen_height ?? 1080}
                onChange={(e) => set("screen_height", Number(e.target.value))}
              />
            </div>
          </div>
        )}
        <div>
          <label className="label">GPU Family</label>
          {hostOs === "macos" ? (
            <select className="input" value="auto" disabled>
              <option value="auto">Apple Silicon (automatic)</option>
            </select>
          ) : hostOs === null ? (
            <select className="input" value="auto" disabled>
              <option value="auto">Automatic (detecting runtime…)</option>
            </select>
          ) : (
            <select
              className="input"
              value={form.gpu_family ?? "auto"}
              onChange={(e) => set("gpu_family", e.target.value as "auto" | "nvidia" | "intel")}
            >
              <option value="auto">Auto (from seed)</option>
              <option value="nvidia">NVIDIA</option>
              <option value="intel">Intel</option>
            </select>
          )}
          <p className="text-xs text-gray-500 mt-1">
            {hostOs === "macos"
              ? "The seed selects a coherent Apple Silicon model and matching hardware profile."
              : "The seed selects a coherent GPU model, CPU, memory, and screen profile within the family."}
          </p>
        </div>
      </div>
    </section>

    <section>
      <h3 className="text-xs font-semibold text-gray-400 uppercase tracking-wider mb-3">Behavior</h3>
      <div className="space-y-3">
        <label className="flex items-center gap-2 text-sm text-gray-300 cursor-pointer">
          <input
            type="checkbox"
            checked={form.humanize ?? false}
            onChange={(e) => set("humanize", e.target.checked)}
            className="rounded border-border bg-surface-2"
          />
          Human-like mouse, keyboard, and scroll behavior
        </label>
        {form.humanize && (
          <div>
            <label className="label">Human Preset</label>
            <select
              className="input"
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
              type="checkbox"
              checked={form.clipboard_sync ?? true}
              onChange={(e) => set("clipboard_sync", e.target.checked)}
              className="rounded border-border bg-surface-2"
            />
            Enable clipboard sync by default in VNC viewer
          </label>
        )}
        <label className="flex items-center gap-2 text-sm text-gray-300 cursor-pointer">
          <input
            type="checkbox"
            checked={form.auto_launch ?? false}
            onChange={(e) => set("auto_launch", e.target.checked)}
            className="rounded border-border bg-surface-2"
          />
          Launch automatically when Manager starts
        </label>
        <label className="flex items-start gap-2 text-sm text-gray-300 cursor-pointer">
          <input
            type="checkbox"
            checked={form.capture_preview ?? true}
            onChange={(e) => set("capture_preview", e.target.checked)}
            className="rounded border-border bg-surface-2 mt-0.5"
          />
          <span>
            Save a preview screenshot of the browser
            <span className="block text-xs text-gray-500">
              Captures the page periodically while running, shown here after the profile stops.
            </span>
          </span>
        </label>
        <label className="flex items-start gap-2 text-sm text-gray-300 cursor-pointer">
          <input
            type="checkbox"
            checked={form.restore_session ?? true}
            onChange={(e) => set("restore_session", e.target.checked)}
            className="rounded border-border bg-surface-2 mt-0.5"
          />
          <span>
            Restore previous tabs on launch
            <span className="block text-xs text-gray-500">
              Reopens the tabs that were open when this profile was last stopped.
            </span>
          </span>
        </label>
      </div>
    </section>

    <section>
      <h3 className="text-xs font-semibold text-gray-400 uppercase tracking-wider mb-3">Compatibility</h3>
      <label className="flex items-center gap-2 text-sm text-gray-300 cursor-pointer">
        <input
          type="checkbox"
          checked={form.allow_3p_cookies ?? false}
          onChange={(e) => set("allow_3p_cookies", e.target.checked)}
          className="rounded border-border bg-surface-2"
        />
        Allow third-party cookies for login, SSO, and challenge flows
      </label>
      <label className="flex items-start gap-2 text-sm text-gray-300 cursor-pointer mt-3">
        <input
          type="checkbox"
          checked={form.transparent_proxy ?? false}
          onChange={(e) => set("transparent_proxy", e.target.checked)}
          className="rounded border-border bg-surface-2 mt-0.5"
        />
        <span>
          Transparent proxy connection
          <span className="block text-xs text-gray-500">
            Stronger proxy connection mode. Requires an HTTP proxy with a username and password.
          </span>
        </span>
      </label>
      <label className="flex items-start gap-2 text-sm text-gray-300 cursor-pointer mt-3">
        <input
          type="checkbox"
          checked={form.portable_cookies ?? false}
          onChange={(e) => set("portable_cookies", e.target.checked)}
          className="rounded border-border bg-surface-2 mt-0.5"
        />
        <span>
          Portable cookies
          <span className="block text-xs text-gray-500">
            Lets this profile move to another machine with its logins. Only cookies saved while this is on are portable, so turn it on before logging in.
          </span>
        </span>
      </label>
      <div className="mt-3">
        <label className="label">Default search engine</label>
        <select
          className="input"
          value={form.search_engine ?? "google"}
          onChange={(e) => set("search_engine", e.target.value as "google" | "bing" | "duckduckgo" | "none")}
        >
          <option value="google">Google</option>
          <option value="bing">Bing</option>
          <option value="duckduckgo">DuckDuckGo</option>
          <option value="none">None</option>
        </select>
        <p className="text-xs text-gray-500 mt-1">
          The browser's default. An engine you pick in the browser's own settings takes priority.
        </p>
      </div>
    </section>

  </>;
}
