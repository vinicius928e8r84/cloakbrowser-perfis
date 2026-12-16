import { Check, ChevronDown } from "lucide-react";
import { useLayoutEffect, useId, useRef, useState, type KeyboardEvent, type ReactNode } from "react";
import { ancorarLista } from "../lib/listasSuspensas";
import { CampoBusca } from "./CampoBusca";

function normalizarBuscaLoja(texto: string) {
  return texto.normalize("NFD").replace(/\p{Diacritic}/gu, "").toLowerCase()
    .replace(/[−–]/g, "-").replace(/[_/]/g, " ")
    .replace(/\b(?:utc|gmt)\s*([+-])\s*(\d{1,2})/g, (_, sinal, horas: string) => `utc${sinal}${horas.padStart(2, "0")}`)
    .trim();
}

export type CoincideBusca = (...valores: string[]) => boolean;

interface PainelProps {
  campo: string;
  expandido?: boolean;
  resumo: string;
  bloqueado: boolean;
  dica?: string;
  pesquisavel?: boolean;
  rolagem?: boolean;
  children: (coincide: CoincideBusca, filtrando: boolean, fechar: () => void, busca: string) => ReactNode;
}

export function PainelSeletorLoja({ expandido, campo, resumo, bloqueado, dica, pesquisavel = true, rolagem = true, children }: PainelProps) {
  const [aberto, setAberto] = useState(false);
  const [busca, setBusca] = useState("");
  const gatilho = useRef<HTMLButtonElement>(null);
  const painelId = useId();
  const lista = useRef<HTMLDivElement>(null);
  const pesquisa = useRef<HTMLInputElement>(null);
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
    gatilho.current?.focus({ preventScroll: true });
  }

  useLayoutEffect(() => {
    if (bloqueado) {
      setAberto(false);
      setBusca("");
    }
  }, [bloqueado]);

  useLayoutEffect(() => {
    const botao = gatilho.current;
    const painel = lista.current;
    if (!visivel || !botao || !painel) return;
    if (typeof painel.showPopover === "function") {
      painel.popover = "manual";
      painel.showPopover();
    }
    const soltar = ancorarLista(botao, painel, pesquisavel ? 244 : 160);
    pesquisa.current?.focus({ preventScroll: true });
    const fora = (e: Event) => {
      if (e.target instanceof Node && !botao.parentElement?.contains(e.target)) {
        setAberto(false);
        setBusca("");
      }
    };
    document.addEventListener("pointerdown", fora, true);
    document.addEventListener("focusin", fora);
    return () => {
      soltar();
      document.removeEventListener("pointerdown", fora, true);
      document.removeEventListener("focusin", fora);
    };
  }, [visivel, pesquisavel]);

  function navegar(e: KeyboardEvent<HTMLDivElement>) {
    if (e.defaultPrevented || e.nativeEvent.isComposing || e.altKey || e.ctrlKey || e.metaKey) return;
    if (e.key === "Escape" && visivel) {
      if (busca && e.target === pesquisa.current) return;
      e.preventDefault();
      e.stopPropagation();
      fechar();
      return;
    }
    const seta = e.key === "ArrowDown" || e.key === "ArrowUp";
    if (!visivel && seta && e.target === gatilho.current) {
      e.preventDefault();
      setAberto(true);
      return;
    }
    if (!visivel || (!seta && (e.target === pesquisa.current || !["Home", "End"].includes(e.key)))) return;
    const opcoes = Array.from(lista.current?.querySelectorAll<HTMLButtonElement>(".itens-seletor > button:enabled") ?? []);
    const atual = opcoes.findIndex(item => item === e.target);
    if (!opcoes.length || (atual < 0 && e.target !== gatilho.current && e.target !== pesquisa.current)) return;
    e.preventDefault();
    const indice = e.key === "Home" ? 0 : e.key === "End" ? opcoes.length - 1
      : e.key === "ArrowDown" ? (atual + 1) % opcoes.length : atual <= 0 ? opcoes.length - 1 : atual - 1;
    const alvo = opcoes[indice]!;
    alvo.focus({ preventScroll: true });
    const painel = lista.current!;
    const topo = painel.querySelector(".cabecalho-seletor")?.getBoundingClientRect().bottom ?? painel.getBoundingClientRect().top;
    const base = painel.getBoundingClientRect().bottom;
    const rect = alvo.getBoundingClientRect();
    if (rect.top < topo) painel.scrollTop -= topo - rect.top;
    else if (rect.bottom > base) painel.scrollTop += rect.bottom - base;
  }

  if (expandido) return <section className="bloco-painel">
    <h2>{campo === "Branding" ? "Identidade da marca" : campo}</h2>
    {children(coincide, false, fechar, "")}
  </section>;

  return (
    <div className="relative min-w-0" onKeyDownCapture={navegar}>
      <span className="label">{campo}</span>
      <button ref={gatilho} type="button" aria-label={`${campo}: ${resumo}`} aria-expanded={visivel}
        aria-controls={visivel ? painelId : undefined} disabled={bloqueado}
        onClick={() => { if (visivel) fechar(); else setAberto(true); }}
        className="input gatilho-seletor">
        <span className="truncate">{resumo}</span>
        <ChevronDown aria-hidden="true" className={`h-4 w-4 shrink-0 ${visivel ? "rotate-180" : ""}`} />
      </button>
      {visivel && (
        <div id={painelId} ref={lista} role="group" aria-label={`Opções de ${campo}`}
          className="ui-popover ui-opcoes">
          {pesquisavel && <div className="cabecalho-seletor">
            <CampoBusca ref={pesquisa} rotulo={`Pesquisar ${campo.toLocaleLowerCase("pt-BR")}`}
              dica={dica ?? "Pesquisar por nome ou código"} valor={busca} alterar={setBusca} className="busca-ampla"
              onKeyDown={evento => { if (evento.key === "Enter") evento.preventDefault(); }} />
          </div>}
          <div className={rolagem ? "itens-seletor" : "itens-seletor space-y-2"}>
            {children(coincide, termos.length > 0, fechar, busca)}
          </div>
        </div>
      )}
    </div>
  );
}

export function OpcaoSeletorLoja({ nome, selecionada, escolher }: {
  nome: string; selecionada: boolean; escolher: () => void;
}) {
  return <button type="button" aria-pressed={selecionada} onClick={escolher}>
    {nome}
    {selecionada && <Check aria-hidden="true" size={16} />}
  </button>;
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
  if (!resultados.length) return <p className="p-2 text-(--ui-auxiliar)">Nenhum resultado.</p>;

  return (
    <>
      {resultados.slice(0, limite).map(([id, nome]) => (
        <OpcaoSeletorLoja key={id} nome={nome} selecionada={id === valor} escolher={() => onChange(id)} />
      ))}
      {resultados.length > limite && (
        <button type="button" className="btn-secondary mt-1 w-full" onClick={() => setLimite(limite + 100)}>
          Mostrar mais
        </button>
      )}
    </>
  );
}
