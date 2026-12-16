import type { ItemDoLote } from "./loteApi";

export const tema = {
  texto: "text-[#191d26]",
  secundario: "text-[#687080]",
  acao: "text-[#0672ea]",
  borda: "border-[#e4e7ed]",
  fundo: "bg-[#f6f7fa]",
  cartao: "ui-cartao",
  botaoPrimario: "btn-primary",
  botaoSecundario: "btn-secondary",
  botaoIcone: "ui-icone",
  botaoPerigo: "btn-danger",
  campo: "ui-campo",
  rotulo: "block text-[13px] font-medium text-[#303643]",
  abaAtiva: "ui-aba-ativa",
  abaInativa: "ui-aba-inativa",
} as const;

const paleta: { fundo: string; texto: string }[] = [
  { fundo: "#e2f6ec", texto: "#08794c" },
  { fundo: "#e7f1ff", texto: "#1269d6" },
  { fundo: "#fff0dd", texto: "#ad5b04" },
  { fundo: "#f1ebff", texto: "#7c44d5" },
  { fundo: "#ffe9ee", texto: "#bf3854" },
  { fundo: "#e8f5f4", texto: "#0f7a70" },
];

const padrao = { fundo: "#f1f3f6", texto: "#687080" };

export function estiloDoSelo(fundo: string, texto: string) {
  return {
    backgroundColor: `light-dark(${fundo}, color-mix(in srgb, ${texto} 25%, #16191f))`,
    color: `light-dark(${texto}, color-mix(in srgb, ${texto} 35%, white))`,
  };
}

export function coresDaEtiqueta(nome: string): { fundo: string; texto: string } {
  const principais: Record<string, number> = { Shopify: 0, Meta: 1, Google: 2, TikTok: 3, Social: 4 };
  if (nome === "Stripe") return { fundo: "#eeefff", texto: "#5559d6" };
  if (nome === "Loja") return { fundo: "#e1f5fc", texto: "#097398" };
  if (nome === "Teste") return padrao;
  if (Object.hasOwn(principais, nome)) return paleta[principais[nome]!] ?? padrao;
  let soma = 0;
  for (let i = 0; i < nome.length; i += 1) soma = (soma + nome.charCodeAt(i) * (i + 1)) % 997;
  return paleta[soma % paleta.length] ?? padrao;
}

export function iniciais(nome: string): string {
  const partes = nome.trim().split(/[\s-]+/).filter(Boolean);
  const primeira = partes[0] ?? "";
  if (!primeira) return "??";
  if (partes.length === 1) return primeira.slice(0, 2).toUpperCase();
  const ultima = partes[partes.length - 1] ?? primeira;
  return (primeira.charAt(0) + ultima.charAt(0)).toUpperCase();
}

export interface SituacaoDoPerfil {
  rotulo: string;
  corDoTexto: string;
  corDoPonto: string;
}

const aberto: SituacaoDoPerfil = {
  rotulo: "Aberto",
  corDoTexto: "#148654",
  corDoPonto: "#23be76",
};

const fechado: SituacaoDoPerfil = {
  rotulo: "Fechado",
  corDoTexto: "#717885",
  corDoPonto: "#b6bdc8",
};

const aquecendo: SituacaoDoPerfil = {
  rotulo: "Aquecendo",
  corDoTexto: "#ad5b04",
  corDoPonto: "#f0a63a",
};

export function situacaoDoPerfil(
  perfil: { status: string },
  item?: ItemDoLote,
): SituacaoDoPerfil {
  if (item?.estado === "aquecendo" || item?.estado === "na_fila") return aquecendo;
  if (perfil.status === "running") return aberto;
  return fechado;
}

export function ultimoUso(data: string | null | undefined, agora: Date = new Date()): string {
  if (!data) return "Nunca";
  const quando = new Date(data);
  if (Number.isNaN(quando.getTime())) return "Sem data";
  const minutos = Math.floor((agora.getTime() - quando.getTime()) / 60000);
  if (minutos < 1) return "Agora";
  if (minutos < 60) return `Há ${minutos} min`;
  const horas = Math.floor(minutos / 60);
  const mesmoDia = quando.toDateString() === agora.toDateString();
  if (mesmoDia) return `Há ${horas} h`;
  const ontem = new Date(agora);
  ontem.setDate(agora.getDate() - 1);
  const hora = `${String(quando.getHours()).padStart(2, "0")}:${String(quando.getMinutes()).padStart(2, "0")}`;
  if (quando.toDateString() === ontem.toDateString()) return `Ontem, ${hora}`;
  if (quando.getFullYear() === agora.getFullYear()) {
    return `${String(quando.getDate()).padStart(2, "0")} ${quando.toLocaleDateString("pt-BR", { month: "short" }).replace(".", "")}`;
  }
  return quando.toLocaleDateString("pt-BR");
}

export const coresDeTag = [
  ["Azul", "#0672ea"], ["Roxo", "#9562dc"], ["Laranja", "#e77728"], ["Verde", "#25ac74"],
  ["Amarelo", "#eab22c"], ["Turquesa", "#36b9a7"], ["Rosa", "#ce388c"], ["Cinza", "#94a3b8"],
] as const;
