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
};

function posicionar(botao: HTMLElement, painel: HTMLElement) {
  const r = botao.getBoundingClientRect();
  const abaixo = window.innerHeight - r.bottom - 14;
  const acima = r.top - 14;
  const altura = painel.scrollHeight + 2;
  const margem = window.innerWidth - painel.offsetWidth - 8;
  const esquerda = r.left - painel.offsetWidth - 6;
  if (altura > Math.max(abaixo, acima) && (esquerda >= 8 || r.right + 6 <= margem)) {
    painel.style.maxHeight = Math.max(40, window.innerHeight - 16) + "px";
    painel.style.left = (esquerda >= 8 ? esquerda : r.right + 6) + "px";
    const centro = r.top + (r.height - painel.offsetHeight) / 2;
    painel.style.top = Math.max(8, Math.min(centro, window.innerHeight - painel.offsetHeight - 8)) + "px";
    return;
  }
  const subir = abaixo < altura && acima > abaixo;
  painel.style.maxHeight = Math.max(40, subir ? acima : abaixo) + "px";
  painel.style.left = Math.max(8, Math.min(r.right - painel.offsetWidth, margem)) + "px";
  painel.style.top = Math.max(8, subir ? r.top - painel.offsetHeight - 6 : r.bottom + 6) + "px";
}

function opcoes(painel: HTMLElement) {
  return Array.from(painel.querySelectorAll<HTMLButtonElement>("button:enabled"));
}

export function MenuDeAcoes({ rotulo, itens, classe = "", desativado }: {
  rotulo: string; itens: Item[]; classe?: string; desativado?: boolean;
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
    const atualizar = (evento: Event) => {
      if (evento.target === painel) return;
      const r = botao.getBoundingClientRect();
      if (r.bottom <= 0 || r.top >= window.innerHeight) abrir(false);
      else posicionar(botao, painel);
    };
    posicionar(botao, painel);
    const alvo = opcoes(painel).at(ultima.current ? -1 : 0);
    (alvo ?? painel).focus({ preventScroll: true });
    if (ultima.current) painel.scrollTop = painel.scrollHeight;
    document.addEventListener("pointerdown", fora, true);
    document.addEventListener("focusin", fora);
    window.addEventListener("resize", atualizar);
    document.addEventListener("scroll", atualizar, true);
    return () => {
      document.removeEventListener("pointerdown", fora, true);
      document.removeEventListener("focusin", fora);
      window.removeEventListener("resize", atualizar);
      document.removeEventListener("scroll", atualizar, true);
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
      onClick={() => { ultima.current = false; abrir(!aberto); }}><MoreHorizontal size={18} aria-hidden="true" /></button>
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
          botoes.at(indice)?.focus();
        }
      }}>
      {itens.map(({ title, icon: Icon, action, disabled, perigo, separador }) => <button key={title} type="button"
        data-perigo={perigo || undefined} data-separador={separador || undefined}
        disabled={disabled || !action} onClick={() => { fechar(); void action?.(); }}>
        {Icon && <Icon size={16} aria-hidden="true" />}<span>{title}</span>
      </button>)}
    </div>, gatilho.current?.closest(".seletor-do-topo, dialog, [role=dialog]") ?? document.body)}
  </>;
}
