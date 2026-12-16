import { DataDoLancamento } from "./CampoData";
import { exibirData } from "../lib/datasDoPainel";
import { useState, type FormEvent } from "react";
import { Eye, Pencil, Trash2 } from "lucide-react";
import { CamposLancamento } from "./CamposNovaReceita";
import { MenuDeAcoes } from "./MenuDeAcoes";
import { TabelaOperacao } from "./sync/ui";
import { ModalDoPainel } from "./ModalDoPainel";
import { tema } from "../lib/temaClocap";
import type { Lancamento } from "./caixaModelo";

type Acao = "Ver transação" | "Editar" | "Excluir";
type Alteracao = (item: Lancamento) => Lancamento | null;
const dia = (iso?: string) => iso ? exibirData(iso) : "—";

export function TabelaLancamentos({ despesa, linhas, lojas, hoje, simbolo, dinheiro, alterar }: {
  despesa: boolean; linhas: Lancamento[]; lojas: string[]; hoje: string; simbolo: string;
  dinheiro: (centavos: number) => string; alterar: (id: string, atualizar: Alteracao) => void;
}) {
  const [dialogo, abrir] = useState<{acao: Acao; item: Lancamento} | null>(null);
  const [erro, avisar] = useState("");
  const nome = despesa ? "Nome" : "Título", origem = despesa ? "Método de pagamento" : "Origem";
  const concluida = despesa ? "Paga" : "Recebida", entidade = despesa ? "despesa" : "receita";
  const item = dialogo?.item;
  function gravar(id: string, atualizar: Alteracao) {
    try {
      alterar(id, atualizar);
      abrir(null);
      avisar("");
    } catch { avisar("Não foi possível salvar a alteração neste navegador."); }
  }
  function editar(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    if (!item) return;
    const dados = new FormData(e.currentTarget);
    const texto = (nome: string) => String(dados.get(nome) ?? "").trim();
    const centavos = (nome: string) => Math.round(Number(texto(nome)) * 100);
    if (!texto("titulo") || (!despesa && !texto("origem"))) { avisar(despesa ? "Informe o nome." : "Informe o título e a origem."); return; }
    gravar(item.id, atual => ({
      ...atual, titulo: texto("titulo"), descricao: texto("descricao"), origem: despesa ? atual.origem : texto("origem"), previsto: centavos("valor"), vencimento: texto("data"),
      ...(despesa ? {categoria: texto("categoria"), conta: texto("conta") || undefined, metodoPagamento: texto("metodoPagamento"), diaMensal: dados.has("mensal") ? (atual.vencimento === texto("data") && atual.diaMensal || Number(texto("data").slice(-2))) : undefined} : {}),
      ...(atual.data && dados.has("efetiva") ? {data: texto("efetiva"), realizado: centavos("recebido")} : {})
    }));
  }
  const mensagem = erro && <p role="alert" className="p-2 text-sm text-rose-700">{erro}</p>;
  return <>
    {!dialogo && mensagem}
    <TabelaOperacao nome={despesa ? "Lançamentos de despesas" : "Lançamentos de receitas"}><table className="ui-lancamentos w-full whitespace-nowrap text-left">
      <thead><tr>
        <th scope="col">{nome}</th>
        <th scope="col">{origem}</th>
        <th scope="col" className="text-right">{despesa ? "Valor" : "Previsto"}</th>
        <th scope="col" className="text-right">Vencimento</th>
        <th scope="col" className="text-right">Data efetiva</th>
        <th scope="col">Situação</th>
        <th scope="col" className="text-right"><span className="sr-only">Opções</span></th>
      </tr></thead>
      <tbody>{linhas.map(i => {
        const metodoEConta = [i.metodoPagamento, i.conta].filter(Boolean).join(" - ");
        const atraso = !i.data && i.vencimento < hoje;
        return <tr key={i.id} className="border-b border-slate-100">
          <th scope="row" className="font-medium">{i.titulo}{despesa && <small className="block text-slate-500">{i.categoria}</small>}</th>
          <td>{despesa ? metodoEConta || "—" : i.origem}</td>
          <td className="text-right">{dinheiro(i.previsto)}</td>
          <td className="text-right">{dia(i.vencimento)}</td>
          <td className="text-right">{dia(i.data)}</td>
          <td><button type="button" aria-pressed={!!i.data} title={i.data ? "Voltar para pendente" : despesa ? "Registrar pagamento" : "Registrar recebimento"}
            className={"rounded-full px-2.5 py-1 text-xs font-medium hover:underline " + (i.data ? "bg-emerald-50 text-emerald-700" : atraso ? "bg-rose-50 text-rose-700" : "bg-blue-50 text-blue-700")}
            onClick={() => gravar(i.id, atual => i.data ? {...atual, data: undefined, realizado: undefined} :
              atual.data ? atual : {...atual, data: hoje, realizado: atual.previsto})}>
            {i.data ? concluida : !despesa && atraso ? "Em atraso" : "Pendente"}
          </button></td>
          <td className="w-px text-right"><MenuDeAcoes classe="ml-auto" rotulo={"Opções de " + i.titulo} itens={
            (["Ver transação","Editar","Excluir"] as const).map(acao => ({
              title: acao, icon: acao === "Editar" ? Pencil : acao === "Excluir" ? Trash2 : Eye,
              perigo: acao === "Excluir", separador: acao === "Excluir",
              action: () => { avisar(""); abrir({acao, item:i}); }
            }))}/></td>
        </tr>;
      })}</tbody>
    </table></TabelaOperacao>
    {item && dialogo && <ModalDoPainel
      title={dialogo.acao === "Ver transação" ? "Detalhes da transação" : dialogo.acao + " " + entidade}
      tamanho={dialogo.acao === "Excluir" ? "compacto" : dialogo.acao === "Editar" ? "amplo" : "padrao"}
      onClose={() => abrir(null)}>
      {dialogo.acao === "Editar" ? <form onSubmit={editar}>
        <div className="corpo-modal space-y-4"><CamposLancamento despesa={despesa} item={item} lojas={lojas} simbolo={simbolo} inicial={item.vencimento}/>
          {item.data && <div className="grid gap-3 sm:grid-cols-2">
            <label className={tema.rotulo}>{despesa ? "Valor pago" : "Valor recebido"} ({simbolo})<input name="recebido" type="number" min=".01" step=".01" required className={tema.campo} defaultValue={(item.realizado ?? item.previsto)/100}/></label>
            <DataDoLancamento rotulo="Data efetiva" name="efetiva" required max={hoje} inicial={item.data} />
          </div>}{mensagem}
        </div><footer className="rodape-modal"><button type="button" className={tema.botaoSecundario} onClick={() => abrir(null)}>Cancelar</button>
          <button className={tema.botaoPrimario}>Salvar</button></footer>
      </form> : dialogo.acao === "Excluir" ? <>
        <div className="corpo-modal campos-modal"><p>Excluir a {entidade} “{item.titulo}” de {dinheiro(item.previsto)}?</p>{mensagem}</div>
        <footer className="rodape-modal"><button className={tema.botaoSecundario} onClick={() => abrir(null)}>Cancelar</button>
          <button className={tema.botaoPerigo} onClick={() => gravar(item.id, () => null)}>Excluir {entidade}</button></footer>
      </> : <div className="corpo-modal"><dl className="ui-lista dados-transacao">
        {Object.entries({[nome]:item.titulo, Descrição:item.descricao || "—", [origem]:despesa ? item.metodoPagamento || "Não informado" : item.origem, ...(despesa && item.origem ? {Fornecedor:item.origem} : {}), ...(despesa ? {Categoria:item.categoria, Conta:item.conta || "Não informada"} : {}), Previsto:dinheiro(item.previsto), Vencimento:dia(item.vencimento),
          Situação:item.data ? concluida : !despesa && item.vencimento < hoje ? "Em atraso" : "Pendente",
          [despesa ? "Pago" : "Recebido"]:item.data ? dinheiro(item.realizado ?? item.previsto) : "—", "Data efetiva":dia(item.data)
        }).map(([k,v]) => <div className="ui-linha" key={k}><dt className="auxiliar-equipe">{k}</dt><dd className="min-w-0 whitespace-pre-wrap break-words text-right tabular-nums">{v}</dd></div>)}
      </dl></div>}
    </ModalDoPainel>}
  </>;
}
