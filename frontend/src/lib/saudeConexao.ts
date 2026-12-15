import { request, type ProxyTestResult } from "./api";

export type Leitura = {
  quando: number;
  ips: string[];
  webrtc: string[];
  dns: number | null;
  resolvedores: string[];
  ipv6: "pendente" | "presente" | "indisponivel";
};

export type Amostra = {
  quando: number;
  ip: string | null;
  ms: number | null;
  evento: "inicio" | "falha" | "retorno" | "troca" | "ok";
};

export type Saude = {
  ativo: boolean;
  minutos: number;
  segundos: number;
  inicial: string | null;
  amostras: number;
  trocas: number;
  falhas: number;
  lacunas: number;
  historico: Amostra[];
  leitura: Leitura | null;
};

export type TestePontual = ProxyTestResult & { quando: number };

export function amostraAtual(dados?: Saude, teste?: TestePontual) {
  const ultima = dados?.ativo ? dados.historico[0] : undefined;
  if (ultima && teste && teste.quando >= ultima.quando) return undefined;
  return ultima;
}

export type Pedido = { acao: "iniciar" | "parar" | "ler"; minutos?: number };

export function consultarSaude(id: string, pedido?: Pedido, signal?: AbortSignal) {
  return request<Saude>(`/api/profiles/${encodeURIComponent(id)}/saude`, {
    method: pedido ? "POST" : "GET",
    body: pedido ? JSON.stringify(pedido) : undefined,
    cache: "no-store", signal,
  });
}

export function alertaDeRede(dados?: Saude) {
  if (!dados) return "";
  const aba = dados.leitura;
  if (dados.historico[0]?.evento === "falha") return "Falha na medição";
  if (dados.trocas) return "Mudança de IP";
  if (aba?.webrtc.some(ip => !aba.ips.includes(ip))) return "WebRTC divergente";
  if (dados.falhas) return "Falha anterior";
  if (dados.lacunas) return "Medição incompleta";
  return "";
}
