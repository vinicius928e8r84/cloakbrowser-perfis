import { ModalDoPainel } from "./ModalDoPainel";
import { useEffect, useState } from "react";
import { rotuloDaSubida, subidaApi, type EstadoDaSubida } from "../lib/subidaApi";

const INTERVALO_MS = 3000;

export function SubidaDosPerfis() {
  const [aberto, abrir] = useState(false);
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
        <button className="ml-4 underline" onClick={() => abrir(true)}>Ver fila</button>
        {aberto && <ModalDoPainel title="Sincronização" onClose={() => abrir(false)}>
          <div className="corpo-modal space-y-4 text-sm">
            <p className="font-medium">{rotuloDaSubida(estado.posicao, estado.total)}</p>
            <progress className="w-full accent-[#0672ea]" aria-label="Envio de perfis"
              value={Math.max(0, estado.posicao - 1)} max={Math.max(1, estado.total)} />
            {estado.atual && <p className="linha-painel justify-between">{estado.atual}<span>Enviando arquivos</span></p>}
            <p className="linha-painel justify-between">Na fila<span>{estado.aguardando}</span></p>
          </div>
          <footer className="rodape-modal"><button className="btn-primary" onClick={() => abrir(false)}>Minimizar</button></footer>
        </ModalDoPainel>}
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
