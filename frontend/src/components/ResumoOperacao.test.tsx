import "@testing-library/jest-dom/vitest";
import { fireEvent, render, screen, within } from "@testing-library/react";
import { expect, it } from "vitest";
import { periodoPronto } from "./FiltroFinanceiro";
import { PaginaFinanceiro } from "./ResumoOperacao";
import { chave, demonstracao, segundaDemo, SeletorDeOperacoesDaSecao } from "./SeletorDeOperacoes";

it("agrupa as duas fases do funil e salva o custo diretamente no produto", () => {
  localStorage.clear();
  render(<><SeletorDeOperacoesDaSecao /><PaginaFinanceiro /></>);
  function trocar(atual: string, proxima: string) {
    fireEvent.click(screen.getByRole("button", { name: atual }));
    fireEvent.click(screen.getByRole("button", { name: proxima }));
  }
  expect(screen.getByRole("heading", { name: "Financeiro" })).toBeVisible();
  expect(screen.getByText(/Selecione uma operação no topo/)).toBeVisible();
  trocar("Todas as operações", "Demonstração local");
  expect(screen.getByRole("button", { name: "Visão geral" })).toHaveAttribute("aria-pressed", "true");
  for (const aba of ["Receitas", "Despesas", "Pagamentos"]) {
    fireEvent.click(screen.getByRole("button", { name: aba }));
    expect(screen.getByRole("region", { name: aba })).toBeVisible();
    expect(screen.queryByRole("region", { name: "Funil da operação" })).toBeNull();
  }
  fireEvent.click(screen.getByRole("button", { name: "Visão geral" }));
  fireEvent.click(screen.getByText("Desempenho da operação"));
  const funil = within(screen.getByRole("region", { name: "Funil da operação" }));
  expect(funil.getAllByRole("heading").map(h => h.textContent)).toEqual(["Funil front-end", "Funil back-end"]);
  expect(funil.getByText("Aceitaram downsell")).toBeVisible();
  expect(screen.queryByRole("button", { name: "Editar dados" })).toBeNull();
  const custo = () => screen.getByLabelText("Custo unitário de Diário de viagem");
  fireEvent.change(custo(), { target: { value: "12.35" } });
  fireEvent.blur(custo());
  const tabela = within(screen.getByRole("table", { name: "Produtos mais vendidos" }));
  expect(tabela.getAllByRole("columnheader").map(c => c.textContent)).toEqual([
    "Produto", "Unidades", "Preço", "Custo", "Lucro unitário", "Faturamento", "Lucro total",
  ]);
  const linha = tabela.getByRole("row", { name: /Diário de viagem/ });
  expect(within(linha).getAllByRole("cell")[2]).toContainElement(custo());
  expect(within(linha).getAllByRole("cell").map(c => c.textContent?.replace(/\s/g, ""))).toEqual([
    "14", "US$39,00", "", "US$26,65", "US$546,00", "US$373,10",
  ]);
  trocar("Demonstração local", "Demonstração 2");
  expect(custo()).toHaveValue(null);
  trocar("Demonstração 2", "Demonstração local");
  expect(custo()).toHaveValue(12.35);
});

it("filtra as vendas por dia e inclui as duas extremidades do intervalo personalizado", () => {
  localStorage.clear();
  localStorage.setItem("clocap.operacaoAtiva.v1", "demo-local");
  render(<PaginaFinanceiro />);
  const clicar = (nome: string) => fireEvent.click(screen.getByRole("button", { name: nome }));
  const unidades = () => within(screen.getByRole("row", { name: /Diário de viagem/ })).getAllByRole("cell")[0];
  fireEvent.click(screen.getByText("Desempenho da operação"));
  expect(unidades()).toHaveTextContent(/^14$/);
  const filtrar = (value: string) => fireEvent.change(screen.getByLabelText("Filtro de período"), {target: {value}});
  filtrar("Ontem");
  expect(unidades()).toHaveTextContent(/^7$/);
  filtrar("Últimos 7 dias");
  expect(unidades()).toHaveTextContent(/^21$/);
  filtrar("Personalizado");
  fireEvent.change(screen.getByLabelText("Data inicial"), { target: { value: periodoPronto("Ontem").inicio } });
  clicar("Aplicar período");
  expect(unidades()).toHaveTextContent(/^21$/);
  expect(screen.queryByLabelText("Data inicial")).toBeNull();
  expect(periodoPronto("Último mês", new Date(2024,2,1))).toEqual({
    nome: "Último mês", inicio: "2024-02-01", fim: "2024-02-29",
  });
});

