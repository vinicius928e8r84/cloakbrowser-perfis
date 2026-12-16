import { ContagemDePerfis, contarPerfis } from "./ContagemDePerfis";
import type { Profile } from "../lib/api";
import { useState, type ReactNode } from "react";
import { Folder, UserPlus } from "lucide-react";
import { adicionarPessoaAoGrupo, definirGestaoDoGrupo, emailKey, retirarPessoaDoGrupo, type LocalGroups } from "../lib/localGroups";
import { useConfirmacao } from "./useConfirmacao";
import { usePlano } from "../lib/planoDaConta";
import type { PessoaDoCrm } from "../lib/crmApi";
import { tema } from "../lib/temaClocap";
import { ModalDoPainel } from "./ModalDoPainel";

type Ator = { papel: string; id?: string; virtual?: boolean } | null;
type Destino = { grupo: string; sub: string | null };

export function GruposDaPaginaDePessoas({ perfis, local, grupoSelecionado, subSelecionado, pessoas, ator, busca, acoes }: {
  perfis: Profile[]; grupoSelecionado: string; subSelecionado: string | null;
  local: LocalGroups; pessoas: PessoaDoCrm[]; ator: Ator; busca: string; acoes: (p: PessoaDoCrm, retirar?: () => void) => ReactNode;
}) {
  const [destino, escolher] = useState<Destino | null>(null);
  const [id, selecionar] = useState("");
  const [salvando, salvar] = useState(false);
  const [gestao, setGestao] = useState(false);
  const [erro, avisar] = useState("");
  const { confirmar, dialogo } = useConfirmacao();
  const nomes = new Map(local.users.map(u => [emailKey(u.email), u.name]));
  for (const p of pessoas) nomes.set(emailKey(p.email), p.nome);
  const administrar = ator?.papel === "fundador";
  const { grupos_de_convite } = usePlano();
  const gerencia = (grupo: string) =>
    (ator?.papel === "plus" || ator?.papel === "admin") && (grupos_de_convite ?? local.gruposGerenciados)?.includes(grupo);
  const contagem = contarPerfis(perfis, local);
  const candidatas = destino ? pessoas.filter(p => {
    if (!administrar && !["essencial", "operador", "leitor"].includes(p.papel)) return false;
    if (!p.ativo || (p.id !== ator?.id && (p.papel === "fundador" ||
        (p.papel === "admin" && (ator?.virtual || ator?.papel !== "fundador"))))) return false;
    const membro = local.members[destino.grupo]?.find(m => emailKey(m.email) === emailKey(p.email));
    return !membro || (p.papel === "plus" && destino.sub === null)
      || (membro.raiz === false && (destino.sub === null || !membro.subgrupos?.includes(destino.sub)));
  }) : [];
  function botao(grupo: string, sub: string | null) {
    return (administrar || gerencia(grupo)) && <button type="button" className={sub ? tema.botaoIcone : tema.botaoSecundario}
      title={sub ? "Adicionar membro" : undefined}
      aria-label={`Adicionar membro em ${[grupo, sub].filter(Boolean).join(" / ")}`}
      onClick={() => { escolher({ grupo, sub }); selecionar(""); setGestao(false); avisar(""); }}>
      <UserPlus size={16} aria-hidden="true" />{!sub && "Adicionar membro"}
    </button>;
  }
  function membros(grupo: string, sub: string | null) {
    const lista = (local.members[grupo] ?? []).filter(m => sub ? m.subgrupos?.includes(sub) : m.raiz !== false).filter(m =>
      [nomes.get(emailKey(m.email)), m.email].some(v => v?.toLocaleLowerCase("pt-BR").includes(busca)));
    if (!lista.length) return busca ? null : <p className="mt-2 text-[13px] auxiliar-equipe">Nenhum membro neste subgrupo.</p>;
    return <ul className="membros-do-grupo">{lista.map(m => {
      const p = pessoas.find(item => emailKey(item.email) === emailKey(m.email));
      const podeRetirar = p && !sub && gerencia(grupo) && ["essencial", "operador", "leitor"].includes(p.papel);
      return <li key={m.email} title={m.email} className="ui-linha">
        {p ? acoes(p, podeRetirar ? () => void retirar(p, grupo) : undefined)
          : <span className="text-sm">{nomes.get(emailKey(m.email)) || m.email}</span>}
      </li>;
    })}</ul>;
  }
  async function retirar(pessoa: PessoaDoCrm, grupo: string) {
    if (!await confirmar("Remover do grupo?", `${pessoa.nome} perderá o acesso concedido por este grupo.`, "Remover")) return;
    avisar("");
    try { await retirarPessoaDoGrupo(pessoa.id, grupo); }
    catch (e) { avisar(e instanceof Error ? e.message : "Não consegui remover o membro."); }
  }
  async function adicionar() {
    if (!destino || !id) return;
    salvar(true);
    try {
      if (administrar && candidatas.find(p => p.id === id)?.papel === "plus" && destino.sub === null) {
        await definirGestaoDoGrupo(id, destino.grupo, gestao);
      } else await adicionarPessoaAoGrupo(id, destino.grupo, destino.sub);
      escolher(null);
    }
    catch (e) { avisar(e instanceof Error ? e.message : "Não consegui adicionar o membro."); }
    finally { salvar(false); }
  }
  const grupos = grupoSelecionado ? [grupoSelecionado] : local.groups;
  return <section className="mb-5">
    {dialogo}
    {!destino && erro && <p role="alert">{erro}</p>}
    {grupos.length > 0 && <>
      <h2 className="titulo-organizacao">Grupos</h2>
      <div className="ui-lista">{grupos.map(grupo => {
        const subs = subSelecionado ? [subSelecionado] : local.subdivisions[grupo] ?? [];
        const identificacao = <>
          <Folder size={17} aria-hidden="true" />
          <h3 className="min-w-0">{grupo}</h3>
        </>;
        const possuiMembros = !local.somenteSubgrupos?.includes(grupo) && local.members[grupo]?.some(m => m.raiz !== false);
        if (!subs.length && !possuiMembros) return (
          <div key={grupo} className="ui-linha flex-wrap">
            {identificacao}
            <span className="ui-resumo">Sem membros</span>
            {botao(grupo, null)}
          </div>
        );
        return <details open key={JSON.stringify([grupo, subSelecionado])} className="ui-expansivel">
          <summary>
            {identificacao}
            <span className="ui-resumo"><ContagemDePerfis valor={contagem.pasta(grupo)} /></span>
          </summary>
          <div>
            {!subSelecionado && botao(grupo, null)}
            {!subSelecionado && possuiMembros && membros(grupo, null)}
            {subs.map(sub => <div key={sub} className="subgrupo-equipe">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h4 className="text-sm font-medium">{sub}</h4><ContagemDePerfis valor={contagem.pasta(grupo, sub)} />{botao(grupo, sub)}
              </div>{membros(grupo, sub)}
            </div>)}
          </div>
        </details>;
      })}</div>
    </>}
    {destino && <ModalDoPainel className="modal-equipe" title="Adicionar membro" onClose={() => { if (!salvando) escolher(null); }}>
      <form onSubmit={e => { e.preventDefault(); void adicionar(); }}>
        <div className="corpo-modal campos-modal">
          <p className="font-semibold">{[destino.grupo, destino.sub].filter(Boolean).join(" / ")}</p>
          <p className="text-sm">{destino.sub ? "Este vínculo dá acesso somente a este subgrupo." : "Este vínculo dá acesso à pasta principal e a todos os subgrupos."}</p>
          <label><span className="label">Membro</span>
            <select className="input" required value={id} onChange={e => {
              const selecionada = candidatas.find(p => p.id === e.target.value);
              selecionar(e.target.value);
              setGestao(local.members[destino.grupo]?.some(m =>
                selecionada && emailKey(m.email) === emailKey(selecionada.email) && m.role === "Dono") ?? false);
            }}>
              <option value="">{candidatas.length ? "Selecione um membro" : "Nenhum membro disponível"}</option>
              {candidatas.map(p => <option value={p.id} key={p.id}>{p.nome} ({p.email})</option>)}
            </select>
          </label>
          {administrar && destino.sub === null && candidatas.find(p => p.id === id)?.papel === "plus" && <label className="flex items-center gap-2 text-sm">
            <input type="checkbox" checked={gestao} onChange={e => setGestao(e.target.checked)} /> Pode gerenciar este grupo
          </label>}
          {erro && <p role="alert">{erro}</p>}
        </div>
        <footer className="rodape-modal">
          <button type="button" className={tema.botaoSecundario} disabled={salvando} onClick={() => escolher(null)}>Cancelar</button>
          <button type="submit" className={tema.botaoPrimario} disabled={salvando || !candidatas.some(p => p.id === id)}><UserPlus size={16} aria-hidden="true" />Adicionar</button>
        </footer>
      </form>
    </ModalDoPainel>}
  </section>;
}
