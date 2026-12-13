import { useId, useLayoutEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { MoreHorizontal, type LucideIcon } from "lucide-react";
import { tema } from "../lib/temaClocap";

type Item = { title: string; icon: LucideIcon; action?: () => unknown; disabled?: boolean };

export function MenuDeAcoes({ rotulo, itens, classe = "", desativado }: {
  rotulo: string; itens: Item[]; classe?: string; desativado?: boolean;
}) {
  const [aberto, abrir] = useState(false);
  const gatilho = useRef<HTMLButtonElement>(null);
  const lista = useRef<HTMLDivElement>(null);
  const id = useId();
  useLayoutEffect(() => {
    const botao = gatilho.current;
    const painel = lista.current;
    if (!aberto || !botao || !painel) return;
    function posicionar() {
      if (!botao || !painel) return;
      const r = botao.getBoundingClientRect();
      const abaixo = window.innerHeight - r.bottom - 14;
      const acima = r.top - 14;
      const subir = abaixo < 80 && acima > abaixo;
      painel.style.maxHeight = Math.max(40, subir ? acima : abaixo) + "px";
      painel.style.left = Math.max(8, Math.min(r.right - painel.offsetWidth, window.innerWidth - painel.offsetWidth - 8)) + "px";
      painel.style.top = (subir ? r.top - painel.offsetHeight - 6 : r.bottom + 6) + "px";
    }
    function fora(e: Event) {
      if (e.target instanceof Node && !painel?.contains(e.target) && !botao?.contains(e.target)) abrir(false);
    }
    posicionar();
    painel.querySelector<HTMLButtonElement>("button:enabled")?.focus({ preventScroll: true });
    document.addEventListener("pointerdown", fora, true);
    document.addEventListener("focusin", fora);
    window.addEventListener("resize", posicionar);
    document.addEventListener("scroll", posicionar, true);
    return () => {
      document.removeEventListener("pointerdown", fora, true);
      document.removeEventListener("focusin", fora);
      window.removeEventListener("resize", posicionar);
      document.removeEventListener("scroll", posicionar, true);
    };
  }, [aberto]);
  function fechar() {
    gatilho.current?.focus({ preventScroll: true });
    abrir(false);
  }
  return <>
    <button type="button" className={tema.botaoIcone + " " + classe} ref={gatilho} aria-label={rotulo}
      aria-expanded={aberto} aria-controls={aberto ? id : undefined} disabled={desativado}
      onClick={() => abrir(!aberto)}><MoreHorizontal size={18} /></button>
    {aberto && createPortal(<div ref={lista} id={id} role="group" aria-label={rotulo}
      className="fixed z-[9999] m-0 w-56 max-w-[calc(100vw-16px)] overflow-y-auto overscroll-contain rounded-xl border border-[#e4e7ed] bg-white p-1.5 text-[#191d26] shadow-lg"
      onKeyDown={e => {
        if (e.key === "Escape") { e.preventDefault(); e.stopPropagation(); fechar(); }
        if (["ArrowDown", "ArrowUp", "Home", "End"].includes(e.key)) {
          e.preventDefault();
          const opcoes = Array.from(e.currentTarget.querySelectorAll<HTMLButtonElement>("button:enabled"));
          const atual = opcoes.indexOf(document.activeElement as HTMLButtonElement);
          const indice = e.key === "Home" ? 0 : e.key === "End" ? opcoes.length - 1 : (atual + (e.key === "ArrowDown" ? 1 : -1) + opcoes.length) % opcoes.length;
          opcoes[indice]?.focus();
        }
      }}>
      {itens.map(({ title, icon: Icon, action, disabled }) => <button key={title} type="button"
        disabled={disabled || !action} onClick={() => { fechar(); void action?.(); }}
        className="flex min-h-9 w-full items-center justify-between gap-3 rounded-lg px-3 text-left text-[13px] font-medium hover:bg-[#f2f6fc] focus-visible:bg-[#edf4ff] disabled:opacity-40">
        {title}<Icon size={16} className="shrink-0 text-[#0672ea]" aria-hidden="true" />
      </button>)}
    </div>, gatilho.current?.closest("dialog") ?? document.body)}
  </>;
}
