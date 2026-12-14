import { useState, type ReactNode } from "react";
import { ChevronDown } from "lucide-react";
import { tema } from "../lib/temaClocap";

import { ModalDoPainel } from "./ModalDoPainel";

export type Periodo = { nome: string; inicio: string; fim: string };
export function dataLocal(d: Date) {
  return [d.getFullYear(), String(d.getMonth()+1).padStart(2,"0"), String(d.getDate()).padStart(2,"0")].join("-");
}
export function periodoPronto(nome = "Hoje", agora = new Date()): Periodo {
  const inicio = new Date(agora), fim = new Date(agora);
  if (nome === "Ontem") {
    inicio.setDate(inicio.getDate()-1);
    fim.setDate(fim.getDate()-1);
  } else if (nome === "Últimos 7 dias") inicio.setDate(inicio.getDate()-6);
  else if (nome === "Último mês") {
    inicio.setDate(1);
    inicio.setMonth(inicio.getMonth()-1);
    fim.setDate(0);
  }
  return { nome, inicio: dataLocal(inicio), fim: dataLocal(fim) };
}

export function FiltroFinanceiro({ periodo, aplicar, moeda }: { moeda: ReactNode; periodo: Periodo; aplicar: (p: Periodo) => void }) {
  const [personalizado, editar] = useState(false);
  const [inicio, de] = useState(periodo.inicio), [fim, ate] = useState(periodo.fim);
  const formatar = (dia: string) => dia.split("-").reverse().join("/");
  function editarDatas() {
    de(periodo.inicio);
    ate(periodo.fim);
    editar(true);
  }
  return <div className="flex flex-wrap items-center gap-2">
    <label className="relative">
      <select aria-label="Filtro de período" value={periodo.nome}
        className={tema.botaoSecundario + " appearance-none pr-9"}
        onChange={e => {
          if (e.target.value === "Personalizado") editarDatas();
          else aplicar(periodoPronto(e.target.value));
        }}>
        {["Hoje", "Ontem", "Últimos 7 dias", "Último mês", "Personalizado"].map(nome =>
          <option key={nome}>{nome}</option>)}
      </select>
      <ChevronDown aria-hidden size={15} className="pointer-events-none absolute right-3 top-1/2 -translate-y-1/2"/>
    </label>
    {moeda}
    {periodo.nome === "Personalizado" && <button type="button" className={tema.botaoSecundario}
      aria-label="Editar intervalo personalizado" onClick={editarDatas}>
      {formatar(periodo.inicio)} – {formatar(periodo.fim)}
    </button>}
    {personalizado && <ModalDoPainel title="Período personalizado" onClose={() => editar(false)}>
      <form onSubmit={e => {
        e.preventDefault();
        if (inicio && fim && inicio <= fim) { aplicar({ nome: "Personalizado", inicio, fim }); editar(false); }
      }}>
        <div className="corpo-modal grid gap-3 sm:grid-cols-2">
          <label className={tema.rotulo}>Data inicial<input type="date" required className={tema.campo} value={inicio} onChange={e => de(e.target.value)}/></label>
          <label className={tema.rotulo}>Data final<input type="date" required min={inicio} className={tema.campo} value={fim} onChange={e => ate(e.target.value)}/></label>
        </div>
        <footer className="rodape-modal">
          <button type="button" className={tema.botaoSecundario} onClick={() => editar(false)}>Cancelar</button>
          <button className={tema.botaoPrimario}>Aplicar período</button>
        </footer>
      </form>
    </ModalDoPainel>}
  </div>;
}
