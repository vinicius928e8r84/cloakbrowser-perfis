import { abrirAbaixo, revelarNoPainel } from "../lib/abrirAbaixo";
import { CalendarDays, ChevronLeft, ChevronRight, X } from "lucide-react";
import { useId, useLayoutEffect, useRef, useState, type KeyboardEvent as TeclaDoDia } from "react";
import { dataCivil, dataLocal, digitarData, exibirData, lerData } from "../lib/datasDoPainel";

const meses = ["Janeiro", "Fevereiro", "Março", "Abril", "Maio", "Junho", "Julho", "Agosto", "Setembro", "Outubro", "Novembro", "Dezembro"];
const semana = ["Domingo", "Segunda-feira", "Terça-feira", "Quarta-feira", "Quinta-feira", "Sexta-feira", "Sábado"];
const rotuloDia = new Intl.DateTimeFormat("pt-BR", { day: "numeric", month: "long", year: "numeric" });

interface Props {
  id?: string;
  rotulo: string;
  acessivel?: string;
  valor: string;
  disabled?: boolean;
  required?: boolean;
  min?: string;
  max?: string;
  name?: string;
  onChange: (valor: string) => void;
}

export function DataDoLancamento({ inicial, ...props }: Omit<Props, "onChange" | "valor"> & { inicial: string }) {
  const [valor, mudar] = useState(inicial);
  return <CampoData {...props} valor={valor} onChange={mudar} />;
}

