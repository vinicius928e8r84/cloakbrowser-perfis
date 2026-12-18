export const userInfoFields = [
  ["address_country", "Country", "text"],
  ["address", "Address", "text"],
  ["address_complement", "Address Line 2", "text"],
  ["city", "City", "text"],
  ["address_region", "State / Region", "text"],
  ["postal_code", "ZIP Code", "text"],
  ["first_name", "First Name", "text"],
  ["last_name", "Last Name", "text"],
  ["birth", "Birth", "date"],
  ["expiration", "Expiração", "date"],
  ["ssn", "SSN", "password"],
  ["company_name", "Company Name", "text"],
  ["ein", "EIN", "password"],
  ["number", "Number", "tel"],
  ["email", "Email", "email"],
] as const;

export const loginServices = [
  ["gmail", "Gmail"],
  ["outlook", "Outlook"],
  ["shopify", "Shopify"],
  ["stripe", "Stripe"],
  ["facebook", "Facebook"],
  ["instagram", "Instagram"],
  ["tiktok", "TikTok"],
] as const;

export const loginFields = [
  ["email", "E-mail", "email"],
  ["password", "Senha", "password"],
  ["recovery_email", "E-mail de recuperação", "email"],
  ["recovery_number", "Número de recuperação", "tel"],
  ["two_factor", "2FA", "password"],
] as const;

type Service = typeof loginServices[number][0];
type Login = Partial<Record<typeof loginFields[number][0], string>> & { recovery_codes?: string };

export const shopifyApps = [
  ["online_store", "API online"],
  ["redirect", "Colcap"],
] as const;

export const shopifyAppFields = [
  ["domain", "Domínio", "text"],
  ["client_id", "Client ID", "text"],
  ["client_secret", "Client Secret", "password"],
  ["access_token", "Token de acesso", "password"],
] as const;

type ShopifyApps = Partial<Record<
  typeof shopifyApps[number][0],
  Partial<Record<typeof shopifyAppFields[number][0], string>> | null
>>;

export type DadosUsuario = Partial<Record<typeof userInfoFields[number][0], string>> & {
  drive_link?: string;
};

export const storeInfoFields = [
  ["language", "Idioma"],
  ["currency", "Moeda"],
  ["market", "Mercado"],
  ["timezone", "Fuso horário"],
] as const;

export const storeMarketingFields = [
  ["domain", "Domínio", "text"],
  ["email", "E-mail", "email"],
  ["phone", "Telefone público de suporte", "tel"],
  ["public_address", "Endereço comercial público completo", "text"],
  ["business_type", "Forma jurídica da empresa", "text"],
  ["delivery_hours", "Prazo de entrega digital (horas)", "number"],
  ["facebook", "Facebook", "text"],
  ["instagram", "Instagram", "text"],
  ["whatsapp", "WhatsApp", "tel"],
  ["tiktok", "TikTok", "text"],
  ["sms", "SMS", "tel"],
  ["twitter", "Twitter", "text"],
] as const;

export type StoreProduct = {
  id: string;
  name: string;
  kind: string;
  price: string;
  quantity: number | null;
};

export const storeBrandingGroups = [
  ["Posicionamento", [
    ["alternate_names", "Nomes alternativos", "text"],
    ["subniche", "Subnicho", "text"],
    ["audience", "Público-alvo", "text"],
    ["product_categories", "Categorias de produtos", "text"],
    ["value_proposition", "Proposta de valor", "textarea"],
    ["archetype", "Arquétipo da marca", "text"],
    ["voice", "Tom de voz", "text"],
    ["approved_claims", "O que a marca pode afirmar", "textarea"],
    ["words_to_avoid", "Palavras e abordagens a evitar", "textarea"],
  ]],
  ["Textos da marca", [
    ["slogan", "Slogan principal", "text"],
    ["alternate_slogans", "Slogans alternativos", "textarea"],
    ["short_description", "Descrição curta", "textarea"],
    ["long_description", "Descrição longa", "textarea"],
    ["about", "Sobre nós", "textarea"],
  ]],
  ["Identidade visual", [
    ["heading_font", "Fonte dos títulos", "text"],
    ["body_font", "Fonte do corpo do texto", "text"],
    ["logo_brief", "Briefing do logo", "textarea"],
  ]],
  ["SEO", [
    ["seo_title", "Título SEO", "text"],
    ["seo_description", "Meta descrição", "textarea"],
  ]],
] as const;

export const storeBrandingColors = [
  ["primary_color", "Primária"],
  ["accent_color", "Destaque"],
  ["background_color", "Fundo"],
  ["text_color", "Texto"],
] as const;

type BrandingField = typeof storeBrandingGroups[number][1][number][0] | typeof storeBrandingColors[number][0];
export type CampoGeravelBranding = BrandingField | "secondary_colors";

