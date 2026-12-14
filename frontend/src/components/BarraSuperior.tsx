import { Bell, ChevronLeft, Moon, Sun, PanelLeft, Trash2 } from "lucide-react";
import { useLayoutEffect, useState, type ReactNode } from "react";
import { tema } from "../lib/temaClocap";

interface Props {
  chaveTema?: string;
  mostrarPerfis: boolean;
  grupo: ReactNode;
  direita?: ReactNode;
  perfisAtivos: boolean;
  onPerfis: () => void;
  recolhida: boolean;
  onRecolher: () => void;
  onNotificacoes: () => void;
  notificacoesAbertas: boolean;
  naoLidas?: number;
  lixeira?: { quantidade: number; aberta: boolean; onOpen: () => void };
}

export function BarraSuperior({ chaveTema, mostrarPerfis, grupo, direita, perfisAtivos, onPerfis, recolhida, onRecolher, onNotificacoes, notificacoesAbertas, naoLidas = 0, lixeira }: Props) {
  const [escuro, setEscuro] = useState(() => document.documentElement.dataset.tema === "dark");
  useLayoutEffect(() => {
    if (!chaveTema) return;
    let valor;
    try {
      valor = localStorage.getItem(chaveTema);
      if (!valor && !localStorage.getItem("clocap-chave-tema")) {
        valor = localStorage.getItem("clocap-tema");
        if (valor) localStorage.setItem(chaveTema, valor);
      }
      localStorage.setItem("clocap-chave-tema", chaveTema);
    } catch {}
    document.documentElement.dataset.tema = valor === "claro" ? "light" : "dark";
    setEscuro(valor !== "claro");
  }, [chaveTema]);
  const acaoMenu = recolhida ? "Expandir menu lateral" : "Recolher menu lateral";
  const acaoTema = escuro ? "Ativar tema claro" : "Ativar tema escuro";
  function alternarTema() {
    if (!chaveTema) return;
    document.documentElement.dataset.tema = escuro ? "light" : "dark";
    setEscuro(!escuro);
    try { localStorage.setItem(chaveTema, escuro ? "claro" : "escuro"); } catch {}
  }

  return (
    <header className="barra-superior relative flex h-[68px] shrink-0 items-center gap-2 border-b border-[#e4e7ed] bg-white px-9">
      <button type="button" className={`${tema.botaoIcone} md:hidden`} aria-label="Alternar barra lateral" title="Alternar barra lateral" onClick={onRecolher}>
        <PanelLeft size={18} aria-hidden="true" />
      </button>
      <button type="button" aria-label={acaoMenu} aria-expanded={!recolhida} title={acaoMenu} onClick={onRecolher}
        className={`absolute top-[42px] z-10 hidden size-6 -translate-y-1/2 place-items-center rounded-full bg-[#333333] text-white hover:bg-[#494949] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-blue-500 md:grid ${recolhida ? "left-2" : "left-0 -translate-x-1/2"}`}>
        <ChevronLeft size={14} strokeWidth={2.5} aria-hidden="true" className={recolhida ? "rotate-180" : undefined} />
      </button>
      {mostrarPerfis && <>
        <span className="mx-2 h-[18px] w-px bg-[#e4e7ed] md:hidden" aria-hidden="true" />
        <button type="button" onClick={onPerfis} aria-current={perfisAtivos ? "page" : undefined} className="opcao-topo shrink-0 rounded-lg px-2 py-2 text-sm font-medium text-[#303643] hover:bg-[#f6f7fa]">
          Perfis
        </button>
      </>}
      {grupo && <><i role="presentation" className="mx-1 h-[18px] w-px shrink-0 bg-[#e4e7ed] md:mx-2" />
        <div className="flex min-w-0 items-center">{grupo}</div></>}

      <div className="ml-auto flex items-center gap-2">
        {direita}
        <button
          type="button"
          className={`${tema.botaoIcone} relative`}
          aria-label="Notificações" aria-description={naoLidas ? "Há avisos pendentes" : undefined}
          aria-expanded={notificacoesAbertas}
          title="Notificações"
          onClick={onNotificacoes}
        >
          <Bell size={18} aria-hidden="true" />
          {naoLidas > 0 && (
            <span className="absolute right-1.5 top-1.5 size-2 rounded-full bg-[#087bff]" aria-hidden="true" />
          )}
        </button>
        {lixeira && <button type="button" aria-label="Lixeira" title="Lixeira" aria-pressed={lixeira.aberta}
          aria-description={lixeira.quantidade ? `${lixeira.quantidade} perfis na lixeira` : "Lixeira vazia"}
          className={`${tema.botaoIcone} relative ${lixeira.aberta ? "bg-[#e2eeff] text-[#086ce1]" : ""}`}
          onClick={lixeira.onOpen}>
          <Trash2 size={18} aria-hidden="true" />
          {lixeira.quantidade > 0 && <span aria-hidden="true" className="absolute -right-1 -top-1 rounded-full bg-[#e9ebf0] px-1 text-[10px] font-medium text-[#687080]">{lixeira.quantidade}</span>}
        </button>}
        <button type="button" className={tema.botaoIcone} aria-label={acaoTema} title={acaoTema} disabled={!chaveTema} onClick={alternarTema}>
          {escuro ? <Moon size={18} aria-hidden="true" /> : <Sun size={18} aria-hidden="true" />}
        </button>
      </div>
    </header>
  );
}
