import { moverPerfil } from "../lib/moverPerfil";
import { aoCriarGrupo } from "../lib/criarGrupo";
import { useConfirmacao } from "./useConfirmacao";
import { NotificacoesDoPainel } from "./NotificacoesDoPainel";
import { useListaDePerfis } from "../hooks/useListaDePerfis";
import type { AbaDoPerfil, EditorDePerfil, Destino } from "../lib/perfilEmEdicao";
import { useCallback, useEffect, useState, type ReactNode } from "react";
import { api, request, type Profile, type ProfileCreateData } from "../lib/api";
import type { ItemDoLote } from "../lib/loteApi";
import { SettingsPanel, type SettingsPanelProps } from "./SettingsPanel";
import { ListaDeGrupos, SeletorDeGrupos } from "./SeletorDeGrupos";
import { PaginaDoPerfil } from "./PaginaDoPerfil";
import { CentralAgentes } from './CentralAgentes';
import { ListaDaHome } from "./ListaDaHome";
import { ConteudoDaSecao } from "./ConteudoDaSecao";
import { BarraSuperior } from "./BarraSuperior";
import { DialogosDaHome } from "./DialogosDaHome";
import { SincronizarGrupos } from "./SincronizarGrupos";
import { useIndicadorDeAvisos } from "../hooks/useIndicadorDeAvisos";
import { useResumoDoPainel } from "../hooks/useResumoDoPainel";
import { crmApi } from "../lib/crmApi";
import { avisarTroca, caminhoDoLogin } from "./EntrarNaConta";
import { SeletorDeOperacoesDaSecao } from "./SeletorDeOperacoes";
import { usePaginaAtual } from "../hooks/usePaginaAtual";
import { acessivelNoEssencial, ehSecao, itensSync, itensMarketing, MenuDaHome, type SecaoDaHome } from "./MenuDaHome";
import { usePlano } from "../lib/planoDaConta";
import { atualizarGrupos, general, groupsChanged, readGroups, saveGroups, type LocalGroups } from "../lib/localGroups";

import { ProfileTagDialog } from "./ProfileTagDialog";