it("abre as pendências do resumo e atualiza o caixa pelo valor efetivamente pago", () => {
  localStorage.clear();
  localStorage.setItem("clocap.operacaoAtiva.v1", "demo-local");
  const { unmount } = render(<PaginaFinanceiro/>);
  fireEvent.click(screen.getByRole("button", { name: /^A pagar/ }));
  expect(screen.getByLabelText("Situação")).toHaveValue("Pendentes");
  fireEvent.click(screen.getByRole("button", { name: "Pendente" }));
  fireEvent.change(screen.getByLabelText("Situação"), {target:{value:"Todos"}});
  fireEvent.click(screen.getByRole("button", {name:"Opções de Envio de pedidos"}));
  fireEvent.click(screen.getByRole("button", {name:"Editar"}));
  fireEvent.change(screen.getByRole("spinbutton", { name: /Valor pago/ }), { target: { value: "250" } });
  fireEvent.click(screen.getByRole("button", { name: "Salvar" }));
  unmount();
  render(<PaginaFinanceiro/>);
  expect(screen.getByRole("button", { name: /^Saiu no período/ })).toHaveTextContent(/1\.334,00/);
  expect(screen.getByRole("button", { name: /^A pagar/ })).toHaveTextContent(/US\$\s*0,00/);
});

it("salva uma receita com checkout escolhido e vencimento do calendário", () => {
  localStorage.clear();
  localStorage.setItem("clocap.operacaoAtiva.v1", "demo-local");
  render(<PaginaFinanceiro/>);
  const clicar = (nome: string | RegExp) => fireEvent.click(screen.getByRole("button", {name: nome}));
  clicar("Receitas"); clicar("Adicionar receita");
  fireEvent.change(screen.getByLabelText("Título"), {target: {value:"Repasse confirmado"}});
  fireEvent.change(screen.getByLabelText("Descrição"), {target: {value:"Detalhes do repasse"}});
  clicar(/^Origem:/);
  clicar("Checkout Demo B");
  fireEvent.change(screen.getByRole("spinbutton", { name: "Valor previsto" }), {target: {value:"91.50"}});
  clicar("Calendário de Vencimento");
  clicar("Próximo mês");
  const calendario = screen.getByRole("dialog", { name: "Calendário de Vencimento" });
  const agora = new Date();
  const proximo = new Date(agora.getFullYear(), agora.getMonth() + 1, 1);
  const data = periodoPronto("Hoje", proximo).inicio;
  const primeiro = within(calendario).getByRole("button", { name: proximo.toLocaleDateString("pt-BR", { day: "numeric", month: "long", year: "numeric" }) });
  fireEvent.click(primeiro);
  clicar("Salvar");
  expect(JSON.parse(localStorage.getItem("clocap.caixa.v1.demo-local")!)).toContainEqual(expect.objectContaining({
    titulo:"Repasse confirmado", descricao:"Detalhes do repasse", origem:"Checkout Demo B", previsto:9150, vencimento:data
  }));
});

