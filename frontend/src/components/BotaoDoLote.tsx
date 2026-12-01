import { porcentagemDoLote, rotuloDoBotao, type EstadoDoLote } from "../lib/loteApi";

const PROBLEMAS = ["erro", "pulado", "nao_contou"];

export function BotaoDoLote({ estado, onAbrir }: { estado: EstadoDoLote; onAbrir: () => void }) {
  const problemas = estado.itens.filter((i) => PROBLEMAS.includes(i.estado)).length;
  return (
    <button
      type="button"
      onClick={onAbrir}
      title="Abrir o painel do lote de aquecimento"
      className="btn-secondary flex min-w-0 items-center gap-2"
    >
      <span className="truncate">{rotuloDoBotao(estado)}</span>
      {estado.ativo && (
        <span
          role="progressbar"
          aria-label="Andamento do lote"
          aria-valuenow={porcentagemDoLote(estado)}
          aria-valuemin={0}
          aria-valuemax={100}
          className="inline-block h-1.5 w-14 shrink-0 overflow-hidden rounded-full bg-surface-4"
        >
          <span className="block h-full bg-accent" style={{ width: `${porcentagemDoLote(estado)}%` }} />
        </span>
      )}
      {estado.ativo && problemas > 0 && (
        <span className="shrink-0 rounded-full bg-amber-500/20 px-1.5 text-[10px] text-amber-300">
          ⚠ {problemas}
        </span>
      )}
    </button>
  );
}
