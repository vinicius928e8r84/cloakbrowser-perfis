import { useState, useCallback, useEffect, useRef } from "react";
import { Sparkles, ArrowLeft, Lock, PanelLeftClose, PanelLeft, SlidersHorizontal, Power, Pencil, Zap } from "lucide-react";
import { useProfiles } from "./hooks/useProfiles";
import { useSalvarSoOQueMudou } from "./hooks/useSalvarSoOQueMudou";
import { api, ApiError, setOnUnauthorized, type ProfileCreateData, type SystemStatus, type LaunchDenial, type RuntimeConfig } from "./lib/api";
import { ProfileList } from "./components/ProfileList";
import { NovoPerfilAutomatico } from "./components/NovoPerfilAutomatico";
import { ProfileForm } from "./components/ProfileForm";
import { ProfileViewer } from "./components/ProfileViewer";
import { NativeWindowStatus } from "./components/NativeWindowStatus";
import { AvisoSoLeitura, EmUso } from "./components/EstadoDoCatalogo";
import { PERGUNTA_DE_SAIR } from "./lib/emprestimoApi";
import { EnviandoPerfis } from "./components/EnviandoPerfis";
import { EnviosDoEmprestimo } from "./components/EnviosDoEmprestimo";
import { SubidaDosPerfis } from "./components/SubidaDosPerfis";
import { BotaoAquecer } from "./components/BotaoAquecer";
import { LaunchButton } from "./components/LaunchButton";
import { UsoDoPerfil } from "./components/UsoDoPerfil";
import { StatusIndicator } from "./components/StatusIndicator";
import { SystemStatusBadge } from "./components/SystemStatusBadge";
import { LaunchErrorBanner } from "./components/LaunchErrorBanner";
import { EntradaNoCompartilhamento } from "./components/EntradaNoCompartilhamento";
import { PastaBloqueada } from "./components/PastaBloqueada";
import { AssistenteDoManager } from "./components/AssistenteDoManager";
import { SettingsPanel } from "./components/SettingsPanel";
import { LoginPage } from "./components/LoginPage";
import { ArchivedProfileDetail, UnarchiveButton } from "./components/ArchivedProfile";
import { NameConflictBanner } from "./components/NameConflictBanner";
import { HomePerfis } from "./components/HomePerfis";
import { ModalDoPainel } from "./components/ModalDoPainel";
import { BotaoDoLote } from "./components/BotaoDoLote";
import { PainelDoLote } from "./components/PainelDoLote";
import { useLote } from "./hooks/useLote";

type AuthState = "checking" | "required" | "ok" | "error";
type View = "empty" | "create-choice" | "create" | "create-auto" | "edit" | "view";

const DEFAULT_RUNTIME_CONFIG: RuntimeConfig = {
  sidebar_width: "16rem",
};

export default function App() {
  const [authState, setAuthState] = useState<AuthState>("checking");
  const [authRequired, setAuthRequired] = useState(false);

  useEffect(() => {
    setOnUnauthorized(() => setAuthState("required"));

    api.authStatus()
      .then(({ auth_required, authenticated }) => {
        setAuthRequired(auth_required);
        if (!auth_required || authenticated) {
          setAuthState("ok");
        } else {
          setAuthState("required");
        }
      })
      .catch((err) => {
        console.warn("[auth] status check failed:", err);
        setAuthState("error");
      });

    return () => setOnUnauthorized(null);
  }, []);

  if (authState === "checking") {
    return (
      <div className="h-screen flex items-center justify-center">
        <div className="text-gray-500 text-sm">Loading...</div>
      </div>
    );
  }

  if (authState === "error") {
    return (
      <div className="h-screen flex items-center justify-center bg-surface-0">
        <div className="text-center">
          <p className="text-red-400 text-sm mb-2">Unable to reach the server</p>
          <button
            onClick={() => {
              setAuthState("checking");
              api.authStatus()
                .then(({ auth_required, authenticated }) => {
                  setAuthRequired(auth_required);
                  setAuthState(!auth_required || authenticated ? "ok" : "required");
                })
                .catch(() => setAuthState("error"));
            }}
            className="text-xs text-gray-400 hover:text-gray-200 underline"
          >
            Retry
          </button>
        </div>
      </div>
    );
  }

  if (authState === "required") {
    return <LoginPage onSuccess={() => setAuthState("ok")} />;
  }

  return (
    <AppContent
      authRequired={authRequired}
      onLogout={async () => {
        await api.logout();
        setAuthState("required");
      }}
    />
  );
}