it.each(["EUR", "GBP", "BRL"])("lembra a seleção de %s no Financeiro e começa em USD mesmo com cadastro antigo", codigo => {
  localStorage.clear();
  localStorage.setItem(chave, JSON.stringify([demonstracao, { ...segundaDemo, moeda: codigo }]));
  localStorage.setItem("clocap.operacaoAtiva.v1", demonstracao.id);
  render(<><SeletorDeOperacoesDaSecao/><PaginaFinanceiro/></>);
  const clicar = (nome: string) => fireEvent.click(screen.getByRole("button", {name: nome}));
  expect(screen.getByRole("button", {name:/Entrou no período/})).toHaveTextContent("US$");
  clicar(demonstracao.nome);
  clicar(segundaDemo.nome);
  const seletor = screen.getByRole("combobox", {name: "Moeda do Financeiro"});
  expect(seletor).toHaveValue("USD");
  fireEvent.change(seletor, { target: { value: codigo } });
  clicar(segundaDemo.nome);
  clicar(demonstracao.nome);
  expect(seletor).toHaveValue("USD");
  clicar(demonstracao.nome);
  clicar(segundaDemo.nome);
  expect(seletor).toHaveValue(codigo);
  const simbolo = new Intl.NumberFormat("pt-BR", {style:"currency", currency:codigo})
    .formatToParts(0).find(p => p.type === "currency")!.value;
  expect(screen.getByRole("button", {name:/Entrou no período/})).toHaveTextContent(simbolo);
  clicar("Receitas");
  clicar("Adicionar receita");
  expect(within(screen.getByRole("dialog")).getByText(simbolo)).toBeVisible();
  clicar("Cancelar");
  clicar("Despesas");
  expect(screen.getByRole("button", {name:/Pago no período/})).toHaveTextContent(simbolo);
});

it("alterna a situação da receita, atualiza os totais e permite consultar, editar e excluir", () => {
  localStorage.clear();
  localStorage.setItem("clocap.operacaoAtiva.v1", "demo-local");
  render(<PaginaFinanceiro/>);
  const clicar = (nome: string) => fireEvent.click(screen.getByRole("button", {name:nome}));
  clicar("Receitas");
  const linha = () => within(screen.getByRole("row", {name:/Repasse previsto/}));
  const total = () => screen.getByRole("button", {name:/Recebido no período/});
  expect(screen.queryByRole("columnheader", {name:"Recebido"})).toBeNull();
  expect(screen.queryByRole("columnheader", {name:"Ação"})).toBeNull();
  fireEvent.click(linha().getByRole("button", {name:"Pendente"}));
  expect(total()).toHaveTextContent("6.155,00");
  fireEvent.click(linha().getByRole("button", {name:"Recebida"}));
  expect(total()).toHaveTextContent("4.265,00");
  const menu = () => clicar("Opções de Repasse previsto");
  menu(); clicar("Ver transação");
  expect(within(screen.getByRole("dialog")).getByText("Checkout Demo B")).toBeVisible();
  clicar("Fechar");
  menu(); clicar("Editar");
  fireEvent.change(screen.getByRole("spinbutton",{name:"Valor previsto"}),{target:{value:"250"}});
  clicar("Salvar");
  expect(linha().getByText(/250,00/)).toBeVisible();
  menu(); clicar("Excluir"); clicar("Cancelar");
  menu(); clicar("Excluir"); clicar("Excluir receita");
  expect(screen.queryByRole("row", {name:/Repasse previsto/})).toBeNull();
  expect(screen.getByRole("button",{name:/^A receber/})).toHaveTextContent("0,00");
});

