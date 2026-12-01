import type { EstadoDoLote, ItemDoLote } from "./loteApi";

export function item(parcial: Partial<ItemDoLote> & { perfil_id: string }): ItemDoLote {
  return {
    nome: parcial.perfil_id,
    estado: "na_fila",
    mensagem: "",
    motivo: null,
    tentativas: 0,
    andamento: null,
    ...parcial,
  };
}

export function lote(itens: ItemDoLote[], parcial: Partial<EstadoDoLote> = {}): EstadoDoLote {
  const feitos = itens.filter((i) => ["contou", "nao_contou", "pulado", "erro", "pausado"].includes(i.estado)).length;
  return { existe: true, ativo: true, terminou: false, total: itens.length, feitos, atual: null, itens, ...parcial };
}
