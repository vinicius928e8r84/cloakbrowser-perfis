import { ROTULO_DO_ESTADO, type ItemDoLote } from "../lib/loteApi";

const COR: Record<ItemDoLote["estado"], string> = {
  na_fila: "bg-surface-4 text-gray-400",
  aquecendo: "bg-blue-500/20 text-blue-300",
  esperando_vaga: "bg-amber-500/20 text-amber-300",
  contou: "bg-green-500/20 text-green-300",
  nao_contou: "bg-amber-500/20 text-amber-300",
  pulado: "bg-amber-500/20 text-amber-300",
  erro: "bg-red-500/20 text-red-300",
  pausado: "bg-surface-4 text-gray-400",
};

export function EstadoNaLista({ item }: { item: ItemDoLote }) {
  return (
    <span
      data-estado-do-lote={item.estado}
      title={item.mensagem || undefined}
      className={`ml-auto shrink-0 rounded-full px-1.5 py-0.5 text-[10px] ${COR[item.estado]}`}
    >
      {ROTULO_DO_ESTADO[item.estado]}
    </span>
  );
}
