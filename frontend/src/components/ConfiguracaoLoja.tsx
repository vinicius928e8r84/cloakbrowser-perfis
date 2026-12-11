import { useId, useState } from "react";
import { camposGeraveisBranding, storeInfoFields, userInfoFields, type DadosUsuario, type GeracaoLoja, type ImagemBranding, type StoreGeneration } from "../lib/api";
import { idiomasLoja, moedasLoja, opcoesFuso } from "../lib/catalogoLoja";
import { OpcoesSeletorLoja, PainelSeletorLoja } from "./SeletorLoja";
import { BrandingDaLoja } from "./BrandingDaLoja";
import { ImagensDeBranding, type ImagemPendente } from "./ImagensDeBranding";
import { MarketingDaLoja } from "./MarketingDaLoja";
import { ProdutosDaLoja } from "./ProdutosDaLoja";
import { MercadoLoja } from "./MercadoLoja";
import { CamposInformacoes } from "./CamposInformacoes";
import { ResultadoDaLoja } from "./ResultadoDaLoja";

const padrao: StoreGeneration = {
  enabled: false,
  platform: "shopify",
  category: "info",
  format: "checkout",
};

const padraoLoja = {
  language: "en",
  currency: "USD",
  market: "US",
  timezone: "America/New_York",
};

const campos = [
  ["platform", "Plataforma", [["shopify", "Shopify"], ["web", "Web"]]],
  ["category", "Categoria", [["info", "Info"], ["nutra", "Nutra"], ["fisico", "Físico"]]],
  ["format", "Formato", [["vitrine", "Vitrine"], ["checkout", "Checkout"]]],
] as const;

interface Props {
  profileId?: string;
  imagensPendentes: Partial<Record<ImagemBranding, ImagemPendente>>;
  onImagemPendente: (imagem: ImagemBranding, tarefa?: ImagemPendente) => void;
  perfil: DadosUsuario;
  valor?: StoreGeneration | null;
  disabled: boolean;
  geracao: GeracaoLoja | null;
  onChange: (valor: StoreGeneration) => void;
  onGerar: (valor: StoreGeneration) => void;
}