export interface HomePerfisProps {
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

function ehPasta(valor: unknown): valor is Destino {
  return !!valor && typeof valor === "object" && "grupo" in valor && typeof valor.grupo === "string"
    && "subdivisao" in valor && (valor.subdivisao === null || typeof valor.subdivisao === "string");
}

export function HomePerfis(props: HomePerfisProps) {
  const essencial = usePlano().plano === "essencial";
  const { confirmar, dialogo } = useConfirmacao();
  const [atual, setSection] = usePaginaAtual<SecaoDaHome>("secao", "Overview", ehSecao);
  const section = essencial && !acessivelNoEssencial(atual) ? "Overview" : atual;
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
  const [gruposAtivos, setGruposAtivos] = usePaginaAtual("grupos", false, v => typeof v === "boolean");
  const [pasta, setPasta] = usePaginaAtual<Destino>("pasta", { grupo: "", subdivisao: null }, ehPasta);
  const [pastaLixeira, setPastaLixeira] = usePaginaAtual<Destino | null>("lixeira", null, ehPasta);
  const trash = pastaLixeira !== null;
  const selecionada = pastaLixeira ?? pasta;
  const group = gruposAtivos || trash ? selecionada.grupo : "";
  const subdivision = gruposAtivos || trash ? selecionada.subdivisao : null;
  const [directIp, setDirectIp] = useState<string | null>(null);
  const [sino, mostrarAvisos] = useState<HTMLButtonElement | null>(null);
  const fecharAvisos = useCallback(() => mostrarAvisos(null), []);
  const [tagEditor, setTagEditor] = useState<{ profileId?: string } | null>(null);
  const [duplicateId, setDuplicateId] = useState<string | null>(null);
  const [descriptionId, setDescriptionId] = useState<string | null>(null);
  const [moving, setMoving] = useState<string | null>(null);
  const [tarefaDe, setTarefaDe] = useState<Profile | null>(null);

  const [menuAberto, setMenuAberto] = useState(false);
  const [recolhida, setRecolhida] = useState(false);
  const { conta, contaCarregada, abertas, setAbertas } = useResumoDoPainel(section === "Tarefas" || !!tarefaDe, section === "Pessoas");
  const administra = ["admin", "fundador"].includes(conta.papel);
  const gruposGerenciados = conta.papel === "plus" ? local.gruposGerenciados ?? [] : undefined;
  const podeCriarTarefa = administra || !!gruposGerenciados?.length;
  const podeCriarPerfil = administra || conta.papel === "essencial" || !!gruposGerenciados?.includes(group);
  const podeEditarPerfil = (id: string) => administra || (conta.papel === "essencial" && !!local.ownedPersonalProfiles?.includes(id))
    || (local.permissoesDosPerfis?.[id]?.editar ?? !!gruposGerenciados?.includes(local.membership[id] ?? ""));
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
  const lista = useListaDePerfis(props.profiles, local, group, subdivision, section !== "Overview" ? "tudo" : gruposAtivos ? "grupos" : "perfis", trash, conta.id ? async (id, fixado) => {
    try {
      await request("/api/fixados/" + id, {method: "PUT", body: JSON.stringify({fixado})});
      await props.onPurged?.();
    } catch { setMessage("Não foi possível salvar os perfis fixados da conta."); }
  } : undefined);
  const { setGrade, setChecked, active, visible, selectedProfiles, atualizarTag, limpar } = lista;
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
        conta={conta}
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
          onNotificacoes={botao => mostrarAvisos(sino ? null : botao)}
          naoLidas={avisos.total + (props.notification ? 1 : 0)}
          notificacoesAbertas={!!sino}
          lixeira={{ quantidade: props.profiles.filter(p => p.archived_at).length, aberta: !props.ajustes && trash, onOpen: () => navegar("Overview", !trash || !!props.ajustes || !!props.editor || !!props.detalhe) }}
        />
        <SincronizarGrupos perfis={props.profiles} admin={administra} />
        {props.editor && message && <p role="alert" className="mx-6 text-sm text-red-700">{message}</p>}
        {sino && <NotificacoesDoPainel sino={sino} onTotal={avisos.receber} podeMarcar={!!conta.id} aviso={props.notification} onFechar={fecharAvisos} />}

        {props.ajustes && <main className="min-h-0 flex-1 overflow-y-auto bg-white">
          <SettingsPanel {...props.ajustes} inline onQuit={props.onQuit} totalPerfis={props.profiles.length} gerenciaSistema={administra}
            permiteTailscale={conta.papel === "fundador" || (contaCarregada && !conta.id && administra)}
            onLogout={() => sairDaConta(true)}
            grupos={<ListaDeGrupos ajustes administrar={administra} {...opcoesGrupos} />} />
        </main>}
        <main hidden={!!props.ajustes} key={props.detalhe ? "detalhe" : props.editor ? "editor" : section} className="min-h-0 flex-1 overflow-y-auto bg-white">
          {props.detalhe ? props.detalhe : props.editor ? (
            <PaginaDoPerfil key={perfil?.id ?? "novo"} {...props.editor} local={local} destino={destino}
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

          {!props.ajustes && !props.detalhe && !props.editor && !trash && section === 'Overview' &&
            <CentralAgentes perfis={visible.filter(p => local.permissoesDosPerfis?.[p.id]?.usar !== false)} observar={props.onView} />}
          {!props.detalhe && !props.editor && section === "Overview" && (
            <ListaDaHome
              acoes={props} lista={lista} local={local} group={group} subdivision={subdivision} gruposAtivos={gruposAtivos}
              trash={trash} directIp={directIp} apagarSelecao={apagarSelecao} apagando={apagando} administra={administra}
              gruposGerenciados={gruposGerenciados} podeEditarPerfil={podeEditarPerfil} podeCriarPerfil={podeCriarPerfil}
              confirmar={confirmar} mensagem={tagEditor || groupEditor ? "" : message} setMessage={setMessage}
              onNew={novoPerfil} onCriarGrupo={opcoesGrupos.onCreate && (() => opcoesGrupos.onCreate?.("group"))}
              onVoltar={() => navegar("Overview")} onNovaTag={administra && (!gruposAtivos || subdivision) ? () => openEditor() : undefined}
              onTag={openEditor} onDescricao={setDescriptionId} onDuplicar={setDuplicateId} onMover={setMoving}
              onTarefa={perfil => { setMessage(""); setTarefaDe(perfil); }}
            />
          )}
        </main>
      </div>

      {dialogo}
      {tagEditor && (!tagEditor.profileId || tagProfile) && <ProfileTagDialog
        perfil={tagProfile} local={local} grupo={group} pasta={subdivision} salvar={props.update}
        onAlterar={atualizarTag}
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
