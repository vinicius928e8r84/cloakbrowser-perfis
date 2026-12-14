import { moverPerfil } from "../lib/moverPerfil";
import { aoCriarGrupo } from "../lib/criarGrupo";
import { useConfirmacao } from "./useConfirmacao";
import { NotificacoesDoPainel } from "./NotificacoesDoPainel";
import { useListaDePerfis } from "../hooks/useListaDePerfis";
import type { AbaDoPerfil, EditorDePerfil, Destino } from "../lib/perfilEmEdicao";
import { ArrowUpDown, Plus } from "lucide-react";
import { useEffect, useState, type ReactNode } from "react";
import { api, request, type Profile, type ProfileCreateData } from "../lib/api";
import { LinhaDaHome } from "./LinhaDaHome";
import type { ItemDoLote } from "../lib/loteApi";
import { SettingsPanel, type SettingsPanelProps } from "./SettingsPanel";
import { ListaDeGrupos, SeletorDeGrupos } from "./SeletorDeGrupos";
import { PaginaDoPerfil } from "./PaginaDoPerfil";
import { ConteudoDaSecao } from "./ConteudoDaSecao";
import { BarraSuperior } from "./BarraSuperior";
import { BarraDaLista } from "./BarraDaLista";
import { RodapeDaLista } from "./RodapeDaLista";
import { DialogosDaHome } from "./DialogosDaHome";
import { SincronizarGrupos } from "./SincronizarGrupos";
import { useIndicadorDeAvisos } from "../hooks/useIndicadorDeAvisos";
import { useResumoDoPainel } from "../hooks/useResumoDoPainel";
import { tema } from "../lib/temaClocap";
import { crmApi } from "../lib/crmApi";
import { avisarTroca, caminhoDoLogin } from "./EntrarNaConta";
import { SeletorDeOperacoesDaSecao } from "./SeletorDeOperacoes";
import { acessivelNoEssencial, itensSync, itensMarketing, MenuDaHome, type SecaoDaHome } from "./MenuDaHome";
import { usePlano } from "../lib/planoDaConta";
import { atualizarGrupos, general, groupsChanged, readGroups, saveGroups, type LocalGroups } from "../lib/localGroups";

import { ProfileTagDialog } from "./ProfileTagDialog";

interface Props {
  nativo?: boolean;
  detalhe?: ReactNode;
  fecharDetalhe?: () => void;
  profiles: Profile[];
  lote: { itens: Record<string, ItemDoLote>; ativo: boolean; iniciar: import("../lib/loteApi").IniciarLote };
  notification: string | null;
  tools: ReactNode;
  onNew: (destino: Destino) => void;
  onSettings: () => void;
  ajustes?: SettingsPanelProps;
  onQuit?: () => void;
  onLogout?: () => void;
  onEdit: (id: string, aba?: AbaDoPerfil) => void;
  onView: (id: string) => void;
  onToggleRun: (profile: Profile) => Promise<void>;
  onWarmup: (id: string) => Promise<void>;
  onArchive: (id: string) => Promise<void>;
  onPurged?: () => Promise<void>;
  onRestore: (id: string) => Promise<void>;
  onDuplicate: (id: string, includeBrowserState: boolean) => Promise<Profile | undefined>;
  onReset: (id: string) => Promise<void>;
  update: (id: string, data: Partial<ProfileCreateData>) => Promise<Profile | undefined>;
  editor?: EditorDePerfil;
}

