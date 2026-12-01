import type { ItemDaLista, ListaDoPais, ListasComuns, Mudanca } from "./listasApi";

export const TIPOS = [
  "notícias",
  "compras só olhando",
  "vídeo",
  "referência",
  "clima e mapas",
  "esportes",
  "receitas e casa",
  "serviços públicos",
  "conteúdo adulto",
];

export const PAISES: Record<string, string> = {
  geral: "Geral (inglês)",
  us: "Estados Unidos",
  br: "Brasil",
  gb: "Reino Unido",
  ca: "Canadá",
  pt: "Portugal",
  de: "Alemanha",
  fr: "França",
  es: "Espanha",
  mx: "México",
  ar: "Argentina",
  au: "Austrália",
  cl: "Chile",
  co: "Colômbia",
  ie: "Irlanda",
  in: "Índia",
  it: "Itália",
  jp: "Japão",
  nl: "Países Baixos",
  nz: "Nova Zelândia",
  pe: "Peru",
};

export type Aba = "sites" | "buscas";

export function nomeDoPais(codigo: string): string {
  return PAISES[codigo] ?? codigo.toUpperCase();
}

export function chaveDoItem(item: ItemDaLista): string {
  return `${item.texto}|${item.tipo}|${item.com_cidade ? 1 : 0}`;
}

export function copiar(listas: ListasComuns): ListasComuns {
  return JSON.parse(JSON.stringify(listas)) as ListasComuns;
}

export function copiarLista(lista: ListaDoPais): ListaDoPais {
  return JSON.parse(JSON.stringify(lista)) as ListaDoPais;
}

export function listaVazia(): ListaDoPais {
  return { sites: [], buscas: [] };
}

export function estaVazia(lista: ListaDoPais): boolean {
  return lista.sites.length === 0 && lista.buscas.length === 0;
}

function diferenca(antes: ItemDaLista[], depois: ItemDaLista[]): number {
  const velhos = new Set(antes.map(chaveDoItem));
  const novos = new Set(depois.map(chaveDoItem));
  return (
    depois.filter((item) => !velhos.has(chaveDoItem(item))).length +
    antes.filter((item) => !novos.has(chaveDoItem(item))).length
  );
}

export function contarMudancas(base: ListasComuns, tela: ListasComuns): number {
  let total = 0;
  for (const codigo of new Set([...Object.keys(base), ...Object.keys(tela)])) {
    if (!base[codigo] || !tela[codigo]) {
      total += 1;
      continue;
    }
    total += diferenca(base[codigo].sites, tela[codigo].sites);
    total += diferenca(base[codigo].buscas, tela[codigo].buscas);
  }
  return total;
}

function dois(numero: number): string {
  return String(numero).padStart(2, "0");
}

export function dataEHora(iso: string | null): string {
  const data = iso ? new Date(iso) : null;
  if (!data || Number.isNaN(data.getTime())) return "data desconhecida";
  const dia = `${dois(data.getDate())}/${dois(data.getMonth() + 1)}`;
  return `${dia} às ${dois(data.getHours())}:${dois(data.getMinutes())}`;
}

export function horaDe(iso: string | null): string {
  const data = iso ? new Date(iso) : null;
  if (!data || Number.isNaN(data.getTime())) return "há pouco";
  return `${dois(data.getHours())}:${dois(data.getMinutes())}`;
}

const SINGULAR = { sites: "site", buscas: "busca" } as const;

function linha(sinal: Mudanca["sinal"], pais: string, o_que: Mudanca["o_que"], item?: ItemDaLista): Mudanca {
  return {
    sinal,
    pais,
    o_que,
    texto: item?.texto ?? null,
    tipo: item?.tipo ?? null,
    com_cidade: item?.com_cidade === true,
  };
}

function mudancasDoPais(pais: string, antes: ListaDoPais, depois: ListaDoPais): Mudanca[] {
  const linhas: Mudanca[] = [];
  for (const [aba, o_que] of Object.entries(SINGULAR) as [Aba, "site" | "busca"][]) {
    const velhos = new Set(antes[aba].map(chaveDoItem));
    const novos = new Set(depois[aba].map(chaveDoItem));
    linhas.push(...depois[aba].filter((i) => !velhos.has(chaveDoItem(i))).map((i) => linha("+", pais, o_que, i)));
    linhas.push(...antes[aba].filter((i) => !novos.has(chaveDoItem(i))).map((i) => linha("-", pais, o_que, i)));
  }
  return linhas;
}

export function listarMudancas(base: ListasComuns, tela: ListasComuns): Mudanca[] {
  const linhas: Mudanca[] = [];
  for (const [pais, lista] of Object.entries(tela)) {
    const antes = base[pais];
    if (antes) {
      linhas.push(...mudancasDoPais(pais, antes, lista));
      continue;
    }
    linhas.push(linha("+", pais, "lista"));
    linhas.push(...mudancasDoPais(pais, listaVazia(), lista));
  }
  for (const pais of Object.keys(base)) {
    if (!tela[pais]) linhas.push(linha("-", pais, "lista"));
  }
  return linhas;
}

export function descreverMudanca(m: Mudanca): string {
  const sinal = m.sinal === "+" ? "+" : "−";
  const pais = nomeDoPais(m.pais);
  if (m.o_que === "lista") {
    return m.sinal === "+" ? `${sinal} ${pais} · lista nova` : `${sinal} ${pais} · lista tirada (volta a usar a geral)`;
  }
  const detalhe = m.com_cidade ? `${m.tipo}, com cidade` : m.tipo;
  return `${sinal} ${pais} · ${m.o_que} “${m.texto}” (${detalhe})`;
}
