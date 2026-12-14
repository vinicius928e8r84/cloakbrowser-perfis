import { ModalDoPainel } from "./ModalDoPainel";
import { useCallback, useEffect, useState, type FormEvent } from "react";
import { request } from "../lib/api";
import { ProxiesEvomi } from "./ProxiesEvomi";
import { Brain, Globe, MessageSquare, Sparkles } from "lucide-react";
import { iaApi, type SituacaoDaIa } from "../lib/iaApi";
import { tema } from "../lib/temaClocap";

const providers = [
  ["openai", "OpenAI"],
  ["evomi", "Evomi"],
  ["deepseek", "DeepSeek"],
  ["claude", "Claude"],
] as const;
const icons = { openai: Sparkles, evomi: Globe, deepseek: Brain, claude: MessageSquare };
type Provider = typeof providers[number][0];

function ChaveDoProvedor({ provider, name, onEvomi }: { provider: Provider; name: string; onEvomi: (ok: boolean, alterada?: boolean) => void }) {
  const [open, setOpen] = useState(false);
  const Icon = icons[provider];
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
        if (provider === "evomi") onEvomi(chave_guardada);
      })
      .catch(() => { if (ativo) setError("Não consegui consultar a chave."); });
    return () => { ativo = false; };
  }, [endpoint, provider, onEvomi]);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setSaving(true);
    setError("");
    try {
      if (provider === "claude") await iaApi.guardarChave(key.trim());
      else await request<SituacaoDaIa>(endpoint, { method: "PUT", body: JSON.stringify({ chave: key.trim() }) });
      setSaved(true);
      setKey("");
      if (provider === "evomi") onEvomi(true, true);
      setOpen(false);
    } catch {
      setError("Não consegui guardar a chave. Verifique o valor e tente novamente.");
    } finally {
      setSaving(false);
    }
  }

  return (
    <section className="linha-chave">
      <div className="linha-painel">
        <span className="icone-tile" data-cor={{ openai: 0, evomi: 2, deepseek: 1, claude: 3 }[provider]}><Icon size={19} /></span>
        <span className="flex-1">{name}<small role="status">{error && saved === null ? error : saved === null ? "Consultando…" : saved ? "Chave configurada" : "Sem chave"}</small></span>
        <button className={tema.botaoSecundario} aria-expanded={open} disabled={saving} aria-label={"Gerenciar chave de " + name}
          onClick={() => { setOpen(!open); setKey(""); }}>{open ? "Cancelar" : saved ? "Alterar" : "Adicionar"}</button>
      </div>
      {open && <ModalDoPainel title={"Chave de API · " + name} onClose={() => { if (!saving) { setOpen(false); setKey(""); } }}>
        <form className="corpo-modal campos-modal" onSubmit={submit}>
        {provider === "claude" && <p className="text-xs text-gray-500">
          A chave fica na pasta do servidor e é compartilhada com o outro Mac. Para o aquecimento, a IA recebe nome, notas,
          etiquetas e os nomes e títulos dos sites do histórico. Senhas, cookies, anexos e endereços completos ficam de fora.
        </p>}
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
        {error && <p role="alert" className="text-xs text-red-400">{error}</p>}
      </form></ModalDoPainel>}
    </section>
  );
}

export function CredenciaisDasApis() {
  const [conexoes, abrirConexoes] = useState(false);
  const [evomi, setEvomi] = useState(false);
  const [revisao, setRevisao] = useState(0);
  const atualizar = useCallback((ok: boolean, alterada = false) => {
    setEvomi(ok);
    if (alterada) setRevisao(atual => atual + 1);
  }, []);
  return <>
    <section className="bloco-painel linhas-ajustes">
      <h2>Chaves de API</h2>
      {providers.map(([provider, name]) => <ChaveDoProvedor key={provider} provider={provider} name={name} onEvomi={atualizar} />)}
    </section>
    <section className="bloco-painel conexoes-painel">
      <h2 className="mb-4">Conexões</h2>
      <div className="linha-painel">
        <Globe size={18} /><span className="flex-1">Evomi<small>Ver conexões disponíveis</small></span>
        <button className={tema.botaoSecundario} onClick={() => abrirConexoes(true)} aria-label="Conexões da Evomi">Gerenciar</button>
      </div>
      {conexoes && <ModalDoPainel title="Conexões da Evomi" onClose={() => abrirConexoes(false)}>
        <div className="corpo-modal"><ProxiesEvomi key={revisao} habilitado={evomi} /></div>
      </ModalDoPainel>}
    </section>
  </>;
}
