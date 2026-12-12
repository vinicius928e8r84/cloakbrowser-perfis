import { Check, ChevronDown, Search } from "lucide-react";
import { useId, useRef, useState, type ReactNode } from "react";

function normalizarBuscaLoja(texto: string) {
  return texto.normalize("NFD").replace(/\p{Diacritic}/gu, "").toLowerCase()
    .replace(/[−–]/g, "-").replace(/[_/]/g, " ")
    .replace(/\b(?:utc|gmt)\s*([+-])\s*(\d{1,2})/g, (_, sinal, horas: string) => `utc${sinal}${horas.padStart(2, "0")}`)
    .trim();
}

export type CoincideBusca = (...valores: string[]) => boolean;

interface PainelProps {
  campo: string;
  resumo: string;
  bloqueado: boolean;
  dica?: string;
  pesquisavel?: boolean;
  rolagem?: boolean;
  children: (coincide: CoincideBusca, filtrando: boolean, fechar: () => void, busca: string) => ReactNode;
}

export function PainelSeletorLoja({ campo, resumo, bloqueado, dica, pesquisavel = true, rolagem = true, children }: PainelProps) {
  const [aberto, setAberto] = useState(false);
  const [busca, setBusca] = useState("");
  const gatilho = useRef<HTMLButtonElement>(null);
  const painelId = useId();
  const termos = normalizarBuscaLoja(busca).split(/\s+/).filter(Boolean);
  const coincide: CoincideBusca = (...valores) => {
    if (!termos.length) return true;
    const texto = normalizarBuscaLoja(valores.join(" "));
    return termos.every((termo) => texto.includes(termo));
  };
  const visivel = !bloqueado && aberto;

  function fechar() {
    setAberto(false);
    setBusca("");
    gatilho.current?.focus();
  }

  return (
    <div className="min-w-0" onBlur={evento => {
      if (visivel && !evento.currentTarget.contains(evento.relatedTarget)) {
        setAberto(false);
        setBusca("");
      }
    }} onKeyDown={(evento) => {
      if (evento.key === "Escape" && visivel) {
        evento.stopPropagation();
        fechar();
      }
    }}>
      <span className="label">{campo}</span>
      <button ref={gatilho} type="button" aria-label={`${campo}: ${resumo}`} aria-expanded={visivel}
        aria-controls={visivel ? painelId : undefined} disabled={bloqueado}
        onClick={() => { if (visivel) fechar(); else setAberto(true); }}
        className={`input flex items-center justify-between gap-2 text-left ${bloqueado ? "text-gray-400" : "text-[#191d26]"}`}>
        <span className="truncate">{resumo}</span>
        <ChevronDown aria-hidden="true" className={`h-4 w-4 shrink-0 ${visivel ? "rotate-180" : ""}`} />
      </button>
      {visivel && (
        <div id={painelId} className="mt-1.5 overflow-hidden rounded-[13px] border border-border bg-white shadow-lg">
          {pesquisavel && (
            <div className="relative border-b border-slate-700/70 p-2">
              <Search aria-hidden="true" className="pointer-events-none absolute left-5 top-1/2 h-4 w-4 -translate-y-1/2 text-gray-400" />
              <input autoFocus type="search" aria-label={`Pesquisar ${campo.toLocaleLowerCase("pt-BR")}`}
                className="input pl-9" placeholder={dica ?? "Pesquisar por nome ou código"}
                value={busca} onChange={(evento) => setBusca(evento.target.value)}
                onKeyDown={(evento) => { if (evento.key === "Enter") evento.preventDefault(); }} />
            </div>
          )}
          <div className={rolagem ? "max-h-64 overflow-y-auto p-1.5 text-sm" : "p-1.5 text-sm"}>
            {children(coincide, termos.length > 0, fechar, busca)}
          </div>
        </div>
      )}
    </div>
  );
}

interface OpcoesProps {
  lista: readonly (readonly [string, string, string?])[];
  valor: string;
  coincide: CoincideBusca;
  onChange: (valor: string) => void;
}

export function OpcoesSeletorLoja({ lista, valor, coincide, onChange }: OpcoesProps) {
  const [limite, setLimite] = useState(100);
  const resultados = lista.filter(([id, nome, regiao]) => coincide(id, nome, regiao ?? ""));
  if (!resultados.length) return <p className="p-2 text-gray-400">Nenhum resultado.</p>;

  return (
    <>
      {resultados.slice(0, limite).map(([id, nome]) => (
        <button key={id} type="button" aria-pressed={id === valor}
          className="flex w-full items-center justify-between gap-2 rounded-md px-2 py-1.5 text-left text-slate-200 hover:bg-slate-800 aria-pressed:bg-teal-950 aria-pressed:text-teal-200"
          onClick={() => onChange(id)}>
          {nome}
          {id === valor && <Check aria-hidden="true" className="h-4 w-4 shrink-0" />}
        </button>
      ))}
      {resultados.length > limite && (
        <button type="button" className="btn-secondary mt-1 w-full" onClick={() => setLimite(limite + 100)}>
          Mostrar mais
        </button>
      )}
    </>
  );
}
