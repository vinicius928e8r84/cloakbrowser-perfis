import { abrirAbaixo } from "../lib/abrirAbaixo";
import { ChevronDown, Layers } from "lucide-react";
import { useLayoutEffect, useRef, useId, useState, type ReactNode } from "react";

export function SeletorDoTopo({ rotulo, ativo = true, onAbrir, children }: {
  rotulo: string; ativo?: boolean; onAbrir?: () => void; children: (fechar: () => void) => ReactNode;
}) {
  const [open, setOpen] = useState(false);
  const root = useRef<HTMLDivElement>(null);
  const trigger = useRef<HTMLButtonElement>(null);
  const painel = useRef<HTMLDivElement>(null);
  useLayoutEffect(() => {
    if (!open || !trigger.current || !painel.current) return;
    const soltar = abrirAbaixo(trigger.current, painel.current, { fechar: () => setOpen(false) });
    const outside = (event: PointerEvent) => {
      if (!root.current?.contains(event.target as Node)) setOpen(false);
    };
    const escape = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        setOpen(false);
        trigger.current?.focus();
      }
    };
    document.addEventListener("pointerdown", outside);
    document.addEventListener("keydown", escape);
    return () => {
      soltar();
      document.removeEventListener("pointerdown", outside);
      document.removeEventListener("keydown", escape);
    };
  }, [open]);
  const id = useId();
  const lista = open && <div ref={painel} id={id} className="ui-popover fixed z-50 [&_.corpo-modal]:p-3 [&_.rodape-modal]:p-3 [&_.linha-painel]:min-h-12">
    {children(() => { setOpen(false); trigger.current?.focus(); })}
  </div>;
  return <div ref={root} className="seletor-do-topo relative min-w-0" onBlur={event => {
    if (event.relatedTarget && !event.currentTarget.contains(event.relatedTarget)) setOpen(false);
  }}>
    <button ref={trigger} title={rotulo} type="button" aria-current={ativo ? "location" : undefined} onClick={() => { if (!open) onAbrir?.(); setOpen(!open); }} aria-controls={open ? id : undefined} aria-expanded={open}
      className="opcao-topo flex min-w-0 max-w-[45vw] items-center gap-2 rounded-lg px-2 py-2 text-sm font-medium text-[#303643] hover:bg-[#f6f7fa]">
      <Layers size={17} className="shrink-0 text-[#717885]" aria-hidden="true" />
      <span className="truncate">{rotulo}</span>
      <ChevronDown size={15} className={open ? "shrink-0 rotate-180" : "shrink-0"} />
    </button>
    {lista}
  </div>;
}
