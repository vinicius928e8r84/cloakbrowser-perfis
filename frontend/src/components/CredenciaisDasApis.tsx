import { useEffect, useState, type FormEvent } from "react";
import { request } from "../lib/api";
import type { SituacaoDaIa } from "../lib/iaApi";
import { ProxiesEvomi } from "./ProxiesEvomi";
import { ChaveDaIa } from "./ChaveDaIa";

const providers = [
  ["openai", "OpenAI"],
  ["evomi", "Evomi"],
  ["deepseek", "DeepSeek"],
] as const;
type Provider = typeof providers[number][0];

function ChaveDoProvedor({ provider, name }: { provider: Provider; name: string }) {
  const [key, setKey] = useState("");
  const [saved, setSaved] = useState<boolean | null>(null);
  const [revisao, setRevisao] = useState(0);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const endpoint = `/api/credenciais/${provider}`;
  const label = `Chave de API da ${name}`;

  useEffect(() => {
    request<SituacaoDaIa>(endpoint)
      .then(({ chave_guardada }) => setSaved(chave_guardada))
      .catch(() => setError("Não consegui consultar a chave."));
  }, [endpoint]);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setSaving(true);
    setError("");
    try {
      await request<SituacaoDaIa>(endpoint, { method: "PUT", body: JSON.stringify({ chave: key.trim() }) });
      setSaved(true);
      setKey("");
      setRevisao((atual) => atual + 1);
    } catch {
      setError("Não consegui guardar a chave. Verifique o valor e tente novamente.");
    } finally {
      setSaving(false);
    }
  }

  return (
    <section className="space-y-3 border-b border-border pb-5">
      <form className="space-y-2" onSubmit={submit}>
        <label className="label" htmlFor={provider}>{label}</label>
        <div className="flex items-center gap-2">
          <input id={provider} className="input min-w-0 flex-1" type="password" autoComplete="off"
            spellCheck={false} maxLength={1024} value={key} disabled={saving}
            onChange={(event) => setKey(event.target.value)}
            placeholder={saved ? "Colar uma chave nova" : "Colar a chave"} />
          <button className="btn-secondary" aria-label={`Guardar chave da ${name}`} disabled={saving || !key.trim()}>
            {saving ? "Guardando…" : "Guardar chave"}
          </button>
        </div>
        {saved !== null && <p role="status" className="text-xs text-gray-300">{saved ? "Chave guardada." : "Nenhuma chave cadastrada."}</p>}
        {error && <p role="alert" className="text-xs text-red-400">{error}</p>}
      </form>
      {provider === "evomi" && <ProxiesEvomi key={revisao} habilitado={saved === true && !saving} />}
    </section>
  );
}

export function CredenciaisDasApis() {
  return (
    <div className="space-y-5">
      {providers.map(([provider, name]) => <ChaveDoProvedor key={provider} provider={provider} name={name} />)}
      <ChaveDaIa label="Chave de API do Claude" />
    </div>
  );
}
