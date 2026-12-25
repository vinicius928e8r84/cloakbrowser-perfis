import { aplicarRascunho, type RascunhoLoja } from "../lib/rascunhoLoja";
import { usePlano } from "../lib/planoDaConta";
import { usePaginaAtual } from "../hooks/usePaginaAtual";
import { secoes, SecoesDoPerfil, type SecaoDoPerfil } from "./SecoesDoPerfil";
import { ResumoDoPerfil } from "./ResumoDoPerfil";
import { TagsDoFormulario } from "./TagsDoFormulario";
import { ProfileFormExtras } from "./ProfileFormExtras";
import { ProfileOptions } from "./ProfileOptions";
import { ProfileNetworkFields } from "./ProfileNetworkFields";
import { Check, Dice5, Save } from "lucide-react";
import { ProcessosDoPerfil } from "./ProcessosDoPerfil";
import { createPortal } from "react-dom";
import { useEffect, useId, useRef, useState } from "react";
import { api, ApiError, categoriasContingencia, type GeracaoLoja, type ImagemBranding, type StoreGeneration, type UserInfo } from "../lib/api";
import { useGeoDoProxy } from "../hooks/useGeoDoProxy";
import { localDaProxy } from "../lib/localDaProxy";
import { CamposDeLogin, type Servico } from "./CamposDeLogin";
import { CamposInformacoes } from "./CamposInformacoes";
import { AgendaDoPerfil } from "./AgendaDoPerfil";
import { ConfiguracaoLoja } from "./ConfiguracaoLoja";
import { AvisoTokenLoja } from "./AvisoTokenLoja";
import { ProfileFilesDraft, ProfileFilesSection, type DraftAttachment } from "./ProfileFiles";
import type { ImagemPendente } from "./ImagensDeBranding";
import type {
  CategoriaContingencia,
  HostOS,
  Profile,
  ProfileCreateData,
  ViewerMode,
} from "../lib/api";

interface ProfileFormProps {
  profile: Profile | null; // null = create mode
  hostOs: HostOS | null;
  viewerMode: ViewerMode | null;
  onSave: (data: ProfileCreateData, finish?: (id: string) => Promise<boolean>, abrirLoja?: boolean) => Promise<boolean | void>;
  onVerSessao?: () => void;
  onCancel: () => void;
  abrirLoja?: boolean;
  abrirProdutos?: boolean;
  rascunhoLoja?: RascunhoLoja;
  abrirArquivos?: boolean;
  groupFields?: React.ReactNode;
  grupo?: string;
  cronograma?: () => void;
  availableTags?: Profile["tags"];
  headerActions?: HTMLDivElement | null;
}

