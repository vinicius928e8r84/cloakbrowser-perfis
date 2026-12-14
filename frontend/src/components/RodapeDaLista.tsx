import { ChevronLeft, ChevronRight } from "lucide-react";
import { tema } from "../lib/temaClocap";

interface Props {
  total: number;
  paginaAtual: number;
  totalDePaginas: number;
  porPagina: number;
  onPagina: (pagina: number) => void;
  grupo: string;
  subdivisao: string | null;
}

export function RodapeDaLista({ total, paginaAtual, totalDePaginas, porPagina, onPagina, grupo, subdivisao }: Props) {
  return (
                    <div className="paginacao-perfis flex flex-wrap items-center gap-3 text-[13px] text-[#717885]">
        <span>
          {total ? `${(paginaAtual - 1) * porPagina + 1}–${Math.min(paginaAtual * porPagina, total)} de ${total}` : "0"} {total === 1 ? "perfil" : "perfis"}
          <span className="sr-only">{subdivisao ? ` · ${grupo} / ${subdivisao}` : grupo ? ` · ${grupo}` : ""}</span>
        </span>
        {total > 0 && (
          <div className="ml-auto flex flex-wrap items-center gap-1">
            <button type="button" className={`${tema.botaoIcone} disabled:opacity-30`} aria-label="Página anterior" disabled={paginaAtual === 1} onClick={() => onPagina(paginaAtual - 1)}>
              <ChevronLeft size={16} aria-hidden="true" />
            </button>
            {Array.from({ length: totalDePaginas }, (_, indice) => indice + 1).map((numero) => (
              <button key={numero} type="button" aria-label={`Página ${numero}`} aria-current={numero === paginaAtual ? "page" : undefined}
                className={`grid size-8 place-items-center rounded-[8px] text-[13px] font-medium ${numero === paginaAtual ? "bg-[#eaf3ff] text-[#0672ea]" : "text-[#414856] hover:bg-[#eff1f5]"}`}
                onClick={() => onPagina(numero)}>
                {numero}
              </button>
            ))}
            <button type="button" className={`${tema.botaoIcone} disabled:opacity-30`} aria-label="Próxima página" disabled={paginaAtual === totalDePaginas} onClick={() => onPagina(paginaAtual + 1)}>
              <ChevronRight size={16} aria-hidden="true" />
            </button>
          </div>
        )}
                    </div>
  );
}
