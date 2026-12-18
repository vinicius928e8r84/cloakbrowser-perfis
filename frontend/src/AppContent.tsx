import { useState, useCallback, useEffect, useRef } from "react";
import { PaginaDaSessao } from "./components/PaginaDaSessao";
import { useConfirmacao } from "./components/useConfirmacao";
import { usePaginaAtual } from "./hooks/usePaginaAtual";
import { useProfiles } from "./hooks/useProfiles";
import { useSalvarSoOQueMudou } from "./hooks/useSalvarSoOQueMudou";
import { SessaoAgente } from './components/SessaoAgente';
import { api, request, ApiError, type ProfileCreateData, type SystemStatus, type LaunchDenial } from "./lib/api";
import { ProfileCreateDialogs } from "./components/ProfileCreateDialogs";
import { ProfileViewer } from "./components/ProfileViewer";
import { NativeWindowStatus } from "./components/NativeWindowStatus";
import { EmUso } from "./components/EstadoDoCatalogo";
import { PERGUNTA_DE_SAIR } from "./lib/emprestimoApi";
import { AvisoDeAtualizacao } from "./components/AvisoDeAtualizacao";
import { EnviandoPerfis, ManagerParado } from "./components/EnviandoPerfis";
import { EnviosDoEmprestimo } from "./components/EnviosDoEmprestimo";
import { SubidaDosPerfis } from "./components/SubidaDosPerfis";
import { aquecimentoApi } from "./lib/aquecimentoApi";
import { BotaoAquecer } from "./components/BotaoAquecer";
import { LaunchButton } from "./components/LaunchButton";
import { LaunchErrorBanner } from "./components/LaunchErrorBanner";
import { EntradaNoCompartilhamento } from "./components/EntradaNoCompartilhamento";
import { PastaBloqueada } from "./components/PastaBloqueada";
import { ArchivedProfileDetail, UnarchiveButton } from "./components/ArchivedProfile";
import { NameConflictBanner } from "./components/NameConflictBanner";
import { HomePerfis } from "./components/HomePerfis";
import { atualizarGrupos } from "./lib/localGroups";
import type { Destino, AbaDoPerfil, EditorDePerfil } from "./lib/perfilEmEdicao";
import { FerramentasDoTopo } from "./components/FerramentasDoTopo";
import { ModalDoPainel } from "./components/ModalDoPainel";
import { PainelDoLote } from "./components/PainelDoLote";
import { useLote } from "./hooks/useLote";
import { usePlano } from "./lib/planoDaConta";

type View = "empty" | "create-choice" | "create" | "create-auto" | "edit" | "view";


interface AppContentProps {
  authRequired: boolean;
  onLogout: () => void;
}

