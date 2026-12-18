import { abrirAbaixo, revelarNoPainel } from "../lib/abrirAbaixo";
import { useId, useLayoutEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { MoreHorizontal, type LucideIcon } from "lucide-react";
import { tema } from "../lib/temaClocap";

type Item = {
  title: string;
  icon?: LucideIcon;
  action?: () => unknown;
  disabled?: boolean;
  perigo?: boolean;
  separador?: boolean;
  marcado?: boolean;
};

function opcoes(painel: HTMLElement) {
  return Array.from(painel.querySelectorAll<HTMLButtonElement>("button:enabled"));
}

export function MenuDeAcoes({ rotulo, itens, classe = "", desativado, icone: Icone = MoreHorizontal }: {
  rotulo: string; itens: Item[]; classe?: string; desativado?: boolean; icone?: LucideIcon;
}) {
  const [aberto, abrir] = useState(false);
  const gatilho = useRef<HTMLButtonElement>(null);
  const lista = useRef<HTMLDivElement>(null);
  const ultima = useRef(false);
  const id = useId();
  useLayoutEffect(() => {
    const botao = gatilho.current;
    const painel = lista.current;
    if (!aberto || !botao || !painel) return;
    function fora(e: Event) {
      if (e.target instanceof Node && !painel?.contains(e.target) && !botao?.contains(e.target)) abrir(false);
    }
    const soltar = abrirAbaixo(botao, painel, { fim: true, fechar: () => abrir(false) });
    const alvo = opcoes(painel).at(ultima.current ? -1 : 0);
    (alvo ?? painel).focus({ preventScroll: true });
    if (ultima.current) painel.scrollTop = painel.scrollHeight;
    document.addEventListener("pointerdown", fora, true);
    document.addEventListener("focusin", fora);
    return () => {
      document.removeEventListener("pointerdown", fora, true);
      document.removeEventListener("focusin", fora);
      soltar();
    };
  }, [aberto]);
  function fechar() {
    gatilho.current?.focus({ preventScroll: true });
    abrir(false);
  }
  return <>
    <button type="button" className={tema.botaoIcone + " ui-mais " + classe} ref={gatilho} aria-label={rotulo}
      title={rotulo} aria-expanded={aberto} aria-controls={aberto ? id : undefined} disabled={desativado}
      onKeyDown={e => {
        if (e.key !== "ArrowDown" && e.key !== "ArrowUp") return;
        e.preventDefault();
        ultima.current = e.key === "ArrowUp";
        abrir(true);
      }}
      onClick={() => { ultima.current = false; abrir(!aberto); }}><Icone size={18} aria-hidden="true" /></button>
    {aberto && createPortal(<div ref={lista} id={id} role="group" aria-label={rotulo}
      className="ui-menu" tabIndex={-1} onClick={e => e.stopPropagation()}
      onKeyDown={e => {
        if (e.key === "Escape") { e.preventDefault(); e.stopPropagation(); fechar(); }
        if (e.key === "Tab") { fechar(); return; }
        if (["ArrowDown", "ArrowUp", "Home", "End"].includes(e.key)) {
          e.preventDefault();
          e.stopPropagation();
          const botoes = opcoes(e.currentTarget);
          if (!botoes.length) return;
          const atual = botoes.indexOf(document.activeElement as HTMLButtonElement);
          const proximo = atual + (e.key === "ArrowDown" ? 1 : -1);
          const indice = e.key === "Home" ? 0 : e.key === "End" ? -1 : proximo % botoes.length;
          const alvo = botoes.at(indice);
          alvo?.focus({ preventScroll: true });
          if (alvo) revelarNoPainel(e.currentTarget, alvo);
        }
      }}>
      {itens.map(({ title, icon: Icon, action, disabled, perigo, separador, marcado }) => <button key={title} type="button"
        role={marcado === undefined ? undefined : "checkbox"} aria-checked={marcado}
        data-perigo={perigo || undefined} data-separador={separador || undefined}
        disabled={disabled || !action} onClick={() => { if (marcado === undefined) fechar(); void action?.(); }}>
        {Icon && <Icon size={16} aria-hidden="true" />}<span>{title}</span>
      </button>)}
    </div>, gatilho.current?.closest(".seletor-do-topo, dialog, [role=dialog]") ?? document.body)}
  </>;
}
