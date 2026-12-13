import { useEffect, useState } from "react";
import type { Profile } from "../lib/api";
import { crmApi } from "../lib/crmApi";
import { atualizarGrupos, groupsChanged, readGroups } from "../lib/localGroups";
import { PaginaDeMetas } from "./PaginaDeMetas";
import { PaginaDePessoas } from "./PaginaDePessoas";
import { QuadroDeTarefas } from "./QuadroDeTarefas";
import { ConvitesDeUsuarios } from "./ConvitesDeUsuarios";
import { EntrarNaConta, AlterarSenha, observarTroca } from "./EntrarNaConta";
import { MembrosPorGrupo } from "./MembrosPorGrupo";
import { Amigos } from "./Amigos";
import { NotificacoesDoPainel } from "./NotificacoesDoPainel";
import "../styles/painel.css";
import "../styles/quadros.css";

const paginas = ["Tarefas", "Metas", "Membros", "Convites", "Amigos", "Notificações"] as const;

export function PainelDoCrm({ perfis, fechar }: { perfis: Profile[]; fechar: () => void }) {
  const [pagina, abrir] = useState<(typeof paginas)[number]>("Tarefas");
  const [conta, identificar] = useState<Awaited<ReturnType<typeof crmApi.sessao>>["pessoa"]>(null);
  const [pessoas, listarPessoas] = useState<Awaited<ReturnType<typeof crmApi.listarPessoas>>["itens"]>([]);
  const [gerir, gerirGrupos] = useState(false);
  const [login, entrar] = useState(false);
  const [primeira, preparar] = useState(false);
  const [erro, avisar] = useState("");
  const [grupos, listar] = useState(readGroups);
  const [barra, setBarra] = useState<HTMLDivElement | null>(null);
  useEffect(() => {
    const atualizar = () => listar(readGroups());
    const cancelar = observarTroca();
    window.addEventListener(groupsChanged, atualizar);
    Promise.all([atualizarGrupos(), crmApi.sessao().then(s => identificar(s.pessoa))])
      .catch(() => avisar("Não consegui carregar a sessão ou os grupos."));
    return () => { cancelar(); window.removeEventListener(groupsChanged, atualizar); };
  }, []);
  return <div className="clocap h-screen overflow-auto bg-white text-gray-900">
    <header className="flex flex-wrap items-center gap-4 border-b p-4">
      <button onClick={fechar}>Voltar aos perfis</button>
      <nav aria-label="Seções do CRM" className="flex flex-wrap gap-3">{paginas.map(p =>
        <button key={p} aria-current={p === pagina ? "page" : undefined} onClick={() => abrir(p)}>{p}</button>
      )}</nav>
      <div ref={setBarra} />
      {conta && ["admin", "fundador"].includes(conta.papel) && <button onClick={() => crmApi.listarPessoas().then(r => { listarPessoas(r.itens); gerirGrupos(true); }).catch(() => avisar("Não consegui carregar os membros."))}>Grupos e contatos</button>}
      <button onClick={() => { preparar(false); entrar(true); }}>{conta && !conta.virtual ? conta.nome : "Entrar"}</button>
      {conta?.virtual && <button onClick={() => { preparar(true); entrar(true); }}>Criar primeiro fundador</button>}
    </header>
    {gerir && <MembrosPorGrupo pessoas={pessoas} local={grupos} fechar={() => gerirGrupos(false)} />}
    {erro && <p role="alert">{erro}</p>}
    {login && <EntrarNaConta primeira={primeira} trocar={!!conta && !conta.virtual} fechar={() => entrar(false)} />}
    {conta?.deve_trocar_senha && <AlterarSenha obrigatoria fechar={() => window.location.reload()} />}
    {pagina === "Tarefas" && <QuadroDeTarefas perfis={perfis} gruposDosPerfis={grupos.membership} usuarioId={conta?.id} onMetas={() => abrir("Metas")} />}
    {pagina === "Metas" && <PaginaDeMetas onTarefas={() => abrir("Tarefas")} />}
    {pagina === "Membros" && <PaginaDePessoas perfis={perfis} barra={barra} />}
    {pagina === "Convites" && <ConvitesDeUsuarios />}
    {pagina === "Amigos" && <Amigos />}
    {pagina === "Notificações" && <NotificacoesDoPainel aviso={null} podeMarcar={!!conta && !conta.virtual} onFechar={() => abrir("Tarefas")} />}
  </div>;
}