export const camposGeraveisBranding: CampoGeravelBranding[] = [
  ...storeBrandingGroups.flatMap(([, campos]) => campos.map(([campo]) => campo)),
  ...storeBrandingColors.map(([campo]) => campo),
  "secondary_colors",
];

export type StoreBranding = Partial<Record<BrandingField, string>> & {
  logo_url?: string;
  secondary_colors?: string[];
  generated_brand?: string;
  generated_niche?: string;
};

export const imagensDeBranding = [
  ["logo", "Logo principal"],
  ["logo-horizontal", "Logo horizontal"],
  ["icone", "Ícone da marca"],
  ["logo-preto", "Logo em preto"],
  ["logo-branco", "Logo em branco"],
  ["hero-desktop", "Banner principal · desktop"],
  ["colecao", "Banner de coleção"],
  ["faixa", "Faixa neutra"],
  ["hero-mobile", "Banner principal · mobile"],
] as const;

export type ImagemBranding = typeof imagensDeBranding[number][0];
export type ModoImagem = "auto" | "manual";
export type ModosImagemBranding = Partial<Record<ImagemBranding, ModoImagem>>;
export type VersoesImagemBranding = Partial<Record<ImagemBranding, Partial<Record<ModoImagem, string>>>>;
export type IdentidadeVisual = {
  brand: string;
  niche: string;
  subniche?: string;
  categories?: string;
  audience?: string;
  logo_brief?: string;
  primary?: string;
  secondary?: string;
  accent?: string;
  background?: string;
  text?: string;
};

export function urlImagemBranding(profileId: string, imagem: ImagemBranding, modo: ModoImagem) {
  return `/api/profiles/${encodeURIComponent(profileId)}/branding-images/${imagem}/${modo}`;
}

export type ContagemVerificacaoLoja = {
  count: number;
  history: { occurrence: number; day: string }[];
};

export type EstadoVerificacaoLoja = {
  unverified: boolean;
  verified: ContagemVerificacaoLoja;
  denied: ContagemVerificacaoLoja;
};

export type StoreInfo = Partial<Record<typeof storeInfoFields[number][0], string>> & {
  use_defaults?: boolean;
  store_theme?: string;
  products?: string;
  use_default_products?: boolean;
  product_catalog?: StoreProduct[] | null;
  product_types?: string[];
  niche?: string;
  random_niche?: boolean | null;
  brand?: string;
  random_brand?: boolean | null;
  verification_count?: number;
  verification?: EstadoVerificacaoLoja | null;
  marketing?: string;
  use_store_marketing?: boolean;
  branding?: StoreBranding | null;
  branding_image_modes?: ModosImagemBranding;
  use_auto_branding?: boolean;
  branding_manual_fields?: CampoGeravelBranding[] | null;
  marketing_channels?: Partial<Record<typeof storeMarketingFields[number][0], string | null>> | null;
};

export type StoreGeneration = {
  enabled: boolean;
  platform: "shopify" | "web";
  category: "info" | "nutra" | "fisico";
  format: "vitrine" | "checkout";
  use_profile_info?: boolean;
  manual_info?: DadosUsuario | null;
  store_info?: StoreInfo | null;
};

export type UserInfo = DadosUsuario & {
  processos_concluidos?: Record<string, Record<string, boolean>>;
  documentos_procurados?: Partial<Record<"ssn" | "ein", boolean>>;
  nome_conexao?: string | null;
  formato_conexao?: StoreGeneration["format"] | null;
  store_generation?: StoreGeneration | null;
  logins?: Partial<Record<Exclude<Service, "shopify">, Login | null>> & {
    shopify?: (Login & { apps?: ShopifyApps | null }) | null;
  };
};

export type GeracaoLoja = {
  etapa: "idle" | "running" | "paused" | "ready" | "error";
  controle?: "pausar" | "apagar";
  fase?: string;
  erro?: string;
  pacote?: boolean;
  marca?: string;
  nicho?: string;
  produtos?: { titulo: string; handle: string }[];
  shopify?: "sem_conexao" | "rascunhos" | "pronto" | "publicado";
  versao?: string;
  publicando?: boolean;
  tema_url?: string;
  desatualizada?: boolean;
  estilo_cadastrado?: boolean;
};

export type EstiloDeLoja = {
  id: string;
  nome: string;
  criado_em: string;
  platform: StoreGeneration["platform"];
  category: StoreGeneration["category"];
  format: StoreGeneration["format"];
  store_info: StoreInfo;
};

export type PreparacaoShopify = {
  etapa: "idle" | "running" | "ready" | "error";
  mensagem: string;
  erro?: string | null;
  manual?: boolean;
  dominio?: string | null;
};

export function urlGeracaoLoja(id: string, sufixo = "") {
  return `/api/profiles/${encodeURIComponent(id)}/store-generation${sufixo}`;
}
