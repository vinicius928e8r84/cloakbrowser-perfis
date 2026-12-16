import { CampoBusca } from "./CampoBusca";
import type { Profile } from "../lib/api";
import { createPortal } from "react-dom";
import { SeletorDeGrupos } from "./SeletorDeGrupos";
import { GruposDaPaginaDePessoas } from "./GruposDaPaginaDePessoas";
import { AcoesDoMembro } from "./AcoesDoMembro";
import { useConfirmacao } from "./useConfirmacao";
import { atualizarGrupos, readGroups, emailKey, groupsChanged, type LocalGroups } from "../lib/localGroups";
import { useCallback, useEffect, useState } from "react";
import { amizadesAlteradas, crmApi, type PessoaDoCrm } from "../lib/crmApi";
import { usePlano } from "../lib/planoDaConta";
import { FormularioDePessoa } from "./FormularioDePessoa";

function normalizarBusca(texto: string) {
  return texto.normalize("NFD").replace(/\p{M}/gu, "").toLocaleLowerCase("pt-BR");
}

export function PaginaDePessoas({ barra, perfis = [], grupoSelecionado, onGrupo }: { grupoSelecionado?: string; onGrupo?: (grupo: string) => void; barra?: HTMLElement | null; perfis?: Profile[] }) {
  const [ator, setAtor] = useState<Awaited<ReturnType<typeof crmApi.sessao>>["pessoa"]>();
  useEffect(() => { crmApi.sessao().then(s => setAtor(s.pessoa)).catch(() => setAtor(null)); }, []);
  const [amigos, setAmigos] = useState<PessoaDoCrm[]>([]);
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
      const [vinculados, amizades] = await Promise.all([crmApi.listarPessoas("membros"), crmApi.listarPessoas("amigos")]);
      setPessoas(vinculados.itens);
      setAmigos(amizades.itens);
    } catch (falha) {
      setErro(falha instanceof Error ? falha.message : "Não consegui carregar os membros.");
    } finally {
      setCarregando(false);
    }
  }, []);

  useEffect(() => {
    void carregar();
    window.addEventListener(amizadesAlteradas, carregar);
    return () => window.removeEventListener(amizadesAlteradas, carregar);
  }, [carregar]);

  const [local, setLocal] = useState(readGroups);
  const [grupoLocal, setGrupoLocal] = useState("");
  const filtro = grupoSelecionado ?? grupoLocal;
  const emailDoAtor = ator?.email && emailKey(ator.email);
  const { grupos_de_convite } = usePlano();
  const podeAdicionar = (grupo: string) => !!ator && !ator.virtual && (
    ator.papel === "fundador" || (grupos_de_convite ?? local.gruposGerenciados)?.includes(grupo) === true);
  const convidados: LocalGroups["members"] = Object.fromEntries(local.groups.map(grupo => [
    grupo,
    (local.members[grupo] ?? []).filter(membro => membro.role !== "Dono" && emailKey(membro.email) !== emailDoAtor && (
      (membro.raiz !== false && !local.somenteSubgrupos?.includes(grupo))
      || local.subdivisions[grupo]?.some(sub => membro.subgrupos?.includes(sub))
    )),
  ]));
  const gruposComMembros = ator === undefined ? [] : local.groups.filter(grupo =>
    convidados[grupo]?.length || podeAdicionar(grupo));
  const grupo = gruposComMembros.includes(filtro) ? filtro : "";
  const gruposVisiveis = grupo ? [grupo] : gruposComMembros;
  const [aviso, setAviso] = useState("");
  useEffect(() => {
    const atualizar = () => setLocal(readGroups());
    window.addEventListener(groupsChanged, atualizar);
    return () => window.removeEventListener(groupsChanged, atualizar);
  }, []);
  const termo = normalizarBusca(busca.trim());
  const corresponde = (texto: string) => normalizarBusca(texto).includes(termo);
  const nomes = new Map(local.users.map(u => [emailKey(u.email), u.name]));
  const cadastrados = [...pessoas, ...amigos];
  for (const pessoa of cadastrados) nomes.set(emailKey(pessoa.email), pessoa.nome);
  const resultados = gruposVisiveis.map(nome => {
    const completo = !termo || (!grupo && corresponde(nome));
    const membros = convidados[nome] ?? [];
    return {
      nome,
      completo,
      membros: completo ? membros : membros.filter(membro =>
        corresponde(membro.email) || corresponde(nomes.get(emailKey(membro.email)) ?? "")),
    };
  }).filter(resultado => resultado.membros.length > 0 || (!termo && podeAdicionar(resultado.nome)));
  const semVinculo = grupo ? [] : amigos.filter(p =>
    p.id !== ator?.id && !Object.values(local.members).some(lista =>
      lista.some(m => emailKey(m.email) === emailKey(p.email))));
  const semGrupo = semVinculo.filter(p => corresponde(p.nome) || corresponde(p.email));
  const total = new Set([
    ...gruposVisiveis.flatMap(nome => (convidados[nome] ?? []).map(m => emailKey(m.email))),
    ...semVinculo.map(p => emailKey(p.email)),
  ]).size;
  const editar = (pessoa: PessoaDoCrm) => setFormulario({ pessoa });
  async function excluir(p: PessoaDoCrm) {
    if (!await confirmar("Excluir membro?", `Excluir a conta de ${p.nome} (${p.email}) do painel inteiro? O cadastro, as sessões e os vínculos com todos os grupos serão apagados.`, "Excluir membro")) return;
    setExcluindo(true);
    setErro("");
    setAviso("");
    try {
      await crmApi.excluirMembro(p.email);
      setPessoas(lista => lista.filter(item => item.id !== p.id));
      setAmigos(lista => lista.filter(item => item.id !== p.id));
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
        <h1>Membros <span className="contagem">{total}</span></h1>
      </header>
      <div className="barra-painel">
        <CampoBusca rotulo={grupo ? "Pesquisar membros" : "Pesquisar membros ou grupos"}
          dica={grupo ? "Buscar por nome ou e-mail" : "Buscar membro ou grupo"} valor={busca} alterar={setBusca} />
      </div>
      {erro && <p role="alert">{erro}</p>}
      {aviso && <p role="status">{aviso}</p>}
      {carregando && <p role="status">Carregando membros…</p>}
      <GruposDaPaginaDePessoas perfis={perfis} local={local} grupos={resultados} busca={termo} nomes={nomes} pessoas={cadastrados} amigos={amigos} ator={ator ?? null} podeAdicionar={podeAdicionar} acoes={acoes} />
      {semGrupo.length > 0 && <section>
        <h2 className="titulo-organizacao">Sem grupo</h2>
        <ul className="ui-lista">
          {semGrupo.map(p => <li key={p.id} className="ui-linha">{acoes(p)}</li>)}
        </ul>
      </section>}
      {!termo && !carregando && !erro && total === 0 && <p>Adicione amigos em Configurações → Amigos.</p>}
      {termo && !carregando && !resultados.length && !semGrupo.length &&
        <p>{grupo ? "Nenhum membro encontrado" : "Nenhum grupo ou membro encontrado"}</p>}
      {dialogo}
      {formulario && (
        <FormularioDePessoa ator={ator ?? null} pessoa={formulario.pessoa} onFechar={() => setFormulario(null)} onSalvo={mensagem => { setFormulario(null); setAviso(mensagem ?? ""); void carregar(); }} />
      )}
    </div>
  );
}
