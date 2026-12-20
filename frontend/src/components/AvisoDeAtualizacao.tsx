import { useAtualizacao } from "../hooks/useAtualizacao";
import { emAndamento, partesAtivas } from "../lib/atualizacaoApi";

const INTERVALO_MS = 10000;

export function AvisoDeAtualizacao() {
  const { estado } = useAtualizacao(INTERVALO_MS);

  if (!estado || !emAndamento(estado)) return null;
  return (
    <div role="status" className="border-b border-accent/30 bg-accent/10 px-4 py-2 text-xs text-accent">
      {partesAtivas(estado)
        .map((parte) => parte.mensagem)
        .join(" ")}
    </div>
  );
}
