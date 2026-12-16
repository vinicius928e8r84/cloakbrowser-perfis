import { DataDoLancamento } from "./CampoData";
import { ContaDaDespesa } from "./ContaDaDespesa";
import { useState } from "react";
import { categorias, type Lancamento } from "./caixaModelo";
import { OpcaoSeletorLoja, PainelSeletorLoja } from "./SeletorLoja";

export function CamposLancamento({ despesa = false, lojas, inicial, simbolo, item }: { despesa?: boolean; item?: Lancamento; simbolo: string; lojas: string[]; inicial: string }) {
  const [metodo, selecionarMetodo] = useState(item?.metodoPagamento ?? "");
  const [origem, selecionarOrigem] = useState(item?.origem ?? "");
  return <div className="grid grid-cols-1 items-start gap-x-4 gap-y-4 min-[480px]:grid-cols-[minmax(0,7fr)_minmax(0,6fr)]">
    <label className="min-w-0"><span className="label">{despesa ? "Nome" : "Título"}</span>
      <input required autoFocus name="titulo" defaultValue={item?.titulo} placeholder={despesa ? "Ex. Assinatura mensal" : "Ex. Repasse de vendas"} className="input"/>
    </label>
    {despesa ? <>
      <label><span className="label">Categoria</span><select className="input" name="categoria" defaultValue={item?.categoria}>{categorias.map(c => <option key={c}>{c}</option>)}</select></label>
      <label><span className="label">Método de pagamento</span>
        <select name="metodoPagamento" className="input" value={metodo} onChange={e => selecionarMetodo(e.target.value)} required={!item}>
          <option value="">{item ? "Não informado" : "Selecione o método"}</option>
          {["Pix", "Cartão de crédito", "Cartão de débito", "Transferência bancária", "Boleto", "Dinheiro", "Outro"].map(m => <option key={m}>{m}</option>)}
        </select>
      </label>
      <ContaDaDespesa key={metodo} metodo={metodo} inicial={metodo === item?.metodoPagamento ? item.conta : undefined}/>
    </> : <div className="min-w-0">
      <PainelSeletorLoja campo="Origem" resumo={origem || (lojas.length ? "Selecione o checkout" : "Sem checkouts")} bloqueado={!lojas.length} pesquisavel={lojas.length > 6}>
        {(coincide, filtrando, fecharLista) => <>
          {lojas.filter(loja => coincide(loja)).map(loja =>
            <OpcaoSeletorLoja key={loja} nome={loja} selecionada={origem === loja}
              escolher={() => { selecionarOrigem(loja); fecharLista(); }} />)}
          {filtrando && !lojas.some(loja => coincide(loja)) && <p className="p-2 text-sm text-(--ui-auxiliar)">Nenhum checkout encontrado.</p>}
        </>}
      </PainelSeletorLoja>
      <input type="hidden" name="origem" value={origem}/>
    </div>}
    <label className="min-w-0"><span className="label">{despesa ? "Valor" : "Valor previsto"}</span>
      <span className="relative block">
        <span aria-hidden className="pointer-events-none absolute inset-y-0 left-3 flex items-center text-xs font-medium text-[#687080]">{simbolo}</span>
        <input required name="valor" defaultValue={item ? item.previsto / 100 : undefined} type="number" step="0.01" min="0.01" placeholder="0,00" className={"input" + (simbolo.length > 2 ? " pl-11!" : " pl-9!")}/>
      </span>
    </label>
    <DataDoLancamento rotulo="Vencimento" inicial={inicial} name="data" required />
    <label className="min-[480px]:col-span-2"><span className="label">Descrição</span>
      <textarea name="descricao" defaultValue={item?.descricao} rows={2} className="input resize-y" />
    </label>
    {despesa && item && <label className="flex items-center gap-2 min-[480px]:col-span-2"><input name="mensal" type="checkbox" role="switch" defaultChecked={!!item?.diaMensal}/>Repetir mensalmente após cada pagamento</label>}
  </div>;
}
