export const tema = {
  texto: "text-[#191d26]",
  secundario: "text-[#717885]",
  acao: "text-[#0672ea]",
  borda: "border-[#e4e7ed]",
  fundo: "bg-[#f6f7fa]",
  cartao: "rounded-[15px] border border-[#eaecf0] bg-white",
  botaoPrimario:
    "flex h-10 items-center justify-center gap-1.5 rounded-[10px] bg-[#0672ea] px-4 text-sm font-semibold text-white hover:bg-[#0561c9] disabled:opacity-50",
  botaoSecundario:
    "flex h-10 items-center justify-center gap-1.5 rounded-[10px] border border-[#e4e7ed] bg-white px-4 text-sm font-medium text-[#303643] hover:bg-[#f6f7fa] disabled:opacity-50",
  botaoIcone:
    "grid size-8 place-items-center rounded-[8px] text-[#414856] hover:bg-[#eff1f5] focus-visible:outline focus-visible:outline-2 focus-visible:outline-[#0672ea]",
  campo:
    "h-10 w-full rounded-[10px] border border-[#e4e7ed] bg-white px-3 text-sm text-[#191d26] outline-none placeholder:text-[#818895] focus:border-[#0672ea]",
  rotulo: "block text-[13px] font-medium text-[#303643]",
  abaAtiva: "bg-white text-[#1b202a] shadow-[0_1px_2px_rgba(16,24,40,0.06)]",
  abaInativa: "text-[#68707e] hover:text-[#1b202a]",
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

export const coresDeTag = [
  ["Azul", "#0672ea"], ["Roxo", "#9562dc"], ["Laranja", "#e77728"], ["Verde", "#25ac74"],
  ["Amarelo", "#eab22c"], ["Turquesa", "#36b9a7"], ["Rosa", "#ce388c"], ["Cinza", "#94a3b8"],
] as const;

export function estiloDaEtiqueta(valor: string | null | undefined) {
  if (valor && /^#[0-9a-f]{6}$/i.test(valor)) return { color: `color-mix(in srgb, ${valor} 66%, #102030)`, backgroundColor: `${valor}22` };
  const cores = coresDaEtiqueta(valor ?? "");
  return { color: cores.texto, backgroundColor: cores.fundo };
}
