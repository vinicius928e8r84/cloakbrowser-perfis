import type { KeyboardEvent } from "react";
import type { LucideIcon } from "lucide-react";

interface Props<T> {
  rotulo: string;
  itens: readonly T[];
  valor: T;
  alterar: (valor: T) => void;
  texto?: (valor: T) => string;
  icone?: (valor: T) => LucideIcon;
  desativado?: (valor: T) => boolean;
  abas?: boolean;
  className?: string;
}

function navegar(evento: KeyboardEvent<HTMLDivElement>) {
  if (evento.altKey || evento.metaKey || evento.ctrlKey || evento.defaultPrevented) return;
  const tecla = evento.key;
  if (!["ArrowLeft", "ArrowRight", "Home", "End"].includes(tecla)) return;
  const opcoes = Array.from(evento.currentTarget.querySelectorAll<HTMLButtonElement>("button:not(:disabled)"));
  const atual = opcoes.findIndex(botao => botao === evento.target);
  if (atual < 0) return;
  evento.preventDefault();
  const proxima = tecla === "Home" ? 0 : tecla === "End" ? opcoes.length - 1
    : (atual + (tecla === "ArrowRight" ? 1 : -1) + opcoes.length) % opcoes.length;
  if (proxima === atual) return;
  const botao = opcoes[proxima];
  botao?.focus();
  botao?.click();
}

export function Segmentado<T>({ rotulo, itens, valor, alterar, texto = String, icone, desativado, abas, className = "" }: Props<T>) {
  const parada = abas && (!itens.includes(valor) || desativado?.(valor))
    ? itens.find(item => !desativado?.(item)) : valor;

  return <div role={abas ? "tablist" : "group"} aria-label={rotulo} onKeyDown={navegar}
    className={`segmentos ui-segmentado ${className}`}>
    {itens.map(item => {
      const ativo = item === valor;
      const nome = texto(item);
      const Icone = icone?.(item);
      return <button key={typeof item === "string" ? item : nome} type="button"
        role={abas ? "tab" : undefined} aria-selected={abas ? ativo : undefined}
        aria-pressed={abas ? undefined : ativo} tabIndex={abas && item !== parada ? -1 : undefined}
        disabled={desativado?.(item)} onClick={() => alterar(item)}
        aria-label={Icone ? nome : undefined} title={Icone ? nome : undefined}>
        {Icone ? <Icone size={16} aria-hidden="true" /> : nome}
      </button>;
    })}
  </div>;
}
