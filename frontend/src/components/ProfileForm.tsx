import { Check, Loader2, Save, X } from "lucide-react";
import { createPortal } from "react-dom";
import { useEffect, useId, useRef, useState } from "react";
import { api, categoriasContingencia, loginFields, loginServices, shopifyAppFields, shopifyApps, userInfoFields, type GeracaoLoja, type ImagemBranding, type StoreGeneration, type UserInfo } from "../lib/api";
import { useGeoDoProxy } from "../hooks/useGeoDoProxy";
import { camposEndereco, paisEndereco } from "../lib/endereco";
import { EntradaComAcoes } from "./CampoComAcoes";
import { IdiomaDoNavegador } from "./IdiomaDoNavegador";
import { CamposInformacoes } from "./CamposInformacoes";
import { AssistenteDoPerfil } from "./AssistenteDoPerfil";
import { ExtensionsSection } from "./ExtensionsSection";
import { ConfiguracaoLoja } from "./ConfiguracaoLoja";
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
  onCancel: () => void;
  abrirLoja?: boolean;
  headerActions?: HTMLDivElement | null;
}

const RESOLUTION_PRESETS: Record<string, { width: number; height: number }> = {
  "1920 × 1080 (Full HD)": { width: 1920, height: 1080 },
  "2560 × 1440 (QHD)": { width: 2560, height: 1440 },
  "1366 × 768 (HD)": { width: 1366, height: 768 },
  "1440 × 900": { width: 1440, height: 900 },
  "1536 × 864": { width: 1536, height: 864 },
  "1280 × 720 (720p)": { width: 1280, height: 720 },
};

const TAG_COLORS = [
  "#6366f1", // indigo
  "#22c55e", // green
  "#f59e0b", // amber
  "#ef4444", // red
  "#06b6d4", // cyan
  "#a855f7", // purple
  "#f97316",
  "#ec4899",
];

