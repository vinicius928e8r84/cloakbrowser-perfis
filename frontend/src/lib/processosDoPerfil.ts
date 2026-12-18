import type { StoreGeneration, UserInfo } from "./lojaApiTipos";

export const processoCheckoutInfo = "shopify_checkout_info";
export const etapasCheckoutInfo = [
  ["criar_loja", "Criar loja"],
  ["verificar_email", "Verificar email"],
  ["2fa", "2FA"],
  ["dados", "Configurar dados pessoais e empresariais"],
  ["moeda", "Configurar moeda"],
  ["idioma", "Configurar idioma"],
  ["mercado", "Configurar mercado"],
  ["app_online", "Loja online"],
  ["app_clocap", "clocap"],
  ["disputas", "Chargeflow / Disputifier"],
  ["aftersell", "Aftersell"],
  ["digital_product", "Digital Product"],
  ["marca", "Marca"],
  ["imagens", "Imagens"],
  ["tema", "Tema"],
  ["produtos", "Produtos"],
  ["checkout", "Checkout"],
  ["dominio", "Trocar domínio"],
  ["email_pedido", "Email de pedido"],
  ["politicas", "Políticas"],
  ["payments", "Cadastrar payments"],
  ["paypal", "Desativar PayPal"],
  ["pixel", "Pixel"],
  ["webhook", "Webhook"],
  ["email_marketing", "Configurar email marketing"],
  ["dynadot", "Dynadot"],
  ["cloudflare", "Cloudflare"],
] as const;

export function usaCheckoutInfo(loja?: StoreGeneration | null) {
  return loja?.platform === "shopify" && loja.category === "info" && loja.format === "checkout";
}

const fasesConfiguracao = [
  ["Contas e segurança", ["criar_loja", "verificar_email", "2fa", "dados"]],
  ["Configuração da loja", ["moeda", "idioma", "mercado"]],
  ["Aplicativos", ["app_desenvolvedor", "disputas", "aftersell", "digital_product"]],
  ["Checkout e pagamentos", ["checkout", "payments", "paypal"]],
  ["Domínio e comunicação", ["grupo_dominio", "email_pedido", "email_marketing"]],
  ["Traqueamento", ["pixel", "webhook"]],
] as const;

const fasesGeracao = [
  ["Marca e catálogo", ["marca", "imagens", "tema", "produtos"]],
  ["Políticas", ["politicas"]],
] as const;

export const processosShopify = [
  ["Configurar loja", fasesConfiguracao],
  ["Gerar loja", fasesGeracao],
] as const;

export type RegistroEtapa = {
  estado: "pendente" | "aguardando" | "em_andamento" | "concluido" | "erro";
  logs?: { data: string; mensagem: string; origem: string; estado: RegistroEtapa["estado"] }[];
  origem: "manual" | "api" | "agente";
  atualizado_em: string;
};
export type EstadoProcessos = Record<string, Record<string, RegistroEtapa>>;

export const gruposDeEtapas: Record<string, { nome: string; chaves: string[] }> = {
  app_desenvolvedor: { nome: "App de desenvolvedor", chaves: ["app_online", "app_clocap"] },
  grupo_dominio: { nome: "Domínio", chaves: ["dynadot", "cloudflare", "dominio"] },
};

export function folhasDasEtapas(chaves: readonly string[]): string[] {
  return chaves.flatMap(chave => gruposDeEtapas[chave]?.chaves ?? [chave]);
}

export const etapasConfiguracao = fasesConfiguracao.flatMap(([, chaves]) => folhasDasEtapas(chaves));

export function etapasMarcadas(dados: EstadoProcessos, perfil: UserInfo) {
  const registros = dados[processoCheckoutInfo] ?? {};
  const antigos = perfil.processos_concluidos?.[processoCheckoutInfo] ?? {};
  return Object.fromEntries(etapasCheckoutInfo.map(([chave]) => {
    const legado = chave.startsWith("app_") ? antigos.app : ["dynadot", "cloudflare"].includes(chave) && antigos.logins_externos;
    return [chave, registros[chave] ? registros[chave].estado === "concluido" : Boolean(antigos[chave] ?? legado)];
  }));
}
