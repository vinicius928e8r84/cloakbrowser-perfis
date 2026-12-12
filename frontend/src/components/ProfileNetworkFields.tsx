import { Loader2 } from "lucide-react";
import type { Dispatch, SetStateAction } from "react";
import type { ProfileCreateData, ProxyTestResult } from "../lib/api";
import { IdiomaDoNavegador } from "./IdiomaDoNavegador";

export function ProfileNetworkFields({ form, set, formId, setForm, pushingProxy, pushFeedback, setPushFeedback, pushProxy, testingProxy, proxyTest, consultarProxy }: {
  form: ProfileCreateData;
  set: <K extends keyof ProfileCreateData>(key: K, value: ProfileCreateData[K]) => void;
  formId: string;
  setForm: Dispatch<SetStateAction<ProfileCreateData>>;
  pushingProxy: boolean;
  pushFeedback: { erro?: string; aviso?: string } | null;
  setPushFeedback: (value: null) => void;
  pushProxy: () => Promise<void>;
  testingProxy: boolean;
  proxyTest: ProxyTestResult | null;
  consultarProxy: (proxy: string, options?: { atraso?: number; apenasVazios?: boolean }) => void;
}) {
  return <>
    <section>
      <h3 className="text-xs font-semibold text-gray-400 uppercase tracking-wider mb-3">Network</h3>
      <div className="space-y-3">
        <div>
          <label className="label" htmlFor={`${formId}-proxy`}>Proxy</label>
          <div className="flex gap-2">
            <input
              className="input min-w-0 flex-1"
              id={`${formId}-proxy`}
              value={form.proxy ?? ""}
              disabled={pushingProxy}
              onChange={(e) => {
                const proxy = e.target.value;
                setForm((anterior) => ({ ...anterior, proxy: proxy || null, timezone: null }));
                setPushFeedback(null);
                consultarProxy(proxy, { atraso: 700 });
              }}
              placeholder="http://user:pass@host:port"
            />
            <button
              type="button"
              className="btn-secondary text-xs whitespace-nowrap disabled:opacity-60 disabled:cursor-not-allowed flex items-center gap-1.5"
              onClick={() => consultarProxy(form.proxy ?? "")}
              disabled={!form.proxy || testingProxy || pushingProxy}
            >
              {testingProxy && <Loader2 className="h-3.5 w-3.5 animate-spin" />}
              Test
            </button>
            <button type="button" onClick={() => void pushProxy()} disabled={pushingProxy || testingProxy}
              className="btn-secondary text-xs whitespace-nowrap disabled:opacity-60 disabled:cursor-not-allowed">
              {pushingProxy ? "Puxando…" : "Push"}
            </button>
          </div>
          {pushFeedback?.erro && <p role="alert" className="mt-1 text-xs text-red-400">{pushFeedback.erro}</p>}
          {pushFeedback?.aviso && <p role="status" className="mt-1 text-xs text-gray-300">{pushFeedback.aviso}</p>}
          {testingProxy && <p role="status" className="mt-1 text-xs text-gray-300">Detectando fuso e locale pelo IP do proxy…</p>}
          {proxyTest && !testingProxy && (
            <p
              className={`text-xs mt-1 ${proxyTest.ok ? "text-emerald-400" : "text-red-400"}`}
            >
              {proxyTest.ok
                ? `✓ ${proxyTest.ip}` +
                  (proxyTest.city || proxyTest.country
                    ? ` · ${[proxyTest.city, proxyTest.country].filter(Boolean).join(", ")}`
                    : "") +
                  (proxyTest.latency_ms != null ? ` · ${proxyTest.latency_ms}ms` : "")
                : proxyTest.error || "Proxy test failed"}
            </p>
          )}
          {proxyTest?.ok && (!proxyTest.timezone || !proxyTest.locale) && (
            <p className="mt-1 text-xs text-amber-300">A localização do IP não informou todos os dados. Você pode preencher o fuso ou escolher o idioma.</p>
          )}
        </div>
        <div className="grid grid-cols-2 gap-3">
          <div>
            <label className="label" htmlFor={`${formId}-timezone`}>Timezone</label>
            <input
              className="input"
              id={`${formId}-timezone`}
              value={form.timezone ?? (form.geoip ? proxyTest?.timezone : null) ?? ""}
              disabled={testingProxy || pushingProxy}
              onChange={(e) => set("timezone", e.target.value || null)}
              placeholder="Fuso horário"
            />
          </div>
          <IdiomaDoNavegador valor={form.locale ?? null} detectado={proxyTest?.locale ?? null}
            bloqueado={pushingProxy} onChange={(locale) => {
              set("locale", locale);
              if (!locale && form.proxy && !proxyTest && !testingProxy) {
                consultarProxy(form.proxy, { apenasVazios: true });
              }
            }} />
        </div>
        <label className="flex items-center gap-2 text-sm text-gray-300 cursor-pointer">
          <input
            type="checkbox"
            checked={form.geoip ?? false}
            disabled={testingProxy}
            onChange={(e) => {
              set("geoip", e.target.checked);
              if (e.target.checked && form.proxy && (!form.timezone?.trim() || !form.locale?.trim())) {
                consultarProxy(form.proxy, { apenasVazios: true });
              }
            }}
            className="rounded border-border bg-surface-2"
          />
          Auto-detect timezone/locale from the proxy exit, or host public IP without a proxy (GeoIP)
        </label>
      </div>
    </section>

  </>;
}