export function ProfileForm({ profile, hostOs, viewerMode, onSave, onCancel, headerActions, abrirLoja = false }: ProfileFormProps) {
  const isEdit = profile !== null;
  const sections = ["Perfil", "Logins", "Usuário", "Loja", "Contestação", "Arquivos"] as const;
  const [activeSection, setActiveSection] = useState<typeof sections[number]>(abrirLoja ? "Loja" : "Perfil");
  const [geracao, setGeracao] = useState<GeracaoLoja | null>(null);
  const geracaoPendente = useRef(false);
  const consultaGeracao = useRef<AbortController | null>(null);

  useEffect(() => {
    if (!profile || activeSection !== "Loja" || (geracao && geracao.etapa !== "running")) return;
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
      setGeracao(await api.gerarLoja(id));
      geracaoPendente.current = false;
      return true;
    } catch (erro) {
      setUserInfoError(erro instanceof Error ? erro.message : "Não consegui iniciar a geração da loja.");
      return false;
    }
  };

  const [form, setForm] = useState<ProfileCreateData>({
    name: "",
    screen_width: 1920,
    screen_height: 1080,
    gpu_family: "auto",
    humanize: false,
    human_preset: "default",
    geoip: true,
    clipboard_sync: true,
    auto_launch: false,
    allow_3p_cookies: true,
    search_engine: "google",
    capture_preview: true,
    restore_session: true,
    transparent_proxy: false,
    portable_cookies: false,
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
  const [tagInput, setTagInput] = useState("");
  const [tagColor, setTagColor] = useState<string | null>("#6366f1");
  const [launchArgInput, setLaunchArgInput] = useState("");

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
      setUserInfo(info);
      setSavedDriveLink(info.drive_link?.trim() ?? "");
      setUserInfoLoaded(true);
      return info;
    }).catch(() => {
      setUserInfoError("Não consegui ler os dados. Feche e abra a seção para tentar novamente.");
      return undefined;
    }).finally(() => {
      userInfoRequest.current = null;
      setUserInfoLoading(false);
    });
    return userInfoRequest.current;
  };

  const pushProxy = async () => {
    setPushingProxy(true);
    setPushFeedback(null);
    limparConsulta();
    try {
      const local = await loadUserInfo();
      if (!local) throw new Error("Não consegui ler a localização na aba User.");
      const country = local.address_country ?? "";
      const regiao = local.address_region?.trim() ?? "";
      const { regioes }: { regioes: Record<string, string> } = camposEndereco(paisEndereco(country));
      const { proxy } = await api.pushProxyEvomi({
        country,
        city: local.city ?? "",
        region: Object.hasOwn(regioes, regiao) ? regioes[regiao] ?? regiao : regiao,
      });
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
    if (!form.name.trim()) {
      setActiveSection("Perfil");
      requestAnimationFrame(() => nameInput.current?.focus());
      return;
    }
    if (nameInput.current?.form?.reportValidity()) void salvarPerfil(loja);
  };

  const randomizeSeed = () => {
    set("fingerprint_seed", Math.floor(Math.random() * 90000) + 10000);
  };

  const currentResolution = Object.entries(RESOLUTION_PRESETS).find(
    ([, v]) => v.width === form.screen_width && v.height === form.screen_height,
  )?.[0] ?? "custom";

  const addTag = () => {
    const tag = tagInput.trim();
    if (!tag) return;
    if (form.tags?.some((t) => t.tag === tag)) return;
    set("tags", [...(form.tags ?? []), { tag, color: tagColor }]);
    setTagInput("");
  };

  const removeTag = (tag: string) => {
    set("tags", (form.tags ?? []).filter((t) => t.tag !== tag));
  };

  const addLaunchArg = () => {
    const arg = launchArgInput.trim();
    if (!arg) return;
    if ((form.launch_args ?? []).includes(arg)) return;
    set("launch_args", [...(form.launch_args ?? []), arg]);
    setLaunchArgInput("");
  };

  const removeLaunchArg = (idx: number) => {
    set("launch_args", (form.launch_args ?? []).filter((_, i) => i !== idx));
  };

  const loginInputs = (
    <>
      {userInfoLoaded && (
        <div className="mt-3 space-y-2">
          {loginServices.map(([service, name]) => (
            <details key={service} className="rounded-md border border-border bg-surface-2 p-3">
              <summary className="cursor-pointer text-sm text-gray-300">{name}</summary>
              <div className="mt-3 grid gap-3 sm:grid-cols-2">
                {loginFields.map(([field, label, type]) => (
                  <EntradaComAcoes
                    key={field}
                    rotulo={label}
                    className="input"
                    type={type}
                    autoComplete={type === "password" ? "new-password" : "off"}
                    disabled={saving}
                    value={userInfo.logins?.[service]?.[field] ?? ""}
                    onChange={(event) => {
                      const value = event.target.value;
                      setUserInfo((previous) => ({
                        ...previous,
                        logins: {
                          ...previous.logins,
                          [service]: { ...previous.logins?.[service], [field]: value },
                        },
                      }));
                      setUserInfoDirty(true);
                    }}
                  />
                ))}
              </div>
              {service === "shopify" && (
                <div className="mt-3 space-y-2">
                  <h3 className="text-sm font-medium text-gray-300">Apps</h3>
                  {shopifyApps.map(([app, appName]) => (
                    <details key={app} className="rounded-md border border-border bg-surface-1 p-3">
                      <summary className="cursor-pointer text-sm text-gray-300">{appName}</summary>
                      <div className="mt-3 grid gap-3 sm:grid-cols-2">
                        {shopifyAppFields.map(([field, label, type]) => (
                          <EntradaComAcoes
                            key={field}
                            rotulo={label}
                            className="input"
                            type={type}
                            autoComplete={type === "password" ? "new-password" : "off"}
                            disabled={saving}
                            value={userInfo.logins?.shopify?.apps?.[app]?.[field] ?? ""}
                            onChange={(event) => {
                              const value = event.target.value;
                              setUserInfo((previous) => {
                                const shopify = previous.logins?.shopify;
                                const apps = shopify?.apps;
                                return {
                                  ...previous,
                                  logins: {
                                    ...previous.logins,
                                    shopify: {
                                      ...shopify,
                                      apps: { ...apps, [app]: { ...apps?.[app], [field]: value } },
                                    },
                                  },
                                };
                              });
                              setUserInfoDirty(true);
                            }}
                          />
                        ))}
                      </div>
                    </details>
                  ))}
                </div>
              )}
            </details>
          ))}
        </div>
      )}
    </>
  );
  const atualizarCampoUsuario = (field: typeof userInfoFields[number][0] | "drive_link", value: string) => {
    setUserInfo((previous) => ({
      ...previous,
      [field]: value,
      ...(field === "address_country" && { address_region: "" }),
    }));
    setUserInfoDirty(true);
  };

  const driveLink = isEdit ? savedDriveLink : userInfo.drive_link?.trim() ?? "";
  const canOpenDriveLink = /^https?:\/\//i.test(driveLink) && URL.canParse(driveLink);
  const camposUsuario = userInfoLoaded && (
    <CamposInformacoes userInfo={userInfo} disabled={saving} onChange={(dados) => {
      setUserInfo((previous) => ({ ...previous, ...dados }));
      setUserInfoDirty(true);
    }} />
  );
  const formId = useId();
  const nameId = `${formId}-name`;
  const saveButton = (
    <button type="submit" form={formId} disabled={saving || saved || sugerindoNome || preparingAttachments || pushingProxy || testingProxy || Boolean(profile?.trava)}
      className={`btn-primary flex items-center gap-1.5 ${headerActions ? "bg-teal-300 font-semibold text-slate-950 hover:bg-teal-200" : ""}`}>
      {saved ? <Check className="h-3.5 w-3.5" /> : <Save className="h-3.5 w-3.5" />}
      <span>{saved ? "Saved" : saving ? "Salvando…" : isEdit ? "Save" : coreCreated ? "Tentar novamente" : "Create"}</span>
    </button>
  );

  return (
    <form id={formId} noValidate onSubmit={(event) => { event.preventDefault(); submit(); }} className="profile-edit-form w-full min-w-0 space-y-4 bg-[#101827] p-4 sm:p-5">
      {headerActions ? createPortal(saveButton, headerActions) : headerActions === undefined && (
        <div className={isEdit ? "flex justify-end" : "mb-6 flex items-center justify-between"}>
          {!isEdit && <h2 className="text-lg font-semibold">New Profile</h2>}
          <div className="flex items-center gap-2">
            <button type="button" onClick={onCancel} className="btn-secondary">Cancel</button>
            {saveButton}
          </div>
        </div>
      )}

      {createError && <p role="alert" className="text-sm text-red-400">{createError}</p>}
      <nav aria-label="Seções do perfil" className="flex flex-wrap gap-1 rounded-xl border border-slate-700/70 bg-[#141c29] p-1.5">
        {sections.map((section) => (
          <button key={section} type="button" aria-pressed={activeSection === section}
            className="rounded-lg px-3 py-2 text-sm font-medium text-slate-300 hover:bg-slate-800 aria-pressed:bg-teal-950 aria-pressed:text-teal-200"
            onClick={() => {
              setActiveSection(section);
              if (section === "Logins" || section === "Usuário" || section === "Loja") void loadUserInfo();
            }}>
            {section === "Usuário" ? "User" : section}
          </button>
        ))}
      </nav>

      {activeSection === "Perfil" && !coreCreated && (
        <AssistenteDoPerfil nome={form.name} notas={form.notes ?? ""}
          onAplicar={(alteracao) => setForm((anterior) => ({
            ...anterior, ...alteracao, contingencia_categoria: alteracao.name ? undefined : anterior.contingencia_categoria,
          }))} />
      )}

      {(activeSection === "Logins" || activeSection === "Usuário") && (
        <div className="profile-edit-sections grid min-w-0 gap-3">
          {activeSection === "Usuário" && userInfoLoaded && (
            <section className="flex items-end gap-2">
              <div className="min-w-0 flex-1">
                <EntradaComAcoes
                  rotulo="Drive Link"
                  className="input"
                  type="url"
                  autoComplete="off"
                  disabled={saving}
                  value={userInfo.drive_link ?? ""}
                  onChange={(event) => atualizarCampoUsuario("drive_link", event.target.value)}
                />
              </div>
              {canOpenDriveLink ? (
                <a className="btn-secondary shrink-0" href={driveLink} target="_blank" rel="noopener noreferrer">
                  Open
                </a>
              ) : (
                <button className="btn-secondary shrink-0 disabled:opacity-50" type="button" disabled>
                  Open
                </button>
              )}
            </section>
          )}
          <section aria-label={activeSection === "Usuário" ? "User" : activeSection}>
            {userInfoLoading && <p role="status" className="text-sm text-slate-300">Carregando…</p>}
            {userInfoError && <p role="alert" className="text-sm text-red-400">{userInfoError}</p>}
            {activeSection === "Logins" ? loginInputs : camposUsuario}
          </section>
        </div>
      )}

      {activeSection === "Loja" && (
        <section aria-label="Loja">
          {userInfoLoading && <p role="status" className="text-sm text-slate-300">Carregando…</p>}
          {userInfoError && <p role="alert" className="text-sm text-red-400">{userInfoError}</p>}
          {userInfoLoaded && (
            <ConfiguracaoLoja profileId={profile?.id} perfil={userInfo} valor={userInfo.store_generation}
              imagensPendentes={brandingImages}
              onImagemPendente={(imagem, tarefa) => setBrandingImages((anteriores) => ({ ...anteriores, [imagem]: tarefa }))}
              disabled={saving || preparingAttachments || Boolean(profile?.trava)}
              onChange={(configuracao) => {
                setUserInfo((previous) => ({ ...previous, store_generation: configuracao }));
                setUserInfoDirty(true);
              }}
              geracao={geracao}
              onGerar={submit} />
          )}
        </section>
      )}

      {activeSection === "Contestação" && (
        <section aria-label="Contestação" className="text-sm text-slate-400">Nenhum campo disponível.</section>
      )}

      {activeSection === "Arquivos" && (
        <div className="profile-edit-sections grid min-w-0 gap-3">
          {profile ? <ProfileFilesSection key={profile.id} profileId={profile.id} profileName={profile.name}
            nativePicker={hostOs === "macos" && ["127.0.0.1", "localhost", "[::1]"].includes(window.location.hostname)} />
            : <ProfileFilesDraft profileName={form.name} attachments={attachments} onChange={setAttachments}
                preparing={preparingAttachments} onPreparing={setPreparingAttachments} disabled={saving} />}
        </div>
      )}

      <fieldset disabled={saving || coreCreated} hidden={activeSection !== "Perfil"}
        className={activeSection === "Perfil" ? "profile-edit-sections grid min-w-0 gap-3" : "hidden"}>
        {/* Last preview — the last frame captured before the browser stopped */}
        {isEdit && !previewError && (
          <section>
            <h3 className="text-xs font-semibold text-gray-400 uppercase tracking-wider mb-3">Last preview</h3>
            <img
              src={`/api/profiles/${profile!.id}/screenshot?t=${previewBuster}`}
              onError={() => setPreviewError(true)}
              alt="Last browser preview"
              className="w-full rounded-md border border-border bg-surface-1 object-contain max-h-72"
            />
          </section>
        )}

        {/* Basic */}
        <section>
          <h3 className="text-xs font-semibold text-gray-400 uppercase tracking-wider mb-3">Basic</h3>
          <div className="grid grid-cols-2 gap-3">
            {!isEdit && (
              <details className="col-span-2 rounded-lg border border-border bg-surface-2 px-3 py-2">
                <summary className="cursor-pointer text-sm font-medium text-slate-200">Contingência
                  {form.contingencia_categoria && <span className="ml-2 text-teal-200">
                    {categoriasContingencia.find(([id]) => id === form.contingencia_categoria)?.[1]}
                  </span>}
                </summary>
                <fieldset className="mt-3 flex flex-wrap gap-3" aria-label="Contingência" disabled={sugerindoNome}>
                  {categoriasContingencia.map(([id, nome]) => (
                    <label key={id} className="flex items-center gap-1.5 text-sm text-slate-200">
                      <input type="radio" name={`${formId}-contingencia`} checked={form.contingencia_categoria === id}
                        onChange={() => void escolherContingencia(id)} />
                      {nome}
                    </label>
                  ))}
                  {form.contingencia_categoria && (
                    <button type="button" className="btn-secondary text-xs" onClick={() => editarNome("")}>Limpar seleção</button>
                  )}
                </fieldset>
                {sugerindoNome && <p role="status" className="mt-2 text-xs text-slate-300">Buscando o próximo número…</p>}
                {erroContingencia && <p role="alert" className="mt-2 text-xs text-red-400">{erroContingencia}</p>}
              </details>
            )}
            <div className="col-span-2">
              <label className="label" htmlFor={nameId}>Profile Name</label>
              <input
                className="input"
                value={form.name}
                onChange={(e) => editarNome(e.target.value)}
                disabled={sugerindoNome}
                id={nameId}
                ref={nameInput}
                placeholder="e.g. Amazon Seller #1"
                required
              />
            </div>
            <div className="col-span-2">
              <label className="label">Fingerprint Seed</label>
              <div className="flex gap-2">
                <input
                  className="input flex-1 no-spin"
                  type="number"
                  value={form.fingerprint_seed ?? ""}
                  onChange={(e) => set("fingerprint_seed", e.target.value ? Number(e.target.value) : null)}
                  placeholder="Auto (random)"
                />
                <button
                  type="button"
                  onClick={randomizeSeed}
                  className="btn-secondary px-2.5"
                  title="Randomize seed"
                >
                  <svg className="h-5 w-5" viewBox="0 0 32 32" fill="none" stroke="currentColor" strokeWidth="1.2" strokeLinejoin="round">
                    {/* Right face - lightest */}
                    <polygon points="28,10 16,16 16,28 28,22" fill="currentColor" opacity="0.06" />
                    <polygon points="28,10 16,16 16,28 28,22" />
                    {/* Left face - medium shade */}
                    <polygon points="4,10 16,16 16,28 4,22" fill="currentColor" opacity="0.2" />
                    <polygon points="4,10 16,16 16,28 4,22" />
                    {/* Top face - brightest */}
                    <polygon points="16,3 28,10 16,16 4,10" fill="currentColor" opacity="0.1" />
                    <polygon points="16,3 28,10 16,16 4,10" />
                    {/* Dots on top face (3 - diagonal) */}
                    <circle cx="11.5" cy="8.5" r="1" fill="currentColor" opacity="0.7" />
                    <circle cx="16" cy="9.5" r="1" fill="currentColor" opacity="0.7" />
                    <circle cx="20.5" cy="10.5" r="1" fill="currentColor" opacity="0.7" />
                    {/* Dots on left face (5 - dice pattern) */}
                    <circle cx="7.5" cy="14" r="0.9" fill="currentColor" opacity="0.6" />
                    <circle cx="12.5" cy="16.5" r="0.9" fill="currentColor" opacity="0.6" />
                    <circle cx="10" cy="19" r="0.9" fill="currentColor" opacity="0.6" />
                    <circle cx="7.5" cy="22" r="0.9" fill="currentColor" opacity="0.6" />
                    <circle cx="12.5" cy="24.5" r="0.9" fill="currentColor" opacity="0.6" />
                    {/* Dots on right face (2 - diagonal) */}
                    <circle cx="20" cy="15" r="0.9" fill="currentColor" opacity="0.5" />
                    <circle cx="24" cy="20" r="0.9" fill="currentColor" opacity="0.5" />
                  </svg>
                </button>
              </div>
            </div>
          </div>
        </section>

        {/* Network */}
        <section>
          <h3 className="text-xs font-semibold text-gray-400 uppercase tracking-wider mb-3">Network</h3>
          <div className="space-y-3">
            <div>
              <label className="label" htmlFor={`${formId}-proxy`}>Proxy</label>
              <div className="flex gap-2">
                <input
                  className="input min-w-0 flex-1"
                  id={`${formId}-proxy`}
                  value={form.proxy ?? ""}
                  disabled={pushingProxy}
                  onChange={(e) => {
                    const proxy = e.target.value;
                    setForm((anterior) => ({ ...anterior, proxy: proxy || null, timezone: null }));
                    setPushFeedback(null);
                    consultarProxy(proxy, { atraso: 700 });
                  }}
                  placeholder="http://user:pass@host:port"
                />
                <button
                  type="button"
                  className="btn-secondary text-xs whitespace-nowrap disabled:opacity-60 disabled:cursor-not-allowed flex items-center gap-1.5"
                  onClick={() => consultarProxy(form.proxy ?? "")}
                  disabled={!form.proxy || testingProxy || pushingProxy}
                >
                  {testingProxy && <Loader2 className="h-3.5 w-3.5 animate-spin" />}
                  Test
                </button>
                <button type="button" onClick={() => void pushProxy()} disabled={pushingProxy || testingProxy}
                  className="btn-secondary text-xs whitespace-nowrap disabled:opacity-60 disabled:cursor-not-allowed">
                  {pushingProxy ? "Puxando…" : "Push"}
                </button>
              </div>
              {pushFeedback?.erro && <p role="alert" className="mt-1 text-xs text-red-400">{pushFeedback.erro}</p>}
              {pushFeedback?.aviso && <p role="status" className="mt-1 text-xs text-gray-300">{pushFeedback.aviso}</p>}
              {testingProxy && <p role="status" className="mt-1 text-xs text-gray-300">Detectando fuso e locale pelo IP do proxy…</p>}
              {proxyTest && !testingProxy && (
                <p
                  className={`text-xs mt-1 ${proxyTest.ok ? "text-emerald-400" : "text-red-400"}`}
                >
                  {proxyTest.ok
                    ? `✓ ${proxyTest.ip}` +
                      (proxyTest.city || proxyTest.country
                        ? ` · ${[proxyTest.city, proxyTest.country].filter(Boolean).join(", ")}`
                        : "") +
                      (proxyTest.latency_ms != null ? ` · ${proxyTest.latency_ms}ms` : "")
                    : proxyTest.error || "Proxy test failed"}
                </p>
              )}
              {proxyTest?.ok && (!proxyTest.timezone || !proxyTest.locale) && (
                <p className="mt-1 text-xs text-amber-300">A localização do IP não informou todos os dados. Você pode preencher o fuso ou escolher o idioma.</p>
              )}
            </div>
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="label" htmlFor={`${formId}-timezone`}>Timezone</label>
                <input
                  className="input"
                  id={`${formId}-timezone`}
                  value={form.timezone ?? (form.geoip ? proxyTest?.timezone : null) ?? ""}
                  disabled={testingProxy || pushingProxy}
                  onChange={(e) => set("timezone", e.target.value || null)}
                  placeholder="Fuso horário"
                />
              </div>
              <IdiomaDoNavegador valor={form.locale ?? null} detectado={proxyTest?.locale ?? null}
                bloqueado={pushingProxy} onChange={(locale) => {
                  set("locale", locale);
                  if (!locale && form.proxy && !proxyTest && !testingProxy) {
                    consultarProxy(form.proxy, { apenasVazios: true });
                  }
                }} />
            </div>
            <label className="flex items-center gap-2 text-sm text-gray-300 cursor-pointer">
              <input
                type="checkbox"
                checked={form.geoip ?? false}
                disabled={testingProxy}
                onChange={(e) => {
                  set("geoip", e.target.checked);
                  if (e.target.checked && form.proxy && (!form.timezone?.trim() || !form.locale?.trim())) {
                    consultarProxy(form.proxy, { apenasVazios: true });
                  }
                }}
                className="rounded border-border bg-surface-2"
              />
              Auto-detect timezone/locale from the proxy exit, or host public IP without a proxy (GeoIP)
            </label>
          </div>
        </section>

        {/* Hardware */}
        <section>
          <h3 className="text-xs font-semibold text-gray-400 uppercase tracking-wider mb-3">Hardware</h3>
          <div className="space-y-3">
            <div>
              <label className="label">Screen Resolution</label>
              <select
                className="input"
                value={currentResolution}
                onChange={(e) => {
                  const preset = RESOLUTION_PRESETS[e.target.value];
                  if (preset) {
                    set("screen_width", preset.width);
                    set("screen_height", preset.height);
                  }
                }}
              >
                {Object.keys(RESOLUTION_PRESETS).map((name) => (
                  <option key={name} value={name}>{name}</option>
                ))}
                <option value="custom">Custom</option>
              </select>
            </div>
            {currentResolution === "custom" && (
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="label">Width</label>
                  <input
                    className="input"
                    type="number"
                    value={form.screen_width ?? 1920}
                    onChange={(e) => set("screen_width", Number(e.target.value))}
                  />
                </div>
                <div>
                  <label className="label">Height</label>
                  <input
                    className="input"
                    type="number"
                    value={form.screen_height ?? 1080}
                    onChange={(e) => set("screen_height", Number(e.target.value))}
                  />
                </div>
              </div>
            )}
            <div>
              <label className="label">GPU Family</label>
              {hostOs === "macos" ? (
                <select className="input" value="auto" disabled>
                  <option value="auto">Apple Silicon (automatic)</option>
                </select>
              ) : hostOs === null ? (
                <select className="input" value="auto" disabled>
                  <option value="auto">Automatic (detecting runtime…)</option>
                </select>
              ) : (
                <select
                  className="input"
                  value={form.gpu_family ?? "auto"}
                  onChange={(e) => set("gpu_family", e.target.value as "auto" | "nvidia" | "intel")}
                >
                  <option value="auto">Auto (from seed)</option>
                  <option value="nvidia">NVIDIA</option>
                  <option value="intel">Intel</option>
                </select>
              )}
              <p className="text-xs text-gray-500 mt-1">
                {hostOs === "macos"
                  ? "The seed selects a coherent Apple Silicon model and matching hardware profile."
                  : "The seed selects a coherent GPU model, CPU, memory, and screen profile within the family."}
              </p>
            </div>
          </div>
        </section>

        {/* Behavior */}
        <section>
          <h3 className="text-xs font-semibold text-gray-400 uppercase tracking-wider mb-3">Behavior</h3>
          <div className="space-y-3">
            <label className="flex items-center gap-2 text-sm text-gray-300 cursor-pointer">
              <input
                type="checkbox"
                checked={form.humanize ?? false}
                onChange={(e) => set("humanize", e.target.checked)}
                className="rounded border-border bg-surface-2"
              />
              Human-like mouse, keyboard, and scroll behavior
            </label>
            {form.humanize && (
              <div>
                <label className="label">Human Preset</label>
                <select
                  className="input"
                  value={form.human_preset}
                  onChange={(e) => set("human_preset", e.target.value)}
                >
                  <option value="default">Default (normal speed)</option>
                  <option value="careful">Careful (slower, deliberate)</option>
                </select>
              </div>
            )}
            {viewerMode === "vnc" && (
              <label className="flex items-center gap-2 text-sm text-gray-300 cursor-pointer">
                <input
                  type="checkbox"
                  checked={form.clipboard_sync ?? true}
                  onChange={(e) => set("clipboard_sync", e.target.checked)}
                  className="rounded border-border bg-surface-2"
                />
                Enable clipboard sync by default in VNC viewer
              </label>
            )}
            <label className="flex items-center gap-2 text-sm text-gray-300 cursor-pointer">
              <input
                type="checkbox"
                checked={form.auto_launch ?? false}
                onChange={(e) => set("auto_launch", e.target.checked)}
                className="rounded border-border bg-surface-2"
              />
              Launch automatically when Manager starts
            </label>
            <label className="flex items-start gap-2 text-sm text-gray-300 cursor-pointer">
              <input
                type="checkbox"
                checked={form.capture_preview ?? true}
                onChange={(e) => set("capture_preview", e.target.checked)}
                className="rounded border-border bg-surface-2 mt-0.5"
              />
              <span>
                Save a preview screenshot of the browser
                <span className="block text-xs text-gray-500">
                  Captures the page periodically while running, shown here after the profile stops.
                </span>
              </span>
            </label>
            <label className="flex items-start gap-2 text-sm text-gray-300 cursor-pointer">
              <input
                type="checkbox"
                checked={form.restore_session ?? true}
                onChange={(e) => set("restore_session", e.target.checked)}
                className="rounded border-border bg-surface-2 mt-0.5"
              />
              <span>
                Restore previous tabs on launch
                <span className="block text-xs text-gray-500">
                  Reopens the tabs that were open when this profile was last stopped.
                </span>
              </span>
            </label>
          </div>
        </section>

        {/* Compatibility */}
        <section>
          <h3 className="text-xs font-semibold text-gray-400 uppercase tracking-wider mb-3">Compatibility</h3>
          <label className="flex items-center gap-2 text-sm text-gray-300 cursor-pointer">
            <input
              type="checkbox"
              checked={form.allow_3p_cookies ?? false}
              onChange={(e) => set("allow_3p_cookies", e.target.checked)}
              className="rounded border-border bg-surface-2"
            />
            Allow third-party cookies for login, SSO, and challenge flows
          </label>
          <label className="flex items-start gap-2 text-sm text-gray-300 cursor-pointer mt-3">
            <input
              type="checkbox"
              checked={form.transparent_proxy ?? false}
              onChange={(e) => set("transparent_proxy", e.target.checked)}
              className="rounded border-border bg-surface-2 mt-0.5"
            />
            <span>
              Transparent proxy connection
              <span className="block text-xs text-gray-500">
                Stronger proxy connection mode. Requires an http:// proxy with a username and password.
              </span>
            </span>
          </label>
          <label className="flex items-start gap-2 text-sm text-gray-300 cursor-pointer mt-3">
            <input
              type="checkbox"
              checked={form.portable_cookies ?? false}
              onChange={(e) => set("portable_cookies", e.target.checked)}
              className="rounded border-border bg-surface-2 mt-0.5"
            />
            <span>
              Portable cookies
              <span className="block text-xs text-gray-500">
                Lets this profile move to another machine with its logins. Only cookies saved while this is on are portable, so turn it on before logging in.
              </span>
            </span>
          </label>
          <div className="mt-3">
            <label className="label">Default search engine</label>
            <select
              className="input"
              value={form.search_engine ?? "google"}
              onChange={(e) => set("search_engine", e.target.value as "google" | "bing" | "duckduckgo" | "none")}
            >
              <option value="google">Google</option>
              <option value="bing">Bing</option>
              <option value="duckduckgo">DuckDuckGo</option>
              <option value="none">None</option>
            </select>
            <p className="text-xs text-gray-500 mt-1">
              The browser's default. An engine you pick in the browser's own settings takes priority.
            </p>
          </div>
        </section>

        {/* Tags */}
        <section>
          <h3 className="text-xs font-semibold text-gray-400 uppercase tracking-wider mb-3">Tags</h3>
          {(form.tags ?? []).length > 0 && (
            <div className="flex flex-wrap gap-1.5 mb-3">
              {(form.tags ?? []).map((t) => (
                <span
                  key={t.tag}
                  className="inline-flex items-center gap-1 text-xs px-2 py-1 rounded-full bg-surface-3 text-gray-300"
                  style={{ color: "#fff", backgroundColor: t.color ? `${t.color}70` : undefined }}
                >
                  {t.tag}
                  <button
                    type="button"
                    onClick={() => removeTag(t.tag)}
                    className="hover:opacity-70"
                  >
                    <X className="h-3 w-3" />
                  </button>
                </span>
              ))}
            </div>
          )}
          <div className="flex flex-wrap items-center gap-2">
            <div className="flex flex-wrap gap-1">
              {TAG_COLORS.map((c) => (
                <button
                  key={c}
                  type="button"
                  onClick={() => setTagColor(c)}
                  className="w-4 h-4 rounded-full border-2 transition-transform"
                  style={{
                    backgroundColor: c,
                    borderColor: tagColor === c ? "#fff" : "transparent",
                    transform: tagColor === c ? "scale(1.2)" : undefined,
                  }}
                />
              ))}
            </div>
            <input
              className="input flex-1"
              value={tagInput}
              onChange={(e) => setTagInput(e.target.value)}
              onKeyDown={(e) => { if (e.key === "Enter") { e.preventDefault(); addTag(); } }}
              placeholder="Add tag..."
            />
            <button type="button" onClick={addTag} className="btn-secondary text-xs">
              Add
            </button>
          </div>
        </section>

        <ExtensionsSection
          profile={profile}
          copyFrom={form.extension_copy_from}
          folders={form.extension_folders ?? []}
          onCreateChange={(copyFrom, folders) => setForm((prev) => ({ ...prev, extension_copy_from: copyFrom, extension_folders: folders }))}
        />

        {/* Advanced */}
        <details className="rounded-md border border-border bg-surface-1 p-3">
          <summary className="cursor-pointer text-xs font-semibold text-gray-400 uppercase tracking-wider">
            Advanced launch arguments
          </summary>
          <p className="text-xs text-gray-500 my-3">
            Unrestricted Chromium flags. Advanced arguments can override Manager-controlled behavior.
          </p>
          {(form.launch_args ?? []).length > 0 && (
            <div className="flex flex-wrap gap-1.5 mb-3">
              {(form.launch_args ?? []).map((arg, index) => (
                <span
                  key={`${arg}-${index}`}
                  className="inline-flex items-center gap-1 text-xs px-2 py-1 rounded-full bg-surface-3 text-gray-300 font-mono"
                >
                  {arg}
                  <button type="button" onClick={() => removeLaunchArg(index)} className="hover:opacity-70">
                    <X className="h-3 w-3" />
                  </button>
                </span>
              ))}
            </div>
          )}
          <div className="flex gap-2">
            <input
              className="input flex-1 font-mono"
              value={launchArgInput}
              onChange={(e) => setLaunchArgInput(e.target.value)}
              onKeyDown={(e) => { if (e.key === "Enter") { e.preventDefault(); addLaunchArg(); } }}
              placeholder="--disable-features=Foo"
            />
            <button type="button" onClick={addLaunchArg} className="btn-secondary text-xs">Add</button>
          </div>
        </details>

        {/* Notes */}
        <section>
          <h3 className="text-xs font-semibold text-gray-400 uppercase tracking-wider mb-3">Notes</h3>
          <textarea
            className="input min-h-[80px] resize-y"
            value={form.notes ?? ""}
            onChange={(e) => set("notes", e.target.value || null)}
            placeholder="Optional notes about this profile..."
          />
        </section>
      </fieldset>
    </form>
  );
}
