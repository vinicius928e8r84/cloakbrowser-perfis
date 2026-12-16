import { CalendarDays, ChevronLeft, ChevronRight, X } from "lucide-react";
import { useEffect, useRef, useState, type KeyboardEvent } from "react";
import "../styles/calendario.css";

const meses = ["Janeiro", "Fevereiro", "Março", "Abril", "Maio", "Junho", "Julho", "Agosto", "Setembro", "Outubro", "Novembro", "Dezembro"];
const semana = ["D", "S", "T", "Q", "Q", "S", "S"];
const nomesSemana = ["Domingo", "Segunda-feira", "Terça-feira", "Quarta-feira", "Quinta-feira", "Sexta-feira", "Sábado"];

function dataLocal(ano: number, mes: number, dia: number) {
  const data = new Date(0);
  data.setHours(12, 0, 0, 0);
  data.setFullYear(ano, mes, dia);
  return data;
}

function iso(data: Date) {
  return `${String(data.getFullYear()).padStart(4, "0")}-${String(data.getMonth() + 1).padStart(2, "0")}-${String(data.getDate()).padStart(2, "0")}`;
}

function exibir(valor: string) {
  return /^\d{4}-\d{2}-\d{2}$/.test(valor) ? valor.split("-").reverse().join("/") : valor;
}

function ler(texto: string) {
  const partes = /^(\d{2})\/(\d{2})\/(\d{4})$/.exec(texto);
  if (!partes) return "";
  const [, dia, mes, ano] = partes;
  const valor = `${ano}-${mes}-${dia}`;
  return Number(ano) > 0 && iso(dataLocal(Number(ano), Number(mes) - 1, Number(dia))) === valor ? valor : "";
}

interface Props {
  id: string;
  rotulo: string;
  valor: string;
  disabled: boolean;
  onChange: (valor: string) => void;
}

