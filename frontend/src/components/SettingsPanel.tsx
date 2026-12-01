import { useEffect, useState } from "react";
import { Loader2, X } from "lucide-react";
import { api, type ManagerSettings, type SystemStatus } from "../lib/api";

interface SettingsPanelProps {
  onClose: () => void;
  onSaved: (status: SystemStatus) => void;
}

type Section = "este-mac" | "compartilhamento" | "aquecimento";

const SECTIONS: { id: Section; label: string }[] = [
  { id: "este-mac", label: "Este Mac" },
  { id: "compartilhamento", label: "Compartilhamento" },
  { id: "aquecimento", label: "Aquecimento" },
];

const MAC_NAME_MAX = 60;

/**
 * Janela de Configurações: menu à esquerda, uma seção por vez.
 * "Este Mac" tem nome, licença e pasta de dados; as outras duas ainda estão vazias.
 */
export function SettingsPanel({ onClose, onSaved }: SettingsPanelProps) {
  const [section, setSection] = useState<Section>("este-mac");
  const [current, setCurrent] = useState<ManagerSettings | null>(null);
  const [macName, setMacName] = useState("");
  const [licenseKey, setLicenseKey] = useState("");
  const [channel, setChannel] = useState<"stable" | "preview">("stable");
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api
      .getSettings()
      .then((s) => {
        setCurrent(s);
        setMacName(s.mac_name);
        setChannel(s.release_channel === "preview" ? "preview" : "stable");
      })
      .catch((err) =>
        setError(
          err instanceof Error ? err.message : "Não consegui carregar as configurações.",
        ),
      );
  }, []);

  const handleSave = async () => {
    setSaving(true);
    setError(null);
    try {
      // Só manda a licença se a pessoa digitou algo (vazio = deixa a atual) e
      // o nome só se mudou (assim, sem mudar, ele segue o nome do computador).
      const payload: {
        license_key?: string;
        release_channel: string;
        mac_name?: string;
      } = { release_channel: channel };
      if (licenseKey.trim()) payload.license_key = licenseKey.trim();
      if (current && macName.trim() !== current.mac_name) {
        payload.mac_name = macName.trim();
      }
      const status = await api.updateSettings(payload);
      onSaved(status);
      onClose();
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Não consegui salvar as configurações.",
      );
    } finally {
      setSaving(false);
    }
  };

  const handleClearKey = async () => {
    setSaving(true);
    setError(null);
    try {
      const status = await api.updateSettings({ license_key: "" });
      onSaved(status);
      onClose();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Não consegui remover a chave.");
    } finally {
      setSaving(false);
    }
  };

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 p-4"
      onClick={onClose}
    >
      <div
        role="dialog"
        aria-label="Configurações"
        className="flex h-[32rem] max-h-full w-full max-w-3xl flex-col rounded-lg border border-border bg-surface-1 shadow-xl"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="flex items-center justify-between border-b border-border px-4 py-3">
          <h2 className="text-sm font-semibold">Configurações</h2>
          <button
            onClick={onClose}
            className="text-gray-500 hover:text-gray-300"
            title="Fechar"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <div className="flex min-h-0 flex-1">
          <nav
            aria-label="Seções das configurações"
            className="w-48 shrink-0 space-y-1 border-r border-border p-2"
          >
            {SECTIONS.map((s) => (
              <button
                key={s.id}
                onClick={() => setSection(s.id)}
                aria-current={section === s.id ? "page" : undefined}
                className={`w-full rounded px-3 py-2 text-left text-sm ${
                  section === s.id
                    ? "bg-surface-2 text-gray-100"
                    : "text-gray-500 hover:text-gray-300"
                }`}
              >
                {s.label}
              </button>
            ))}
          </nav>

          <div className="min-w-0 flex-1 overflow-y-auto p-4">
            {section === "este-mac" && (
              <EsteMac
                current={current}
                macName={macName}
                onMacName={setMacName}
                licenseKey={licenseKey}
                onLicenseKey={setLicenseKey}
                channel={channel}
                onChannel={setChannel}
              />
            )}
            {section === "compartilhamento" && (
              <h3 className="text-sm font-semibold">Compartilhamento</h3>
            )}
            {section === "aquecimento" && (
              <div className="flex items-center gap-2">
                <h3 className="text-sm font-semibold">Aquecimento</h3>
                <span className="rounded bg-surface-2 px-2 py-0.5 text-xs text-gray-400">
                  igual nos dois Macs
                </span>
              </div>
            )}
            {section !== "este-mac" && (
              <p className="mt-3 text-xs text-gray-500">Nada para configurar aqui ainda.</p>
            )}
            {error && <p className="mt-4 text-xs text-red-400">{error}</p>}
          </div>
        </div>

        <div className="flex items-center justify-between gap-2 border-t border-border px-4 py-3">
          {current?.license_key_set ? (
            <button
              onClick={handleClearKey}
              disabled={saving}
              className="text-xs text-gray-500 hover:text-red-400 disabled:opacity-50"
            >
              Remover chave
            </button>
          ) : (
            <span />
          )}
          <div className="flex items-center gap-2">
            <button onClick={onClose} disabled={saving} className="btn-secondary">
              Cancelar
            </button>
            <button
              onClick={handleSave}
              disabled={saving}
              className="btn-primary flex items-center gap-1.5"
            >
              {saving && <Loader2 className="h-3.5 w-3.5 animate-spin" />}
              <span>{saving ? "Aplicando…" : "Salvar"}</span>
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}

