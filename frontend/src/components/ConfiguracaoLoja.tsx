import { SeletorComSeta } from "./SeletorComSeta";
import { useLojaGerada } from "../lib/useLojaGerada";
import { Dado, MarcaGerada } from "./DadosGerados";
import { Segmentado } from "./Segmentado";
import { ChevronRight } from "lucide-react";
import { pendenciasLoja, type Pendencia } from "../lib/pendenciasLoja";
import { useEffect, useId, useState, useRef } from "react";
import { camposGeraveisBranding, storeInfoFields, userInfoFields, type DadosUsuario, type EstiloDeLoja, type GeracaoLoja, type ImagemBranding, type StoreGeneration } from "../lib/api";
import { idiomasLoja, moedasLoja, opcoesFuso } from "../lib/catalogoLoja";
import { OpcoesSeletorLoja, PainelSeletorLoja } from "./SeletorLoja";
import { BrandingDaLoja } from "./BrandingDaLoja";
import { ImagensDeBranding, type ImagemPendente } from "./ImagensDeBranding";
import { MarketingDaLoja } from "./MarketingDaLoja";
import { ProdutosDaLoja } from "./ProdutosDaLoja";
import { MercadoLoja } from "./MercadoLoja";
import { CamposInformacoes } from "./CamposInformacoes";
import { ResultadoDaLoja } from "./ResultadoDaLoja";
import { VerificacaoDaLoja } from "./VerificacaoDaLoja";
import { CampoTemaDaLoja } from "./TemaDaLoja";
import { temaAleatorio, temaPadrao, temasDaCombinacao } from "../lib/temasDaLoja";
import { AcaoDaLoja } from "./AcaoDaLoja";
import { apiEstilosDeLoja } from "../lib/estilosDeLojaApi";

function fluxoGerado(status: GeracaoLoja | null) {
  return status?.etapa === "ready" || (status?.etapa === "error" && !!status.pacote);
}

const padrao: StoreGeneration = {
  enabled: false,
  platform: "shopify",
  category: "info",
  format: "checkout",
};

function assinatura(config: StoreGeneration): string {
  return JSON.stringify({
    ...config, use_profile_info: config.use_profile_info ?? true,
    store_info: { ...config.store_info, use_defaults: config.store_info?.use_defaults ?? true },
  }, (_chave, valor) => valor && typeof valor === "object" && !Array.isArray(valor)
    ? Object.fromEntries(Object.entries(valor).sort(([a], [b]) => a.localeCompare(b))) : valor);
}

const padraoLoja = {
  language: "en",
  currency: "USD",
  market: "US",
  timezone: "America/New_York",
};

const campos = [
  ["platform", "Plataforma", [["shopify", "Shopify"], ["web", "Web"]]],
  ["category", "Categoria", [["info", "Infoproduto"], ["nutra", "Nutra"], ["fisico", "Físico"]]],
  ["format", "Formato", [["vitrine", "Vitrine"], ["checkout", "Checkout"]]],
] as const;

interface Props {
  profileId?: string;
  imagensPendentes: Partial<Record<ImagemBranding, ImagemPendente>>;
  onImagemPendente: (imagem: ImagemBranding, tarefa?: ImagemPendente) => void;
  perfil: DadosUsuario;
  valor?: StoreGeneration | null;
  disabled: boolean;
  abrirProdutos?: boolean;
  onConfigurarManual?: () => void;
  geracao: GeracaoLoja | null;
  onAtualizarGeracao?: (status: GeracaoLoja) => void;
  onChange: (valor: StoreGeneration) => void;
  onGerar: (valor: StoreGeneration) => void;
}