it("mostra o título na lista e a descrição nos detalhes da receita", () => {
  localStorage.clear();
  localStorage.setItem("clocap.operacaoAtiva.v1", "demo-local");
  const hoje = periodoPronto().inicio;
  localStorage.setItem("clocap.caixa.v1.demo-local", JSON.stringify([
    {id:"nova", tipo:"Receitas", titulo:"Repasse semanal", descricao:"Pedidos de sexta-feira", origem:"Loja", previsto:500, vencimento:hoje},
    {id:"antiga", tipo:"Receitas", descricao:"Repasse anterior", origem:"Loja", previsto:300, vencimento:hoje}
  ]));
  render(<PaginaFinanceiro/>);
  const clicar = (nome: string) => fireEvent.click(screen.getByRole("button", {name:nome}));
  clicar("Receitas");
  expect(screen.getByRole("columnheader", {name:"Título"})).toBeVisible();
  expect(screen.getByRole("rowheader", {name:"Repasse anterior"})).toBeVisible();
  expect(screen.queryByText("Pedidos de sexta-feira")).toBeNull();
  clicar("Opções de Repasse semanal"); clicar("Ver transação");
  expect(within(screen.getByRole("dialog")).getByText("Pedidos de sexta-feira")).toBeVisible();
});

it("cria despesa mensal, alterna o pagamento sem duplicar parcelas e abre os detalhes pelo menu", () => {
  localStorage.clear();
  localStorage.setItem("clocap.operacaoAtiva.v1", "demo-local");
  render(<PaginaFinanceiro/>);
  const clicar = (name:string) => fireEvent.click(screen.getByRole("button",{name}));
  clicar("Despesas"); clicar("Adicionar despesa");
  for (const [label,value] of [["Nome","Hospedagem"],["Descrição","Servidor da equipe"],["Método de pagamento","Pix"]]) {
    fireEvent.change(screen.getByLabelText(label!),{target:{value}});
  }
  fireEvent.change(screen.getByRole("spinbutton",{name:"Valor"}),{target:{value:"100"}});
  expect(screen.queryByLabelText("Fornecedor")).toBeNull();
  clicar("Salvar");
  clicar("Opções de Hospedagem"); clicar("Editar");
  expect(screen.getByLabelText("Método de pagamento")).toHaveValue("Pix");
  fireEvent.click(screen.getByRole("checkbox",{name:/Repetir mensalmente/}));
  clicar("Salvar");
  expect(screen.queryByText("Servidor da equipe")).toBeNull();
  const linha = () => within(screen.getByRole("row",{name:/Hospedagem/}));
  for (const estado of ["Pendente","Paga","Pendente"]) fireEvent.click(linha().getByRole("button",{name:estado}));
  const salvos = JSON.parse(localStorage.getItem("clocap.caixa.v1.demo-local")!) as {titulo:string}[];
  expect(salvos.filter(i=>i.titulo === "Hospedagem")).toHaveLength(2);
  clicar("Opções de Hospedagem"); clicar("Ver transação");
  expect(within(screen.getByRole("dialog")).getByText("Servidor da equipe")).toBeVisible();
  clicar("Fechar"); clicar("Opções de Hospedagem"); clicar("Excluir"); clicar("Excluir despesa");
  expect(screen.queryByRole("row",{name:/Hospedagem/})).toBeNull();
});

it("salva uma conta de crédito e oferece a conta somente no método correspondente em novas despesas", () => {
  localStorage.clear();
  localStorage.setItem("clocap.operacaoAtiva.v1","demo-local");
  render(<PaginaFinanceiro/>);
  const clicar = (name:string|RegExp) => fireEvent.click(screen.getByRole("button",{name}));
  const metodo = (value:string) => fireEvent.change(screen.getByLabelText("Método de pagamento"),{target:{value}});
  clicar("Despesas"); clicar("Adicionar despesa"); metodo("Cartão de crédito"); clicar(/^Conta:/); clicar("Adicionar conta");
  fireEvent.change(screen.getByLabelText("Nome da conta"),{target:{value:"Cartão 1234"}});
  clicar("Salvar conta");
  expect(screen.getByRole("button",{name:"Conta: Cartão 1234"})).toBeVisible();
  clicar("Cancelar"); clicar("Adicionar despesa"); metodo("Cartão de débito"); clicar(/^Conta:/);
  expect(screen.queryByRole("button",{name:"Cartão 1234"})).toBeNull();
  metodo("Cartão de crédito"); clicar(/^Conta:/); clicar("Cartão 1234");
  fireEvent.change(screen.getByLabelText("Nome"),{target:{value:"Compra teste"}});
  fireEvent.change(screen.getByRole("spinbutton",{name:"Valor"}),{target:{value:"39.90"}});
  clicar("Salvar");
  expect(within(screen.getByRole("row", {name:/Compra teste/})).getByRole("cell", {name:"Cartão de crédito - Cartão 1234"})).toBeVisible();
  clicar("Opções de Compra teste"); clicar("Ver transação");
  expect(within(screen.getByRole("dialog")).getByText("Cartão 1234")).toBeVisible();
});

