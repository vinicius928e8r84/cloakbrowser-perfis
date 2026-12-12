import type { ReactNode } from "react";
import { Lock, Power, Sparkles } from "lucide-react";
import type { SystemStatus } from "../lib/api";
import { SystemStatusBadge } from "./SystemStatusBadge";
import { BotaoDoLote } from "./BotaoDoLote";

interface Props {
  status: SystemStatus | null;
  loteVisivel: boolean;
  estadoDoLote: Parameters<typeof BotaoDoLote>[0]["estado"];
  onAssistente: () => void;
  onAbrirLote: () => void;
  authRequired: boolean;
  onLogout: () => void;
  onQuit: () => void;
}

export function FerramentasDoTopo({
  status, loteVisivel, estadoDoLote, onAssistente, onAbrirLote, authRequired, onLogout, onQuit,
}: Props): ReactNode {
  return (
    <>
      <button type="button" className="flex h-[34px] items-center gap-2 rounded-[8px] px-2 text-[13px] font-medium text-[#454c59] hover:bg-[#f6f7fa]" onClick={onAssistente}>
        <Sparkles size={17} /> <span className="max-lg:sr-only">Assistente</span>
      </button>
      <SystemStatusBadge status={status} />
      {loteVisivel && <BotaoDoLote estado={estadoDoLote} onAbrir={onAbrirLote} />}
      {authRequired && (
        <button type="button" className="grid size-8 place-items-center rounded-[8px] text-[#414856] hover:bg-[#eff1f5]" title="Sair da conta" aria-label="Sair da conta" onClick={onLogout}>
          <Lock size={17} />
        </button>
      )}
      <button type="button" className="grid size-8 place-items-center rounded-[8px] text-[#414856] hover:bg-[#eff1f5]" title="Sair do Manager (para o servidor)" aria-label="Sair do Manager (para o servidor)" onClick={onQuit}>
        <Power size={17} />
      </button>
    </>
  );
}
