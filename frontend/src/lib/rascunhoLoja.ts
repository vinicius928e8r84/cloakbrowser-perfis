import type { StoreGeneration, UserInfo } from "./api";

export type RascunhoLoja = Partial<Pick<StoreGeneration, "platform" | "category" | "format" | "use_profile_info">> & {
  brand?: string;
  niche?: string;
};

export function aplicarRascunho(info: UserInfo, rascunho: RascunhoLoja): UserInfo {
  const { brand, niche, ...opcoes } = rascunho;
  const anterior = info.store_generation;
  return {
    ...info,
    store_generation: {
      enabled: false, platform: "shopify", category: "info", format: "checkout",
      ...anterior, ...opcoes,
      store_info: {
        ...anterior?.store_info,
        ...(brand ? { brand, random_brand: false } : {}),
        ...(niche ? { niche, random_niche: false } : {}),
      },
    },
  };
}