it.each(["Receitas", "Despesas"])("mantém o último cadastro no topo de %s ao reabrir o painel", aba => {
  localStorage.clear();
  localStorage.setItem("clocap.operacaoAtiva.v1", "demo-local");
  const {unmount} = render(<PaginaFinanceiro/>);
  const clicar = (name:string|RegExp) => fireEvent.click(screen.getByRole("button",{name}));
  clicar(aba);
  const receita = aba === "Receitas";
  for (const nome of ["Primeiro cadastro", "Último cadastro"]) {
    clicar(receita ? "Adicionar receita" : "Adicionar despesa");
    fireEvent.change(screen.getByLabelText(receita ? "Título" : "Nome"), {target:{value:nome}});
    if (receita) { clicar(/^Origem:/); clicar("Checkout Demo B"); }
    else fireEvent.change(screen.getByLabelText("Método de pagamento"), {target:{value:"Pix"}});
    fireEvent.change(screen.getByRole("spinbutton",{name:receita ? "Valor previsto" : "Valor"}), {target:{value:"12"}});
    clicar("Salvar");
  }
  const topo = () => screen.getAllByRole("rowheader").slice(0,2).map(c => c.textContent);
  expect(topo()[0]).toContain("Último cadastro");
  fireEvent.click(within(screen.getByRole("row",{name:/Último cadastro/})).getByRole("button",{name:"Pendente"}));
  unmount();
  render(<PaginaFinanceiro/>);
  clicar(aba);
  expect(topo()[0]).toContain("Último cadastro");
  expect(topo()[1]).toContain("Primeiro cadastro");
});

it("desconta despesas e reserva, divide os centavos e guarda a configuração por operação", () => {
  localStorage.clear();
  localStorage.setItem("clocap.operacaoAtiva.v1","demo-local");
  const tela = render(<PaginaFinanceiro/>);
  const clicar = (name:string) => fireEvent.click(screen.getByRole("button",{name}));
  clicar("Pagamentos");
  fireEvent.change(screen.getByLabelText(/Manter em caixa/), {target:{value:"895.99"}});
  clicar("Aplicar reserva");
  clicar("Editar sócios");
  const campos = screen.getAllByLabelText("Participação (%)");
  fireEvent.change(campos[0]!,{target:{value:"60"}});
  clicar("Salvar sócios");
  expect(screen.getByRole("alert")).toHaveTextContent("100%");
  fireEvent.change(campos[1]!,{target:{value:"40"}});
  clicar("Salvar sócios");
  tela.unmount();
  render(<PaginaFinanceiro/>);
  clicar("Pagamentos");
  expect(screen.getByLabelText(/Manter em caixa/)).toHaveValue(895.99);
  expect(screen.getByRole("row",{name:/Marina/})).toHaveTextContent(/0,00/);
  expect(screen.getByLabelText(/Valor a dividir/)).toHaveValue(2000.01);
  clicar("Dividir");
  expect(screen.getByRole("row",{name:/Marina/})).toHaveTextContent(/1.200,01/);
  expect(screen.getByRole("row",{name:/Rafael/})).toHaveTextContent(/800,00/);
  expect(screen.getByRole("button",{name:"Dividir"})).toBeDisabled();
  fireEvent.change(screen.getByLabelText(/Valor a dividir/), {target:{value:"10"}});
  clicar("Dividir");
  expect(screen.getByRole("row",{name:/Rafael/})).toHaveTextContent(/804,00/);
  clicar("Visão geral");
  expect(screen.getByRole("button",{name:/Saiu no período/})).toHaveTextContent(/3.094,01/);
  clicar("Pagamentos");
  expect(screen.getByRole("row",{name:/Marina/})).toHaveTextContent(/1.206,01/);
});

