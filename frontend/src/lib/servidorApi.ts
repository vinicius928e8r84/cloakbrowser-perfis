import { request } from "./api";

export interface ServidorConfig {
  endereco: string;
  conta: string;
}

export type EstadoDaConexao = "fora_da_rede" | "servidor_sem_resposta" | "ok";

export interface ResultadoDoTeste {
  estado: EstadoDaConexao;
  mensagem: string;
}

export const servidorApi = {
  ler: () => request<ServidorConfig>("/api/servidor"),

  gravar: (dados: Partial<ServidorConfig>) =>
    request<ServidorConfig>("/api/servidor", {
      method: "PUT",
      body: JSON.stringify(dados),
    }),

  testarConexao: () =>
    request<ResultadoDoTeste>("/api/servidor/testar-conexao", { method: "POST" }),
};
