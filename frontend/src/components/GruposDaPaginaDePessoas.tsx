import { ContagemDePerfis, contarPerfis } from "./ContagemDePerfis";
import type { Profile } from "../lib/api";
import { useState, type ReactNode } from "react";
import { Folder, UserPlus } from "lucide-react";
import { adicionarPessoaAoGrupo, emailKey, retirarPessoaDoGrupo, type LocalGroups, type PermissaoDePerfis } from "../lib/localGroups";
import { useConfirmacao } from "./useConfirmacao";
import { usePlano } from "../lib/planoDaConta";
import type { PessoaDoCrm } from "../lib/crmApi";
import { tema } from "../lib/temaClocap";
import { ModalDoPainel } from "./ModalDoPainel";
import { PermissaoDosPerfis, rotulosDasPermissoes } from "./PermissaoDosPerfis";

type Ator = { papel: string; id?: string; virtual?: boolean } | null;
type Destino = { grupo: string; sub: string | null };
type GrupoEncontrado = { nome: string; completo: boolean; membros: LocalGroups["members"][string] };

export function GruposDaPaginaDePessoas({ perfis, local, grupos, busca, nomes, pessoas, ator, acoes }: {
  perfis: Profile[]; grupos: GrupoEncontrado[]; busca: string; nomes: Map<string, string>;
  local: LocalGroups; pessoas: PessoaDoCrm[]; ator: Ator; acoes: (p: PessoaDoCrm, retirar?: () => void) => ReactNode;
}) {
  const [destino, escolher] = useState<Destino | null>(null);
  const [id, selecionar] = useState("");
  const [salvando, salvar] = useState(false);
  const [gestao, setGestao] = useState(false);
  const [permissao, setPermissao] = useState<PermissaoDePerfis>("ver");
  const [erro, avisar] = useState("");
  const { confirmar, dialogo } = useConfirmacao();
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
      || (destino.sub === null ? membro.raiz === false : !membro.subgrupos?.includes(destino.sub));
  }) : [];
  const papel = candidatas.find(p => p.id === id)?.papel;
  const podeDelegar = administrar && destino?.sub === null && papel === "plus";
  function botao(grupo: string, sub: string | null) {
    return (administrar || gerencia(grupo)) && <button type="button" className={sub ? tema.botaoIcone : `${tema.botaoIcone} adicionar-membro-grupo`}
      title="Adicionar membro"
      aria-label={`Adicionar membro em ${[grupo, sub].filter(Boolean).join(" / ")}`}
      onClick={() => { escolher({ grupo, sub }); selecionar(""); setGestao(false); setPermissao("ver"); avisar(""); }}>
      <UserPlus size={16} aria-hidden="true" />
    </button>;
  }
  function membros(grupo: string, sub: string | null, lista: GrupoEncontrado["membros"]) {
    if (!lista.length) return <p className="mt-2 text-[13px] auxiliar-equipe">Nenhum membro nesta pasta.</p>;
    return <ul className="membros-do-grupo">{lista.map(m => {
      const p = pessoas.find(item => emailKey(item.email) === emailKey(m.email));
      const nivel = (sub ? m.permissoesDasPastas?.[sub] : undefined) ?? m.permissaoPerfis;
      const podeRetirar = p && !sub && gerencia(grupo) && ["essencial", "operador", "leitor"].includes(p.papel);
      return <li key={m.email} title={m.email} className="ui-linha">
        {p ? acoes(p, podeRetirar ? () => void retirar(p, grupo) : undefined)
          : <span className="text-sm">{nomes.get(emailKey(m.email)) || m.email}</span>}
        {nivel && nivel !== "usar" && <small>{rotulosDasPermissoes[nivel]}</small>}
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
      await adicionarPessoaAoGrupo(id, destino.grupo, destino.sub,
        papel === "leitor" ? "ver" : permissao, podeDelegar ? gestao : undefined);
      escolher(null);
    }
    catch (e) { avisar(e instanceof Error ? e.message : "Não consegui adicionar o membro."); }
    finally { salvar(false); }
  }
  return <section className="mb-5">
    {dialogo}
    {!destino && erro && <p role="alert">{erro}</p>}
    {grupos.length > 0 && <>
      <h2 className="titulo-organizacao">Grupos</h2>
      <div className="grid gap-[var(--ui-espaco-campo)]">{grupos.map(({ nome: grupo, completo, membros: encontrados }) => {
        const raiz = local.somenteSubgrupos?.includes(grupo) ? [] : encontrados.filter(m => m.raiz !== false);
        const pastas = (local.subdivisions[grupo] ?? []).map(sub => ({
          sub, lista: encontrados.filter(m => m.subgrupos?.includes(sub)),
        })).filter(({ lista }) => completo || lista.length > 0);
        return <div key={JSON.stringify([grupo, busca])} className="ui-lista grupo-de-membros">
          <details open className="ui-expansivel">
            <summary>
              <Folder size={17} aria-hidden="true" />
              <h3 className="min-w-0">{grupo}</h3>
              <span className="ui-resumo"><ContagemDePerfis valor={contagem.pasta(grupo)} /></span>
            </summary>
            <div>
              {raiz.length > 0 && membros(grupo, null, raiz)}
              {pastas.map(({ sub, lista }) => <div key={sub} className="subgrupo-equipe">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <h4 className="text-sm font-medium">{sub}</h4><ContagemDePerfis valor={contagem.pasta(grupo, sub)} />{botao(grupo, sub)}
                </div>{membros(grupo, sub, lista)}
              </div>)}
            </div>
          </details>
          {botao(grupo, null)}
        </div>;
      })}</div>
    </>}
    {destino && <ModalDoPainel className="modal-equipe" title="Adicionar membro" onClose={() => { if (!salvando) escolher(null); }}>
      <form onSubmit={e => { e.preventDefault(); void adicionar(); }}>
        <div className="corpo-modal campos-modal">
          <p className="font-semibold">{[destino.grupo, destino.sub].filter(Boolean).join(" / ")}</p>
          <p className="text-sm">{destino.sub ? "Este vínculo dá acesso somente a esta pasta." : "Este vínculo dá acesso a todas as pastas do grupo."}</p>
          <label><span className="label">Membro</span>
            <select className="input" required value={id} onChange={e => {
              const selecionada = candidatas.find(p => p.id === e.target.value);
              selecionar(e.target.value);
              setPermissao(local.members[destino.grupo]?.find(m =>
                selecionada && emailKey(m.email) === emailKey(selecionada.email))?.permissaoPerfis ?? "ver");
              setGestao(local.members[destino.grupo]?.some(m =>
                selecionada && emailKey(m.email) === emailKey(selecionada.email) && m.role === "Dono") ?? false);
            }}>
              <option value="">{candidatas.length ? "Selecione um membro" : "Nenhum membro disponível"}</option>
              {candidatas.map(p => <option value={p.id} key={p.id}>{p.nome} ({p.email})</option>)}
            </select>
          </label>
          <PermissaoDosPerfis valor={permissao} mudar={setPermissao} papel={papel} pasta={!!destino.sub} />
          {podeDelegar && <label className="flex items-center gap-2 text-sm">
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