export function ConfiguracaoLoja({ profileId, perfil, valor, disabled, onChange, onGerar, geracao, imagensPendentes, onImagemPendente }: Props) {
  const config = valor ?? padrao;
  const [fusos] = useState(opcoesFuso);
  const fluxoAtual = config.platform === "shopify" && config.category === "info" && config.format === "checkout";

  const seletorId = useId();
  const brandingManual = config.store_info?.branding_manual_fields
    ?? (config.store_info?.use_auto_branding === false ? camposGeraveisBranding : []);
  const usarPadrao = config.store_info?.use_defaults ?? true;
  const usarPerfil = config.use_profile_info ?? true;
  const dadosConta = config.manual_info ?? Object.fromEntries(
    userInfoFields.map(([campo]) => [campo, perfil[campo]]),
  );
  const atualizarDados = (alteracao: DadosUsuario) => onChange({
    ...config,
    manual_info: { ...dadosConta, ...alteracao },
  });

  return (
    <fieldset disabled={disabled} className="space-y-4 rounded-xl border border-slate-700/70 bg-[#141c29] p-4">
      <div className="grid gap-3 sm:grid-cols-3">
        {campos.map(([campo, rotulo, opcoes]) => (
          <label key={campo}>
            <span className="label">{rotulo}</span>
            <select className="input" value={config[campo]} onChange={(event) => {
              const opcao = opcoes.find(([id]) => id === event.target.value);
              if (opcao) onChange({ ...config, [campo]: opcao[0] });
            }}>
              {opcoes.map(([id, nome]) => <option key={id} value={id}>{nome}</option>)}
            </select>
          </label>
        ))}
      </div>
      {fluxoAtual && (
        <fieldset className="rounded-lg border border-slate-700/70 p-3">
          <legend className="px-1 text-sm font-semibold text-slate-200">1. Informações de conta</legend>
          <label className="flex items-center gap-2 text-sm text-slate-200">
            <input type="checkbox" className="h-4 w-4 accent-teal-300" checked={usarPerfil}
              onChange={(event) => onChange({
                ...config,
                use_profile_info: event.target.checked,
                manual_info: event.target.checked ? config.manual_info : dadosConta,
              })} />
            Usar informações do perfil
          </label>
          {!usarPerfil && (
            <CamposInformacoes userInfo={dadosConta} disabled={disabled} onChange={atualizarDados} />
          )}
        </fieldset>
      )}
      {fluxoAtual && (
        <fieldset className="rounded-lg border border-slate-700/70 p-3">
          <legend className="px-1 text-sm font-semibold text-slate-200">2. Informações da loja</legend>
          <label className="mb-3 flex items-center gap-2 text-sm text-slate-200">
            <input type="checkbox" className="h-4 w-4 accent-teal-300" checked={usarPadrao}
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
              const mudarModo = (valor: boolean) => onChange({
                ...config,
                store_info: { ...config.store_info, [modo]: valor },
              });
              return (
                <PainelSeletorLoja key={campo} campo={titulo}
                  resumo={aleatorio ? "Aleatório" : texto || "Digitar"} bloqueado={disabled} pesquisavel={false}>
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
                        Digitar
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
          <div className="mt-4">
            <ProdutosDaLoja dados={config.store_info} disabled={disabled}
              moeda={usarPadrao ? padraoLoja.currency : config.store_info?.currency || padraoLoja.currency}
              onChange={(alteracao) => onChange({
                ...config,
                store_info: { ...config.store_info, ...alteracao },
              })} />
          </div>
          <MarketingDaLoja dados={config.store_info} numeroPerfil={perfil.number}
            onChange={(alteracao) => onChange({
              ...config,
              store_info: { ...config.store_info, ...alteracao },
            })} />
          <div className="mt-4">
            <BrandingDaLoja dados={config.store_info?.branding} disabled={disabled}
              manuais={brandingManual}
              onModo={(branding_manual_fields) => onChange({
                ...config,
                store_info: { ...config.store_info, branding_manual_fields },
              })}
              onChange={(branding) => onChange({
                ...config,
                store_info: { ...config.store_info, branding },
              })}>
              <ImagensDeBranding profileId={profileId} pendentes={imagensPendentes} onPendente={onImagemPendente} modos={config.store_info?.branding_image_modes}
                logoAnterior={config.store_info?.branding?.logo_url}
                identidade={{
                  brand: (!config.store_info?.random_brand && config.store_info?.brand?.trim())
                    || config.store_info?.branding?.generated_brand || "",
                  niche: (!config.store_info?.random_niche && config.store_info?.niche?.trim())
                    || config.store_info?.branding?.generated_niche || "",
                  subniche: config.store_info?.branding?.subniche,
                  categories: config.store_info?.branding?.product_categories,
                  audience: config.store_info?.branding?.audience,
                  logo_brief: config.store_info?.branding?.logo_brief,
                  primary: config.store_info?.branding?.primary_color,
                  secondary: config.store_info?.branding?.secondary_colors?.[0],
                  accent: config.store_info?.branding?.accent_color,
                  background: config.store_info?.branding?.background_color,
                  text: config.store_info?.branding?.text_color,
                }}
                onModo={(imagem, modo) => onChange({
                  ...config,
                  store_info: {
                    ...config.store_info,
                    branding_image_modes: { ...config.store_info?.branding_image_modes, [imagem]: modo },
                  },
                })} />
            </BrandingDaLoja>
          </div>
        </fieldset>
      )}
      {!fluxoAtual && <p className="text-sm text-slate-400">Combinação reservada para uma etapa futura.</p>}
      {profileId && geracao && <ResultadoDaLoja profileId={profileId} result={geracao} />}
      <div className="flex justify-end">
        <button type="button" className="btn-primary" disabled={!fluxoAtual || geracao?.etapa === "running"}
          onClick={() => onGerar({ ...config, enabled: true })}>
          {geracao?.etapa === "running" ? "Gerando loja…" : profileId ? "Gerar loja" : "Criar perfil e gerar loja"}
        </button>
      </div>
    </fieldset>
  );
}
