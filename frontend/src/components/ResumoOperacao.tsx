import { useState, useSyncExternalStore } from "react";
import { FiltroFinanceiro, periodoPronto, type Periodo } from "./FiltroFinanceiro";
import { Caixa } from "./Caixa";
import { ChartNoAxesCombined, ChevronDown, Store } from "lucide-react";
import { useOperacoes, type Operacao } from "./SeletorDeOperacoes";
import { tema } from "../lib/temaClocap";
import { Abas, Bloco, Selo, TabelaOperacao } from "./sync/ui";
import { inicial, type Dados } from "./sync/modelo";

const etapas = ["Visitantes", "Adicionaram ao carrinho", "Iniciaram checkout", "Pagaram",
  "Receberam upsell", "Aceitaram upsell", "Receberam downsell", "Aceitaram downsell"];
type Movimento = {
  data: string;
  etapas: number[];
  unidades: Record<string, number>;
  checkouts: Record<string, { unidades: number; faturamento: number }>;
};
type Resumo = {
  dias?: Movimento[];
  totais: (number | null)[];
  socios: string[];
  percentuais?: number[];
  socioIds?: string[];
  checkouts?: Record<string, { unidades: number | null; faturamento: number | null }>;
  produtos: Record<string, { unidades: number | null; custo: number | null }>;
};
const quantidade = (n: number | null | undefined) => n?.toLocaleString("pt-BR") ?? "—";
function percentual(n: number, total: number) {
  return (n / total).toLocaleString("pt-BR", { style: "percent", maximumFractionDigits: 1 });
}

const moedas = ["USD", "EUR", "GBP", "BRL"];
const eventoMoeda = "clocap.financeiro.moeda";
function observarMoeda(atualizar: () => void) {
  window.addEventListener(eventoMoeda, atualizar);
  window.addEventListener("storage", atualizar);
  return () => {
    window.removeEventListener(eventoMoeda, atualizar);
    window.removeEventListener("storage", atualizar);
  };
}

export function PaginaFinanceiro() {
  const { selecionada } = useOperacoes();
  const chaveMoeda = eventoMoeda + "." + (selecionada?.id ?? "");
  const codigo = useSyncExternalStore(observarMoeda, () => {
    const salva = localStorage.getItem(chaveMoeda);
    return salva && moedas.includes(salva) ? salva : "USD";
  });
  const seletorMoeda = <label className="relative">
    <select aria-label="Moeda do Financeiro" disabled={!selecionada} value={codigo}
      className={tema.botaoSecundario + " appearance-none pr-9 tabular-nums disabled:opacity-60"}
      onChange={e => {
        localStorage.setItem(chaveMoeda, e.target.value);
        window.dispatchEvent(new Event(eventoMoeda));
      }}>
      {moedas.map(m => <option key={m}>{m}</option>)}
    </select>
    <ChevronDown aria-hidden size={15} className="pointer-events-none absolute right-3 top-1/2 -translate-y-1/2"/>
  </label>;
  const [periodo, aplicar] = useState(() => periodoPronto());
  const [aba, selecionarAba] = useState("Visão geral");
  const [visita, novaVisita] = useState(0);
  const demo = selecionada && ["demo-local", "demo-reserva"].includes(selecionada.id);
  return <section className="pagina-painel ui-financeiro space-y-5">
    <header className="titulo-painel flex flex-wrap items-center justify-between gap-3">
      <h1>Financeiro</h1>
      {selecionada && <Selo>{demo ? "Demonstração · dados de exemplo" : "Dados manuais"}</Selo>}
    </header>
    <Abas itens={["Visão geral", "Receitas", "Despesas", "Pagamentos"]} valor={aba} alterar={nome => { selecionarAba(nome); novaVisita(v => v + 1); }} />
    <FiltroFinanceiro periodo={periodo} aplicar={aplicar} moeda={seletorMoeda} />
    {!selecionada ? <p className={tema.cartao + " p-5"}>Selecione uma operação no topo para ver os dados financeiros.</p>
      : <ResumoOperacao key={selecionada.id + visita} op={selecionada} codigo={codigo} periodo={periodo} aba={aba} selecionar={selecionarAba} />}
  </section>;
}

