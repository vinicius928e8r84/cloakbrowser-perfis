import { CampoBusca } from "./CampoBusca";
import { rotuloDoPapel } from "../lib/papeisDaConta";
import type { Profile } from "../lib/api";
import { createPortal } from "react-dom";
import { SeletorDeGrupos } from "./SeletorDeGrupos";
import { GruposDaPaginaDePessoas } from "./GruposDaPaginaDePessoas";
import { AcoesDoMembro } from "./AcoesDoMembro";
import { useConfirmacao } from "./useConfirmacao";
import { atualizarGrupos, readGroups, emailKey, groupsChanged, type LocalGroups } from "../lib/localGroups";
import { useCallback, useEffect, useState } from "react";
import { crmApi, type PessoaDoCrm } from "../lib/crmApi";
import { FormularioDePessoa } from "./FormularioDePessoa";

export function PaginaDePessoas({ barra, perfis = [], grupoSelecionado, onGrupo }: { grupoSelecionado?: string; onGrupo?: (grupo: string) => void; barra?: HTMLElement | null; perfis?: Profile[] }) {
  const [ator, setAtor] = useState<Awaited<ReturnType<typeof crmApi.sessao>>["pessoa"]>();
  useEffect(() => { crmApi.sessao().then(s => setAtor(s.pessoa)).catch(() => setAtor(null)); }, []);
  const [pessoas, setPessoas] = useState<PessoaDoCrm[]>([]);
  const [excluindo, setExcluindo] = useState(false);
  const { confirmar, dialogo } = useConfirmacao();
  const [busca, setBusca] = useState("");
  const [carregando, setCarregando] = useState(true);
  const [erro, setErro] = useState("");
  const [formulario, setFormulario] = useState<{ pessoa: PessoaDoCrm | null } | null>(null);

  const carregar = useCallback(async () => {
    setErro("");
    try {
      const { itens } = await crmApi.listarPessoas();
      setPessoas(itens);
    } catch (falha) {
      setErro(falha instanceof Error ? falha.message : "Não consegui carregar os membros.");
    } finally {
      setCarregando(false);
    }
  }, []);

  useEffect(() => { void carregar(); }, [carregar]);

  const [local, setLocal] = useState(readGroups);
  const [grupoLocal, setGrupoLocal] = useState("");
  const filtro = grupoSelecionado ?? grupoLocal;
  const emailDoAtor = ator?.email && emailKey(ator.email);
  const convidados: LocalGroups["members"] = Object.fromEntries(local.groups.map(grupo => [
    grupo,
    (local.members[grupo] ?? []).filter(membro => membro.role !== "Dono" && (
      (membro.raiz !== false && !local.somenteSubgrupos?.includes(grupo))
      || local.subdivisions[grupo]?.some(sub => membro.subgrupos?.includes(sub))
    )),
  ]));
  const gruposComMembros = ator === undefined ? [] : local.groups.filter(grupo =>
    convidados[grupo]?.some(membro => emailKey(membro.email) !== emailDoAtor));
  const grupo = gruposComMembros.includes(filtro) ? filtro : "";
  const gruposVisiveis = grupo ? [grupo] : gruposComMembros;
  const emails = new Set(gruposVisiveis.flatMap(nome => (convidados[nome] ?? []).map(membro => emailKey(membro.email))));
  const [aviso, setAviso] = useState("");
  useEffect(() => {
    const atualizar = () => setLocal(readGroups());
    window.addEventListener(groupsChanged, atualizar);
    return () => window.removeEventListener(groupsChanged, atualizar);
  }, []);
  const termo = busca.trim().toLocaleLowerCase("pt-BR");
  const podeVerSemGrupo = !grupo && (!ator || ["admin", "fundador"].includes(ator.papel));
  const semGrupo = podeVerSemGrupo ? pessoas.filter(p => !Object.values(local.members).some(lista =>
    lista.some(m => emailKey(m.email) === emailKey(p.email)))) : [];
  const noFiltro = (email: string) => emails.has(emailKey(email));
  const corresponde = (p: PessoaDoCrm) => [p.nome, p.email, p.papel, rotuloDoPapel(p.papel)].some(v => v.toLocaleLowerCase("pt-BR").includes(termo));
  const editar = (pessoa: PessoaDoCrm) => setFormulario({ pessoa });
  async function excluir(p: PessoaDoCrm) {
    if (!await confirmar("Excluir membro?", `Excluir a conta de ${p.nome} (${p.email}) do painel inteiro? O cadastro, as sessões e os vínculos com todos os grupos serão apagados.`, "Excluir membro")) return;
    setExcluindo(true);
    setErro("");
    setAviso("");
    try {
      await crmApi.excluirMembro(p.email);
      setPessoas(lista => lista.filter(item => item.id !== p.id));
      setAviso("Membro excluído.");
      await atualizarGrupos();
    } catch (e) { setErro(e instanceof Error ? e.message : "Não consegui concluir a operação."); }
    finally { setExcluindo(false); }
  }
  const acoes = (p: PessoaDoCrm, retirar?: () => void) =>
    <AcoesDoMembro pessoa={p} retirar={retirar} ator={ator ?? null} ocupado={excluindo} editar={editar} excluir={excluir} />;
  return (
    <div className="pagina-painel pagina-equipe pagina-membros">
      {barra && createPortal(<SeletorDeGrupos apenasGrupos {...local} groups={gruposComMembros} profiles={perfis} group={grupo} subdivision={null}
          onSelect={onGrupo ?? setGrupoLocal} />, barra)}
      <header className="titulo-painel">
        <h1>Membros <span className="contagem">{grupo ? emails.size : pessoas.length}</span></h1>
      </header>
      <div className="barra-painel">
        <CampoBusca rotulo="Pesquisar membros" dica="Buscar membros" valor={busca} alterar={setBusca} />
      </div>
      {erro && <p role="alert">{erro}</p>}
      {aviso && <p role="status">{aviso}</p>}
      {carregando && <p role="status">Carregando membros…</p>}
      <GruposDaPaginaDePessoas perfis={perfis} local={local} grupos={gruposVisiveis} convidados={convidados} pessoas={pessoas} ator={ator ?? null} busca={termo} acoes={acoes} />
      {semGrupo.some(corresponde) && <section>
        <h2 className="titulo-organizacao">Sem grupo</h2>
        <ul className="ui-lista">
          {semGrupo.filter(corresponde).map(p => <li key={p.id} className="ui-linha">{acoes(p)}</li>)}
        </ul>
      </section>}
      {termo && !semGrupo.some(corresponde) && !pessoas.some(p => noFiltro(p.email) && corresponde(p)) && !local.users.some(u => noFiltro(u.email) && [u.name,u.email].some(v => v.toLowerCase().includes(termo))) && <p>Nenhum membro encontrado</p>}
      {dialogo}
      {formulario && (
        <FormularioDePessoa ator={ator ?? null} pessoa={formulario.pessoa} onFechar={() => setFormulario(null)} onSalvo={mensagem => { setFormulario(null); setAviso(mensagem ?? ""); void carregar(); }} />
      )}
    </div>
  );
}
