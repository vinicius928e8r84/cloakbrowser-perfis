import { Bell, PanelLeft } from "lucide-react";
import type { ReactNode } from "react";
import { tema } from "../lib/temaClocap";

interface Props {
  grupo: ReactNode;
  direita?: ReactNode;
  onRecolher: () => void;
  onNotificacoes: () => void;
  notificacoesAbertas: boolean;
  naoLidas?: number;
}

export function BarraSuperior({ grupo, direita, onRecolher, onNotificacoes, notificacoesAbertas, naoLidas = 0 }: Props) {
  return (
    <header className="barra-superior flex h-[68px] shrink-0 items-center gap-2 border-b border-[#e4e7ed] bg-white px-9">
      <button type="button" className={tema.botaoIcone} aria-label="Alternar barra lateral" title="Alternar barra lateral" onClick={onRecolher}>
        <PanelLeft size={18} aria-hidden="true" />
      </button>
      <span className="mx-2 h-[18px] w-px bg-[#e4e7ed]" aria-hidden="true" />
      <div className="flex min-w-0 items-center">{grupo}</div>

      <div className="ml-auto flex items-center gap-2">
        {direita}
        <span className="mx-1 h-[18px] w-px bg-[#e4e7ed]" aria-hidden="true" />
        <button
          type="button"
          className={`${tema.botaoIcone} relative`}
          aria-label="Notificações"
          aria-expanded={notificacoesAbertas}
          title="Notificações"
          onClick={onNotificacoes}
        >
          <Bell size={18} aria-hidden="true" />
          {naoLidas > 0 && (
            <span className="absolute right-1.5 top-1.5 size-2 rounded-full bg-[#087bff]" aria-hidden="true" />
          )}
        </button>
      </div>
    </header>
  );
}
