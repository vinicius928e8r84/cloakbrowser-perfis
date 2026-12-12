import { ProfileFormExtras } from "./ProfileFormExtras";
import { ProfileOptions } from "./ProfileOptions";
import { ProfileNetworkFields } from "./ProfileNetworkFields";
import { Check, Save } from "lucide-react";
import { createPortal } from "react-dom";
import { useEffect, useId, useRef, useState } from "react";
import { api, categoriasContingencia, loginFields, loginServices, shopifyAppFields, shopifyApps, userInfoFields, type GeracaoLoja, type ImagemBranding, type StoreGeneration, type UserInfo } from "../lib/api";
import { useGeoDoProxy } from "../hooks/useGeoDoProxy";
import { camposEndereco, paisEndereco } from "../lib/endereco";
import { EntradaComAcoes } from "./CampoComAcoes";
import { CamposInformacoes } from "./CamposInformacoes";
import { AssistenteDoPerfil } from "./AssistenteDoPerfil";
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

        <ProfileOptions
          form={form}
          set={set}
          hostOs={hostOs}
          viewerMode={viewerMode}
        />

        <ProfileFormExtras
          form={form}
          set={set}
          profile={profile}
          setForm={setForm}
        />

      </fieldset>
    </form>
  );
}
