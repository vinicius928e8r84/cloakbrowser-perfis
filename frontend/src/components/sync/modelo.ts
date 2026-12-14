import type { Operacao } from "../SeletorDeOperacoes";

export type Produto = {
  id: string;
  titulo: string;
  preco: number;
  comparar: string;
  sku: string;
  codigo: string;
  descricao: string;
  marca: string;
  tipo: string;
  handle: string;
  tags: string;
  imagens: string[];
};
export type Mapa = { origem: string; destino: string };
export type Dados = {
  vitrine: Produto[];
  catalogos: Record<string, Produto[]>;
  mapas: Record<string, Mapa[]>;
  pool: string[];
  ativo: string;
  plano: { loja: string; minutos: number }[];
  rodando: boolean;
  historico: string[];
  execucoes: { hora: string; destino: string; logs: string[]; teste: boolean }[];
  instalado: boolean;
  site: string;
};
export type TelaProps = { dados: Dados; salvar: (dados: Dados) => void; op: Operacao };
export const moeda = (n: number) => n.toLocaleString("pt-BR", { style: "currency", currency: "BRL" });
export const hora = () => new Date().toLocaleString("pt-BR");
export function inicial(op: Operacao): Dados {
  const demo = ["demo-local", "demo-reserva"].includes(op.id);
  const vitrine = demo
    ? ["Atlas de jardins", "Caderno de trilhas", "Guia do litoral", "Diário de viagem"].map((titulo, i) => ({
        titulo,
        id: String(1001 + i),
        preco: [49, 69, 89, 39][i]!,
        sku: "ED-" + (101 + i),
        comparar: "",
        codigo: "",
        descricao: "Edição ilustrada em formato digital.",
        marca: "Estúdio Atlas",
        tipo: "Guia digital",
        handle: "edicao-" + (i + 1),
        tags: "Coleção editorial",
        imagens: ["/lojas/paisagem-" + i + ".svg"],
      }))
    : [];
  const loja = op.checkout.nome;
  const pool = op.id === "demo-local" ? [loja, "Checkout Demo B"] : [loja];
  const checkout = vitrine
    .slice(0, 3)
    .map((p, i) => ({ ...p, id: String(2001 + i), preco: p.preco + (i === 1 ? 10 : 0) }));
  return {
    vitrine,
    ativo: loja,
    pool,
    catalogos: { [loja]: checkout },
    mapas: { [loja]: checkout.map((p, i) => ({ origem: vitrine[i]!.id, destino: p.id })) },
    plano: [],
    rodando: false,
    historico: [],
    execucoes: [],
    instalado: false,
    site: "",
  };
}
