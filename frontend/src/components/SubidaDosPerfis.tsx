import { useEffect, useState } from "react";
import { rotuloDaSubida, subidaApi, type EstadoDaSubida } from "../lib/subidaApi";

const INTERVALO_MS = 3000;

export function SubidaDosPerfis() {
  const [estado, setEstado] = useState<EstadoDaSubida | null>(null);

  useEffect(() => {
    const carregar = () => subidaApi.estado().then(setEstado).catch(() => setEstado(null));
    carregar();
    const timer = setInterval(carregar, INTERVALO_MS);
    return () => clearInterval(timer);
  }, []);

  if (!estado) return null;
  if (estado.ativo) {
    return (
      <div role="status" className="border-b border-accent/30 bg-accent/10 px-4 py-2 text-xs text-accent">
        {rotuloDaSubida(estado.posicao, estado.total)}
        {estado.atual ? ` (${estado.atual})` : ""}
      </div>
    );
  }
  if (estado.aguardando > 0 && estado.erro) {
    return (
      <div role="alert" className="border-b border-amber-500/30 bg-amber-500/10 px-4 py-2 text-xs text-amber-200">
        {estado.erro}
      </div>
    );
  }
  return null;
}
