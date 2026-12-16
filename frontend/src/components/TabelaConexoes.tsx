import { Pencil, Trash2, Webhook, Wifi, type LucideIcon } from "lucide-react";
import { useState } from "react";
import { api, request } from "../lib/api";
import type { AbaDoPerfil } from "../lib/perfilEmEdicao";
import { tema } from "../lib/temaClocap";
import { TabelaOperacao } from "./sync/ui";
import { ModalDoPainel } from "./ModalDoPainel";
import { caminhoConexoes, NovaConexao, type DadosEdicao } from "./NovaConexao";
import type { useConexoes } from "./useConexoes";

type Linha = ReturnType<typeof useConexoes>["linhas"][number];
type Acoes = { onEdit: (id: string, aba: AbaDoPerfil) => void; atualizar: () => void; autorizar: (id: string) => void };

export function TabelaConexoes({ linhas, ...acoes }: Acoes & { linhas: Linha[] }) {
  return <TabelaOperacao nome="Lista de conexões">
    <table aria-label="Conexões" className="w-full min-w-[850px] border-collapse text-left">
      <thead>
        <tr>
          <th scope="col">Nome</th>
          <th scope="col">Domínio</th>
          <th scope="col" className="text-right">API Shopify</th>
          <th scope="col">Auth</th>
          <th scope="col" className="text-right">Produtos</th>
          <th scope="col">Status</th>
          <th scope="col" className="text-right">Ações</th>
        </tr>
      </thead><tbody>{linhas.map(c => <LinhaConexao key={JSON.stringify([c.id, c.dominio, c.plataforma, !!c.cadastrada])} c={c} {...acoes} />)}</tbody>
    </table>
  </TabelaOperacao>;
}