export function AppContent({ authRequired, onLogout }: AppContentProps) {
  const essencial = usePlano().plano === "essencial";
  const { profiles, loading, error, nameConflict, dismissNameConflict, refresh, create, update, archive, unarchive, launch, stop, reset, duplicate } = useProfiles();
  const [selectedId, setSelectedId] = usePaginaAtual<string | null>("perfil", null, v => typeof v === "string");
  const [view, setView] = usePaginaAtual<View>("vista", "empty", (v): v is View =>
    !!selectedId && (v === "edit" || v === "view"));
  const [systemStatus, setSystemStatus] = useState<SystemStatus | null>(null);
  const [launchError, setLaunchError] = useState<LaunchDenial | null>(null);
  const [abaDoPerfil, setAbaDoPerfil] = useState<AbaDoPerfil>("Perfil");
  const demonstraSoftwareAdmin = import.meta.env.VITE_PREVIA_ATUALIZACAO === "1"
    && window.location.hash === "#software-admin";
  const [settingsOpen, setSettingsOpen] = usePaginaAtual("ajustes", demonstraSoftwareAdmin, v => typeof v === "boolean");
  const [salvandoPerfil, setSalvandoPerfil] = useState(false);
  const [warmupId, setWarmupId] = useState<string | null>(null);
  const [destinoNovo, setDestinoNovo] = useState<Destino>({ grupo: "", subdivisao: null });
  const draftProfileId = useRef<string | null>(null);
  const creating = useRef(false);
  const [stopped, setStopped] = useState(false);
  const [enviando, setEnviando] = useState(0);
  const [notice, setNotice] = useState<string | null>(null);
  const lote = useLote();
  const [painelDoLote, setPainelDoLote] = useState<boolean | string>(false);

  const { confirmar, dialogo } = useConfirmacao();
  const handleQuit = useCallback(async () => {
    if (!await confirmar("Encerrar o Clocap?", `${PERGUNTA_DE_SAIR}${lote.avisoAoSair}`, "Encerrar")) {
      return;
    }
    try {
      const resposta = await api.shutdown();
      if (resposta.enviando) {
        setEnviando(resposta.enviando);
        return;
      }
    } catch {
    }
    setStopped(true);
  }, [confirmar, lote.avisoAoSair]);

  useEffect(() => {
    api.getStatus().then(setSystemStatus).catch(() => setSystemStatus(null));
  }, []);

  const selected = profiles.find((p) => p.id === selectedId) ?? null;

  const prevSelectedId = useRef(selectedId);
  const selectedLastErrorMsg = selected?.last_error?.message ?? null;
  useEffect(() => {
    const switched = prevSelectedId.current !== selectedId;
    prevSelectedId.current = selectedId;
    if (switched) {
      setLaunchError(selected?.last_error ?? null);
      return;
    }
    if (selected?.last_error) setLaunchError(selected.last_error);
  }, [selectedId, selectedLastErrorMsg]);

  const handleSelect = useCallback((id: string) => {
    setAbaDoPerfil("Perfil");
    setSelectedId(id);
    setView("view");
  }, []);

  const handleNew = useCallback((destino?: Destino) => {
    setAbaDoPerfil("Perfil");
    draftProfileId.current = null;
    setDestinoNovo(destino ?? { grupo: "", subdivisao: null });
    setSelectedId(null);
    setView(essencial ? "create" : "create-choice");
  }, [essencial]);

  const handleCreate = useCallback(async (data: ProfileCreateData, finish?: (id: string) => Promise<boolean>, abrirLoja = false) => {
    if (creating.current) return false;
    creating.current = true;
    setSalvandoPerfil(true);
    try {
      let id = draftProfileId.current;
      if (!id) {
        const profile = await create({ ...data, grupo: destinoNovo.grupo, subdivisao: destinoNovo.subdivisao ?? undefined });
        if (!profile) return false;
        id = profile.id;
        draftProfileId.current = id;
      }
      await atualizarGrupos();
      if (finish && !(await finish(id))) return false;
      setAbaDoPerfil(abrirLoja ? "Loja" : "Perfil");
      setSelectedId(id);
      setView("edit");
      return true;
    } finally {
      creating.current = false;
      setSalvandoPerfil(false);
    }
  }, [create, destinoNovo]);

  const importarLote = useCallback(async (
    executar: (criar: typeof create) => Promise<{ concluidos: string[]; completo: boolean }>,
  ) => {
    if (creating.current) return;
    creating.current = true;
    try {
      const { concluidos, completo } = await executar(async (dados) => {
        return create({ ...dados, modo_criacao: "automatico", grupo: destinoNovo.grupo, subdivisao: destinoNovo.subdivisao ?? undefined });
      });
      await atualizarGrupos();
      if (!completo) return;
      if (concluidos.length === 1) {
        setSelectedId(concluidos[0] ?? null);
        setView("edit");
      } else {
        setView("empty");
        setNotice(`${concluidos.length} perfis importados`);
      }
    } finally {
      creating.current = false;
    }
  }, [create, destinoNovo]);

  const handleUpdate = useSalvarSoOQueMudou(selectedId, selected, update);

  const salvarPelaPagina = useCallback(async (dados: ProfileCreateData) => {
    setSalvandoPerfil(true);
    try {
      return await handleUpdate(dados);
    } finally {
      setSalvandoPerfil(false);
    }
  }, [handleUpdate]);

  const editor: EditorDePerfil | undefined = view === "create" || (view === "edit" && selected && !selected.archived_at)
    ? {
        profile: view === "create" ? null : selected,
        erro: error, salvando: salvandoPerfil, systemStatus, aba: abaDoPerfil,
        onVerSessao: selected ? () => handleSelect(selected.id) : undefined,
        destinoInicial: destinoNovo, onCriar: handleCreate, onSalvar: salvarPelaPagina,
        onFechar: () => { setSelectedId(null); setView("empty"); },
      }
    : undefined;

  const handleUnarchive = useCallback(async (id: string) => {
    const profile = await unarchive(id);
    if (!profile) return;
    setNotice(`${profile.name} voltou para a lista`);
    setSelectedId(profile.id);
    setView("edit");
  }, [unarchive]);

  useEffect(() => {
    if (!notice) return;
    const timer = setTimeout(() => setNotice(null), 4000);
    return () => clearTimeout(timer);
  }, [notice]);

  const handleLaunch = useCallback(async (id = selectedId, verSessao = true) => {
    if (!id) return;
    setLaunchError(null);
    try {
      const result = await launch(id);
      if (result && verSessao) {
        setSelectedId(id);
        setView("view");
      }
    } catch (err) {
      if (err instanceof ApiError && (err.status === 402 || err.status === 403)) {
        setLaunchError({
          message: err.message,
          reason: (err.reason as LaunchDenial["reason"]) ?? "license",
          upgrade_url: err.upgradeUrl,
        });
      } else {
        setLaunchError({
          message: err instanceof Error ? err.message : "Failed to launch profile",
          reason: "license",
        });
      }
    }
  }, [selectedId, launch]);

  const erroDoAquecimento = useCallback(
    (mensagem: string | null) => setLaunchError(mensagem ? { message: mensagem, reason: "license" } : null),
    [],
  );

  const observarSessao = async (id: string) => {
    const perfil = profiles.find(p => p.id === id);
    if (perfil?.agente_interno || perfil?.viewer_mode === "vnc") {
      handleSelect(id);
      return;
    }
    try {
      await aquecimentoApi.mostrar(id);
    } catch (erro) {
      setNotice(erro instanceof Error ? erro.message : "Não consegui mostrar a janela do perfil.");
    }
  };

  const handleClipboardSyncChange = useCallback(async (enabled: boolean) => {
    if (!selectedId) throw new Error("No profile selected");
    const updated = await update(selectedId, { clipboard_sync: enabled });
    if (!updated) throw new Error("Failed to save clipboard preference");
  }, [selectedId, update]);

  const handleVncDisconnect = useCallback(() => {
    setView("edit");
  }, []);

  if (loading) {
    return (
      <div className="h-screen flex items-center justify-center">
        <div className="text-gray-500 text-sm">Carregando…</div>
      </div>
    );
  }

  if (enviando && !stopped) {
    return <EnviandoPerfis quantos={enviando} onTerminou={() => setStopped(true)} />;
  }

  if (stopped) return <ManagerParado />;

  return (
    <div className="relative flex h-dvh flex-col overflow-clip">
      {dialogo}
      <PastaBloqueada />
      <EntradaNoCompartilhamento />
      <AvisoDeAtualizacao />
      <SubidaDosPerfis />
      <EnviosDoEmprestimo profiles={profiles} />
      {nameConflict && (
        <NameConflictBanner
          conflict={nameConflict}
          onUnarchive={handleUnarchive}
          onDismiss={dismissNameConflict}
        />
      )}
      {notice && (
        <div role="status" className="px-4 py-1.5 text-xs text-center bg-green-500/10 border-b border-green-500/30 text-green-300">
          {notice}
        </div>
      )}
      {launchError && (
        <LaunchErrorBanner error={launchError} onDismiss={() => setLaunchError(null)} />
      )}
        {error && !editor && (
          <div className="px-4 py-2 bg-red-600/15 border-b border-red-600/30 text-red-400 text-sm">
            {error}
          </div>
        )}

        {painelDoLote && lote.visivel && (
          <PainelDoLote
            estado={lote.estado}
            destacar={typeof painelDoLote === "string" ? painelDoLote : undefined}
            onFechar={() => setPainelDoLote(false)}
            onPararDepois={lote.pararDepois}
            onPararAgora={lote.pararAgora}
            onAquecerDeNovo={lote.iniciar}
            onEditarProxy={(id) => {
              setPainelDoLote(false);
              setSelectedId(id);
              setAbaDoPerfil("Perfil");
              setView("edit");
            }}
            onDispensar={lote.dispensar}
          />
        )}

      <div className="flex min-h-0 flex-1 flex-col">
        <HomePerfis
          nativo={systemStatus?.host_os === "macos" && ["127.0.0.1", "localhost", "[::1]"].includes(window.location.hostname)}
          profiles={profiles}
          lote={lote.paraALista}
          abrirLoteDoPerfil={setPainelDoLote}
          notification={notice || error || launchError?.message || null}
          onNew={handleNew}
          onSettings={() => setSettingsOpen(true)}
          ajustes={settingsOpen ? {
            onClose: () => setSettingsOpen(false), onSaved: setSystemStatus, status: systemStatus,
            demonstraSoftwareAdmin,
          } : undefined}
          onQuit={handleQuit}
          onLogout={authRequired ? onLogout : undefined}
          onEdit={(id, aba = "Perfil") => { setAbaDoPerfil(aba); setSelectedId(id); setView("edit"); }}
          onView={handleSelect}
          onToggleRun={async (profile) => {
            if (profile.status === "running" && profile.em_automacao) await observarSessao(profile.id);
            else if (profile.status === "running") await stop(profile.id);
            else await handleLaunch(profile.id, false);
          }}
          onWarmup={async (id) => setWarmupId(id)}
          onArchive={archive}
          onPurged={refresh}
          onRestore={async (id) => { if (await unarchive(id)) setNotice("Perfil restaurado."); }}
          onDuplicate={duplicate}
          onReset={reset}
          update={update}
          editor={editor}
          fecharDetalhe={() => { setSelectedId(null); setView("empty"); }}
          detalhe={view === "view" && selected && <PaginaDaSessao key={selected.id} perfil={selected}
            voltar={() => { setSelectedId(null); setView("empty"); }}
            editar={() => { setAbaDoPerfil("Perfil"); setView("edit"); }}
            acoes={<>
              {selected.archived_at && (
                <UnarchiveButton onUnarchive={() => handleUnarchive(selected.id)} />
              )}
              {!selected.archived_at && selected.trava && <EmUso />}
              {!selected.archived_at && !selected.trava && (
                <LaunchButton
                  key={`abrir-${selected.id}`}
                  profileId={selected.id}
                  status={selected.status}
                  emAutomacao={selected.em_automacao}
                  onObserve={async () => {
                    if (!selected.agente_interno) return observarSessao(selected.id);
                    if (!await confirmar('Abrir no computador?', 'O agente será desconectado e a janela será reaberta. Alterações não salvas podem ser perdidas.', 'Abrir perfil')) return;
                    try {
                      await request(`/api/profiles/${selected.id}/launch?origem=assumir`, { method: 'POST' });
                    } catch (erro) {
                      setNotice(erro instanceof Error ? erro.message : 'Não foi possível assumir o perfil.');
                    } finally {
                      await refresh();
                    }
                  }}
                  onLaunch={handleLaunch}
                />
              )}
            </>}>
            {selected.agente_interno ? <SessaoAgente key={selected.id} id={selected.id} /> : selected.viewer_mode === "vnc" ? (
              <ProfileViewer
                key={selected.id}
                profileId={selected.id}
                profileName={selected.name}
                cdpUrl={selected.cdp_url}
                clipboardSync={selected.clipboard_sync}
                onClipboardSyncChange={handleClipboardSyncChange}
                onDisconnect={handleVncDisconnect}
              />
            ) : (
              <NativeWindowStatus
                key={selected.id}
                profileId={selected.id}
                profileName={selected.name}
                cdpUrl={selected.cdp_url}
                capturePreview={selected.capture_preview}
              />
            )}
          </PaginaDaSessao>}
          tools={<FerramentasDoTopo
            status={systemStatus}
            onSettings={() => setSettingsOpen(true)} onQuit={handleQuit}
            loteVisivel={lote.visivel}
            estadoDoLote={lote.estado}
            onAbrirLote={() => setPainelDoLote(!painelDoLote)}
          />}
        />
      </div>
      {warmupId && <ModalDoPainel title="Aquecimento" tamanho="compacto" onClose={() => setWarmupId(null)}>
        <BotaoAquecer key={warmupId} profileId={warmupId} rodando={profiles.some((profile) => profile.id === warmupId && profile.status === "running")}
          erro={launchError?.message} onErro={erroDoAquecimento} onResultado={setNotice} />
      </ModalDoPainel>}
      <ProfileCreateDialogs view={view} setView={setView} criando={() => creating.current} somenteManual={essencial}
        error={error} handleCreate={handleCreate} importarLote={importarLote} systemStatus={systemStatus} />

          {view === "edit" && selected && selected.archived_at && (
            <ModalDoPainel title={selected.name} onClose={() => setView("empty")} tamanho="amplo">
              <ArchivedProfileDetail profile={selected} />
              <footer className="rodape-modal">
                <button type="button" className="btn-secondary" onClick={() => setView("empty")}>Cancelar</button>
                <UnarchiveButton onUnarchive={() => handleUnarchive(selected.id)} />
              </footer>
            </ModalDoPainel>
          )}

    </div>
  );
}
