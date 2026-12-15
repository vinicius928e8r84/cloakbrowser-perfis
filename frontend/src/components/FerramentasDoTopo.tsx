import { useState, type ReactNode } from "react";
import { RotateCw } from "lucide-react";
import { tema } from "../lib/temaClocap";
import { StatusDoSistema } from "./StatusDoSistema";
import type { SystemStatus } from "../lib/api";
import { BotaoDoLote } from "./BotaoDoLote";

interface Props {
  status: SystemStatus | null;
  loteVisivel: boolean;
  onSettings: () => void;
  onQuit: () => void;
  estadoDoLote: Parameters<typeof BotaoDoLote>[0]["estado"];
  onAbrirLote: () => void;
}

export function FerramentasDoTopo({
  status, onSettings, onQuit, loteVisivel, estadoDoLote, onAbrirLote,
}: Props): ReactNode {
  const [aberto, setAberto] = useState(false);
  const [atualizando, setAtualizando] = useState(false);

  function atualizarPagina() {
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
      window.location.reload();
      return;
    }
    setAtualizando(true);
  }

  return (
    <>
      {status && <button type="button" className="status-painel" aria-label="Sistema online" aria-haspopup="dialog" onClick={() => setAberto(true)} title={"Licença " + status.license_tier + " · " + status.binary_version}>
        <i /> Sistema online {status.windows_fonts_complete === false && <span className="text-amber-700"> · Fontes incompletas</span>}
      </button>}
      <button type="button" className={tema.botaoIcone} title="Atualizar página" aria-label="Atualizar página"
        disabled={atualizando} onClick={atualizarPagina}>
        <RotateCw size={18} aria-hidden="true" className={atualizando ? "giro-atualizar-pagina" : undefined}
          onAnimationEnd={() => window.location.reload()} />
      </button>
      {aberto && status && <StatusDoSistema status={status} onClose={() => setAberto(false)} onSettings={onSettings} onQuit={onQuit} />}
      {loteVisivel && <BotaoDoLote estado={estadoDoLote} onAbrir={onAbrirLote} />}
    </>
  );
}