function LinhaConexao({ c, onEdit, atualizar, autorizar }: Acoes & { c: Linha }) {
  const [modal, setModal] = useState<"remover" | "webhooks" | null>(null);
  const [edicao, setEdicao] = useState<{ rota: string; dados: DadosEdicao } | null>(null);
  const [ocupado, setOcupado] = useState(false);
  const [status, setStatus] = useState("");
  const [produtos, setProdutos] = useState("—");
  const [erro, setErro] = useState("");
  const [hooks, setHooks] = useState("");
  const caminho = caminhoConexoes + "/" + encodeURIComponent(c.dominio || "");
  const editar = () => onEdit(c.id, c.plataforma === "Site web" ? "Loja" : "Perfil");

  async function abrirEdicao() {
    setOcupado(true); setErro("");
    try {
      if (c.id) {
        const info = await api.getUserInfo(c.id);
        const app = info.logins?.shopify?.apps?.redirect;
        if (!app) throw new Error("Credenciais do Redirect não encontradas.");
        setEdicao({ rota: caminhoConexoes + "/perfis/" + encodeURIComponent(c.id), dados: {
          nome: info.nome_conexao || c.nome, formato: c.formato || c.formatoPerfil || "",
          domain: app.domain || "", client_id: app.client_id || "", client_secret: app.client_secret || "",
        } });
      } else {
        const rota = caminhoConexoes + "/manual/" + encodeURIComponent(c.dominio || "");
        setEdicao({ rota, dados: await request<DadosEdicao>(rota, { cache: "no-store" }) });
      }
    } catch (e) {
      setErro(e instanceof Error ? e.message : "Não foi possível abrir a conexão.");
    } finally { setOcupado(false); }
  }

  async function executar(acao: "teste" | "webhooks" | "remover") {
    setOcupado(true); setErro("");
    try {
      if (acao === "teste") {
        const r = await request<{ produtos: { count: number; precision: string } | null }>(caminho + "/consultar/teste", { method: "POST" });
        setStatus("Conectado"); setProdutos(r.produtos ? String(r.produtos.count) + (r.produtos.precision === "AT_LEAST" ? "+" : "") : "—");
      } else if (acao === "webhooks") {
        const r = await request<{ topicos: string[]; mais: boolean }>(caminho + "/consultar/webhooks", { method: "POST" });
        setHooks(r.topicos.length ? r.topicos.join("\n") + (r.mais ? "\nExibindo os primeiros 50." : "") : "Nenhum webhook cadastrado.");
      } else {
        await request(c.id ? caminhoConexoes + "/perfis/" + encodeURIComponent(c.id) : caminho, { method: "DELETE" });
        setModal(null); atualizar();
      }
    } catch (e) {
      setErro(e instanceof Error ? e.message : "Não foi possível concluir a ação.");
      if (acao === "teste") { setStatus("Falha no teste"); setProdutos("—"); }
    } finally { setOcupado(false); }
  }
  function botao(Icone: LucideIcon, rotulo: string, ativo: boolean, clicar: () => void) {
    return <button type="button" disabled={!ativo || ocupado} aria-label={rotulo + " · " + c.nome} title={rotulo}
      className={tema.botaoIcone + " disabled:opacity-35"} onClick={clicar}><Icone size={15} /></button>;
  }
  return <tr className="border-t border-[#ebedf1] hover:bg-[#fafbfd]">
    <th scope="row" className="font-semibold">{c.nome}{c.plataforma !== "Shopify" && <small className="block font-normal">{c.plataforma}</small>}</th>
    <td className="max-w-64 whitespace-normal break-words text-[#697180]">{c.dominio || "—"}</td>
    <td className="text-right tabular-nums">{c.versao || "—"}</td>
    <td>{c.cadastrada ? <span className="etiqueta-painel" data-cor="2">Autorizada</span> : c.plataforma === "Shopify" ?
      <button className={tema.botaoSecundario} onClick={() => c.redirect ? autorizar(c.id) : editar()}>
        {c.redirect ? "Autorizar" : "Configurar"}</button> : "—"}</td>
    <td className="text-right tabular-nums">{produtos}</td><td className="max-w-64 whitespace-normal break-words text-[#697180]" aria-live="polite">{ocupado && !modal ? "Testando…" : status || "Não testado"}
      {erro && !modal && <small role="alert" className="block text-[#bf3854]">{erro}</small>}</td>
    <td className="w-px whitespace-normal"><div className="flex items-center justify-end gap-2">
      {botao(Wifi, "Testar conexão", !!c.cadastrada, () => void executar("teste"))}
      {botao(Webhook, "Consultar webhooks", !!c.cadastrada, () => { setHooks(""); setModal("webhooks"); void executar("webhooks"); })}
      {botao(Pencil, "Editar", !!c.id || !!c.cadastrada, () => void abrirEdicao())}
      {botao(Trash2, "Remover conexão", !!c.id || !!c.cadastrada, () => { setErro(""); setModal("remover"); })}
    </div>
    {edicao && <NovaConexao fechar={() => setEdicao(null)} edicao={{ ...edicao, concluida: () => { setEdicao(null); setStatus(""); setProdutos("—"); atualizar(); } }} />}
    {modal && <ModalDoPainel title={modal === "remover" ? "Remover conexão" : "Webhooks"}
      tamanho={modal === "remover" ? "compacto" : "padrao"} onClose={() => { if (!ocupado) { setModal(null); setErro(""); } }}>
      <div className="corpo-modal campos-modal">
        {modal === "webhooks" && <p className="whitespace-pre-line">{ocupado ? "Consultando…" : hooks}</p>}
        {modal === "remover" && <p>Remover a conexão de {c.nome} ({c.dominio}) deste painel? {c.id && "O perfil e suas credenciais serão preservados."}</p>}
        {erro && <p role="alert">{erro}</p>}
      </div>
      {modal === "remover" && <footer className="rodape-modal">
        <button type="button" className={tema.botaoSecundario} disabled={ocupado} onClick={() => { setModal(null); setErro(""); }}>Cancelar</button>
        <button type="button" className={tema.botaoPerigo} disabled={ocupado} onClick={() => void executar(modal)}>Remover</button>
      </footer>}
    </ModalDoPainel>}
    </td></tr>;
}