interface AppContentProps {
  authRequired: boolean;
  onLogout: () => void;
}

function AppContent({ authRequired, onLogout }: AppContentProps) {
  const { profiles, loading, error, nameConflict, dismissNameConflict, create, update, archive, unarchive, reorder, launch, stop, reset, duplicate } = useProfiles();
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [view, setView] = useState<View>("empty");
  const [sidebarOpen, setSidebarOpen] = useState(true);
  const [systemStatus, setSystemStatus] = useState<SystemStatus | null>(null);
  const [launchError, setLaunchError] = useState<LaunchDenial | null>(null);
  const [lojaAoAbrir, setLojaAoAbrir] = useState(false);
  const [profileActions, setProfileActions] = useState<HTMLDivElement | null>(null);
  const [assistenteAberto, setAssistenteAberto] = useState(false);
  const [settingsOpen, setSettingsOpen] = useState(false);
  const [warmupId, setWarmupId] = useState<string | null>(null);
  const createdInGroup = useRef<((id: string) => void) | null>(null);
  const draftProfileId = useRef<string | null>(null);
  const creating = useRef(false);
  const [stopped, setStopped] = useState(false);
  const [enviando, setEnviando] = useState(0);
  const [notice, setNotice] = useState<string | null>(null);
  const lote = useLote();
  const [painelDoLote, setPainelDoLote] = useState(false);
  const [runtimeConfig, setRuntimeConfig] = useState<RuntimeConfig>(DEFAULT_RUNTIME_CONFIG);

  const handleQuit = useCallback(async () => {
    if (!window.confirm(`${PERGUNTA_DE_SAIR}${lote.avisoAoSair}`)) {
      return;
    }
    try {
      const resposta = await api.shutdown();
      if (resposta.enviando) {
        setEnviando(resposta.enviando);
        return;
      }
    } catch {
      // The server exits mid-request, so a network error here is expected.
    }
    setStopped(true);
  }, [lote.avisoAoSair]);

  useEffect(() => {
    api.getStatus().then(setSystemStatus).catch(() => setSystemStatus(null));
  }, []);

  useEffect(() => {
    let cancelled = false;

    api.getConfig()
      .then((config) => {
        if (!cancelled) {
          setRuntimeConfig({ ...DEFAULT_RUNTIME_CONFIG, ...config });
        }
      })
      .catch((err) => {
        console.warn("[config] failed to load runtime config:", err);
      });

    return () => {
      cancelled = true;
    };
  }, []);

  const selected = profiles.find((p) => p.id === selectedId) ?? null;

  // Switching profiles clears the banner (like X); a post-handshake denial
  // (profile.last_error, arriving via the poll) shows only while its own
  // profile stays selected, never carried across a switch.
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
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [selectedId, selectedLastErrorMsg]);

  const handleSelect = useCallback((id: string) => {
    setLojaAoAbrir(false);
    setSelectedId(id);
    const profile = profiles.find((p) => p.id === id);
    setView(profile?.status === "running" ? "view" : "edit");
  }, [profiles]);

  const handleNew = useCallback((afterCreate?: (id: string) => void) => {
    draftProfileId.current = null;
    createdInGroup.current = afterCreate ?? null;
    setSelectedId(null);
    setView("create-choice");
  }, []);

  const handleCreate = useCallback(async (data: ProfileCreateData, finish?: (id: string) => Promise<boolean>, abrirLoja = false) => {
    if (creating.current) return false;
    creating.current = true;
    try {
      let id = draftProfileId.current;
      if (!id) {
        const profile = await create(data);
        if (!profile) return false;
        id = profile.id;
        draftProfileId.current = id;
        createdInGroup.current?.(id);
        createdInGroup.current = null;
      }
      if (finish && !(await finish(id))) return false;
      setLojaAoAbrir(abrirLoja);
      setSelectedId(id);
      setView("edit");
      return true;
    } finally {
      creating.current = false;
    }
  }, [create]);

  const importarLote = useCallback(async (
    executar: (criar: typeof create) => Promise<{ concluidos: string[]; completo: boolean }>,
  ) => {
    if (creating.current) return;
    creating.current = true;
    try {
      const { concluidos, completo } = await executar(async (dados) => {
        const perfil = await create(dados);
        if (perfil) createdInGroup.current?.(perfil.id);
        return perfil;
      });
      if (!completo) return;
      createdInGroup.current = null;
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
  }, [create]);

  const handleUpdate = useSalvarSoOQueMudou(selectedId, selected, update);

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

  const handleLaunch = useCallback(async (id = selectedId) => {
    if (!id) return;
    setLaunchError(null);
    try {
      const result = await launch(id);
      if (result) {
        setSelectedId(id);
        setView("view");
      }
    } catch (err) {
      // A license denial (out of seats, bad/expired key) → 402/403 with a
      // structured detail; surface it in the top banner.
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

  const handleStop = useCallback(async () => {
    if (!selectedId) return;
    await stop(selectedId);
    setView("edit");
  }, [selectedId, stop]);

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
        <div className="text-gray-500 text-sm">Loading...</div>
      </div>
    );
  }

  if (enviando && !stopped) {
    return <EnviandoPerfis quantos={enviando} onTerminou={() => setStopped(true)} />;
  }

  if (stopped) {
    return (
      <div className="h-screen flex flex-col items-center justify-center bg-surface-0 text-center px-6">
        <Power className="h-10 w-10 text-gray-600 mb-4" />
        <h1 className="text-lg font-medium mb-1">O CloakBrowser Manager parou</h1>
        <p className="text-sm text-gray-500">O servidor não está mais rodando. Você pode fechar esta aba.</p>
        <p className="text-xs text-gray-600 mt-4">Abra o aplicativo de novo para ligá-lo.</p>
      </div>
    );
  }

  return (
    <div className="h-screen flex flex-col">
      {assistenteAberto && <AssistenteDoManager onClose={() => setAssistenteAberto(false)} />}
      {settingsOpen && (
        <SettingsPanel
          onClose={() => setSettingsOpen(false)}
          onSaved={setSystemStatus}
        />
      )}
      <PastaBloqueada />
      <EntradaNoCompartilhamento />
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
        {/* Error banner */}
        {error && (
          <div className="px-4 py-2 bg-red-600/15 border-b border-red-600/30 text-red-400 text-sm">
            {error}
          </div>
        )}

        {painelDoLote && lote.visivel && (
          <PainelDoLote
            estado={lote.estado}
            onFechar={() => setPainelDoLote(false)}
            onPararDepois={lote.pararDepois}
            onPararAgora={lote.pararAgora}
            onAquecerDeNovo={lote.iniciar}
            onEditarProxy={(id) => {
              setPainelDoLote(false);
              handleSelect(id);
            }}
            onDispensar={lote.dispensar}
          />
        )}

      <div className={view === "view" ? "hidden" : "flex min-h-0 flex-1 flex-col"}>
        <HomePerfis
          profiles={profiles}
          lote={lote.paraALista}
          notification={notice || error || launchError?.message || null}
          onNew={handleNew}
          onSettings={() => setSettingsOpen(true)}
          onEdit={(id) => { setLojaAoAbrir(false); setSelectedId(id); setView("edit"); }}
          onView={handleSelect}
          onToggleRun={async (profile) => {
            if (profile.status === "running") await stop(profile.id);
            else await handleLaunch(profile.id);
          }}
          onWarmup={async (id) => setWarmupId(id)}
          onArchive={archive}
          onRestore={async (id) => { if (await unarchive(id)) setNotice("Perfil restaurado."); }}
          onDuplicate={duplicate}
          onReset={reset}
          update={update}
          tools={<>
            <button type="button" className="btn-secondary flex items-center gap-2" onClick={() => setAssistenteAberto(true)}>
              <Sparkles size={16} /> Assistente
            </button>
            <SystemStatusBadge status={systemStatus} />
            {lote.visivel && <BotaoDoLote estado={lote.estado} onAbrir={() => setPainelDoLote(!painelDoLote)} />}
            {authRequired && <button type="button" className="btn-secondary" title="Sair da conta" onClick={onLogout}><Lock size={16} /></button>}
            <button type="button" className="btn-secondary" title="Sair do Manager (para o servidor)" onClick={handleQuit}><Power size={16} /></button>
          </>}
        />
      </div>
      {warmupId && <ModalDoPainel title="Aquecimento" onClose={() => setWarmupId(null)}>
        <div className="flex flex-wrap items-center gap-3 p-5">
          <BotaoAquecer key={warmupId} profileId={warmupId} rodando={profiles.some((profile) => profile.id === warmupId && profile.status === "running")} onErro={erroDoAquecimento} onResultado={setNotice} />
          {launchError && <p className="w-full text-sm text-red-300" role="alert">{launchError.message}</p>}
        </div>
      </ModalDoPainel>}
      {view === "create-choice" && (
        <ModalDoPainel title="Novo perfil" onClose={() => setView("empty")}>
          <div className="grid grid-cols-2 gap-3 p-5">
            <button type="button" onClick={() => setView("create")}
              className="flex min-h-24 flex-col items-start justify-center gap-3 rounded-xl border border-border bg-surface-2 p-4 text-left text-sm font-semibold hover:border-teal-500 focus-visible:outline-teal-300">
              <Pencil size={20} aria-hidden="true" className="text-teal-300" />
              Manual
            </button>
            <button type="button" onClick={() => setView("create-auto")}
              className="flex min-h-24 flex-col items-start justify-center gap-3 rounded-xl border border-border bg-surface-2 p-4 text-left text-sm font-semibold hover:border-teal-500 focus-visible:outline-teal-300">
              <Zap size={20} aria-hidden="true" className="text-teal-300" />
              Automático
            </button>
          </div>
        </ModalDoPainel>
      )}

      {view === "create-auto" && (
        <ModalDoPainel title="Novo perfil · Automático" onClose={() => { if (!creating.current) setView("empty"); }} wide>
          {error && <p role="alert" className="px-5 pt-3 text-sm text-red-300">{error}</p>}
          <NovoPerfilAutomatico onCreate={handleCreate} onImport={importarLote} onBack={() => setView("create-choice")}
            nativePicker={systemStatus?.host_os === "macos" && ["127.0.0.1", "localhost", "[::1]"].includes(window.location.hostname)} />
        </ModalDoPainel>
      )}

      {view === "create" && (
        <ModalDoPainel title="Novo perfil" onClose={() => { if (!creating.current) setView("empty"); }}
          actionRef={setProfileActions} wide>
          {error && <p role="alert" className="px-5 pt-3 text-sm text-red-300">{error}</p>}
          <ProfileForm
            profile={null}
            headerActions={profileActions}
            hostOs={systemStatus?.host_os ?? null}
            viewerMode={systemStatus?.viewer_mode ?? null}
            onSave={handleCreate}
            onCancel={() => setView("empty")}
          />
        </ModalDoPainel>
      )}

          {view === "edit" && selected && selected.archived_at && (
            <ModalDoPainel title={selected.name} onClose={() => setView("empty")} wide>
              <div className="p-4"><UnarchiveButton onUnarchive={() => handleUnarchive(selected.id)} /></div>
              <ArchivedProfileDetail profile={selected} />
            </ModalDoPainel>
          )}

          {view === "edit" && selected && !selected.archived_at && (
            <ModalDoPainel title={`Editar perfil · ${selected.name}`} onClose={() => setView("empty")} actionRef={setProfileActions} wide>
              {error && <p role="alert" className="px-5 pt-3 text-sm text-red-300">{error}</p>}
              <AvisoSoLeitura profile={selected} />
              <fieldset disabled={Boolean(selected.trava)} className="min-w-0">
                <ProfileForm
                  key={selected.id}
                  profile={selected}
                  abrirLoja={lojaAoAbrir}
                  headerActions={profileActions}
                  hostOs={systemStatus?.host_os ?? null}
                  viewerMode={systemStatus?.viewer_mode ?? null}
                  onSave={handleUpdate}
                  onCancel={() => {
                    setSelectedId(null);
                    setView("empty");
                  }}
                />
              </fieldset>
            </ModalDoPainel>
          )}

      {view === "view" && <div className="flex min-h-0 flex-1">
      {/* Sidebar */}
      {sidebarOpen && (
        <div
          aria-label="Profile sidebar"
          className="flex min-h-0 flex-col border-r border-border bg-surface-1 flex-shrink-0"
          style={{ width: runtimeConfig.sidebar_width }}
        >
          <div className="min-h-0 flex-1">
          <ProfileList
            profiles={profiles}
            selectedId={selectedId}
            onSelect={handleSelect}
            onNew={handleNew}
            onReorder={reorder}
            lote={lote.paraALista}
          />
          </div>
          <div className="border-t border-border p-2">
            <button type="button" onClick={() => setSettingsOpen(true)} className="btn-secondary flex w-full items-center gap-2">
              <SlidersHorizontal size={17} /> Configurações
            </button>
          </div>
        </div>
      )}

      {/* Main panel */}
      <div className="relative flex-1 flex flex-col min-w-0">
        {/* Top bar */}
        <div className="flex items-center justify-between px-4 py-2 border-b border-border bg-surface-1">
          <div className="flex items-center gap-3">
            <button type="button" className="btn-secondary flex items-center gap-2" onClick={() => { setSelectedId(null); setView("empty"); }}>
              <ArrowLeft size={16} /> Perfis
            </button>
            <button
              onClick={() => setSidebarOpen(!sidebarOpen)}
              className="text-gray-500 hover:text-gray-300 p-1"
              title={sidebarOpen ? "Hide sidebar" : "Show sidebar"}
            >
              {sidebarOpen ? <PanelLeftClose className="h-4 w-4" /> : <PanelLeft className="h-4 w-4" />}
            </button>
            {selected && (
              <div className="flex items-center gap-2">
                <StatusIndicator status={selected.status} size="md" />
                <span className="text-sm font-medium">{selected.name}</span>
              </div>
            )}
          </div>
          <div className="flex items-center gap-3">
            <SystemStatusBadge status={systemStatus} />
            <button
              onClick={handleQuit}
              className="text-gray-500 hover:text-red-400 p-1"
              title="Sair do Manager (para o servidor)"
            >
              <Power className="h-4 w-4" />
            </button>
            {selected && selected.archived_at && (
              <UnarchiveButton onUnarchive={() => handleUnarchive(selected.id)} />
            )}
            {lote.visivel && <BotaoDoLote estado={lote.estado} onAbrir={() => setPainelDoLote(!painelDoLote)} />}
            {selected && !selected.archived_at && !selected.trava && (
              <BotaoAquecer
                key={`aquecer-${selected.id}`}
                profileId={selected.id}
                rodando={selected.status === "running"}
                onErro={erroDoAquecimento}
                onResultado={setNotice}
              />
            )}
            {selected && !selected.archived_at && selected.trava && <EmUso />}
            {selected && !selected.archived_at && !selected.trava && (
              <LaunchButton
                key={`abrir-${selected.id}`}
                profileId={selected.id}
                status={selected.status}
                onLaunch={handleLaunch}
                onStop={handleStop}
              />
            )}
            {authRequired && (
              <button
                onClick={onLogout}
                className="text-gray-500 hover:text-gray-300 p-1"
                title="Log out"
              >
                <Lock className="h-3.5 w-3.5" />
              </button>
            )}
          </div>
        </div>

        {selected && !selected.archived_at && (
          <UsoDoPerfil key={selected.id} profileId={selected.id} status={selected.status} />
        )}

        {/* Content */}
        <div className="flex-1 overflow-y-auto overscroll-contain">
          {view === "view" && selected && selected.status === "running" && (
            selected.viewer_mode === "vnc" ? (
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
            )
          )}
        </div>
      </div>
      </div>}
    </div>
  );
}