function ResumoOperacao({ op, codigo, periodo, aba, selecionar }: { op: Operacao; codigo: string; periodo: Periodo; aba: string; selecionar: (aba: string) => void }) {
  const formato = new Intl.NumberFormat("pt-BR", { style: "currency", currency: codigo });
  const moeda = formato.format;
  const simbolo = formato.formatToParts(0).find(parte => parte.type === "currency")!.value;
  const demo = ["demo-local", "demo-reserva"].includes(op.id);
  const chave = "clocap.resumo.v1." + op.id;
  const [catalogo] = useState<Dados>(() => {
    const salvo = sessionStorage.getItem("clocap.sync.preview.v1." + op.id);
    return salvo ? JSON.parse(salvo) : inicial(op);
  });
  const [base, definir] = useState<Resumo>(() => {
    const salvo = localStorage.getItem(chave);
    if (salvo) return JSON.parse(salvo);
    return {
      totais: [],
      socios: demo ? ["Marina", "Rafael"] : [],
      produtos: {},
    };
  });
  const [exemplos] = useState<Movimento[]>(() => {
    if (!demo) return [];
    return ["Hoje", "Ontem"].map((nome, i) => {
      const unidades = i ? [24,13,16,7] : [48,26,32,14];
      const divisor = i + 1;
      const checkouts: Movimento["checkouts"] = op.id === "demo-local"
        ? { "Checkout Demo A": { unidades: i ? 37 : 75, faturamento: i ? 2333 : 4775 },
            "Checkout Demo B": { unidades: i ? 23 : 45, faturamento: i ? 1437 : 2765 } }
        : { "Checkout Demo B": { unidades: 120 / divisor, faturamento: 7540 / divisor } };
      return { data: periodoPronto(nome).inicio, etapas: [1200,300,180,90,80,20,50,10].map(n => n / divisor),
        unidades: Object.fromEntries(unidades.map((n,j) => [String(1001+j), n])), checkouts };
    });
  });
  const dias = (base.dias ?? exemplos).filter(d => d.data >= periodo.inicio && d.data <= periodo.fim);
  const dados: Resumo = {
    socios: base.socios,
    totais: etapas.map((_,i) => dias.length ? dias.reduce((s,d) => s + (d.etapas[i] ?? 0), 0) : null),
    produtos: Object.fromEntries(catalogo.vitrine.map(p => [p.id, {
      custo: base.produtos[p.id]?.custo ?? null,
      unidades: dias.length ? dias.reduce((s,d) => s + (d.unidades[p.id] ?? 0), 0) : null,
    }])),
    checkouts: Object.fromEntries(catalogo.pool.map(loja => [loja, {
      unidades: dias.length ? dias.reduce((s,d) => s + (d.checkouts[loja]?.unidades ?? 0), 0) : null,
      faturamento: dias.length ? dias.reduce((s,d) => s + (d.checkouts[loja]?.faturamento ?? 0), 0) : null,
    }])),
  };
  const [erro, avisar] = useState("");
  const produtos = [...catalogo.vitrine].sort((a,b) =>
    (dados.produtos[b.id]?.unidades ?? -1) - (dados.produtos[a.id]?.unidades ?? -1));
  function salvarCusto(id: string, campo: HTMLInputElement) {
    if (!campo.reportValidity()) {
      campo.value = dados.produtos[id]?.custo?.toString() ?? "";
      avisar("Informe um custo positivo ou zero, com até duas casas decimais.");
      return;
    }
    try {
      const salvo = localStorage.getItem(chave);
      const atual: Resumo = salvo ? JSON.parse(salvo) : base;
      const item = atual.produtos[id];
      const custo = campo.value === "" ? null : campo.valueAsNumber;
      const novo = { ...atual, produtos: { ...atual.produtos, [id]: { unidades: item?.unidades ?? null, custo } } };
      localStorage.setItem(chave, JSON.stringify(novo));
      definir(novo);
      avisar("");
    } catch {
      campo.value = dados.produtos[id]?.custo?.toString() ?? "";
      avisar("Não foi possível salvar o custo neste navegador.");
    }
  }
  function salvarSocios(socios: string[], percentuais: number[], socioIds: string[]) {
    const salvo = localStorage.getItem(chave);
    const atualizado = { ...(salvo ? JSON.parse(salvo) : base), socios, percentuais, socioIds };
    localStorage.setItem(chave, JSON.stringify(atualizado));
    definir(atualizado);
  }
  return <Caixa socioIds={base.socioIds ?? base.socios.map((_,i) => "socio-" + i)} socios={base.socios} percentuais={base.percentuais ?? (demo && base.socios.join("|") === "Marina|Rafael" ? [50, 50] : [])} salvarSocios={salvarSocios} moeda={moeda} simbolo={simbolo} lojas={catalogo.pool} operacao={op.id} demo={demo} periodo={periodo} aba={aba} selecionar={selecionar} checkout={<Bloco titulo="Vendas por checkout">
          {catalogo.pool.length ? <TabelaOperacao nome="Vendas por loja"><table aria-label="Vendas por checkout" className="w-full text-right text-xs tabular-nums">
            <thead className="text-slate-600"><tr><th className="p-2 text-left">Loja checkout</th><th className="p-2">Faturamento</th><th className="p-2">Unidades vendidas</th></tr></thead>
            <tbody>{catalogo.pool.map(loja => { const venda = dados.checkouts?.[loja]; return <tr key={loja} className="border-t border-slate-100">
              <th scope="row" className="p-2 text-left font-medium">{loja} {catalogo.ativo === loja && <Selo cor="verde">Ativo</Selo>}</th>
              <td className="p-2">{venda?.faturamento != null ? moeda(venda.faturamento) : "—"}</td><td className="p-2">{quantidade(venda?.unidades)}</td>
            </tr>; })}</tbody></table></TabelaOperacao> : <p>Nenhum checkout cadastrado.</p>}
        </Bloco>}>
    <div className="ui-lista">
      <details className="ui-expansivel">
        <summary><ChartNoAxesCombined size={17} aria-hidden="true" /><span>Desempenho da operação</span></summary>
        <div className="ui-grade-desempenho ui-desempenho">
          {!dias.length && <p role="status" className="col-span-full text-slate-600">Nenhum dado com data registrada neste período.</p>}
          <div className="min-w-0">
            <section aria-label="Funil da operação" className={tema.cartao + " p-5"}>
              {["Funil front-end", "Funil back-end"].map((titulo, grupo) => <div key={titulo} className="mx-auto max-w-md">
                <h2 className="py-3 text-center font-semibold">{titulo}</h2>
                {etapas.slice(grupo * 4, grupo * 4 + 4).map((rotulo, ordem) => {
                  const i = grupo * 4 + ordem;
                  const recuo = i * 3.7, base = recuo + 3.7;
                  const total = dados.totais[i];
                  const referencia = dados.totais[i === 3 ? 0 : i - 1];
                  const conversao = [3,5,7].includes(i) && referencia && total != null
                    ? percentual(total, referencia) : "";
                  return <div key={rotulo} className="relative mb-0.5 grid h-14 place-content-center text-center">
                    <svg aria-hidden="true" className="absolute inset-0 h-full w-full" viewBox="0 0 100 64" preserveAspectRatio="none">
                      <polygon points={`${recuo + 0.5},1 ${99.5-recuo},1 ${99.5-base},63 ${base + 0.5},63`}
                        fill={grupo ? "var(--ui-selecao)" : "var(--ui-fundo)"} stroke="var(--ui-link)" strokeWidth="1" vectorEffect="non-scaling-stroke"/>
                    </svg>
                    <span className="relative text-xs text-slate-600">{rotulo}</span>
                    <strong className="relative text-lg tabular-nums">{quantidade(total)}
                      {conversao && <small className="ml-1 text-xs font-normal" title={i === 3 ? "Dos visitantes" : "De quem recebeu a oferta"}>({conversao})</small>}
                    </strong>
                  </div>;
                })}
              </div>)}
            </section>
          </div>
          <div className="min-w-0 space-y-4">
            <Bloco titulo="Produtos mais vendidos">{produtos.length ? <TabelaOperacao nome="Desempenho por produto"><table aria-label="Produtos mais vendidos" className="w-full text-right text-xs tabular-nums">
              <thead className="text-slate-600"><tr>{["Produto", "Unidades", "Preço", "Custo", "Lucro unitário", "Faturamento", "Lucro total"].map((t,i) => <th key={t} className={i ? "p-2" : "p-2 text-left"}>{t}</th>)}</tr></thead>
              <tbody>{produtos.map(p => { const item = dados.produtos[p.id];
                const lucro = item?.custo != null ? (Math.round(p.preco * 100) - Math.round(item.custo * 100)) / 100 : null;
                return <tr className="border-t border-slate-100" key={p.id}>
                <th scope="row" className="p-2 text-left font-medium">{p.titulo}<small className="block text-slate-500">{p.sku}</small></th>
                <td className="p-2">{quantidade(item?.unidades)}</td>
                <td className="p-2">{moeda(p.preco)}</td>
                <td className="p-2"><input type="number" min="0" step="0.01" placeholder={simbolo + " —"}
                  aria-label={"Custo unitário de " + p.titulo} defaultValue={item?.custo ?? ""}
                  className="input ui-custo-operacao text-right"
                  onKeyDown={e => { if (e.key === "Enter") e.currentTarget.blur(); }}
                  onBlur={e => salvarCusto(p.id, e.currentTarget)}/></td>
                <td className="p-2">{lucro != null ? moeda(lucro) : "—"}</td>
                <td className="p-2">{item?.unidades != null ? moeda(item.unidades * p.preco) : "—"}</td>
                <td className="p-2">{lucro != null && item?.unidades != null ? moeda(item.unidades * lucro) : "—"}</td></tr>; })}</tbody></table></TabelaOperacao>
                : <p>O catálogo da vitrine está vazio.</p>}</Bloco>
            {erro && <p role="alert">{erro}</p>}
            <Bloco titulo="Vitrine e sócios">
              <p className="flex items-center gap-2"><Store size={16}/>Vitrine · {op.vitrine?.nome ?? "Site externo"}</p>
              <p>Sócios · {dados.socios.join(", ") || "Nenhum informado"}</p>
            </Bloco>
          </div>
        </div>
      </details>
    </div>
  </Caixa>;
}
