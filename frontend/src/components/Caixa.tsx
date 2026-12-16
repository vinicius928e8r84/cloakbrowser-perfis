import { PagamentosSocios } from "./PagamentosSocios";
import { TabelaLancamentos } from "./TabelaReceitas";
import { ModalDoPainel } from "./ModalDoPainel";
import { CamposLancamento } from "./CamposNovaReceita";
import { useState, type ReactNode, type FormEvent } from "react";
import { ArrowDownLeft, ArrowUpRight, Wallet, Clock3, ChevronRight, Plus, CircleAlert } from "lucide-react";
import { tema } from "../lib/temaClocap";
import { Bloco } from "./sync/ui";
import { periodoPronto, type Periodo } from "./FiltroFinanceiro";
import { categorias, exemplos, lerLancamentos, proximaParcela, type Tipo, type Lancamento } from "./caixaModelo";

const soma = (itens: Lancamento[]) => itens.reduce((s, i) => s + (i.realizado ?? i.previsto), 0);
const opcoes = ["Todos", "Concluídos", "Pendentes", "Atrasados"];
function Total({ titulo, valor, Icone, cor, abrir }: { titulo: string; valor: string; Icone: typeof Wallet; cor: string; abrir?: () => void }) {
  const conteudo = <><span className="flex items-center gap-2 text-sm font-medium"><Icone aria-hidden="true" size={18} className={"shrink-0 " + cor}/>{titulo}{abrir && <ChevronRight size={15} className="ml-auto text-slate-400"/>}</span>
    <strong className="mt-3 block text-2xl font-semibold tracking-tight tabular-nums">{valor}</strong></>;
  const classe = tema.cartao + " p-4 text-left";
  return abrir ? <button onClick={abrir} className={classe + " hover:border-(--ui-link)"}>{conteudo}</button> : <div className={classe}>{conteudo}</div>;
}

