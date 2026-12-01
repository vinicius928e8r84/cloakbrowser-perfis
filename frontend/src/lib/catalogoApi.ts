import { request } from "./api";

export interface Trava {
  mac: string;
  desde: string;
}

export interface ConferenciaDoCatalogo {
  ligado: boolean;
  servidor: boolean;
  mensagem: string | null;
}

export const INTERVALO_DA_CONFERENCIA_MS = 30_000;

export const catalogoApi = {
  conferir: () => request<ConferenciaDoCatalogo>("/api/catalogo/conferir", { method: "POST" }),
};

function haQuanto(desde: Date, agora: Date): string {
  const minutos = Math.max(0, Math.floor((agora.getTime() - desde.getTime()) / 60_000));
  if (minutos < 1) return "agora há pouco";
  if (minutos < 60) return `há ${minutos} min`;
  const horas = Math.floor(minutos / 60);
  if (horas < 24) return `há ${horas} h`;
  const dias = Math.floor(horas / 24);
  return dias === 1 ? "há 1 dia" : `há ${dias} dias`;
}

export function textoDaTrava(trava: Trava, agora: Date = new Date()): string {
  const desde = new Date(trava.desde);
  if (Number.isNaN(desde.getTime())) return `Com ${trava.mac}`;
  const hora = desde.toLocaleTimeString("pt-BR", { hour: "2-digit", minute: "2-digit" });
  return `Com ${trava.mac} desde ${hora} (${haQuanto(desde, agora)})`;
}

export function textoDoSelo(criadoEmMac: string | null | undefined): string {
  return criadoEmMac ? `Novo · criado em ${criadoEmMac}` : "Novo";
}
