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
  local: LocalGroups; pessoas: PessoaDoCrm[]; ator: Ator; busca: string; acoes: (p: PessoaDoCrm) => ReactNode;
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
    return (administrar || gerencia(grupo)) && <button type="button" className="flex items-center gap-1 text-[13px] font-medium text-[#1269d6]"
      aria-label={`Adicionar membro em ${[grupo, sub].filter(Boolean).join(" / ")}`}
      onClick={() => { escolher({ grupo, sub }); selecionar(""); setGestao(false); avisar(""); }}>
      <UserPlus size={15} />Adicionar membro
    </button>;
  }
  function membros(grupo: string, sub: string | null) {
    const lista = (local.members[grupo] ?? []).filter(m => sub ? m.subgrupos?.includes(sub) : m.raiz !== false).filter(m =>
      [nomes.get(emailKey(m.email)), m.email].some(v => v?.toLocaleLowerCase("pt-BR").includes(busca)));
    if (!lista.length) return <p className="mt-2 text-[13px] text-[#717885]">{sub ? "Nenhum membro neste subgrupo." :
      local.members[grupo]?.length ? "Os membros estão nos subgrupos abaixo." : "Nenhum membro neste grupo."}</p>;
    return <ul className="mt-2 flex flex-wrap items-start gap-2">{lista.map(m => {
      const p = pessoas.find(item => emailKey(item.email) === emailKey(m.email));
      return <li key={m.email} title={m.email}>{p ? <>{acoes(p)}
        {!sub && gerencia(grupo) && ["essencial", "operador", "leitor"].includes(p.papel) &&
          <button type="button" className="px-2 py-1 text-xs text-[#ba2831]" onClick={() => void retirar(p, grupo)}>Remover do grupo</button>}
      </> :
        <span className="etiqueta-painel">{nomes.get(emailKey(m.email)) || m.email}</span>}</li>;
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
  return <section className="bloco-painel mb-4">
    {dialogo}
    {!destino && erro && <p role="alert">{erro}</p>}
    <div className="barra-painel"><h2>Grupos</h2></div>
    <div className="grid gap-3 p-4 items-start md:grid-cols-2">{(grupoSelecionado ? [grupoSelecionado] : local.groups).map(grupo =>
      <details open key={JSON.stringify([grupo, subSelecionado])} className="rounded-xl border border-[#e4e7ed] p-4">
        <summary className="flex cursor-pointer list-none items-center gap-2">
          <h3 className="flex items-center gap-2 font-semibold"><Folder size={17}/>{grupo}</h3>
        </summary>
        <div className="mt-3 border-t border-[#e4e7ed] pt-3">
        {!subSelecionado && botao(grupo, null)}
        {!subSelecionado && !local.somenteSubgrupos?.includes(grupo) && membros(grupo, null)}
        {(subSelecionado ? [subSelecionado] : local.subdivisions[grupo] ?? []).map(sub => <div key={sub} className="mt-3 border-l-2 border-[#e4e7ed] pl-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h4 className="text-sm font-medium">{sub}</h4><ContagemDePerfis valor={contagem.pasta(grupo, sub)} />
          </div>{botao(grupo, sub)}{membros(grupo, sub)}
        </div>)}
      </div></details>)}</div>
    {destino && <ModalDoPainel title="Adicionar membro" onClose={() => { if (!salvando) escolher(null); }}>
      <form onSubmit={e => { e.preventDefault(); void adicionar(); }}>
        <div className="corpo-modal grid gap-3">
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
          <button className={tema.botaoPrimario} disabled={salvando || !candidatas.some(p => p.id === id)}>Adicionar</button>
        </footer>
      </form>
    </ModalDoPainel>}
  </section>;
}