export function ConfiguracaoLoja({ abrirProdutos, onConfigurarManual, profileId, perfil, valor, disabled: bloqueado, onChange: comunicarMudanca, onGerar, geracao, onAtualizarGeracao, imagensPendentes, onImagemPendente }: Props) {
  const abas = ["Conta", "Marca", "Imagens", "Produtos", "Contato", "Redes Sociais"] as const;
  const [aba, setAba] = useState<typeof abas[number]>(abrirProdutos ? "Produtos" : "Conta");
  const [estilos, setEstilos] = useState<EstiloDeLoja[]>([]);
  const [original, setOriginal] = useState(() => assinatura(valor ?? padrao));
  const [cadastradoAgora, setCadastradoAgora] = useState(false);
  const disabled = bloqueado || geracao?.etapa === "running" || geracao?.etapa === "paused";
  const onChange = comunicarMudanca;
  useEffect(() => {
    const controle = new AbortController();
    apiEstilosDeLoja.listar(controle.signal).then((lista) => {
      if (!controle.signal.aborted) setEstilos(lista);
    }).catch(() => {});
    return () => controle.abort();
  }, []);
  useEffect(() => { setOriginal(assinatura(valor ?? padrao)); setCadastradoAgora(false); }, [profileId, geracao?.etapa]);
  const config = valor ?? padrao;
  const comResumo = aba === "Conta" || aba === "Marca";
  const info = config.store_info;
  const gerada = useLojaGerada(profileId, geracao);
  const editor = useRef<HTMLFieldSetElement>(null);
  const prazoPadrao = config.category === "info" && !info?.marketing_channels?.delivery_hours;
  const corrigirPrazo = prazoPadrao && geracao?.erro?.includes("prazo de entrega");
  const pendencias = pendenciasLoja(geracao?.erro, prazoPadrao ? {
    ...info, marketing_channels: { ...info?.marketing_channels, delivery_hours: "1" },
  } : info);
  const [destino, irPara] = useState<Pendencia>();
  useEffect(() => {
    if (!destino || aba !== "Contato") return;
    const campo = editor.current?.querySelector<HTMLInputElement>(`[data-pendencia="${destino.campo}"]`);
    campo?.focus({ preventScroll: true });
    campo?.scrollIntoView?.({ block: "center" });
    irPara(undefined);
  }, [destino, aba]);
  const pronta = fluxoGerado(geracao);
  const [fusos] = useState(opcoesFuso);
  const fluxoAtual = config.platform === "shopify" && config.category === "info" && config.format === "checkout";

  const seletorId = useId();
  const brandingManual = config.store_info?.branding_manual_fields
    ?? (config.store_info?.use_auto_branding === false ? camposGeraveisBranding : []);
  const marca = gerada.marca ? { ...info?.branding, ...gerada.marca } : info?.branding;
  if (marca && gerada.marca) {
    for (const campo of brandingManual) {
      Object.assign(marca, { [campo]: info?.branding?.[campo] ?? gerada.marca[campo] });
    }
  }
  const definir = (campos: Partial<NonNullable<StoreGeneration["store_info"]>>) => onChange({
    ...config, store_info: { ...info, ...campos },
  });
  const paleta = [marca?.primary_color || "#103776", marca?.accent_color || "#387ef2",
    marca?.secondary_colors?.[0] || "#aad8fc", marca?.background_color || "#f6f7fa"];
  const usarPadrao = config.store_info?.use_defaults ?? true;
  const usarPerfil = config.use_profile_info ?? true;
  const dadosConta = config.manual_info ?? Object.fromEntries(
    userInfoFields.map(([campo]) => [campo, perfil[campo]]),
  );
  const atualizarDados = (alteracao: DadosUsuario) => onChange({
    ...config,
    manual_info: { ...dadosConta, ...alteracao },
  });

  function alterarCombinacao(campo: (typeof campos)[number][0], valor: string) {
    const proximo = { ...config, [campo]: valor } as StoreGeneration;
    const tema = config.store_info?.store_theme;
    if (tema && tema !== temaAleatorio && tema !== temaPadrao
      && !temasDaCombinacao(proximo).some((item) => item.id === tema)
      && !estilos.some((estilo) => estilo.id === tema && estilo.platform === proximo.platform
        && estilo.category === proximo.category && estilo.format === proximo.format)) {
      proximo.store_info = { ...config.store_info, store_theme: temaPadrao };
    }
    onChange(proximo);
  }

  function aplicarEstilo(estilo: EstiloDeLoja) {
    onChange({
      ...config,
      platform: estilo.platform,
      category: estilo.category,
      format: estilo.format,
      store_info: { ...estilo.store_info, store_theme: estilo.id },
    });
  }

  function atualizarLoja(novo: StoreGeneration) {
    if (fluxoAtual && pendencias?.[0]) {
      setAba("Contato");
      irPara(pendencias[0]);
      return;
    }
    if (novo.category === "info" && !novo.store_info?.marketing_channels?.delivery_hours) {
      novo = { ...novo, store_info: { ...novo.store_info, marketing_channels: {
        ...novo.store_info?.marketing_channels, delivery_hours: "1",
      } } };
    }
    if (!pronta || !gerada.marca || !fluxoAtual) return onGerar(novo);
    const dados = { ...novo.store_info };
    if ((dados.random_brand ?? !dados.brand?.trim()) && gerada.marca.generated_brand) {
      dados.brand = gerada.marca.generated_brand;
      dados.random_brand = false;
    }
    if ((dados.random_niche ?? !dados.niche?.trim()) && gerada.marca.generated_niche) {
      dados.niche = gerada.marca.generated_niche;
      dados.random_niche = false;
    }
    onGerar({ ...novo, store_info: dados });
  }

  function aoCadastrarEstilo(estilo: EstiloDeLoja) {
    setEstilos((anteriores) => [...anteriores.filter((item) => item.id !== estilo.id), estilo]);
    setCadastradoAgora(true);
  }

  return (
    <fieldset ref={editor} disabled={bloqueado} className="editor-loja min-w-0">
      <div className="acoes-editor-loja" role="group" aria-label="Ações da loja">
      <Segmentado rotulo="Seções da loja" className="abas-loja" itens={abas} valor={aba} alterar={setAba}
        desativado={item => !fluxoAtual && item !== "Conta"} />
      {gerada.aviso && <p role="status">{gerada.aviso}</p>}
      <AcaoDaLoja onConfigurarManual={onConfigurarManual} profileId={profileId} config={config} fluxoAtual={fluxoAtual} geracao={geracao}
        onAtualizarGeracao={onAtualizarGeracao} editou={!!corrigirPrazo || assinatura(config) !== original} cadastradaAgora={cadastradoAgora} onGerar={atualizarLoja} onEstiloCadastrado={aoCadastrarEstilo} />
      </div>
      <fieldset disabled={disabled} className="min-w-0 contents">
      <div className={fluxoAtual && comResumo ? "divisao-painel" : ""}>
        <div className="conteudo-editor-loja min-w-0">
      {geracao?.etapa === "error" && pendencias && fluxoAtual && <ResultadoDaLoja result={geracao} pendencias={pendencias}
        corrigir={item => { setAba("Contato"); irPara(item); }} />}
      <div hidden={aba !== "Conta" && fluxoAtual} className="conta-editor-loja">
          <fieldset className={fluxoAtual ? "bloco-painel space-y-3" : ""}>
            {fluxoAtual && <legend className="px-1 text-sm font-semibold text-slate-200">Informações de conta</legend>}
            {fluxoAtual && <label className="flex items-center gap-2 text-sm text-slate-200">
              <input type="checkbox" role="switch" checked={usarPerfil}
                onChange={(event) => onChange({
                  ...config,
                  use_profile_info: event.target.checked,
                  manual_info: event.target.checked ? config.manual_info : dadosConta,
                })} />
              Usar informações do perfil
            </label>}
        <div className="grid gap-3 sm:grid-cols-2">
          {campos.map(([campo, rotulo, opcoes]) => (
            <label key={campo}>
              <span className="label">{rotulo}</span>
              <SeletorComSeta value={config[campo]} onChange={(event) => {
                const opcao = opcoes.find(([id]) => id === event.target.value);
                if (opcao) alterarCombinacao(campo, opcao[0]);
              }}>
                {opcoes.map(([id, nome]) => <option key={id} value={id}>{nome}</option>)}
              </SeletorComSeta>
            </label>
          ))}
          <CampoTemaDaLoja valor={config.store_info?.store_theme} combinacao={config} bloqueado={disabled}
            estilos={estilos} onAplicar={aplicarEstilo}
            onChange={(store_theme) => onChange({ ...config, store_info: { ...config.store_info, store_theme } })} />
        </div>
            {fluxoAtual && !usarPerfil && (
              <CamposInformacoes userInfo={dadosConta} disabled={disabled} onChange={atualizarDados} />
            )}
          </fieldset>
        {fluxoAtual && (
          <fieldset className="bloco-painel space-y-3">
            <legend className="px-1 text-sm font-semibold text-slate-200">Informações da loja</legend>
            <label className="mb-3 flex items-center gap-2 text-sm text-slate-200">
              <input type="checkbox" role="switch" checked={usarPadrao}
                onChange={(event) => onChange({
                  ...config,
                  store_info: { ...config.store_info, use_defaults: event.target.checked },
                })} />
              Padrão
            </label>
            <div className="grid gap-3 sm:grid-cols-2">
              {storeInfoFields.map(([campo, rotulo]) => {
                const valorPadrao = padraoLoja[campo];
                const bloqueado = usarPadrao;
                const salvo = config.store_info?.[campo];
                const texto = bloqueado ? valorPadrao : salvo || valorPadrao;
                const atualizar = (novo: string) => onChange({
                  ...config,
                  store_info: { ...config.store_info, [campo]: novo },
                });
                if (pronta) return <Dado key={campo} rotulo={rotulo} valor={usarPadrao ? valorPadrao : salvo ?? valorPadrao}
                  placeholder={valorPadrao} mudar={v => definir({ ...(usarPadrao ? padraoLoja : {}), use_defaults: false,
                    [campo]: campo === "currency" ? v.toUpperCase() : v })} />;
                if (campo === "market") {
                  return <MercadoLoja key={campo} valor={bloqueado ? padraoLoja.market : salvo ?? padraoLoja.market}
                    bloqueado={bloqueado || disabled} onChange={atualizar} />;
                }
                const opcoes = { language: idiomasLoja, currency: moedasLoja, timezone: fusos };
                const lista = opcoes[campo];
                const nome = lista.find(([id]) => id === texto)?.[1];
                const itens = nome ? lista : [[texto, texto] as const, ...lista];
                return (
                  <PainelSeletorLoja key={campo} campo={rotulo} resumo={nome ?? texto}
                    bloqueado={bloqueado || disabled}
                    dica={campo === "timezone" ? "Pesquisar região, cidade ou UTC" : undefined}>
                    {(coincide, filtrando, fechar) => (
                      <OpcoesSeletorLoja key={String(filtrando)} lista={itens} valor={texto} coincide={coincide}
                        onChange={(id) => { atualizar(id); fechar(); }} />
                    )}
                  </PainelSeletorLoja>
                );
              })}
            </div>
            <div className="mt-4 grid grid-cols-2 items-start gap-3">
              {([
                ["niche", "random_niche", "Nicho", "Nome do nicho"],
                ["brand", "random_brand", "Nome da marca", "Nome da marca"],
              ] as const).map(([campo, modo, titulo, rotulo]) => {
                const texto = config.store_info?.[campo] ?? "";
                const aleatorio = config.store_info?.[modo] ?? !texto.trim();
                const gerado = campo === "brand" ? gerada.marca?.generated_brand : gerada.marca?.generated_niche;
                if (pronta) return <Dado key={campo} rotulo={titulo} valor={aleatorio ? gerado ?? texto : texto}
                  mudar={v => definir({ [campo]: v, [modo]: false })} />;
                const mudarModo = (valor: boolean) => onChange({
                  ...config,
                  store_info: { ...config.store_info, [modo]: valor, ...(!valor && gerado ? { [campo]: gerado } : {}) },
                });
                return (
                  <PainelSeletorLoja key={campo} campo={titulo}
                    resumo={aleatorio ? "Aleatório" : texto || "Personalizado"} bloqueado={disabled} pesquisavel={false}>
                    {() => (
                      <fieldset aria-label={titulo} className="space-y-2 p-2 text-sm text-slate-200">
                        <label className="flex items-center gap-2">
                          <input type="radio" className="accent-teal-300" name={`${seletorId}-${campo}`}
                            checked={aleatorio} onChange={() => mudarModo(true)} />
                          Aleatório
                        </label>
                        <label className="flex items-center gap-2">
                          <input type="radio" className="accent-teal-300" name={`${seletorId}-${campo}`}
                            checked={!aleatorio} onChange={() => mudarModo(false)} />
                          Personalizado
                        </label>
                        {!aleatorio && (
                          <label className="block">
                            <span className="label">{rotulo}</span>
                            <input className="input" value={texto} onChange={(event) => onChange({
                              ...config,
                              store_info: { ...config.store_info, [campo]: event.target.value },
                            })} />
                          </label>
                        )}
                      </fieldset>
                    )}
                  </PainelSeletorLoja>
                );
              })}
            </div>
          </fieldset>
        )}
      </div>
      {fluxoAtual && aba === "Marca" && (
        pronta ? <MarcaGerada marca={marca ?? {}} alterar={(campo, valor) => definir({
          branding_manual_fields: [...new Set([...brandingManual, campo])],
          branding: { ...info?.branding, [campo]: valor },
        })} /> : <BrandingDaLoja dados={marca} disabled={disabled}
          manuais={brandingManual}
          onModo={(branding_manual_fields) => onChange({
            ...config,
            store_info: { ...config.store_info, branding_manual_fields },
          })}
          onChange={(branding) => onChange({
            ...config,
            store_info: { ...config.store_info, branding: {
              ...info?.branding, ...Object.fromEntries(brandingManual.map(c => [c, branding[c]])),
            } },
          })} />
      )}
      {fluxoAtual && aba === "Imagens" && (
        <ImagensDeBranding pronta={pronta} geradas={gerada.imagens} profileId={profileId} pendentes={imagensPendentes} onPendente={onImagemPendente} modos={config.store_info?.branding_image_modes}
          logoAnterior={config.store_info?.branding?.logo_url}
          identidade={{
            brand: (!config.store_info?.random_brand && config.store_info?.brand?.trim())
              || marca?.generated_brand || "",
            niche: (!config.store_info?.random_niche && config.store_info?.niche?.trim())
              || marca?.generated_niche || "",
            subniche: marca?.subniche, categories: marca?.product_categories, audience: marca?.audience,
            logo_brief: marca?.logo_brief, primary: marca?.primary_color, secondary: marca?.secondary_colors?.[0],
            accent: marca?.accent_color, background: marca?.background_color, text: marca?.text_color,
          }}
          onModo={(imagem, modo) => onChange({
            ...config,
            store_info: {
              ...config.store_info,
              branding_image_modes: { ...config.store_info?.branding_image_modes, [imagem]: modo },
            },
          })} />
      )}
      {fluxoAtual && aba === "Produtos" && (
        <div className="produtos-editor-loja">
          <ProdutosDaLoja pronta={pronta} titulos={gerada.titulos} gerados={gerada.produtos} dados={config.store_info} disabled={disabled}
            moeda={usarPadrao ? padraoLoja.currency : config.store_info?.currency || padraoLoja.currency}
            onChange={(alteracao) => onChange({
              ...config,
              store_info: { ...config.store_info, ...alteracao },
            })} />
        </div>
      )}
      {fluxoAtual && (aba === "Contato" || aba === "Redes Sociais") && (
        <MarketingDaLoja imagens={gerada.sociais} perfilId={profileId} versao={geracao?.versao} sociais={aba === "Redes Sociais"} pendencias={pendencias} pronta={pronta} posts={gerada.posts} dados={{ ...info, branding: marca }} conta={usarPerfil ? perfil : (config.manual_info ?? {})} usarPerfil={usarPerfil}
          onChange={(alteracao) => onChange({
            ...config,
            store_info: { ...config.store_info, ...alteracao },
          })} />
      )}
      {!fluxoAtual && <p className="text-sm text-slate-400">Combinação reservada para uma etapa futura.</p>}
      {geracao?.etapa === "error" && (!pendencias || !fluxoAtual) && <ResultadoDaLoja result={geracao} />}
        </div>
        {fluxoAtual && comResumo && <aside className="grid min-w-0 content-start gap-4">
          <VerificacaoDaLoja info={info} onChange={verification => onChange({
            ...config,
            store_info: { ...info, verification, verification_count: verification.verified.count },
          })} />
          <section className="bloco-painel">
            <h3>Prévia da marca</h3>
            <img className="my-4 h-[120px] w-full rounded-xl" alt="" src="/lojas/paisagem-0.svg" />
            <strong>{(!info?.random_brand && info?.brand?.trim()) || marca?.generated_brand || geracao?.marca || "Nome a definir"}</strong>
            <p className="mt-1 text-[13px] text-[#717885]">{(!info?.random_niche && info?.niche) || marca?.generated_niche || geracao?.nicho}</p>
            <div className="mt-4 flex gap-3" aria-label="Paleta de cores">{paleta.map((cor, i) =>
              <span key={i} className="size-7 rounded-full border border-border" style={{ backgroundColor: cor }} title={cor} />)}</div>
          </section>
          {aba === "Marca" && <section className="bloco-painel">
            <h3>Conteúdo</h3>
            <button type="button" className="linha-painel" aria-label="Ver catálogo de produtos" onClick={() => setAba("Produtos")}>
              <span>Produtos<small>{info?.use_default_products === false ? (info.product_catalog?.length ?? 0) + " no catálogo" : gerada.produtos ? `${gerada.produtos.length} no catálogo` : "Padrão"}</small></span>
              <ChevronRight size={15} />
            </button>
            <button type="button" className="linha-painel" aria-label="Ver canais de contato" onClick={() => setAba("Contato")}>
              <span>Contato<small>Canais de contato</small></span><ChevronRight size={15} />
            </button>
          </section>}
        </aside>}
      </div>
      </fieldset>
    </fieldset>
  );
}