export function Caixa({ socioIds, socios, percentuais, salvarSocios, moeda, simbolo, lojas, operacao, demo, periodo, aba, selecionar, checkout, children }: {
  socioIds: string[]; socios: string[]; percentuais: number[]; salvarSocios: (nomes: string[], percentuais: number[], ids: string[]) => void;
  moeda: (valor: number) => string; simbolo: string; lojas: string[]; operacao: string; demo: boolean; periodo: Periodo; aba: string; selecionar: (aba: string) => void; checkout: ReactNode; children: ReactNode;
}) {
  const dinheiro = (centavos: number) => moeda(centavos / 100);
  const chave = "clocap.caixa.v1." + operacao;
  const [itens, definir] = useState<Lancamento[]>(() => {
    const salvo = localStorage.getItem(chave);
    return salvo ? lerLancamentos(salvo) : demo ? exemplos(operacao) : [];
  });
  const [filtro, filtrar] = useState("Todos"), [categoria, categorizar] = useState("");
  const [novo, abrirNovo] = useState(false);
  const [erro, avisar] = useState("");
  const hoje = periodoPronto().inicio;
  const noPeriodo = itens.filter(i => {
    const data = i.data ?? i.vencimento;
    return data >= periodo.inicio && data <= periodo.fim;
  });
  const atrasado = (i: Lancamento) => !i.data && i.vencimento < hoje;
  const grupo = (tipo: Tipo, situacao: string) => noPeriodo.filter(i => i.tipo === tipo &&
    (situacao === "Todos" || (situacao === "Concluídos" && i.data) || (situacao === "Pendentes" && !i.data) || (situacao === "Atrasados" && atrasado(i))));
  function abrir(tipo: Tipo, situacao: string, cat = "") {
    filtrar(situacao); categorizar(cat); abrirNovo(false); selecionar(tipo);
  }
  const entrada = soma(grupo("Receitas", "Concluídos")), saida = soma(grupo("Despesas", "Concluídos"));
  const verde = "text-(--ui-sucesso)", rosa = "text-(--ui-destrutivo)", azul = "text-(--ui-link)";
  function saldoCaixa(lista: Lancamento[]) {
    return lista.reduce((saldo,i) => !i.data ? saldo : saldo + (i.tipo === "Receitas" ? 1 : -1) * (i.realizado ?? i.previsto), 0);
  }
  function registrarDivisao(parcelas: number[], ajuste?: {id: string; valor: number}) {
    const salvo = localStorage.getItem(chave);
    const atuais = salvo ? lerLancamentos(salvo) : itens;
    const total = parcelas.reduce((s,v) => s+v,0);
    if (JSON.stringify(atuais) !== JSON.stringify(itens)) {
      definir(atuais);
      throw new Error("O caixa foi atualizado. Confira o valor antes de dividir.");
    }
    if (total <= 0 || total > saldoCaixa(atuais)) throw new Error("O valor supera o saldo em caixa da operação.");
    const pagamentos: Lancamento[] = parcelas.flatMap((valor,i) => valor > 0 ? [{
      id:crypto.randomUUID(), socioId:socioIds[i], tipo:"Despesas", titulo:"Distribuição · " + socios[i], descricao:"",
      aporteCompensado: ajuste && socioIds[i] === ajuste.id ? ajuste.valor : undefined,
      categoria:"Distribuição aos sócios", origem:"", previsto:valor, realizado:valor, data:hoje, vencimento:hoje
    }] : []);
    const novos = [...atuais,...pagamentos];
    localStorage.setItem(chave,JSON.stringify(novos));
    definir(novos);
  }
  function registrarAporte(id: string, valor: number) {
    const indice = socioIds.indexOf(id);
    if (indice < 0 || !Number.isSafeInteger(valor) || valor <= 0) throw new Error("Confira o sócio e o valor do aporte.");
    const salvo = localStorage.getItem(chave);
    const atuais = salvo ? lerLancamentos(salvo) : itens;
    const aporte: Lancamento = {
      id:crypto.randomUUID(), socioId:id, tipo:"Receitas", titulo:"Aporte · " + socios[indice],
      origem:socios[indice]!, categoria:"Aporte de sócio", descricao:"", previsto:valor, realizado:valor, data:hoje, vencimento:hoje
    };
    const novos = [...atuais, aporte];
    localStorage.setItem(chave, JSON.stringify(novos));
    definir(novos);
  }
  if (aba === "Pagamentos") return <PagamentosSocios key={periodo.inicio + periodo.fim} socioIds={socioIds} saldo={saldoCaixa(itens)} registrar={registrarDivisao}
    compensados={socioIds.map(id => itens.reduce((s,i) => i.socioId === id && i.tipo === "Despesas" && i.data
      ? s + Math.min(i.aporteCompensado ?? 0, i.realizado ?? i.previsto) : s, 0))}
    registrarAporte={registrarAporte} aportes={socioIds.map(id => soma(itens.filter(i => i.tipo === "Receitas" && i.socioId === id && i.data)))}
    acumulados={socioIds.map(id => soma(itens.filter(i => i.tipo === "Despesas" && i.socioId === id && i.data)))} operacao={operacao} socios={socios} percentuais={percentuais} salvarSocios={salvarSocios}
    recebido={entrada} pago={saida} aReceber={soma(grupo("Receitas","Pendentes"))} aPagar={soma(grupo("Despesas","Pendentes"))}
    dinheiro={dinheiro} simbolo={simbolo}/>;
  if (aba === "Visão geral") {
    const gastos = categorias.map(nome => ({ nome, valor: soma(grupo("Despesas", "Concluídos").filter(i => i.categoria === nome)) }))
      .filter(c => c.valor > 0).sort((a,b) => b.valor - a.valor);
    return <section aria-label={aba} className="space-y-4">
      <div className="ui-totais-financeiros grid gap-3">
        <Total titulo="Entrou no período" valor={dinheiro(entrada)} Icone={ArrowDownLeft} cor={verde} abrir={() => abrir("Receitas","Concluídos")}/>
        <Total titulo="Saiu no período" valor={dinheiro(saida)} Icone={ArrowUpRight} cor={rosa} abrir={() => abrir("Despesas","Concluídos")}/>
        <Total titulo="Resultado de caixa" valor={dinheiro(entrada-saida)} Icone={Wallet} cor={azul}/>
      </div>
      <div className="ui-pendencias grid gap-3">{(["Receitas","Despesas"] as const).map(tipo =>
        <button key={tipo} className={tema.cartao + " flex items-center gap-3 p-4 text-left hover:border-(--ui-link)"} onClick={() => abrir(tipo,"Pendentes")}>
          <Clock3 size={19} className="text-slate-500"/><span className="flex-1"><strong>{tipo === "Receitas" ? "A receber" : "A pagar"}</strong>
          <small className="block text-slate-500">Vencimento no período · {grupo(tipo,"Atrasados").length} em atraso</small></span>
          <b className="text-right tabular-nums">{dinheiro(soma(grupo(tipo,"Pendentes")))}</b><ChevronRight size={15}/></button>)}</div>
      <div className="ui-vendas grid items-start gap-4">{checkout}<Bloco titulo="Despesas pagas por categoria">
        {gastos.length ? gastos.map(g => <button className="block w-full rounded text-left hover:bg-slate-50" key={g.nome} onClick={() => abrir("Despesas","Concluídos",g.nome)}>
          <span className="flex justify-between"><span>{g.nome}</span><b className="ml-auto text-right tabular-nums">{dinheiro(g.valor)}</b></span>
          <span className="mt-2 block h-1.5 rounded-full bg-slate-100"><span className="block h-full rounded-full bg-blue-500" style={{width: (100*g.valor/saida) + "%"}}/></span></button>) : <p>Nenhuma despesa paga no período.</p>}
      </Bloco></div>{children}</section>;
  }
  const tipo: Tipo = aba === "Receitas" ? "Receitas" : "Despesas";
  const receita = tipo === "Receitas";
  const linhas = grupo(tipo, filtro).filter(i => !categoria || i.categoria === categoria)
    .reverse();
  function salvar(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const dados = new FormData(e.currentTarget);
    const campo = (nome: string) => String(dados.get(nome) ?? "").trim();
    const valor = Math.round(Number(campo("valor")) * 100);
    try {
      const salvo = localStorage.getItem(chave);
      const atuais: Lancamento[] = salvo ? lerLancamentos(salvo) : itens;
      if (!campo("titulo") || !campo(receita ? "origem" : "metodoPagamento")) {
        avisar(receita ? "Informe o título e a origem." : "Informe o nome e o método de pagamento."); return;
      }
      const vencimento = campo("data");
      const novos: Lancamento[] = [...atuais, { id: crypto.randomUUID(), tipo, titulo: campo("titulo"), descricao: campo("descricao"),
        origem: campo("origem"), conta: campo("conta") || undefined, metodoPagamento: receita ? undefined : campo("metodoPagamento"), categoria: campo("categoria"), previsto: valor, vencimento }];
      localStorage.setItem(chave, JSON.stringify(novos)); definir(novos); abrirNovo(false); avisar(""); filtrar("Todos"); categorizar("");
    } catch { avisar("Não foi possível salvar neste navegador. Tente novamente."); }
  }
  return <section aria-label={aba} className="space-y-4"><div className="ui-totais-financeiros grid gap-3">
    <Total titulo={receita ? "Recebido no período" : "Pago no período"} valor={dinheiro(soma(grupo(tipo,"Concluídos")))} Icone={receita ? ArrowDownLeft : ArrowUpRight} cor={receita ? verde : rosa} abrir={() => abrir(tipo,"Concluídos")}/>
    <Total titulo={receita ? "A receber" : "A pagar"} valor={dinheiro(soma(grupo(tipo,"Pendentes")))} Icone={Clock3} cor={azul} abrir={() => abrir(tipo,"Pendentes")}/>
    <Total titulo="Em atraso no período" valor={dinheiro(soma(grupo(tipo,"Atrasados")))} Icone={CircleAlert} cor="text-(--ui-alerta)" abrir={() => abrir(tipo,"Atrasados")}/>
  </div><div className="bloco-painel space-y-4">
    <div className="flex flex-wrap items-center justify-between gap-3"><h2 className="text-base font-semibold">{receita ? "Recebimentos" : "Contas e pagamentos"}</h2>
      <button className={tema.botaoPrimario} onClick={() => { abrirNovo(true); avisar(""); }}><Plus size={16}/>{receita ? "Adicionar receita" : "Adicionar despesa"}</button></div>
    {novo && <ModalDoPainel title={receita ? "Nova receita" : "Nova despesa"} tamanho="amplo" onClose={() => abrirNovo(false)}>
      <form onSubmit={salvar}>
        <div className="corpo-modal">
          <CamposLancamento despesa={!receita} simbolo={simbolo} lojas={lojas} inicial={periodo.fim}/>
          {erro && <p role="alert" className="mt-3 text-[13px] text-[#bf3854]">{erro}</p>}
        </div>
        <footer className="rodape-modal">
          <button type="button" className={tema.botaoSecundario} onClick={() => abrirNovo(false)}>Cancelar</button>
          <button type="submit" className={tema.botaoPrimario}>Salvar</button>
        </footer>
      </form>
    </ModalDoPainel>}
    <div className="flex flex-wrap gap-2"><select aria-label="Situação" className={tema.botaoSecundario} value={filtro} onChange={e => filtrar(e.target.value)}>{opcoes.map(o => <option key={o}>{o}</option>)}</select>
      {!receita && <select aria-label="Filtrar categoria" className={tema.botaoSecundario} value={categoria} onChange={e => categorizar(e.target.value)}><option value="">Todas as categorias</option>{categorias.map(c => <option key={c}>{c}</option>)}</select>}</div>
    {linhas.length ? <TabelaLancamentos despesa={!receita} linhas={linhas} lojas={lojas} hoje={hoje} simbolo={simbolo} dinheiro={dinheiro}
      alterar={(id, atualizar) => {
        const salvo = localStorage.getItem(chave);
        const atuais: Lancamento[] = salvo ? lerLancamentos(salvo) : itens;
        const parcelasNovas: Lancamento[] = [];
        const novos = atuais.flatMap(i => {
          if (i.id !== id || i.tipo !== tipo) return [i];
          const atualizado = atualizar(i);
          if (!atualizado) return [];
          if (i.diaMensal && i.data && !atualizado.data) atualizado.parcelaGerada = true;
          if (atualizado.diaMensal && !i.data && atualizado.data && !i.parcelaGerada) {
            parcelasNovas.push(proximaParcela(atualizado));
            return [{...atualizado, parcelaGerada: true}];
          }
          return [atualizado];
        });
        novos.push(...parcelasNovas);
        localStorage.setItem(chave, JSON.stringify(novos));
        definir(novos);
      }}/> :
      <p className="rounded-lg bg-slate-50 p-4 text-slate-600">Nenhum lançamento para o período e os filtros selecionados.</p>}
  </div>
  <Bloco titulo={receita ? "Pedidos pagos" : "Chargeback / Refund"}>
    <p className="rounded-lg bg-slate-50 p-4 text-slate-600">{receita ? "Nenhum pedido para exibir." : "Nenhuma contestação ou reembolso para exibir."}</p>
  </Bloco>
  </section>;
}
