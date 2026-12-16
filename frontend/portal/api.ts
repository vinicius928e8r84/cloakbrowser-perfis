type Plano = "pro" | "plus" | "essencial";
export type Conta = { nome: string; papel: Plano; plano: { nome: Plano; perfis: number | null }; ate: string | null };
export type Perfil = { id: string; nome: string; notas: string; tags: string; grupo: string | null; equipe: string | null;
  atual: number; quando: string; meu: boolean; editar: boolean; ocupado: boolean; tamanho: number };
export type Grupo = { id: string; nome: string; meu: boolean; nivel: string; membros: { id: string; nome: string; nivel: string }[] };
export type Painel = { perfis: Perfil[]; grupos: Grupo[]; uso: number; cota: number; agora: string; plano: Conta["plano"] };
export type Aparelho = { id: string; aparelho: string; atual: boolean; ultimo_uso_em: string; criado_em: string };
export type Versao = { numero: number; arquivo: boolean; autor: string; quando: string };
export type Trava = { reserva: string; base: number };
export type Avisar = (texto: string) => void;

export const erro = (e: unknown) => e instanceof Error ? e.message : "Não foi possível concluir.";
export const data = (iso: string) => new Date(iso).toLocaleString("pt-BR", { dateStyle: "short", timeStyle: "short" });
export const hora = (iso?: string) => iso ? new Date(iso).toLocaleTimeString("pt-BR") : "Aguardando";
export function volume(b: number) {
  const escala = Math.min(3, Math.max(0, Math.floor(Math.log(Math.max(1, b)) / Math.log(1024))));
  return (b / 1024 ** escala).toLocaleString("pt-BR", { maximumFractionDigits: 2 }) + " " + ["B", "KiB", "MiB", "GiB"][escala];
}

export async function api<T = unknown>(rota: string, method = "GET", dados?: unknown, reserva?: string): Promise<T> {
  const arquivo = dados instanceof File;
  const headers: Record<string,string> = { "X-Clocap": "web", "Content-Type": arquivo ? "application/octet-stream" : "application/json" };
  if (reserva) headers.reserva = reserva;
  const res = await fetch("/v1" + rota, { method, headers, credentials: "same-origin", cache: "no-store",
    signal: AbortSignal.timeout(arquivo ? 120000 : 20000),
    body: arquivo ? dados : method === "GET" ? undefined : JSON.stringify(dados ?? {}),
  }).catch(() => { throw new Error("Sem resposta do servidor. Confira sua conexão e tente de novo."); });
  if (res.status === 401 && (rota !== "/sessao" || method !== "POST")) window.dispatchEvent(new Event("fim-sessao"));
  const json = await res.json().catch(() => null);
  if (!res.ok || !json) throw new Error(json?.detail ?? "Não foi possível confirmar a operação.");
  return json as T;
}

export const perfilUrl = (p: Perfil) => "/perfis/" + p.id;
export const reservar = (p: Perfil) => api<Trava & {dados:Perfil}>(perfilUrl(p) + "/abrir", "POST");
export const liberar = (p: Perfil, t: Trava) => api(perfilUrl(p) + "/liberar", "POST", t);
