import { rotuloDoPapel } from "../lib/papeisDaConta";
import { MenuDeAcoes } from "./MenuDeAcoes";
import { useEffect, useState, type FormEvent } from "react";
import { createPortal } from "react-dom";
import { PerfilDoConvidado, type IdentificacaoConvite } from "./PerfilDoConvidado";
import { UserRound, Trash2, ShieldCheck } from "lucide-react";
import { crmApi, type PessoaDoCrm } from "../lib/crmApi";
import { request } from "../lib/api";
import { useConfirmacao } from "./useConfirmacao";
import { atualizarGrupos, emailKey, readGroups } from "../lib/localGroups";
import { usePlano } from "../lib/planoDaConta";
import { tema } from "../lib/temaClocap";

import { PermissoesDoConvite, resumoDasPermissoes, type PermissoesRegistradas } from "./PermissoesDoConvite";

type Convite = { convidadoPor?: IdentificacaoConvite | null; papel?: string; gerenciavel?: boolean; podeCancelar?: boolean; nome?: string; codigo?: string; email: string; criadoEm: string; estado: "pendente" | "cadastrado"; permissoes?: PermissoesRegistradas };
const chave = "clocap.convites.pendentes.v1";
function ler(): Convite[] {
  try {
    const dados: unknown = JSON.parse(localStorage.getItem(chave) ?? "[]");
    if (!Array.isArray(dados)) return [];
    const convites: Convite[] = dados.filter((item): item is Convite => !!item && typeof item.email === "string"
      && typeof item.criadoEm === "string" && item.estado === "pendente");
    return convites;
  } catch { return []; }
}

