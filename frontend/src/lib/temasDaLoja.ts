import type { StoreGeneration } from "./lojaApiTipos";

export type CombinacaoDaLoja = Pick<StoreGeneration, "platform" | "category" | "format">;

export type TemaDaLoja = CombinacaoDaLoja & {
  id: string;
  nome: string;
};

export const temaAleatorio = "aleatorio";
export const temaPadrao = "padrao";

export const temasDaLoja: readonly TemaDaLoja[] = [
  { id: "premium", nome: "Premium", platform: "shopify", category: "info", format: "checkout" },
  { id: "editorial", nome: "Editorial", platform: "shopify", category: "info", format: "checkout" },
  { id: "sea-moss", nome: "Sea Moss", platform: "shopify", category: "nutra", format: "vitrine" },
  { id: "omaze-cotswolds", nome: "Omaze Cotswolds", platform: "shopify", category: "fisico", format: "vitrine" },
  { id: "botb", nome: "BOTB", platform: "shopify", category: "fisico", format: "vitrine" },
  { id: "raffle-house", nome: "Raffle House", platform: "shopify", category: "fisico", format: "vitrine" },
];

export function temasDaCombinacao(combinacao: CombinacaoDaLoja): TemaDaLoja[] {
  return temasDaLoja.filter((tema) => tema.platform === combinacao.platform
    && tema.category === combinacao.category && tema.format === combinacao.format);
}

export function temaDaCombinacao(id: string | undefined, combinacao: CombinacaoDaLoja): TemaDaLoja | undefined {
  if (!id) return undefined;
  return temasDaCombinacao(combinacao).find((tema) => tema.id === id);
}

export function resumoDoTema(id: string | undefined, combinacao: CombinacaoDaLoja): string {
  if (id === temaAleatorio) return "Aleatório";
  if (id === temaPadrao) return "Padrão";
  return temaDaCombinacao(id, combinacao)?.nome ?? "Padrão";
}
