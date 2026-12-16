import type { Membro } from "../components/MembrosDoGrupo";
import { ApiError, request, type Profile } from "./api";

export type LocalUser = { id: string; name: string; email: string };
export type LocalGroups = {
  groups: string[];
  ownedPersonalProfiles?: string[];
  sharedPersonalProfiles?: string[];
  somenteSubgrupos?: string[];
  gruposGerenciados?: string[];
  membership: Record<string, string>;
  tags: Record<string, Profile["tags"]>;
  tagsPastas?: Record<string, Record<string, Profile["tags"]>>;
  tagsPerfis?: Profile["tags"];
  subdivisions: Record<string, string[]>;
  members: Record<string, Membro[]>;
  subdivisionMembership: Record<string, string | null>;
  users: LocalUser[];
};

export const general = "Geral";
export const groupsChanged = "cloakbrowser-groups-changed";
export const emailKey = (email: string) => email.trim().toLowerCase();

export function tagsDoLocal(dados: LocalGroups, grupo: string, pasta: string | null): Profile["tags"] {
  return grupo ? (pasta ? dados.tagsPastas?.[grupo]?.[pasta] ?? [] : []) : dados.tagsPerfis ?? [];
}

type Estado = { versao: string; dados: LocalGroups };
const vazio: LocalGroups = {
  groups: [], membership: {}, tags: {}, members: {},
  subdivisions: {}, subdivisionMembership: {}, users: [],
};
export const gruposApi = {
  adicionarPessoa: (pessoa_id: string, grupo: string, subgrupo: string | null) =>
    request<Estado>("/api/grupos/membros", { method: "POST", body: JSON.stringify({ pessoa_id, grupo, subgrupo }) }),
  definirGestao: (pessoa_id: string, grupo: string, gerenciar: boolean) =>
    request<Estado>("/api/grupos/membros", { method: "POST", body: JSON.stringify({ pessoa_id, grupo, gerenciar }) }),
  ler: () => request<Estado>("/api/grupos", { cache: "no-store" }),
  salvar: (estado: Estado) => request<Estado>("/api/grupos", { method: "PUT", body: JSON.stringify(estado) }),
};

let atual: Estado | undefined;
export const gruposCarregados = () => !!atual;
let geracao = 0;
let salvando = false;
export function readGroups(): LocalGroups {
  return structuredClone(atual?.dados ?? vazio);
}

function exibir(estado?: Estado) {
  if (estado && (!estado.versao || !Array.isArray(estado.dados?.groups))) throw Error("Servidor de grupos indisponível.");
  if (estado?.versao === atual?.versao) return;
  atual = estado;
  window.dispatchEvent(new Event(groupsChanged));
}

export function limparGrupos() {
  geracao++;
  exibir();
}

export async function atualizarGrupos() {
  if (salvando) return;
  const ordem = ++geracao;
  const resposta = await gruposApi.ler();
  if (ordem === geracao) exibir(resposta);
}

export async function adicionarPessoaAoGrupo(id: string, grupo: string, subgrupo: string | null) {
  const resposta = await gruposApi.adicionarPessoa(id, grupo, subgrupo);
  geracao++;
  exibir(resposta);
}

export async function definirGestaoDoGrupo(id: string, grupo: string, gerenciar: boolean) {
  const resposta = await gruposApi.definirGestao(id, grupo, gerenciar);
  geracao++;
  exibir(resposta);
}

export async function retirarPessoaDoGrupo(id: string, grupo: string) {
  const consulta = new URLSearchParams({ pessoa_id: id, grupo });
  const resposta = await request<Estado>(`/api/grupos/membros?${consulta}`, { method: "DELETE" });
  geracao++;
  exibir(resposta);
}

export async function saveGroups(dados: LocalGroups) {
  if (salvando) throw Error("Aguarde o salvamento dos grupos.");
  if (!atual) throw Error("Aguarde o carregamento dos grupos e tente de novo.");
  const ordem = ++geracao;
  salvando = true;
  try {
    const resposta = await gruposApi.salvar({ versao: atual.versao, dados });
    if (ordem === geracao) exibir(resposta);
  } catch (erro) {
    if (erro instanceof ApiError && erro.status === 409) {
      const resposta = await gruposApi.ler();
      if (ordem === geracao) exibir(resposta);
    }
    throw erro;
  } finally {
    salvando = false;
  }
}