export function ConvitesDeUsuarios() {
  const { plano } = usePlano();
  const [ator, setAtor] = useState("");
  const [grupos, setGrupos] = useState<string[]>([]);
  const [grupo, setGrupo] = useState("");
  const conviteDeGrupo = ator === "plus" || ator === "admin";

  const [perfil, setPerfil] = useState<Convite | null>(null);
  const [privilegiados, setPrivilegiados] = useState<Convite[]>([]);
  const [contas, setContas] = useState<PessoaDoCrm[]>([]);
  const [criando, setCriando] = useState(false);
  useEffect(() => {
    crmApi.sessao().then(({ pessoa }) => {
      if (pessoa && !pessoa.virtual) setAtor(pessoa.papel);
      if (pessoa && !pessoa.virtual && ["plus", "admin"].includes(pessoa.papel)) {
        void request<{ grupos_de_convite: string[] }>("/api/faturamento")
          .then(dados => setGrupos(dados.grupos_de_convite ?? [])).catch(() => {});
      }
    }).catch(() => {});
    if (ler().length) crmApi.listarPessoas().then(({ itens }) => setContas(itens ?? [])).catch(() => {});
    request<Convite[]>("/api/convidados/privilegiados").then(itens => {
      if (Array.isArray(itens)) setPrivilegiados(itens);
    }).catch(() => {});
  }, []);
  const [nome, setNome] = useState("");
  const [editando, setEditando] = useState<Convite | null>(null);
  const [excluindo, setExcluindo] = useState(false);
  const { confirmar, dialogo } = useConfirmacao();
  const [email, setEmail] = useState("");
  const [convites, setConvites] = useState(ler);
  const [permissoes, setPermissoes] = useState<PermissoesRegistradas | null>(null);
  const [editarPermissoes, setEditarPermissoes] = useState(false);
  const destinoAtual = emailKey(email);
  const emailValido = /^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(destinoAtual);
  const papel = permissoes?.papel ?? "operador";
  const registradas = !!permissoes && permissoes.email === destinoAtual;
  const [erro, setErro] = useState("");
  const [aviso, setAviso] = useState("");
  function gravar(lista: Convite[]) {
    localStorage.setItem(chave, JSON.stringify(lista));
    setConvites(lista);
  }
  async function cancelar(convite: Convite) {
    if (!convite.codigo || !await confirmar("Cancelar convite?", "O código deixa de funcionar e a vaga volta a ficar disponível.", "Cancelar convite")) return;
    try {
      await request(`/api/convidados/privilegiados/${encodeURIComponent(convite.codigo)}`, { method: "DELETE" });
      setPrivilegiados(lista => lista.filter(c => c.codigo !== convite.codigo));
      setAviso("Convite cancelado.");
    } catch (e) { setErro(e instanceof Error ? e.message : "Não consegui cancelar o convite."); }
  }
  async function excluir(convite: Convite) {
    if (!await confirmar("Excluir usuário?", "Excluir " + convite.email + " do Clocap Browser? O código, as permissões, o cadastro, as sessões e os vínculos desse usuário serão apagados.", "Excluir usuário")) return;
    setExcluindo(true);
    setErro(""); setAviso("");
    try {
      await request("/api/convidados/excluir-cadastro", { method: "POST", body: JSON.stringify({ email: convite.email }) });
      setPrivilegiados(lista => lista.filter(c => c.email !== convite.email));
      gravar(ler().filter(c => c.email !== convite.email));
      await atualizarGrupos().catch(() => {});
      setAviso("Usuário excluído.");
    } catch (e) { setErro(e instanceof Error ? e.message : "Não consegui excluir o usuário."); }
    finally { setExcluindo(false); }
  }
  async function salvarEdicao(permissoes: PermissoesRegistradas) {
    if (!editando) return;
    try {
      if (editando.papel === "operador") {
        await request("/api/convidados/privilegiados/permissoes", { method: "PUT", body: JSON.stringify({ ...(editando.estado === "cadastrado" ? { email: editando.email } : { codigo: editando.codigo }), permissoes }) });
        setPrivilegiados(lista => lista.map(c => c.email === editando.email ? { ...c, permissoes } : c));
        setAviso("Permissões salvas."); setErro(""); setEditando(null);
        return;
      }
      const lista = ler();
      if (!lista.some(c => c.email === editando.email && c.codigo === editando.codigo)) throw Error("O convite mudou. Reabra a lista.");
      gravar(lista.map(c => c.email === editando.email ? { ...c, permissoes } : c));
      setAviso("Permissões salvas."); setErro("");
    } catch { setErro("Não consegui atualizar este convite."); }
    setEditando(null);
  }
  async function convidar(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setErro(""); setAviso("");
    const destino = emailKey(email);
    if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(destino)) return setErro("Informe um e-mail válido.");
    if (criando) return;
    if (conviteDeGrupo ? !grupo : !registradas) return setErro(conviteDeGrupo ? "Selecione o grupo." : "Registre as permissões deste usuário antes de convidar.");
    if (!conviteDeGrupo && ler().some(c => c.email === destino)) return setErro("Este e-mail já está em Convidados.");
    setCriando(true);
    try {
      const dados = conviteDeGrupo ? { email: destino, grupo, papel: "operador" } : { nome, email: destino, papel, permissoes };
      const novo = await request<Convite>("/api/convidados/privilegiados", { method: "POST", body: JSON.stringify(dados) });
      setPrivilegiados(lista => [...lista, { ...novo, gerenciavel: !conviteDeGrupo && papel !== "fundador" }]);
      setEmail(""); setNome(""); setPermissoes(null);
      setAviso(conviteDeGrupo ? "Convite disponível na conta do membro." : "Convite criado. Código: " + novo.codigo);
    } catch (e) { setErro(e instanceof Error ? e.message : "Não foi possível criar o convite."); }
    finally { setCriando(false); }
  }
  if (plano === "essencial" || (ator !== "fundador" && !conviteDeGrupo)) return null;
  const locais = conviteDeGrupo ? [] : convites.filter(c => !privilegiados.some(p => emailKey(p.email) === emailKey(c.email)));
  const convidados = [...locais, ...privilegiados];
  return <section className="space-y-3">
    <h3 className="ui-titulo-ajuste">{conviteDeGrupo ? "Convidar membro para um grupo" : "Convidar usuário"}</h3>
    <div className="ui-lista">
      <div className="ui-conteudo-ajuste space-y-3">
        <form onSubmit={convidar} className="space-y-4">
          <div className="dupla-campos">
            {!conviteDeGrupo && <label className={tema.rotulo}>Nome do convidado
              <input className={tema.campo} required maxLength={120} pattern=".*\S.*" value={nome} onChange={e => setNome(e.target.value)} />
            </label>}
            <label className={tema.rotulo}>E-mail do convidado
              <input className={tema.campo} type="email" autoComplete="email" required maxLength={254} value={email} onChange={e => { setEmail(e.target.value); if (emailKey(e.target.value) !== destinoAtual) setPermissoes(null); setErro(""); setAviso(""); }} placeholder="nome@exemplo.com" />
            </label>
            {conviteDeGrupo && <label className={tema.rotulo}>Grupo
              <select className={tema.campo} value={grupo} required onChange={e => setGrupo(e.target.value)}>
                <option value="">Selecione um grupo</option>
                {grupos.map(nome => <option key={nome}>{nome}</option>)}
              </select>
            </label>}
          </div>
          <div className="ui-acoes-ajuste">
            {!conviteDeGrupo && <button type="button" className={tema.botaoSecundario} disabled={!emailValido} aria-haspopup="dialog" onClick={() => setEditarPermissoes(true)}>Permissões</button>}
            <button className={tema.botaoPrimario} disabled={criando || !emailValido || (conviteDeGrupo ? !grupo : !registradas)}>Convidar</button>
          </div>
        </form>
        <p className="ui-contexto-ajuste">{conviteDeGrupo ? "Convide um amigo que já aceitou sua solicitação em Configurações → Amigos." : registradas ? `Permissões registradas: ${resumoDasPermissoes(permissoes)}.` : "Informe o e-mail e registre as permissões para habilitar o convite."}</p>
        {editarPermissoes && <PermissoesDoConvite ator={ator} email={destinoAtual} atual={permissoes} fechar={() => setEditarPermissoes(false)} registrar={dados => { setPermissoes(dados); setEditarPermissoes(false); setErro(""); }} />}
        {erro && <p role="alert" className="text-sm text-red-700">{erro}</p>}
        {aviso && <p role="status" className="text-sm text-green-700">{aviso}</p>}
      </div>
      <details open={!!convidados.length} className="ui-expansivel">
        <summary><span>Convidados</span><span className="ui-resumo">{convidados.length}</span></summary>
        <div>
          {!convidados.length && <p className="ui-contexto-ajuste">Nenhum convidado.</p>}
          <ul className="ui-convidados">{convidados.map(c => {
            const conta = locais.includes(c) ? contas.find(p => emailKey(p.email) === emailKey(c.email)) : undefined;
            const cargo = conta?.papel ?? (c.estado === "cadastrado" ? c.papel : undefined);
            const protegido = cargo === "fundador" || (cargo === "admin" && ator !== "fundador");
            const gerenciavel = !protegido && (!c.papel || c.gerenciavel);
            const nomeExibido = conta?.nome || c.nome || readGroups().users.find(u => emailKey(u.email) === c.email)?.name || "Nome não informado";
            return <li key={c.email} className="ui-linha">
              <div className="min-w-0"><strong>{nomeExibido}</strong><p className="break-all">{c.email}</p></div>
              <span className="etiqueta-painel" data-cor="5">{cargo ? rotuloDoPapel(cargo) : "Pendente"}</span>
              <MenuDeAcoes classe="ml-auto" rotulo={"Opções de " + c.email} desativado={excluindo} itens={[
                { title: "Ver perfil", icon: UserRound, action: () => setPerfil({ ...c, nome: nomeExibido, papel: cargo ?? c.papel ?? c.permissoes?.papel ?? "operador" }) },
                ...(gerenciavel && (!(cargo ?? c.papel) || (cargo ?? c.papel) === "operador") ? [{ title: "Editar permissões", icon: ShieldCheck, action: () => setEditando(c) }] : []),
                ...(gerenciavel ? [{ title: "Excluir usuário", icon: Trash2, perigo: true, separador: true, action: () => excluir(c) }] : []),
                ...(c.podeCancelar ? [{ title: "Cancelar convite", icon: Trash2, perigo: true, separador: !gerenciavel, action: () => cancelar(c) }] : []),
              ]} />
            </li>;
          })}</ul>
        </div>
      </details>
    </div>
    {perfil && createPortal(<PerfilDoConvidado convite={perfil} fechar={() => setPerfil(null)} />, document.body)}
    {editando && <PermissoesDoConvite editando email={editando.email} atual={editando.permissoes ?? { email: editando.email, acessos: [], registradoEm: editando.criadoEm }} registrar={salvarEdicao} fechar={() => setEditando(null)} />}
    {dialogo}
  </section>;
}
