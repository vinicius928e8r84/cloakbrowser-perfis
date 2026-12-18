import { request, urlGeracaoLoja, type GeracaoLoja } from "./api";

export function publicarLoja(id: string, versao: string) {
  return request<GeracaoLoja>(urlGeracaoLoja(id, `?publicar=${encodeURIComponent(versao)}`), { method: "POST" });
}
