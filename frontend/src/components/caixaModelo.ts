import { periodoPronto } from "./FiltroFinanceiro";

export const categorias = ["Tráfego pago", "Produtos", "Frete", "Taxas de checkout", "Ferramentas", "Equipe", "Distribuição aos sócios", "Outras"];
export type Tipo = "Receitas" | "Despesas";
export type Lancamento = {
  id: string; socioId?: string; aporteCompensado?: number; tipo: Tipo; titulo?: string; descricao: string; origem: string; categoria: string; metodoPagamento?: string; conta?: string;
  vencimento: string; previsto: number; data?: string; realizado?: number; diaMensal?: number; parcelaGerada?: boolean;
};

export function lerLancamentos(salvo: string): Lancamento[] {
  const itens: Lancamento[] = JSON.parse(salvo);
  return itens.map(item => item.titulo == null
    ? { ...item, titulo: item.descricao, descricao: "" } : item);
}

export function exemplos(operacao: string): Lancamento[] {
  const hoje = periodoPronto().inicio, ontem = periodoPronto("Ontem").inicio;
  const checkout = operacao === "demo-local" ? "Checkout Demo A" : "Checkout Demo B";
  function item(id: string, tipo: Tipo, descricao: string, origem: string, categoria: string, previsto: number, vencimento: string, data?: string): Lancamento {
    return { id, tipo, titulo: descricao, descricao: "", origem, categoria, previsto, vencimento, data, realizado: data ? previsto : undefined };
  }
  return [
    item("r1", "Receitas", "Repasse de vendas", checkout, "", 426500, ontem, hoje),
    item("r2", "Receitas", "Repasse previsto", "Checkout Demo B", "", 189000, hoje),
    item("r3", "Receitas", "Repasse complementar", checkout, "", 57200, ontem),
    item("d1", "Despesas", "Campanha de aquisição", "Meta Ads", "Tráfego pago", 92500, hoje, hoje),
    item("d2", "Despesas", "Plano mensal da loja", "Shopify", "Ferramentas", 15900, hoje, hoje),
    item("d3", "Despesas", "Envio de pedidos", "Transportadora", "Frete", 28500, hoje),
    item("d4", "Despesas", "Produção de criativos", "Estúdio", "Equipe", 39000, ontem),
  ];
}

export function proximaParcela(item: Lancamento): Lancamento {
  const ano = Number(item.vencimento.slice(0, 4)), mes = Number(item.vencimento.slice(5, 7));
  const ultimo = new Date(ano, mes + 1, 0).getDate();
  const vencimento = periodoPronto("Hoje", new Date(ano, mes, Math.min(item.diaMensal!, ultimo))).inicio;
  return { ...item, id: crypto.randomUUID(), parcelaGerada: false, vencimento, data: undefined, realizado: undefined };
}