interface EsteMacProps {
  current: ManagerSettings | null;
  macName: string;
  onMacName: (value: string) => void;
  licenseKey: string;
  onLicenseKey: (value: string) => void;
  channel: "stable" | "preview";
  onChannel: (value: "stable" | "preview") => void;
}

function EsteMac(props: EsteMacProps) {
  const { current } = props;
  return (
    <div className="space-y-4">
      <div>
        <label className="label" htmlFor="mac-name">
          Nome deste Mac
        </label>
        <input
          id="mac-name"
          className="input"
          maxLength={MAC_NAME_MAX}
          autoComplete="off"
          value={props.macName}
          onChange={(e) => props.onMacName(e.target.value)}
          placeholder={current?.mac_name_default ?? ""}
        />
        <p className="mt-1 text-xs text-gray-500">
          É o nome que o outro Mac vai ver. Se apagar, volta o nome do computador.
        </p>
      </div>

      <div>
        <label className="label" htmlFor="license-key">
          Chave de licença do CloakBrowser
        </label>
        <input
          id="license-key"
          className="input font-mono"
          type="password"
          autoComplete="off"
          spellCheck={false}
          value={props.licenseKey}
          onChange={(e) => props.onLicenseKey(e.target.value)}
          placeholder={
            current?.license_key_set
              ? `Atual: ${current.license_key_masked ?? "definida"} — digite para trocar`
              : "cb_… (uma chave grátis funciona)"
          }
        />
        <p className="mt-1 text-xs text-gray-500">
          Uma chave por Manager — todos os perfis dividem as mesmas vagas.{" "}
          <a
            href="https://cloakbrowser.dev/free"
            target="_blank"
            rel="noreferrer"
            className="text-accent hover:underline"
          >
            Pegar uma chave grátis
          </a>
          .
        </p>
      </div>

      <div>
        <label className="label" htmlFor="release-channel">
          Canal de versões
        </label>
        <select
          id="release-channel"
          className="input"
          value={props.channel}
          onChange={(e) =>
            props.onChannel(e.target.value === "preview" ? "preview" : "stable")
          }
        >
          <option value="stable">Estável</option>
          <option value="preview">Prévia (acesso antecipado)</option>
        </select>
      </div>

      <div>
        <span className="label">Pasta de dados</span>
        <p className="input select-all break-all font-mono text-xs">
          {current?.data_dir ?? "…"}
        </p>
        <p className="mt-1 text-xs text-gray-500">
          Onde ficam os perfis, o banco e os anexos deste Mac.
        </p>
      </div>
    </div>
  );
}
