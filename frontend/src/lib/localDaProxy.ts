import { camposEndereco, paisEndereco } from "./endereco";
import type { UserInfo } from "./api";

export function localDaProxy(local: UserInfo) {
  const country = local.address_country ?? "";
  const regiao = local.address_region?.trim() ?? "";
  const { regioes }: { regioes: Record<string, string> } = camposEndereco(paisEndereco(country));
  return {
    country,
    city: local.city ?? "",
    region: Object.hasOwn(regioes, regiao) ? regioes[regiao] ?? regiao : regiao,
  };
}
