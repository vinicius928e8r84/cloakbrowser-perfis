import { ChevronRight, ContactRound, KeyRound } from "lucide-react";
import { useState, type FormEvent } from "react";
import { request, type StoreGeneration } from "../lib/api";
import { tema } from "../lib/temaClocap";
import { ModalDoPainel } from "./ModalDoPainel";

import { DadosDoRedirect } from "./DadosDoRedirect";

type Formato = StoreGeneration["format"];
export type CadastroShopify = { pendente?: boolean; versao?: string; nome?: string | null; dominio: string; perfil: string | null; formato: Formato };
export type PerfilRedirect = { id: string; nome: string; formato?: Formato; cadastrado: boolean };
export const caminhoConexoes = "/api/conexoes/shopify";

export type DadosEdicao = { nome: string; formato: Formato | ""; domain: string; client_id: string; client_secret: string };
type Novo = {
  perfilInicial?: string; perfis: PerfilRedirect[]; carregando: boolean; falhas: boolean; recarregar: () => void;
  salvar: (cadastro: CadastroShopify) => void; edicao?: never;
};
type Editar = { edicao: { rota: string; dados: DadosEdicao; concluida: () => void } };

export function NovaConexao(props: (Novo | Editar) & { fechar: () => void }) {
  const { fechar, edicao } = props;
  const nova = "salvar" in props ? props : undefined;
  const { perfilInicial, perfis = [], carregando, falhas, recarregar } = nova ?? {};
  const [modo, setModo] = useState<"perfil" | "manual" | null>(edicao ? "manual" : perfilInicial ? "perfil" : null);
  const [id, setId] = useState(perfilInicial || "");
  const [formato, setFormato] = useState<string>(edicao?.dados.formato || "");
  const [ocupado, setOcupado] = useState(false);
  const [erro, setErro] = useState("");
  const perfil = modo === "perfil" ? perfis.find(p => p.id === id) : undefined;
  async function confirmar(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    if (ocupado || (modo === "perfil" && (!perfil || perfil.cadastrado))) return;
    const campos = new FormData(e.currentTarget);
    setErro("");
    setOcupado(true);
    try {
      const rota = perfil ? "/perfis/" + encodeURIComponent(perfil.id) : "/manual";
      const dados = perfil ? { formato: perfil.formato || formato } : Object.fromEntries(campos);
      if (edicao) {
        await request(edicao.rota, { method: "PUT", body: JSON.stringify(dados) });
        edicao.concluida();
        return;
      }
      nova?.salvar(await request<CadastroShopify>(caminhoConexoes + rota, { method: "POST", body: JSON.stringify(dados) }));
    } catch (e) {
      setErro(e instanceof Error ? e.message : "Não foi possível cadastrar a conexão.");
      setOcupado(false);
    }
  }
  return <ModalDoPainel title={edicao ? "Editar conexão" : "Nova Conexão"} className={modo === "manual" ? "sm:max-w-[560px]" : ""} onClose={() => { if (!ocupado) fechar(); }}>
    {!modo ? <div className="corpo-modal grid gap-2">
      {([
        ["perfil", "Selecionar perfil", "Usar as credenciais salvas no perfil.", ContactRound],
        ["manual", "Conexão manual", "Informar as credenciais da loja Shopify.", KeyRound],
      ] as const).map(([opcao, titulo, descricao, Icone]) => <button key={opcao} type="button"
        aria-label={titulo} aria-describedby={"descricao-conexao-" + opcao}
        className="linha-painel rounded-xl border border-[#e4e7ed] px-3.5 py-2 hover:border-[#b7d6f8] hover:bg-[#f6faff] focus-visible:outline-[#0672ea]"
        onClick={() => setModo(opcao)}>
        <span className="icone-tile" data-cor={opcao === "perfil" ? "0" : "5"}><Icone size={19} /></span>
        <span className="flex-1">{titulo}<small id={"descricao-conexao-" + opcao}>{descricao}</small></span>
        <ChevronRight size={16} />
      </button>)}
    </div> : <form onSubmit={confirmar}><fieldset disabled={ocupado} className="min-w-0">
      <div className={"corpo-modal campos-modal " + (modo === "manual" ? "sm:grid-cols-2" : "")}>
      {modo === "perfil" ? <>
        <label><span className="label">Perfil com Redirect</span>
          <select className="input" required value={id} onChange={e => { setId(e.target.value); setFormato(""); setErro(""); }}>
            <option value="">Selecionar perfil</option>
            {perfis.map(p => <option key={p.id} value={p.id} disabled={p.cadastrado}>{p.nome}{p.cadastrado && " · já conectado"}</option>)}
          </select>
        </label>
        {carregando ? <p role="status">Carregando perfis…</p> : !perfis.length && <p>Nenhum perfil com o app Redirect configurado.</p>}
        {falhas && <p role="alert">Alguns perfis não puderam ser consultados. <button type="button" className="underline" onClick={recarregar}>Tentar novamente</button></p>}
      </> : <>
        <label><span className="label">Nome</span><input className="input" name="nome" defaultValue={edicao?.dados.nome} required pattern=".*\S.*" /></label>
      </>}
      {perfil?.formato ? <p className="flex items-center justify-between rounded-xl bg-[#f6f7fa] px-3 py-2.5 text-[13px] text-[#586170]">Formato do perfil <span className="etiqueta-painel">{perfil.formato === "vitrine" ? "Vitrine" : "Checkout"}</span></p>
        : (modo === "manual" || perfil) && <label><span className="label">{modo === "manual" ? "Tipo" : "Formato da conexão"}</span>
          <select className="input" name="formato" required value={formato} onChange={e => setFormato(e.target.value)}>
            <option value="">{modo === "manual" ? "Selecionar tipo" : "Selecionar formato"}</option><option value="vitrine">Vitrine</option><option value="checkout">Checkout</option>
          </select></label>}
      {modo === "manual" && <>
        <label className="sm:col-span-2"><span className="label">Domínio Shopify</span><input className="input" name="domain" defaultValue={edicao?.dados.domain} placeholder="loja.myshopify.com" required /></label>
        <label><span className="label">Client ID</span><input className="input" name="client_id" defaultValue={edicao?.dados.client_id} autoComplete="off" required /></label>
        <label><span className="label">Client Secret</span><input className="input" name="client_secret" defaultValue={edicao?.dados.client_secret} type="password" autoComplete="new-password" required /></label>
        <div className="col-span-full grid min-w-0 gap-3 rounded-xl border border-[#e4e7ed] bg-[#f8f9fb] p-3.5"><DadosDoRedirect /></div>
      </>}
      {erro && <p role="alert" className="col-span-full text-sm text-[#bf3854]">{erro}</p>}
      </div>
      <footer className="rodape-modal sticky bottom-0 bg-white"><button className={tema.botaoSecundario} type="button" onClick={() => { if (edicao) { fechar(); return; } setModo(null); setId(""); setFormato(""); setErro(""); }}>{edicao ? "Cancelar" : "Voltar"}</button>
        <button className={tema.botaoPrimario} disabled={ocupado || (modo === "perfil" && !perfil) || !(perfil?.formato || formato)}>{edicao ? (ocupado ? "Salvando…" : "Salvar alterações") : (ocupado ? "Conectando…" : "Conectar Shopify")}</button></footer>
    </fieldset></form>}
  </ModalDoPainel>;
}
