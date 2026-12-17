import { request } from "./api";
import type { EstiloDeLoja } from "./lojaApiTipos";

export const apiEstilosDeLoja = {
  listar: async (signal?: AbortSignal) => {
    const resposta = await request<{ estilos: EstiloDeLoja[] }>("/api/estilos-de-loja", { signal, cache: "no-store" });
    return resposta.estilos;
  },
  cadastrar: (profileId: string, nome: string) => request<EstiloDeLoja>(
    `/api/profiles/${encodeURIComponent(profileId)}/store-generation/estilo`,
    { method: "POST", body: JSON.stringify({ nome }) },
  ),
};