export function HomePerfis(props: Props) {
  const essencial = usePlano().plano === "essencial";
  const { confirmar, dialogo } = useConfirmacao();
  const [section, setSection] = useState<SecaoDaHome>("Overview");
  const [local, setLocal] = useState(readGroups);
  useEffect(() => {
    const refresh = () => setLocal(readGroups());
    window.addEventListener(groupsChanged, refresh);
    return () => window.removeEventListener(groupsChanged, refresh);
  }, []);
  const [grupoMembros, setGrupoMembros] = useState("");
  const [grupoMetas, setGrupoMetas] = useState("");
  const grupoDasMetas = local.groups.includes(grupoMetas) ? grupoMetas : "";
  const [grupoTarefas, setGrupoTarefas] = useState("");
  const grupoDoQuadro = local.groups.includes(grupoTarefas) ? grupoTarefas : "";
  const [gruposAtivos, setGruposAtivos] = useState(false);
  const [pasta, setPasta] = useState<Destino>({ grupo: "", subdivisao: null });
  const [pastaLixeira, setPastaLixeira] = useState<Destino | null>(null);
  const trash = pastaLixeira !== null;
  const selecionada = pastaLixeira ?? pasta;
  const group = gruposAtivos || trash ? selecionada.grupo : "";
  const subdivision = gruposAtivos || trash ? selecionada.subdivisao : null;
  const [directIp, setDirectIp] = useState<string | null>(null);
  const [notifications, setNotifications] = useState(false);
  const [tagEditor, setTagEditor] = useState<{ profileId?: string } | null>(null);
  const [duplicateId, setDuplicateId] = useState<string | null>(null);
  const [descriptionId, setDescriptionId] = useState<string | null>(null);
  const [moving, setMoving] = useState<string | null>(null);
  const [tarefaDe, setTarefaDe] = useState<Profile | null>(null);

  const [contaAberta, setContaAberta] = useState(false);
  const [menuAberto, setMenuAberto] = useState(false);
  const [recolhida, setRecolhida] = useState(false);
  const { conta, contaCarregada, abertas, setAbertas } = useResumoDoPainel(section === "Tarefas" || !!tarefaDe, section === "Pessoas");
  const administra = ["admin", "fundador"].includes(conta.papel);
  const gruposGerenciados = conta.papel === "plus" ? local.gruposGerenciados ?? [] : undefined;
  const podeCriarTarefa = administra || !!gruposGerenciados?.length;
  const podeCriarPerfil = administra || conta.papel === "essencial" || !!gruposGerenciados?.includes(group);
  const podeEditarPerfil = (id: string) => administra || (conta.papel === "essencial" && !!local.ownedPersonalProfiles?.includes(id))
    || !!gruposGerenciados?.includes(local.membership[id] ?? "");
  async function sairDaConta(abrirLogin = false) {
    if (abrirLogin || conta.id || !props.onLogout) await crmApi.sair();
    if (!abrirLogin) await props.onLogout?.();
    avisarTroca();
    if (abrirLogin) window.location.replace(caminhoDoLogin);
    else if (!props.onLogout) window.location.reload();
  }
  const avisos = useIndicadorDeAvisos(conta.id);
  const [groupEditor, setGroupEditor] = useState<"group" | "subdivision" | null>(null);
  const [name, setName] = useState("");
  const [apagando, setApagando] = useState(false);
  const [message, setMessage] = useState("");
  const {
    fixados, alternarFixado, ordem, setOrdem, aba, setAba, setPagina, grade, setGrade, query, setQuery, tagFilter, setTagFilter,
    batch, setBatch, checked, setChecked, active, tags, search, visible, porAba, porPagina,
    totalDePaginas, paginaAtual, paginaVisivel, visibleIds, selectedProfiles, allChecked, limpar,
  } = useListaDePerfis(props.profiles, local, group, subdivision, section !== "Overview" ? "tudo" : gruposAtivos ? "grupos" : "perfis", trash);
  const perfil = props.editor?.profile;
  const destino = perfil ? {
    grupo: local.membership[perfil.id] ?? "",
    subdivisao: local.subdivisionMembership[perfil.id] ?? null,
  } : props.editor?.destinoInicial ?? { grupo: group, subdivisao: subdivision };
  const duplicateProfile = props.profiles.find(({ id }) => id === duplicateId);
  const descriptionProfile = props.profiles.find(({ id }) => id === descriptionId);
  const tagProfile = props.profiles.find(({ id }) => id === tagEditor?.profileId);
  const needsDirectIp = section === "Overview" && !props.editor && visible.some((profile) => !profile.proxy && !profile.creator_ip);
  useEffect(() => {
    if (!needsDirectIp) return;
    let active = true;
    api.directIp().then(({ ip }) => { if (active) setDirectIp(ip); }).catch(() => {});
    return () => { active = false; };
  }, [needsDirectIp]);

  async function apagarSelecao() {
    if (apagando || !trash || !selectedProfiles.length) return;
    const alvos = selectedProfiles;
    const quantidade = alvos.length === 1 ? "1 perfil" : `${alvos.length} perfis`;
    const nomes = alvos.map(p => p.name).join("\n");
    if (!await confirmar(`Apagar ${quantidade} permanentemente?`, `${nomes}\n\nOs perfis listados e seus arquivos serão apagados. Essa ação é irreversível.`, "Apagar permanentemente")) return;
    setApagando(true);
    const apagados = new Set<string>();
    const falhas: string[] = [];
    try {
      for (const perfil of alvos) {
        try {
          await api.purgeProfile(perfil.id);
          apagados.add(perfil.id);
        } catch (erro) {
          falhas.push(`${perfil.name} (${erro instanceof Error ? erro.message : "falha na exclusão"})`);
        }
      }
      setChecked(atual => atual.filter(id => !apagados.has(id)));
      setMessage(falhas.length
        ? `Apagados: ${apagados.size} de ${alvos.length}. Falha ao apagar: ${falhas.join(", ")}.`
        : `${quantidade} ${alvos.length === 1 ? "apagado" : "apagados"} permanentemente.`);
      await props.onPurged?.();
    } finally {
      setApagando(false);
    }
  }

  async function changeLocal(change: (previous: LocalGroups) => LocalGroups) {
    const next = change(readGroups());
    try { await saveGroups(next); setMessage(""); return true; }
    catch (erro) { setMessage(erro instanceof Error ? erro.message : "Não consegui salvar os grupos."); return false; }
  }

  async function move(id: string, grupo: string, sub: string | null = null) {
    if (!gruposGerenciados) return moverPerfil(id, grupo, sub, changeLocal, setMessage, setMoving);
    try {
      await request("/api/grupos/mover-perfil", {
        method: "POST", body: JSON.stringify({ profile_id: id, grupo, subgrupo: sub }),
      });
      await atualizarGrupos();
      setMoving(null);
      setMessage("");
      return true;
    } catch (erro) {
      setMessage(erro instanceof Error ? erro.message : "Não consegui mover o perfil.");
      return false;
    }
  }

  function navegar(secao: SecaoDaHome, lixeira = false) {
    if (essencial && !acessivelNoEssencial(secao)) return;
    if (props.editor?.salvando) return;
    props.ajustes?.onClose();
    props.editor?.onFechar();
    if (props.detalhe) props.fecharDetalhe?.();
    setPastaLixeira(lixeira ? pastaLixeira ?? { grupo: "", subdivisao: null } : null);
    if (lixeira) setGrade(false);
    setSection(secao);
    setMenuAberto(false);
    setMessage("");
    limpar();
  }

  function selectGroup(target: string, section: string | null = null, lixeira = false) {
    navegar("Overview", lixeira);
    if (lixeira) setPastaLixeira({ grupo: target, subdivisao: section });
    else {
      setPasta({ grupo: target, subdivisao: section });
      setGruposAtivos(true);
    }
    if (target) setGrade(false);
  }

  function novoPerfil() {
    if (podeCriarPerfil) props.onNew(conta.papel === "essencial" ? { grupo: "", subdivisao: null } : destino);
  }

  function openEditor(profileId?: string) {
    setName("");
    setMessage("");
    setTagEditor({ profileId });
  }

  const createGroup = aoCriarGrupo({ name, groupEditor, local, setMessage, changeLocal, selectGroup, setGroupEditor });

  const [barraDePessoas, setBarraDePessoas] = useState<HTMLDivElement | null>(null);
  const opcoesGrupos = {
    ...local, profiles: props.profiles, group, subdivision, onSelect: selectGroup,
    onCreate: administra ? (mode: "group" | "subdivision") => { setName(""); setMessage(""); setGroupEditor(mode); } : undefined,
  };

  return (
    <div className="clocap flex min-h-0 flex-1 bg-white text-[#191d26]" data-menu={menuAberto} onKeyDown={e => {
      if (e.key === "Escape") setMenuAberto(false);
    }}>
      {menuAberto && <button type="button" aria-label="Fechar menu" className="fixed inset-0 z-30 bg-black/25 md:hidden" onClick={() => setMenuAberto(false)} />}
      <MenuDaHome
        section={section}
        onSelect={secao => navegar(secao)}
        onSettings={() => { setMenuAberto(false); props.onSettings(); }}
        recolhida={recolhida && !menuAberto}
        conta={conta} aberta={contaAberta} setAberta={setContaAberta}
        tarefasEmAberto={abertas}
        ajustes={!!props.ajustes}
        onQuit={administra ? props.onQuit : undefined}
        onLogout={props.onLogout || conta.id ? sairDaConta : undefined}
        lixeira={{ aberta: trash }}
      />
      <div className="flex min-h-0 min-w-0 flex-1 flex-col">
        <BarraSuperior
          chaveTema={contaCarregada ? (conta.id ? `clocap-tema:conta:${conta.id}` : "clocap-tema:local") : undefined}
          mostrarPerfis={!props.ajustes && !props.editor && !props.detalhe && section === "Overview"}
          grupo={!props.ajustes && !props.editor && !props.detalhe && (
            section === "Tarefas" ? <SeletorDeGrupos {...local} apenasGrupos descricaoTodos="Ver todas as tarefas"
              group={grupoDoQuadro} subdivision={null} onSelect={setGrupoTarefas} /> :
            section === "Metas" ? <SeletorDeGrupos {...local} apenasGrupos descricaoTodos="Ver todas as metas"
              group={grupoDasMetas} subdivision={null} onSelect={setGrupoMetas} /> :
            (section === "Financeiro" || [...itensSync, ...itensMarketing].some(item => item.name === section)) ? <SeletorDeOperacoesDaSecao key={section} /> :
            (section === "Pessoas" || section === "Operações") ? <div ref={setBarraDePessoas} /> :
            section === "Overview" && local.groups.length > 0 && <SeletorDeGrupos {...opcoesGrupos} members={undefined} group={selecionada.grupo} subdivision={selecionada.subdivisao}
              lixeira={trash} ativo={trash || gruposAtivos}
              onSelect={(grupo, subdivisao) => selectGroup(grupo, subdivisao, trash)} />
          )}
          perfisAtivos={section === "Overview" && !gruposAtivos}
          onPerfis={() => { navegar("Overview"); setGruposAtivos(false); }}
          direita={props.tools}
          onRecolher={() => window.innerWidth < 768 ? setMenuAberto(!menuAberto) : setRecolhida(!recolhida)}
          onNotificacoes={() => setNotifications(!notifications)}
          naoLidas={avisos.total + (props.notification ? 1 : 0)}
          notificacoesAbertas={notifications}
          lixeira={{ quantidade: props.profiles.filter(p => p.archived_at).length, aberta: !props.ajustes && trash, onOpen: () => navegar("Overview", !trash || !!props.ajustes || !!props.editor || !!props.detalhe) }}
        />
        <SincronizarGrupos perfis={props.profiles} admin={administra} />
        {props.editor && message && <p role="alert" className="mx-6 text-sm text-red-700">{message}</p>}
        {notifications && <NotificacoesDoPainel onTotal={avisos.receber} podeMarcar={!!conta.id} aviso={props.notification} onFechar={() => setNotifications(false)} />}

        {props.ajustes && <main className="min-h-0 flex-1 overflow-y-auto bg-white">
          <SettingsPanel {...props.ajustes} onMinhaConta={conta ? () => setContaAberta(true) : undefined} inline onQuit={props.onQuit} totalPerfis={props.profiles.length} gerenciaSistema={administra}
            onLogout={() => sairDaConta(true)}
            grupos={<ListaDeGrupos ajustes administrar={administra} {...opcoesGrupos} />} />
        </main>}
        <main hidden={!!props.ajustes} key={props.detalhe ? "detalhe" : props.editor ? "editor" : section} className="min-h-0 flex-1 overflow-y-auto bg-white">
          {props.detalhe ? props.detalhe : props.editor ? (
            <PaginaDoPerfil key={perfil?.id ?? "novo"} {...props.editor} local={local} perfis={props.profiles} destino={destino}
              destinosPermitidos={administra ? undefined : gruposGerenciados ?? []}
              cronograma={perfil ? () => void props.onWarmup(perfil.id) : undefined}
              onDestino={alvo => {
                if (perfil) return move(perfil.id, alvo.grupo, alvo.subdivisao);

              }} />
          ) : section !== "Overview" && (!essencial || acessivelNoEssencial(section)) ? (
            <ConteudoDaSecao barraDePessoas={barraDePessoas} grupoMembros={grupoMembros} onGrupoMembros={setGrupoMembros} nativo={!!props.nativo} key={section} section={section} perfis={section === "Pessoas" ? props.profiles : (section === "Tarefas" || section === "Conexões") ? props.profiles.filter(p => !p.archived_at) : active.filter(p => !subdivision || local.subdivisionMembership[p.id] === subdivision)}
              grupoMetas={grupoDasMetas} grupoTarefas={grupoDoQuadro} gruposDosPerfis={local.membership} usuarioId={conta.id} onNavigate={navegar} onCount={setAbertas} onEdit={(id, aba) => podeEditarPerfil(id) ? props.onEdit(id, aba) : props.onView(id)} onNew={novoPerfil}
              podeCriarTarefa={podeCriarTarefa} gruposGerenciados={gruposGerenciados} />
          ) : null}

          {!props.detalhe && !props.editor && section === "Overview" && (
            <div className="pagina-perfis space-y-5 px-9 py-8">
              <div className="flex flex-wrap items-center gap-3">
                <div className="flex items-center gap-3">
                  <h1 className="text-[31px] font-semibold leading-tight tracking-tight text-[#191d26]">
                    {trash ? "Lixeira" : subdivision || group || (gruposAtivos ? "Todos os grupos" : "Perfis")}
                  </h1>
                  <span className="rounded-[8px] bg-[#f1f3f6] px-2.5 py-1 text-sm font-medium text-[#697282]">{porAba.length}</span>
                </div>
                <div className="ml-auto flex flex-wrap items-center gap-2">
                  {!trash && !local.groups.length && opcoesGrupos.onCreate && <button type="button" className={tema.botaoSecundario} onClick={() => opcoesGrupos.onCreate?.("group")}>Novo grupo</button>}
                  {trash ? (
                    <button className={tema.botaoSecundario} onClick={() => navegar("Overview")}>Ver perfis</button>
                  ) : podeCriarPerfil && (
                    <button type="button" className={tema.botaoPrimario} onClick={novoPerfil}>
                      <Plus size={17} aria-hidden="true" /> Novo perfil
                    </button>
                  )}
                </div>
              </div>

              {trash && <p className="text-sm text-[#697282]">Perfis na lixeira há mais de 60 dias são apagados permanentemente.</p>}
              <BarraDaLista
                emGrupo={!!group}
                acoes={{ ...props, apagando, apagarSelecao }}
                aba={aba}
                onAba={setAba}
                query={query}
                onQuery={setQuery}
                onPagina={setPagina}
                grade={grade && !group && !trash} setGrade={setGrade}
                salvarTags={props.update}
                tags={tags}
                tagFilter={tagFilter}
                onTagFilter={setTagFilter}
                onNovaTag={administra ? () => openEditor() : undefined}
                trash={trash}
                mensagem={tagEditor || groupEditor ? "" : message}
                selecionados={selectedProfiles.length}
                batch={batch}
                setBatch={setBatch}
                selectedProfiles={selectedProfiles}
                podeEditarSelecao={selectedProfiles.every(profile => podeEditarPerfil(profile.id))}
                podeMoverSelecao={administra}
                iniciarLote={props.lote?.iniciar}
                onLoteIniciado={() => setChecked([])}
              />


              <div className={grade && !trash && !group ? "grade-perfis" : `lista-perfis overflow-hidden ${tema.cartao}`}>
                <table className="w-full table-fixed text-left">
                  <thead className="h-11 bg-[#f8f9fb] text-[12px] font-medium text-[#666f7d]">
                    <tr>
                      <th className="w-12 pl-5 pr-2">
                        <input type="checkbox" aria-label="Selecionar todos os perfis visíveis" checked={allChecked} disabled={!porAba.length}
                          className="size-4 rounded-[5px] border-[#d3d8e0]"
                          onChange={() => setChecked(allChecked ? [] : visibleIds)} />
                      </th>
                      <th className="w-[28%]" aria-sort={!ordem ? "none" : ordem === 1 ? "ascending" : "descending"}>
                        <button type="button" className="flex items-center gap-1" onClick={() => setOrdem(ordem === 1 ? -1 : 1)}>
                          Perfil <ArrowUpDown size={13} />
                        </button>
                      </th>
                      <th className="w-[24%]">Conexão</th>
                      <th className="w-[18%]">Tags</th>
                      <th className="w-[22%]">{trash ? "Arquivado em" : "Descrição"}</th>
                      <th className="w-20"><span className="sr-only">Opções</span></th>
                    </tr>
                  </thead>
                  <tbody>
                    {paginaVisivel.map((profile) => <LinhaDaHome key={profile.id} profile={profile} directIp={directIp} itemDoLote={props.lote?.itens[profile.id]}
                      podeEditar={podeEditarPerfil(profile.id)} podeMover={administra || !!gruposGerenciados?.includes(local.membership[profile.id] ?? "")}
                      podeCriarTarefa={administra || !!gruposGerenciados?.includes(local.membership[profile.id] ?? "")}
                      fixado={fixados.includes(profile.id)} onFixar={() => {
                        try { alternarFixado(profile.id); }
                        catch { setMessage("Não foi possível salvar os perfis fixados neste navegador."); }
                      }} checked={checked.includes(profile.id)} onCheck={() => setChecked(checked.includes(profile.id) ? checked.filter((id) => id !== profile.id) : [...checked, profile.id])}
                      onEdit={() => props.onEdit(profile.id)} onDescription={() => setDescriptionId(profile.id)} onRename={async name => Boolean(await props.update(profile.id, { name }))} onView={() => props.onView(profile.id)} onToggleRun={() => props.onToggleRun(profile)} onTags={() => openEditor(profile.id)}
                      onWarmup={() => props.onWarmup(profile.id)} onRestore={() => props.onRestore(profile.id)}
                      onMove={() => setMoving(profile.id)}
                      onNewTask={() => { setMessage(""); setTarefaDe(profile); }}
                      pessoal={local.ownedPersonalProfiles?.includes(profile.id)}
                      onDuplicate={() => setDuplicateId(profile.id)}
                      onReset={async () => {
                        if (await confirmar("Redefinir sessão?", `Resetar “${profile.name}”? Cookies, histórico e dados dos sites serão apagados. Favoritos e configurações serão mantidos.`, "Resetar")) {
                          await props.onReset(profile.id);
                        }
                      }}
                      onPurge={async () => {
                        if (!await confirmar("Apagar perfil permanentemente?", `“${profile.name}” e seus arquivos serão apagados. Essa ação é irreversível.`, "Apagar permanentemente")) return;
                        try {
                          await api.purgeProfile(profile.id);
                          await props.onPurged?.();
                          setMessage("Perfil apagado permanentemente.");
                        } catch (error) {
                          setMessage(error instanceof Error ? error.message : "Falha ao apagar perfil.");
                        }
                      }}
                      onArchive={async () => { if (await confirmar("Mover para a lixeira?", `Mover “${profile.name}” para a lixeira? Você poderá restaurar o perfil.`, "Arquivar")) await props.onArchive(profile.id); }}
                    />)}
                    {!porAba.length && (
                      <tr>
                        <td colSpan={6} className="px-6 py-16 text-center text-sm text-[#717885]">
                          {search || tagFilter || aba !== "todos" ? "Nenhum perfil corresponde aos filtros." : trash ? "Nenhum perfil na lixeira." : "Nenhum perfil neste grupo."}
                        </td>
                      </tr>
                    )}
                  </tbody>
                </table>
              </div>

              <RodapeDaLista
                total={porAba.length}
                paginaAtual={paginaAtual}
                totalDePaginas={totalDePaginas}
                porPagina={porPagina}
                onPagina={setPagina}
                grupo={group}
                subdivisao={subdivision}
              />
            </div>
          )}
        </main>
      </div>

      {dialogo}
      {tagEditor && (!tagEditor.profileId || tagProfile) && <ProfileTagDialog
        perfil={tagProfile} ativos={active} local={local} grupo={group} salvar={props.update}
        onAlterar={(anterior, atual) => { if (tagFilter === anterior) setTagFilter(atual); }}
        onClose={() => setTagEditor(null)} />}
      <DialogosDaHome
        duplicateProfile={duplicateProfile}
        onDuplicate={props.onDuplicate}
        onFecharDuplicate={() => setDuplicateId(null)}
        descriptionProfile={descriptionProfile}
        onUpdate={props.update}
        onFecharDescricao={() => setDescriptionId(null)}
        name={name}
        message={message}
        setName={setName}
        local={local}
        groupEditor={groupEditor}
        group={group || general}
        onFecharGrupo={() => { setGroupEditor(null); setMessage(""); }}
        createGroup={createGroup}
        tarefaDe={tarefaDe}
        onFecharTarefa={() => setTarefaDe(null)}
        onTarefaCriada={(titulo, perfil) => setMessage(`Tarefa “${titulo}” criada para o perfil “${perfil}”. Veja em Tarefas.`)}
        moving={moving}
        onMover={move}
        destinosDaMudanca={gruposGerenciados}
        onFecharMover={() => setMoving(null)}
      />
    </div>
  );
}
