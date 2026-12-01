import { request } from "./api";

export interface TravaVista {
  mac: string;
  desde: string;
  deste_mac: boolean;
  mensagem: string;
}

export interface TravaPerdida {
  por: string | null;
  quando: string | null;
  mensagem: string;
}

export interface VersaoSeparada {
  versao: string;
  quando: string;
  mac: string;
  mensagem: string;
}

export interface UsoDoPerfil {
  ligado: boolean;
  trava: TravaVista | null;
  perdida: TravaPerdida | null;
  separadas: VersaoSeparada[];
}

const base = (id: string) => `/api/profiles/${id}`;
const post = (caminho: string, corpo?: unknown) =>
  request<{ ok: boolean }>(caminho, { method: "POST", body: corpo ? JSON.stringify(corpo) : undefined });

export const usoApi = {
  ler: (id: string) => request<UsoDoPerfil>(`${base(id)}/uso`),

  forcar: (id: string, trava: TravaVista) =>
    post(`${base(id)}/forcar-liberacao`, { mac: trava.mac, desde: trava.desde }),

  usar: (id: string, versao: string) => post(`${base(id)}/versoes-separadas/${versao}/usar`),

  deixar: (id: string, versao: string) => post(`${base(id)}/versoes-separadas/${versao}/deixar`),
};
