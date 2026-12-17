import { ModalDoPainel } from "./ModalDoPainel";
import { useEffect, useState, type FormEvent } from "react";
import { request } from "../lib/api";
import { CloudApi } from "./CloudApi";
import { iaApi, type SituacaoDaIa } from "../lib/iaApi";
import { tema } from "../lib/temaClocap";

const providers = [
  ["openai", "OpenAI"],
  ["evomi", "Evomi"],
  ["deepseek", "DeepSeek"],
  ["claude", "Claude"],
  ["venice", "Venice AI"],
] as const;
type Provider = typeof providers[number][0];

function ChaveDoProvedor({ provider, name }: { provider: Provider; name: string }) {
  const [open, setOpen] = useState(false);
  const [key, setKey] = useState("");
  const [saved, setSaved] = useState<boolean | null>(null);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const endpoint = `/api/credenciais/${provider}`;
  const label = provider === "claude" ? "Chave de API do Claude" : `Chave de API da ${name}`;

  useEffect(() => {
    let ativo = true;
    (provider === "claude" ? iaApi.ler() : request<SituacaoDaIa>(endpoint))
      .then(({ chave_guardada }) => {
        if (!ativo) return;
        setSaved(chave_guardada);
      })
      .catch(() => { if (ativo) setError("Não consegui consultar a chave."); });
    return () => { ativo = false; };
  }, [endpoint, provider]);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setSaving(true);
    setError("");
    try {
      if (provider === "claude") await iaApi.guardarChave(key.trim());
      else await request<SituacaoDaIa>(endpoint, { method: "PUT", body: JSON.stringify({ chave: key.trim() }) });
      setSaved(true);
      setKey("");
      setOpen(false);
    } catch {
      setError("Não consegui guardar a chave. Verifique o valor e tente novamente.");
    } finally {
      setSaving(false);
    }
  }

  return (
    <section className="linha-chave">
      <div className="ui-linha">
        <span className="flex-1">{name}<small role="status">{error && saved === null ? error : saved === null ? "Consultando…" : saved ? "Chave configurada" : "Sem chave"}</small></span>
        <button className={tema.botaoSecundario} aria-haspopup="dialog" disabled={saving} aria-label={"Gerenciar chave de " + name}
          onClick={() => { setOpen(!open); setKey(""); }}>{open ? "Cancelar" : saved ? "Alterar" : "Adicionar"}</button>
      </div>
      {open && <ModalDoPainel tamanho="compacto" title={"Chave de API · " + name} onClose={() => { if (!saving) { setOpen(false); setKey(""); } }}>
        <form onSubmit={submit}>
          <div className="corpo-modal space-y-3">
            {provider === "claude" && <p className="text-xs text-gray-500">
              A chave fica na pasta do servidor e é compartilhada com o outro Mac. Para o aquecimento, a IA recebe nome, notas,
              etiquetas e os nomes e títulos dos sites do histórico. Senhas, cookies, anexos e endereços completos ficam de fora.
            </p>}
            <label className="label" htmlFor={provider}>{label}</label>
            <input id={provider} className="input min-w-0 flex-1" type="password" autoComplete="off"
              spellCheck={false} maxLength={1024} value={key} disabled={saving}
              onChange={(event) => setKey(event.target.value)}
              placeholder={saved ? "Colar uma chave nova" : "Colar a chave"} />
            {error && <p role="alert" className="text-xs text-red-400">{error}</p>}
          </div>
          <footer className="rodape-modal">
            <button type="button" className={tema.botaoSecundario} disabled={saving} onClick={() => { setOpen(false); setKey(""); }}>Cancelar</button>
            <button className={tema.botaoPrimario} aria-label={`Guardar chave da ${name}`} disabled={saving || !key.trim()}>
              {saving ? "Guardando…" : "Guardar chave"}
            </button>
          </footer>
        </form>
      </ModalDoPainel>}
    </section>
  );
}

export function CredenciaisDasApis() {
  return <>
    <section className="space-y-3">
      <h2 className="ui-titulo-ajuste">Chaves de API</h2>
      <div className="ui-lista">
        {providers.map(([provider, name]) => <ChaveDoProvedor key={provider} provider={provider} name={name} />)}
      </div>
    </section>
    <CloudApi />
  </>;
}
