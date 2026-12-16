import { ContaDaDespesa } from "./ContaDaDespesa";
import { useRef, useState } from "react";
import { CalendarDays, Check, ChevronDown, ChevronLeft, ChevronRight } from "lucide-react";
import { categorias, type Lancamento } from "./caixaModelo";
import { dataLocal } from "./FiltroFinanceiro";
import { PainelSeletorLoja } from "./SeletorLoja";
import { tema } from "../lib/temaClocap";

const semanas = ["Dom", "Seg", "Ter", "Qua", "Qui", "Sex", "Sáb"];
const exibir = (iso: string) => iso.split("-").reverse().join("/");

export function CamposLancamento({ despesa = false, lojas, inicial, simbolo, item }: { despesa?: boolean; item?: Lancamento; simbolo: string; lojas: string[]; inicial: string }) {
  const [metodo, selecionarMetodo] = useState(item?.metodoPagamento ?? "");
  const [origem, selecionarOrigem] = useState(item?.origem ?? "");
  const [data, escolher] = useState(inicial);
  const [mes, mudarMes] = useState(() => new Date(inicial.slice(0, 7) + "-01T12:00:00"));
  const [aberto, abrir] = useState(false);
  const botao = useRef<HTMLButtonElement>(null);
  const ano = mes.getFullYear(), indice = mes.getMonth();
  const dias = new Date(ano, indice + 1, 0).getDate();
  function fechar() { abrir(false); botao.current?.focus(); }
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
          {lojas.filter(loja => coincide(loja)).map(loja => <button key={loja} type="button" aria-pressed={origem === loja}
            className="flex w-full items-center justify-between gap-2 rounded-lg px-2.5 py-2 text-left text-sm hover:bg-[#f2f4f7] aria-pressed:bg-[#e7f1ff] aria-pressed:text-[#1269d6]"
            onClick={() => { selecionarOrigem(loja); fecharLista(); }}>
            {loja}{origem === loja && <Check size={14}/>}
          </button>)}
          {filtrando && !lojas.some(loja => coincide(loja)) && <p className="p-2 text-sm text-slate-500">Nenhum checkout encontrado.</p>}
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
    <div className="contents" onBlur={e => {
      if (!e.currentTarget.contains(e.relatedTarget) && !e.relatedTarget?.closest(".rodape-modal")) abrir(false);
    }}
      onKeyDown={e => { if (aberto && e.key === "Escape") { e.preventDefault(); fechar(); } }}>
      <div className="min-w-0">
        <span className="label">Vencimento</span>
        <button type="button" ref={botao} aria-label={"Vencimento " + exibir(data)} aria-expanded={aberto}
          className="input flex items-center gap-2 text-left tabular-nums" onClick={() => { mudarMes(new Date(data.slice(0,7) + "-01T12:00:00")); abrir(!aberto); }}>
          <CalendarDays size={15} className="text-slate-500"/>{exibir(data)}<ChevronDown size={14} className="ml-auto text-[#687080]"/>
        </button><input type="hidden" name="data" value={data}/>
      </div>
      {aberto && <div role="group" aria-label="Calendário de vencimento" className="ui-calendario-caixa col-span-full w-full max-w-72 justify-self-center min-[480px]:justify-self-end rounded-xl border p-3 shadow-lg">
        <div className="flex items-center justify-between">
          <button type="button" aria-label="Mês anterior" className={tema.botaoIcone} onClick={() => mudarMes(new Date(ano, indice - 1, 1))}><ChevronLeft size={15}/></button>
          <strong className="text-[13px] capitalize" aria-live="polite">{mes.toLocaleDateString("pt-BR",{month:"long",year:"numeric"})}</strong>
          <button type="button" aria-label="Próximo mês" className={tema.botaoIcone} onClick={() => mudarMes(new Date(ano, indice + 1, 1))}><ChevronRight size={15}/></button>
        </div>
        <div className="mt-2 grid grid-cols-7 gap-y-0.5 border-t border-[#eaecf0] pt-2 text-center text-[13px] tabular-nums">
          {semanas.map((s,i) => <span aria-hidden key={i} className="pb-2 text-[11px] font-medium text-[#687080]">{s}</span>)}
          {Array.from({length:dias}, (_, i) => {
            const iso = dataLocal(new Date(ano, indice, i + 1));
            return <button type="button" key={iso} aria-label={exibir(iso)} aria-pressed={data === iso}
              style={i === 0 ? {gridColumnStart: mes.getDay() + 1} : undefined}
              className={"h-8 rounded-lg " + (data === iso ? "bg-(--ui-acao) font-semibold text-white" : "hover:bg-(--ui-selecao)")}
              onClick={() => { escolher(iso); fechar(); }}>{i+1}</button>;
          })}
        </div>
      </div>}
    </div>
    <label className="min-[480px]:col-span-2"><span className="label">Descrição</span>
      <textarea name="descricao" defaultValue={item?.descricao} rows={2} className="input resize-y" />
    </label>
    {despesa && item && <label className="flex items-center gap-2 min-[480px]:col-span-2"><input name="mensal" type="checkbox" defaultChecked={!!item?.diaMensal}/>Repetir mensalmente após cada pagamento</label>}
  </div>;
}