export function CampoData({ id, rotulo, acessivel, valor, disabled, required, min, max, name, onChange }: Props) {
  const gerado = useId();
  const campoId = id ?? gerado;
  const [rascunho, editar] = useState({ valor, texto: exibirData(valor) });
  const texto = rascunho.valor === valor ? rascunho.texto : exibirData(valor);
  const [aberto, abrir] = useState(false);
  const [foco, focar] = useState(() => dataLocal(new Date()));
  const [mes, mudarMes] = useState(() => new Date());
  const [anoDigitado, digitarAno] = useState<string | null>(null);
  const [avisar, mostrarErro] = useState(false);
  const campo = useRef<HTMLInputElement>(null);
  const raiz = useRef<HTMLDivElement>(null);
  const calendario = useRef<HTMLDivElement>(null);
  const gatilho = useRef<HTMLButtonElement>(null);
  const hoje = dataLocal(new Date());
  const dataLida = lerData(texto);
  const minimo = min || "0001-01-01";
  const maximo = max || "9999-12-31";
  const limitar = (dia: string) => dia < minimo ? minimo : dia > maximo ? maximo : dia;
  const erro = texto && !dataLida ? "Informe uma data válida no formato dd/mm/aaaa."
    : dataLida && dataLida < minimo ? "Use uma data a partir de " + exibirData(minimo) + "."
    : dataLida && dataLida > maximo ? "Use uma data até " + exibirData(maximo) + "."
    : !texto && required ? "Informe a data." : "";
  const exibirErro = erro && (avisar || texto.length === 10);
  useLayoutEffect(() => { campo.current?.setCustomValidity(erro); }, [erro]);
  useLayoutEffect(() => { if (disabled) abrir(false); }, [disabled]);
  useLayoutEffect(() => {
    const painel = calendario.current;
    const referencia = campo.current;
    if (!aberto || !painel || !referencia) return;
    const dialogo = referencia.closest("dialog");
    const grupo = referencia.closest<HTMLElement>(".data-rotulada");
    const reservar = dialogo && grupo && dialogo.querySelector(".rodape-modal");
    const quadro = reservar ? referencia.closest<HTMLElement>(".corpo-modal") : null;
    const alturaMaxima = reservar ? Math.min(painel.scrollHeight + 2,
      Math.max(218, Math.floor(window.innerHeight * .9) - dialogo.offsetHeight - 12)) : undefined;
    if (grupo && alturaMaxima) grupo.style.setProperty("--reserva-data", alturaMaxima + 6 + "px");
    if (reservar) painel.classList.add("calendario-interno");
    const soltar = abrirAbaixo(referencia, painel, { quadro, alturaMaxima, fechar: () => abrir(false) });
    const fora = (e: Event) => {
      if (e.target instanceof Node && !raiz.current?.contains(e.target)) abrir(false);
    };
    const teclado = (e: KeyboardEvent) => {
      if (e.key === "Tab") document.addEventListener("focusin", fora, { once: true, signal: eventos.signal });
    };
    const eventos = new AbortController();
    document.addEventListener("keydown", teclado, { signal: eventos.signal });
    document.addEventListener("click", fora, { capture: true, signal: eventos.signal });
    return () => {
      eventos.abort();
      soltar();
      if (alturaMaxima) grupo?.style.removeProperty("--reserva-data");
    };
  }, [aberto]);
  useLayoutEffect(() => {
    const painel = calendario.current;
    if (!aberto || !painel) return;
    const alvo = painel.querySelector<HTMLButtonElement>(`[data-dia="${foco}"]`);
    if (alvo) {
      alvo.focus({ preventScroll: true });
      revelarNoPainel(painel, alvo);
    }
  }, [aberto, foco]);

  function fechar() {
    abrir(false);
    gatilho.current?.focus({ preventScroll: true });
  }
  function escolher(novo: string) {
    editar({ valor: novo, texto: exibirData(novo) });
    mostrarErro(false);
    onChange(novo);
    fechar();
  }
  function mostrar() {
    if (aberto) return fechar();
    const dia = limitar(dataLida || hoje);
    mudarMes(new Date(dia + "T12:00:00"));
    digitarAno(null);
    focar(dia);
    abrir(true);
  }
  function navegar(e: TeclaDoDia<HTMLButtonElement>, data: Date) {
    const saltos: Record<string, number> = { ArrowLeft: -1, ArrowRight: 1, ArrowUp: -7, ArrowDown: 7, Home: -data.getDay(), End: 6 - data.getDay() };
    if (e.key in saltos) data.setDate(data.getDate() + saltos[e.key]!);
    else if (e.key === "PageUp" || e.key === "PageDown") data = dataCivil(data.getFullYear(), data.getMonth() + (e.key === "PageUp" ? -1 : 1), 1);
    else return;
    e.preventDefault();
    if (data.getFullYear() < 1 || data.getFullYear() > 9999) return;
    const alvo = limitar(dataLocal(data));
    mudarMes(new Date(alvo + "T12:00:00"));
    focar(alvo);
  }
  const ano = mes.getFullYear();
  const indice = mes.getMonth();
  const inicio = dataCivil(ano, indice, 1);
  const primeiro = dataLocal(inicio);
  const ultimo = dataLocal(dataCivil(ano, indice + 1, 0));
  const ativo = foco >= primeiro && foco <= ultimo ? limitar(foco) : limitar(primeiro);
  inicio.setDate(1 - inicio.getDay());
  function irPara(a: number, m: number) {
    const dia = limitar(dataLocal(dataCivil(a, m, 1)));
    mudarMes(new Date(dia + "T12:00:00"));
  }
  return <div className={id ? "min-w-0" : "data-rotulada"}>
    {!id && <label htmlFor={campoId} className="label">{rotulo}</label>}
    <div ref={raiz} className="campo-data" onKeyDown={e => {
      if (aberto && e.key === "Escape" && !e.defaultPrevented) {
        e.preventDefault();
        e.stopPropagation();
        fechar();
      }
    }}>
      <input ref={campo} id={campoId} className="input" type="text" inputMode="numeric" autoComplete="off"
        placeholder="dd/mm/aaaa" maxLength={10} disabled={disabled} required={required} value={texto}
        aria-label={acessivel} aria-invalid={exibirErro || undefined} aria-describedby={exibirErro ? campoId + "-erro" : undefined}
        onBlur={() => mostrarErro(true)} onInvalid={() => mostrarErro(true)}
        onKeyDown={e => { if (e.key === "ArrowDown" && e.altKey) { e.preventDefault(); mostrar(); } }}
        onChange={e => {
          const novo = digitarData(e.target.value);
          const data = lerData(novo);
          editar({ valor: data || valor, texto: novo });
          mostrarErro(false);
          if (!novo || data) onChange(data);
        }} />
      {name && <input type="hidden" name={name} disabled={disabled} value={erro ? "" : dataLida} />}
      <div className="acoes-data">
        {texto && <button type="button" disabled={disabled} aria-label={`Limpar ${rotulo}`} title={`Limpar ${rotulo}`}
          onClick={() => escolher("")}><X size={15} aria-hidden="true" /></button>}
        <button ref={gatilho} type="button" disabled={disabled} aria-label={`Calendário de ${rotulo}`} title={`Calendário de ${rotulo}`}
          aria-haspopup="dialog" aria-expanded={aberto} aria-controls={aberto ? campoId + "-calendario" : undefined}
          onClick={mostrar}><CalendarDays size={17} aria-hidden="true" /></button>
      </div>
      {exibirErro && <span id={campoId + "-erro"} className="erro-data">{erro}</span>}
      {aberto && <div ref={calendario} id={campoId + "-calendario"} role="dialog" aria-modal="false" aria-label={`Calendário de ${rotulo}`}
        className="calendario" onKeyDown={e => {
          if (e.key === "Enter" && e.target instanceof HTMLInputElement) { e.preventDefault(); e.currentTarget.querySelector<HTMLButtonElement>('[tabindex="0"]')?.focus(); }
        }}>
        <div data-cabecalho>
        <header>
          <button type="button" aria-label="Mês anterior" disabled={primeiro <= minimo}
            onClick={() => irPara(ano, indice - 1)}><ChevronLeft size={17} /></button>
          <select aria-label="Mês" value={indice} onChange={e => irPara(ano, Number(e.target.value))}>
            {meses.map((nome, i) => <option key={nome} value={i}
              disabled={dataLocal(dataCivil(ano, i + 1, 0)) < minimo || dataLocal(dataCivil(ano, i, 1)) > maximo}>{nome}</option>)}
          </select>
          <input aria-label="Ano" type="text" inputMode="numeric" maxLength={4} value={anoDigitado ?? String(ano).padStart(4, "0")}
            onFocus={e => e.target.select()} onBlur={() => digitarAno(null)}
            onChange={e => {
              const texto = e.target.value;
              if (!/^\d{0,4}$/.test(texto)) return;
              digitarAno(texto);
              if (texto.length === 4 && Number(texto)) irPara(Number(texto), indice);
            }} />
          <button type="button" aria-label="Próximo mês" disabled={ultimo >= maximo}
            onClick={() => irPara(ano, indice + 1)}><ChevronRight size={17} /></button>
        </header>
        <div className="dias-calendario dias-semana">
          {semana.map(dia => <span key={dia} title={dia}>{dia[0]}</span>)}
        </div>
        </div>
        <div className="dias-calendario">
          {Array.from({ length: 42 }, (_, i) => {
            const data = dataCivil(inicio.getFullYear(), inicio.getMonth(), inicio.getDate() + i);
            const dia = dataLocal(data);
            return <button key={dia} type="button" data-dia={dia} data-fora={data.getMonth() !== indice}
              disabled={data.getFullYear() < 1 || data.getFullYear() > 9999 || limitar(dia) !== dia}
              tabIndex={dia === ativo ? 0 : -1} aria-label={rotuloDia.format(data)}
              aria-pressed={dia === dataLida} aria-current={dia === hoje ? "date" : undefined}
              onKeyDown={e => navegar(e, data)} onClick={() => escolher(dia)}>{data.getDate()}</button>;
          })}
        </div>
        <footer>
          <button type="button" disabled={limitar(hoje) !== hoje} onClick={() => escolher(hoje)}>Hoje</button>
          <button type="button" onClick={() => escolher("")}>Limpar data</button>
        </footer>
      </div>}
    </div>
  </div>;
}