const chaveAnterior = "cloakbrowser.home.groups.v1";
const chaveImportado = chaveAnterior + ".importado";

export function gruposAnteriores(): LocalGroups | undefined {
  try {
    if (localStorage.getItem(chaveImportado)) return;
    const json = localStorage.getItem(chaveAnterior);
    if (!json) return;
    const dados: LocalGroups = { ...vazio, ...JSON.parse(json) };
    if (dados.groups.length > 1 || dados.users.length || Object.values(dados.members).some(m => m.length)
      || Object.values(dados.subdivisions).some(s => s.length) || Object.values(dados.tags).some(t => t.length)) return dados;
  } catch { return; }
}

export async function importarGrupos(anteriores: LocalGroups, perfis: Profile[]) {
  const dados = readGroups();
  const contatos = new Map(dados.users.map(u => [emailKey(u.email), u]));
  for (const u of anteriores.users) if (!contatos.has(emailKey(u.email))) contatos.set(emailKey(u.email), u);
  const localizar = (nome: string, nomes: string[]) => nomes.find(n => n.toLowerCase() === nome.toLowerCase());
  for (const original of anteriores.groups) {
    if (Object.hasOwn(Object.prototype, original)) throw Error("Há um nome de grupo inválido.");
    const nome = localizar(original, dados.groups) ?? original;
    const novo = !dados.groups.includes(nome);
    if (novo) dados.groups.push(nome);
    const divisoes = dados.subdivisions[nome] ??= [];
    for (const sub of anteriores.subdivisions[original] ?? []) if (!localizar(sub, divisoes)) divisoes.push(sub);
    if (novo && !divisoes.length) divisoes.push("Principal");
    const tags = dados.tags[nome] ??= [];
    for (const t of anteriores.tags[original] ?? []) if (!tags.some(x => x.tag === t.tag)) tags.push(t);
    const membros = dados.members[nome] ??= [];
    for (const m of anteriores.members[original] ?? []) {
      const email = emailKey(m.email);
      if (membros.some(x => emailKey(x.email) === email)) continue;
      membros.push(m);
      if (!contatos.has(email)) contatos.set(email, { id: crypto.randomUUID(), name: "", email });
    }
  }
  dados.users = [...contatos.values()];
  const importadas = new Map<string, string>();
  for (const { id } of perfis) {
    const anterior = anteriores.membership[id];
    if (!anterior || dados.membership[id]) continue;
    const grupo = localizar(anterior, dados.groups);
    if (!grupo) continue;
    const sub = anteriores.subdivisionMembership[id];
    dados.membership[id] = grupo;
    const divisoes = dados.subdivisions[grupo] ??= [];
    let destino = sub && localizar(sub, divisoes);
    if (!destino) {
      destino = importadas.get(grupo);
      if (!destino) {
        destino = "Perfis importados";
        let i = 2;
        while (localizar(destino, divisoes)) destino = "Perfis importados " + i++;
        divisoes.push(destino);
        importadas.set(grupo, destino);
      }
    }
    dados.subdivisionMembership[id] = destino;
  }
  await saveGroups(dados);
  localStorage.setItem(chaveImportado, "1");
}

export async function gerenciarPasta(pedido: { grupo: string; sub: string | null; acao: "editar" | "excluir" | "remover"; nome?: string; destino?: string[]; email?: string }) {
  if (!atual) throw Error("Aguarde o carregamento dos grupos.");
  try {
    const resposta = await request<Estado>("/api/grupos/acao", { method: "POST", body: JSON.stringify({ ...pedido, versao: atual.versao }) });
    geracao++;
    exibir(resposta);
  } catch (erro) {
    if (erro instanceof ApiError && erro.status === 409) await atualizarGrupos();
    throw erro;
  }
}