export function ProfileForm({ profile, hostOs, viewerMode, onSave, onCancel, onVerSessao, headerActions, abrirLoja = false, abrirProdutos, rascunhoLoja, abrirArquivos, groupFields, grupo, cronograma, availableTags }: ProfileFormProps) {
  const isEdit = profile !== null;
  const [secao, setSecao] = useState("Geral");
  const essencial = usePlano().plano === "essencial";
  const [secaoAtiva, setActiveSection] = usePaginaAtual<SecaoDoPerfil>(`aba:${profile?.id}`,
    abrirLoja ? "Loja" : abrirArquivos ? "Arquivos" : "Perfil",
    (v): v is SecaoDoPerfil => !!profile && secoes.some(nome => nome === v));
  const activeSection = essencial && secaoAtiva !== "Logins" ? "Perfil" : secaoAtiva;
  const [avisoToken, setAvisoToken] = useState("");
  const [abrirShopify, setAbrirShopify] = useState(false);
  const [ensino, setEnsino] = useState<'ensinar' | 'editar'>();
  const [abrirLojaOnline, setAbrirLojaOnline] = useState(false);
  const [geracao, setGeracao] = useState<GeracaoLoja | null>(null);
  const geracaoPendente = useRef(false);
  const consultaGeracao = useRef<AbortController | null>(null);

  useEffect(() => {
    if (!profile || (activeSection !== "Loja" && geracao?.etapa !== "running") || (geracao && geracao.etapa !== "running")) return;
    const controlador = new AbortController();
    consultaGeracao.current = controlador;
    let timer: ReturnType<typeof setTimeout> | undefined;
    const consultar = async () => {
      try {
        const resposta = await api.statusGeracaoLoja(profile.id, controlador.signal);
        if (!controlador.signal.aborted) setGeracao(resposta);
      } catch {
        if (!controlador.signal.aborted && geracao?.etapa === "running") timer = setTimeout(consultar, 4000);
      }
    };
    timer = setTimeout(consultar, geracao ? 2000 : 0);
    return () => { controlador.abort(); clearTimeout(timer); };
  }, [activeSection, geracao, profile?.id]);

  const iniciarGeracao = async (id: string) => {
    consultaGeracao.current?.abort();
    try {
      const atualizar = geracao?.etapa === "ready" || (geracao?.etapa === "error" && geracao.pacote && geracao.shopify === "pronto");
      if (atualizar && !geracao?.versao) throw new Error("Reabra o perfil para identificar a loja original.");
      setGeracao(atualizar && geracao?.versao ? await api.atualizarLoja(id, geracao.versao) : await api.gerarLoja(id));
      geracaoPendente.current = false;
      return true;
    } catch (erro) {
      geracaoPendente.current = false;
      if (erro instanceof ApiError && erro.reason === "token_loja_online") {
        setAvisoToken(erro.message);
      } else {
        setUserInfoError(erro instanceof Error ? erro.message : "Não consegui iniciar a geração da loja.");
      }
      return false;
    }
  };

  const [form, setForm] = useState<ProfileCreateData>({
    name: "",
    screen_width: 1920,
    screen_height: 1080,
    gpu_family: "auto",
    humanize: true,
    human_preset: "default",
    geoip: true,
    clipboard_sync: true,
    auto_launch: false,
    allow_3p_cookies: true,
    search_engine: "google",
    capture_preview: true,
    restore_session: true,
    transparent_proxy: false,
    portable_cookies: true,
    launch_args: [],
    tags: [],
  });

  const [pushingProxy, setPushingProxy] = useState(false);
  const [pushFeedback, setPushFeedback] = useState<{ erro?: string; aviso?: string } | null>(null);
  const userInfoRequest = useRef<Promise<UserInfo | undefined> | null>(null);
  const [previewError, setPreviewError] = useState(false);
  const [previewBuster, setPreviewBuster] = useState(0);

  const [coreCreated, setCoreCreated] = useState(false);
  const [attachments, setAttachments] = useState<DraftAttachment[]>([]);
  const [brandingImages, setBrandingImages] = useState<Partial<Record<ImagemBranding, ImagemPendente>>>({});
  const [preparingAttachments, setPreparingAttachments] = useState(false);
  const [createError, setCreateError] = useState("");
  const [userInfo, setUserInfo] = useState<UserInfo>({});
  const [savedDriveLink, setSavedDriveLink] = useState("");
  const [userInfoDirty, setUserInfoDirty] = useState(false);
  const [userInfoLoaded, setUserInfoLoaded] = useState(!profile);
  const [userInfoLoading, setUserInfoLoading] = useState(false);
  const [userInfoError, setUserInfoError] = useState("");
  const [sugerindoNome, setSugerindoNome] = useState(false);
  const [erroContingencia, setErroContingencia] = useState("");
  const consultaNome = useRef<AbortController | null>(null);
  const [saving, setSaving] = useState(false);
  const [saved, setSaved] = useState(false);
  const { testingProxy, proxyTest, consultarProxy, limparConsulta } = useGeoDoProxy(({ timezone }, apenasVazios) => {
    if (!apenasVazios && timezone) {
      setForm((anterior) => ({ ...anterior, timezone }));
    }
  });
  const savedTimer = useRef<ReturnType<typeof setTimeout> | undefined>(undefined);

  useEffect(() => () => {
    clearTimeout(savedTimer.current);
    consultaNome.current?.abort();
  }, []);
  useEffect(() => {
    if (profile) {
      setForm({
        name: profile.name,
        fingerprint_seed: profile.fingerprint_seed,
        proxy: profile.proxy,
        timezone: profile.timezone,
        locale: profile.locale,
        screen_width: profile.screen_width,
        screen_height: profile.screen_height,
        gpu_family: profile.gpu_family,
        color_scheme: profile.color_scheme,
        humanize: profile.humanize,
        human_preset: profile.human_preset,
        geoip: profile.geoip,
        clipboard_sync: profile.clipboard_sync,
        auto_launch: profile.auto_launch,
        allow_3p_cookies: profile.allow_3p_cookies,
        search_engine: profile.search_engine,
        capture_preview: profile.capture_preview,
        restore_session: profile.restore_session,
        transparent_proxy: profile.transparent_proxy,
        portable_cookies: profile.portable_cookies,
        launch_args: profile.launch_args ?? [],
        notes: profile.notes,
        tags: profile.tags ?? [],
      });
      if (profile.proxy && profile.geoip && (!profile.timezone?.trim() || !profile.locale?.trim())) {
        consultarProxy(profile.proxy, { apenasVazios: true });
      }
    }
    // Re-fetch the preview for the newly selected profile (bust the cache).
    setPreviewError(false);
    setPreviewBuster(Date.now());
  }, [profile?.id]);

  useEffect(() => {
    if (hostOs === "macos") {
      setForm((previous) => ({ ...previous, gpu_family: "auto" }));
    }
  }, [hostOs]);

  const set = <K extends keyof ProfileCreateData>(key: K, value: ProfileCreateData[K]) => {
    setForm((prev) => ({ ...prev, [key]: value }));
  };

  const loadUserInfo = async () => {
    if (!profile || userInfoLoaded) return userInfo;
    if (userInfoRequest.current) return userInfoRequest.current;
    setUserInfoLoading(true);
    setUserInfoError("");
    userInfoRequest.current = api.getUserInfo(profile.id).then((info) => {
      const dados = rascunhoLoja ? aplicarRascunho(info, rascunhoLoja) : info;
      setUserInfo(dados);
      if (rascunhoLoja) setUserInfoDirty(true);
      setSavedDriveLink(info.drive_link?.trim() ?? "");
      setUserInfoLoaded(true);
      return dados;
    }).catch(() => {
      setUserInfoError("Não consegui ler os dados. Feche e abra a seção para tentar novamente.");
      return undefined;
    }).finally(() => {
      userInfoRequest.current = null;
      setUserInfoLoading(false);
    });
    return userInfoRequest.current;
  };

  const atualizarCredenciais = async () => {
    if (!profile) return;
    try {
      const info = await api.getUserInfo(profile.id);
      setUserInfo((anterior) => ({ ...anterior, logins: { ...anterior.logins, shopify: info.logins?.shopify } }));
      setUserInfoError("");
    } catch {
      setUserInfoError("Não consegui atualizar as credenciais do perfil.");
    }
  };

  const pushProxy = async () => {
    setPushingProxy(true);
    setPushFeedback(null);
    limparConsulta();
    try {
      const local = await loadUserInfo();
      if (!local) throw new Error("Não consegui ler a localização na aba Usuário.");
      const { proxy } = await api.pushProxyEvomi(localDaProxy(local));
      setForm((anterior) => ({ ...anterior, proxy, timezone: null, transparent_proxy: false }));
      consultarProxy(proxy);
      setPushFeedback({ aviso: "Proxy SOCKS5 preenchido. Salve o perfil para aplicar." });
    } catch (falha) {
      setPushFeedback({ erro: falha instanceof Error ? falha.message : "Não consegui puxar o proxy da Evomi." });
    } finally {
      setPushingProxy(false);
    }
  };

  useEffect(() => {
    if (abrirLoja) void loadUserInfo();
  }, []);

  const escolherContingencia = async (categoria: CategoriaContingencia) => {
    consultaNome.current?.abort();
    const consulta = new AbortController();
    consultaNome.current = consulta;
    setSugerindoNome(true);
    setErroContingencia("");
    try {
      const { nome } = await api.sugerirNomeContingencia(categoria, consulta.signal);
      if (!consulta.signal.aborted) setForm((anterior) => ({ ...anterior, name: nome, contingencia_categoria: categoria }));
    } catch {
      if (!consulta.signal.aborted) setErroContingencia("Não consegui sugerir o nome. Tente selecionar a contingência novamente.");
    } finally {
      if (!consulta.signal.aborted) setSugerindoNome(false);
    }
  };

  const editarNome = (name: string) => {
    setCreateError("");
    setForm((anterior) => ({ ...anterior, name, contingencia_categoria: undefined }));
  };

  const salvarPerfil = async (loja?: StoreGeneration) => {
    if (saving || sugerindoNome || preparingAttachments || pushingProxy || testingProxy || profile?.trava || !form.name.trim()) return;
    if (loja) geracaoPendente.current = true;
    const dados = loja ? { ...userInfo, store_generation: loja } : userInfo;
    if (!profile && loja) {
      setUserInfo(dados);
      setUserInfoDirty(true);
    }
    setSaving(true);
    try {
      const result = profile ? await onSave(form) : await onSave(form, async (id) => {
        setCoreCreated(true);
        setCreateError("");
        const pendencias: string[] = [];
        if (userInfoDirty || loja) {
          try {
            await api.saveUserInfo(id, dados);
            setUserInfo(dados);
            setUserInfoDirty(false);
          } catch {
            pendencias.push("dados do Chaveiro");
          }
        }
        for (const [key, image] of Object.entries(brandingImages)) {
          if (!image) continue;
          const imagem = key as ImagemBranding;
          try {
            if ("arquivo" in image) await api.enviarImagemBranding(id, imagem, image.arquivo);
            else await api.gerarImagemBranding(id, imagem, image.identidade);
            setBrandingImages((anteriores) => ({ ...anteriores, [imagem]: undefined }));
          } catch {
            pendencias.push(image.rotulo);
          }
        }
        for (const attachment of attachments) {
          try {
            await api.uploadProfileFile(id, attachment.file, attachment.kind);
            setAttachments((anteriores) => anteriores.filter((item) => item !== attachment));
          } catch {
            pendencias.push(attachment.file.name);
          }
        }
        if (pendencias.length) setCreateError(`Perfil criado. Ainda falta salvar ${pendencias.join(", ")}. Tente novamente.`);
        if (pendencias.length) return false;
        if (geracaoPendente.current && !(await iniciarGeracao(id))) return false;
        return true;
      }, geracaoPendente.current);
      if (result === false) return;
      if (profile && (userInfoDirty || loja)) {
        try {
          await api.saveUserInfo(profile.id, dados);
          setUserInfo(dados);
          setSavedDriveLink(dados.drive_link?.trim() ?? "");
          setUserInfoDirty(false);
          setUserInfoError("");
        } catch {
          setUserInfoError("O Chaveiro não salvou os dados. Tente salvar novamente.");
          return;
        }
      }
      if (profile && loja && !(await iniciarGeracao(profile.id))) return;
      setSaved(true);
      clearTimeout(savedTimer.current);
      savedTimer.current = setTimeout(() => setSaved(false), 1500);
    } finally {
      setSaving(false);
    }
  };

  const nameInput = useRef<HTMLInputElement>(null);
  const submit = (loja?: StoreGeneration) => {
    if (rascunhoLoja && !userInfoLoaded) return;
    if (loja) {
      const app = userInfo.logins?.shopify?.apps?.online_store;
      if (!app?.domain?.trim() || !(app.access_token?.trim() || (app.client_id?.trim() && app.client_secret?.trim()))) {
        setAvisoToken("Falta o token do aplicativo API online da Shopify.");
        return;
      }
    }
    if (!form.name.trim()) {
      setSecao("Geral");
      setCreateError("Dê um nome ao perfil.");
      setActiveSection("Perfil");
      requestAnimationFrame(() => nameInput.current?.focus());
      return;
    }
    if (nameInput.current?.form?.reportValidity()) void salvarPerfil(loja);
  };

  const randomizeSeed = () => {
    set("fingerprint_seed", Math.floor(Math.random() * 90000) + 10000);
  };

  const [servico, selecionarServico] = useState<Servico>("shopify");
  const alterarDados = (dados: UserInfo) => {
    setUserInfo(anterior => ({ ...anterior, ...dados }));
    setUserInfoDirty(true);
  };
  const driveLink = isEdit ? savedDriveLink : userInfo.drive_link?.trim() ?? "";
  const formId = useId();
  const nameId = `${formId}-name`;
  const saveButton = (
    <button type="submit" form={formId} disabled={(!!rascunhoLoja && !userInfoLoaded) || saving || saved || sugerindoNome || preparingAttachments || pushingProxy || testingProxy || Boolean(profile?.trava)}
      className="btn-primary salvar-perfil">
      {saved ? <Check className="h-3.5 w-3.5" /> : <Save className="h-3.5 w-3.5" />}
      <span>{saved ? "Salvo" : saving ? "Salvando…" : isEdit ? "Salvar" : coreCreated ? "Tentar novamente" : "Criar perfil"}</span>
    </button>
  );

  return (
    <form id={formId} noValidate onSubmit={(event) => { event.preventDefault(); submit(); }} className="profile-edit-form w-full min-w-0 space-y-4 bg-[#101827] p-4 sm:p-5">
      {headerActions ? createPortal(saveButton, headerActions) : headerActions === undefined && (
        <div className={isEdit ? "flex justify-end" : "mb-6 flex items-center justify-between"}>
          {!isEdit && <h2 className="text-lg font-semibold">Novo perfil</h2>}
          <div className="flex items-center gap-2">
            <button type="button" onClick={onCancel} className="btn-secondary">Cancelar</button>
            {saveButton}
          </div>
        </div>
      )}

      {createError && <p role="alert" className="text-sm text-red-400">{createError}</p>}
      <SecoesDoPerfil atual={activeSection} essencial={essencial} selecionar={section => {
        if (section !== "Logins") setAbrirLojaOnline(false);
        setAbrirShopify(false);
        setEnsino(undefined);
        setActiveSection(section);
        if (section === "Logins" || section === "Usuário" || section === "Loja" || section === "Processos") void loadUserInfo();
      }} />

      {avisoToken && <AvisoTokenLoja mensagem={avisoToken} perfil={profile?.id} logins={userInfo.logins}
        aoAtualizar={atualizarCredenciais}
        fechar={() => setAvisoToken("")} abrirLogins={aplicativo => {
          setAvisoToken("");
          selecionarServico("shopify");
          setAbrirLojaOnline(aplicativo);
          setActiveSection("Logins");
        }} />}

      {(activeSection === "Logins" || activeSection === "Usuário") && (
        <section className="dados-privados" aria-label={activeSection}>
          {userInfoLoading && <p role="status" className="text-sm text-slate-500">Carregando…</p>}
          {userInfoError && <p role="alert" className="text-sm text-red-600">{userInfoError}</p>}
          {userInfoLoaded && (activeSection === "Logins"
            ? <CamposDeLogin abrirLojaOnline={abrirLojaOnline} logins={userInfo.logins} disabled={saving}
                servico={servico} selecionar={selecionarServico} onChange={alterarDados} />
            : <CamposInformacoes userInfo={userInfo} disabled={saving} onChange={alterarDados} driveLink={driveLink} />
          )}
        </section>
      )}

      {activeSection === "Loja" && (
        <section aria-label="Loja">
          {userInfoLoading && <p role="status" className="text-sm text-slate-300">Carregando…</p>}
          {userInfoError && <p role="alert" className="text-sm text-red-400">{userInfoError}</p>}
          {userInfoLoaded && (
            <ConfiguracaoLoja abrirProdutos={abrirProdutos} profileId={profile?.id} perfil={userInfo} valor={userInfo.store_generation}
              onConfigurarManual={modo => {
                setEnsino(modo);
                setAbrirShopify(true);
                setActiveSection("Processos");
              }}
              imagensPendentes={brandingImages}
              onImagemPendente={(imagem, tarefa) => setBrandingImages((anteriores) => ({ ...anteriores, [imagem]: tarefa }))}
              disabled={saving || preparingAttachments || Boolean(profile?.trava)}
              onChange={(configuracao) => {
                setUserInfo((previous) => ({ ...previous, store_generation: configuracao }));
                setUserInfoDirty(true);
              }}
              geracao={geracao}
              onAtualizarGeracao={status => {
                consultaGeracao.current?.abort();
                setGeracao(status);
              }}
              onGerar={submit} />
          )}
        </section>
      )}

      {activeSection === "Contestação" && (
        <section aria-label="Contestação" className="grid justify-items-center gap-3 rounded-[15px] border border-border px-6 py-14 text-sm">
          <h3 className="text-base font-semibold">Nenhuma contestação</h3>
          <p>Os registros deste perfil vão aparecer aqui quando estiverem disponíveis.</p>
          <button type="button" className="btn-secondary" onClick={() => setActiveSection("Arquivos")}>Ver arquivos</button>
        </section>
      )}

      {activeSection === "Processos" && <>
        {userInfoLoading && <p role="status" className="text-sm text-slate-300">Carregando dados do usuário…</p>}
        {userInfoError && <p role="alert" className="text-sm text-red-400">{userInfoError}</p>}
        {userInfoLoaded && <ProcessosDoPerfil ensino={ensino} abrirShopify={abrirShopify} profileId={profile?.id} userInfo={userInfo} onChange={alterarDados} disabled={saving || Boolean(profile?.trava)} />}
      </>}

      {activeSection === "Arquivos" && (
        <div className="profile-edit-sections grid min-w-0 gap-3">
          {profile ? <ProfileFilesSection key={profile.id} gerando={geracao?.etapa === "running"} profileId={profile.id} profileName={profile.name}
            nativePicker={hostOs === "macos" && ["127.0.0.1", "localhost", "[::1]"].includes(window.location.hostname)} />
            : <ProfileFilesDraft profileName={form.name} attachments={attachments} onChange={setAttachments}
                preparing={preparingAttachments} onPreparing={setPreparingAttachments} disabled={saving} />}
        </div>
      )}

      <fieldset disabled={saving || coreCreated} hidden={activeSection !== "Perfil"}
        className={activeSection === "Perfil" ? "profile-edit-sections dados-perfil grid min-w-0 gap-5" : "hidden"}>
        <ResumoDoPerfil onVerSessao={onVerSessao} profile={profile} form={form} grupo={grupo} cronograma={cronograma} secao={secao} selecionar={setSecao}>
          {profile && previewError && <img alt="" src="/lojas/paisagem-0.svg" className="h-[120px] w-full rounded-xl object-cover" />}
          {profile && !previewError && <img src={`/api/profiles/${profile.id}/screenshot?t=${previewBuster}`}
            onError={() => setPreviewError(true)} alt="Última prévia do navegador"
            className="max-h-60 w-full rounded-xl object-contain" />}
        </ResumoDoPerfil>
        <div className="corpo-perfil grid min-w-0 content-start gap-4">
        <section hidden={secao !== "Geral"}>
          <h3>Identificação</h3>
          <div className="grid grid-cols-2 gap-4">
            <div>
              <label className="label" htmlFor={nameId}>Nome do perfil</label>
              <input
                className="input"
                value={form.name}
                onChange={(e) => editarNome(e.target.value)}
                disabled={sugerindoNome}
                id={nameId}
                ref={nameInput}
                placeholder="Ex. Minha loja"
                required
              />
            </div>
            {groupFields}
            {!isEdit && <label className="label">Contingência
              <select className="input mt-1" value={form.contingencia_categoria ?? ""} disabled={sugerindoNome}
                onChange={e => e.target.value ? void escolherContingencia(e.target.value as CategoriaContingencia) : editarNome("")}>
                <option value="">Selecione uma categoria</option>
                {categoriasContingencia.map(([id, nome]) => <option key={id} value={id}>{nome}</option>)}
              </select>
              {sugerindoNome && <span role="status">Buscando o próximo número…</span>}
              {erroContingencia && <span role="alert" className="text-red-700">{erroContingencia}</span>}
            </label>}
            {!isEdit && <label className="label">Identificador
              <input className="input mt-1" type="number" value={form.fingerprint_seed ?? ""}
                onChange={e => set("fingerprint_seed", e.target.value ? Number(e.target.value) : null)} placeholder="Automático" />
            </label>}
            <label className="label col-span-full">Descrição
              <textarea className="input mt-1.5 min-h-[90px] resize-y" value={form.notes ?? ""}
                onChange={e => set("notes", e.target.value || null)} placeholder="Adicionar descrição" />
            </label>
            <TagsDoFormulario nomePerfil={profile?.name} tags={form.tags ?? []} disponiveis={availableTags ?? []} atualizar={tags => set("tags", tags)} />
          </div>
        </section>
        <div className="grupo-editor" hidden={secao !== "Geral"}>
        <ProfileNetworkFields
          form={form}
          set={set}
          formId={formId}
          setForm={setForm}
          pushingProxy={pushingProxy}
          pushFeedback={pushFeedback}
          setPushFeedback={setPushFeedback}
          pushProxy={pushProxy}
          testingProxy={testingProxy}
          proxyTest={proxyTest}
          consultarProxy={consultarProxy}
        />

        </div>
        <div className="grupo-editor" hidden={secao !== "Preferências"}>
        <ProfileOptions
          identificador={isEdit && (
            <div>
              <label className="label" htmlFor={formId + "-identificador"}>Identificador</label>
              <div className="flex gap-2">
                <input
                  className="input flex-1 no-spin"
                  type="number"
                  id={formId + "-identificador"}
                  value={form.fingerprint_seed ?? ""}
                  onChange={(e) => set("fingerprint_seed", e.target.value ? Number(e.target.value) : null)}
                  placeholder="Automático"
                />
                <button
                  type="button"
                  onClick={randomizeSeed}
                  className="ui-icone"
                  title="Gerar outro valor"
                >
                  <Dice5 size={18} />
                </button>
              </div>
            </div>
          )}
          form={form}
          set={set}
          hostOs={hostOs}
          viewerMode={viewerMode}
        />

        </div>
        {secao === "Cronograma" && profile && <AgendaDoPerfil id={profile.id} />}
        <ProfileFormExtras
          secao={secao}
          form={form}
          set={set}
          profile={profile}
          setForm={setForm}
        />


        </div>
      </fieldset>
    </form>
  );
}
