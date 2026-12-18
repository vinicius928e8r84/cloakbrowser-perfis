import { useAtualizacao } from "../hooks/useAtualizacao";
import { emAndamento, partesAtivas } from "../lib/atualizacaoApi";

import { OfertaClocap } from "./CanaisDeAtualizacao";

const INTERVALO_MS = 10000;

export function AvisoDeAtualizacao() {
  const { estado } = useAtualizacao(INTERVALO_MS);

  if (!estado) return null;
  if (!emAndamento(estado)) return estado.oferta ? <div className="border-b px-4 py-2" role="status">
    <OfertaClocap estado={estado} />
    {estado.manager.fase === "erro" && <p role="alert">{estado.manager.mensagem}</p>}
  </div> : null;
  return (
    <div role="status" className="border-b border-accent/30 bg-accent/10 px-4 py-2 text-xs text-accent">
      {partesAtivas(estado)
        .map((parte) => parte.mensagem)
        .join(" ")}
    </div>
  );
}