it("acumula os aportes do sócio no caixa, separados das distribuições", () => {
  localStorage.clear();
  localStorage.setItem("clocap.operacaoAtiva.v1","demo-local");
  const pagina = render(<PaginaFinanceiro/>);
  const clicar = (name:string) => fireEvent.click(screen.getByRole("button",{name}));
  clicar("Pagamentos");
  for (const valor of ["75.15","25"]) {
    clicar("Registrar aporte");
    fireEvent.change(screen.getByLabelText("Sócio"),{target:{value:"socio-1"}});
    fireEvent.change(screen.getByLabelText(/Valor do aporte/),{target:{value:valor}});
    clicar("Salvar aporte");
  }
  pagina.unmount();
  render(<PaginaFinanceiro/>);
  expect(screen.getByRole("button",{name:/Entrou no período/})).toHaveTextContent("4.365,15");
  clicar("Pagamentos");
  const celulas = within(screen.getByRole("row",{name:/Rafael/})).getAllByRole("cell");
  expect(celulas[1]).toHaveTextContent("100,15");
  expect(celulas[2]).toHaveTextContent(/\s0,00/);
  const balanco = () => within(screen.getByRole("row",{name:/Rafael/})).getAllByRole("cell").at(-1);
  expect(screen.getAllByRole("columnheader").at(-1)).toHaveTextContent("Balanço");
  expect(balanco()).toHaveTextContent(/-US\$\s*100,15/);
  fireEvent.change(screen.getByLabelText(/Valor a dividir/), {target:{value:"200.30"}});
  clicar("Dividir");
  expect(balanco()).toHaveTextContent(/^US\$\s*0,00$/);
  fireEvent.change(screen.getByLabelText(/Valor a dividir/), {target:{value:"10"}});
  clicar("Dividir");
  expect(balanco()).toHaveTextContent(/\+US\$\s*5,00/);
});

it("compensa parte do aporte descontando a mesma quantia do outro sócio", () => {
  localStorage.clear();
  localStorage.setItem("clocap.operacaoAtiva.v1","demo-local");
  render(<PaginaFinanceiro/>);
  const clicar = (name:string) => fireEvent.click(screen.getByRole("button",{name}));
  const mudar = (rotulo:RegExp,value:string) => fireEvent.change(screen.getByLabelText(rotulo),{target:{value}});
  clicar("Pagamentos"); clicar("Registrar aporte"); mudar(/^Sócio$/,"socio-0"); mudar(/Valor do aporte/,"75"); clicar("Salvar aporte");
  mudar(/Valor a dividir/,"200");
  fireEvent.click(screen.getByLabelText("Compensar aporte")); mudar(/Sócio que receberá/,"socio-0"); mudar(/Valor a compensar/,"60");
  expect(screen.getByText("Prévia da divisão")).toBeVisible();
  clicar("Dividir");
  expect(within(screen.getByRole("row",{name:/Marina/})).getAllByRole("cell")[2]).toHaveTextContent("160,00");
  expect(within(screen.getByRole("row",{name:/Rafael/})).getAllByRole("cell")[2]).toHaveTextContent("40,00");
  mudar(/Valor a dividir/,"200"); fireEvent.click(screen.getByLabelText("Compensar aporte")); mudar(/Sócio que receberá/,"socio-0");
  expect(screen.getByLabelText(/Valor a compensar/)).toHaveAttribute("max","15");
});