export function CampoData({ id, rotulo, valor, disabled, onChange }: Props) {
  const [edicao, editar] = useState({ valor, texto: exibir(valor) });
  const texto = edicao.valor === valor ? edicao.texto : exibir(valor);
  const [aberto, abrir] = useState(false);
  const [foco, focar] = useState(() => iso(new Date()));
  const [mes, mudarMes] = useState(() => new Date());
  const [posicao, posicionar] = useState({ left: 0, top: 0 });
  const campo = useRef<HTMLInputElement>(null);
  const raiz = useRef<HTMLDivElement>(null);
  const calendario = useRef<HTMLDivElement>(null);
  const gatilho = useRef<HTMLButtonElement>(null);
  const invalida = Boolean(texto) && !ler(texto);
  const erro = "Informe uma data válida no formato dd/mm/aaaa.";

  useEffect(() => { campo.current?.setCustomValidity(invalida ? erro : ""); }, [invalida]);
  useEffect(() => { if (disabled) abrir(false); }, [disabled]);
  useEffect(() => {
    if (!aberto) return;
    const fora = (e: Event) => { if (!raiz.current?.contains(e.target as Node)) abrir(false); };
    const ajustar = () => {
      const rect = campo.current!.getBoundingClientRect();
      const altura = calendario.current!.offsetHeight;
      const largura = calendario.current!.offsetWidth;
      posicionar({
        left: Math.max(8, Math.min(rect.left, window.innerWidth - largura - 8)),
        top: Math.max(8, rect.bottom + altura + 14 <= window.innerHeight ? rect.bottom + 6 : rect.top - altura - 6),
      });
    };
    ajustar();
    document.addEventListener("pointerdown", fora);
    document.addEventListener("focusin", fora);
    window.addEventListener("resize", ajustar);
    window.addEventListener("scroll", ajustar, true);
    return () => {
      document.removeEventListener("pointerdown", fora);
      document.removeEventListener("focusin", fora);
      window.removeEventListener("resize", ajustar);
      window.removeEventListener("scroll", ajustar, true);
    };
  }, [aberto]);
  useEffect(() => {
    if (aberto) calendario.current?.querySelector<HTMLButtonElement>(`[data-dia="${foco}"]`)?.focus({ preventScroll: true });
  }, [aberto, foco]);

  function fechar() {
    abrir(false);
    gatilho.current?.focus({ preventScroll: true });
  }

  function escolher(novo: string) {
    editar({ valor: novo, texto: exibir(novo) });
    onChange(novo);
    fechar();
  }

  function mostrar() {
    if (aberto) return fechar();
    const atual = ler(texto) ? new Date(`${ler(texto)}T12:00:00`) : new Date();
    mudarMes(atual);
    focar(iso(atual));
    abrir(true);
  }

  function navegar(e: KeyboardEvent<HTMLButtonElement>, data: Date) {
    const saltos: Record<string, number> = { ArrowLeft: -1, ArrowRight: 1, ArrowUp: -7, ArrowDown: 7, Home: -data.getDay(), End: 6 - data.getDay() };
    if (e.key in saltos) data.setDate(data.getDate() + saltos[e.key]!);
    else if (e.key === "PageUp" || e.key === "PageDown") data = dataLocal(data.getFullYear(), data.getMonth() + (e.key === "PageUp" ? -1 : 1), 1);
    else return;
    e.preventDefault();
    if (data.getFullYear() < 1 || data.getFullYear() > 9999) return;
    mudarMes(data);
    focar(iso(data));
  }

  const inicio = dataLocal(mes.getFullYear(), mes.getMonth(), 1);
  inicio.setDate(1 - inicio.getDay());
  const hoje = iso(new Date());
  return <div ref={raiz} className="campo-data">
    <input ref={campo} id={id} className="input" type="text" inputMode="numeric" autoComplete="off"
      placeholder="dd/mm/aaaa" maxLength={10} disabled={disabled} value={texto}
      aria-invalid={invalida || undefined} aria-describedby={invalida ? `${id}-erro` : undefined}
      onKeyDown={e => { if (e.key === "ArrowDown" && e.altKey) { e.preventDefault(); mostrar(); } }}
      onChange={e => {
        const novo = e.target.value;
        const data = ler(novo);
        editar({ valor: data || valor, texto: novo });
        if (!novo || data) onChange(data);
      }} />
    <div className="acoes-data">
      {texto && <button type="button" disabled={disabled} aria-label={`Limpar ${rotulo}`} title={`Limpar ${rotulo}`}
        onClick={() => escolher("")}><X size={15} aria-hidden="true" /></button>}
      <button ref={gatilho} type="button" disabled={disabled} aria-label={`Calendário de ${rotulo}`} title={`Calendário de ${rotulo}`}
        aria-haspopup="dialog" aria-expanded={aberto} aria-controls={aberto ? `${id}-calendario` : undefined}
        onClick={mostrar}><CalendarDays size={17} aria-hidden="true" /></button>
    </div>
    {invalida && <span id={`${id}-erro`} className="erro-data">{erro}</span>}
    {aberto && <div ref={calendario} id={`${id}-calendario`} role="dialog" aria-label={`Calendário de ${rotulo}`}
      className="calendario" style={posicao} onKeyDown={e => { if (e.key === "Escape") { e.preventDefault(); e.stopPropagation(); fechar(); } }}>
      <header>
        <button type="button" aria-label="Mês anterior" disabled={mes.getFullYear() === 1 && mes.getMonth() === 0}
          onClick={() => mudarMes(dataLocal(mes.getFullYear(), mes.getMonth() - 1, 1))}><ChevronLeft size={17} /></button>
        <select aria-label="Mês" value={mes.getMonth()} onChange={e => mudarMes(dataLocal(mes.getFullYear(), Number(e.target.value), 1))}>
          {meses.map((nome, i) => <option key={nome} value={i}>{nome}</option>)}
        </select>
        <input aria-label="Ano" type="number" min={1} max={9999} value={mes.getFullYear()}
          onChange={e => { const ano = Number(e.target.value); if (ano >= 1 && ano <= 9999) mudarMes(dataLocal(ano, mes.getMonth(), 1)); }} />
        <button type="button" aria-label="Próximo mês" disabled={mes.getFullYear() === 9999 && mes.getMonth() === 11}
          onClick={() => mudarMes(dataLocal(mes.getFullYear(), mes.getMonth() + 1, 1))}><ChevronRight size={17} /></button>
      </header>
      <div className="dias-calendario">
        {semana.map((dia, i) => <span key={i} title={nomesSemana[i]}>{dia}</span>)}
        {Array.from({ length: 42 }, (_, i) => {
          const data = dataLocal(inicio.getFullYear(), inicio.getMonth(), inicio.getDate() + i);
          const valorDia = iso(data);
          return <button key={valorDia} type="button" data-dia={valorDia} data-fora={data.getMonth() !== mes.getMonth()}
            disabled={data.getFullYear() < 1 || data.getFullYear() > 9999}
            aria-label={data.toLocaleDateString("pt-BR", { day: "numeric", month: "long", year: "numeric" })}
            aria-pressed={valorDia === valor} aria-current={valorDia === hoje ? "date" : undefined}
            onKeyDown={e => navegar(e, data)} onClick={() => escolher(valorDia)}>{data.getDate()}</button>;
        })}
      </div>
      <footer>
        <button type="button" onClick={() => escolher(hoje)}>Hoje</button>
        <button type="button" onClick={() => escolher("")}>Limpar data</button>
      </footer>
    </div>}
  </div>;
}
