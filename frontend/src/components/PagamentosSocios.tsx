import { useState } from "react";
import { Pencil, Plus, Trash2 } from "lucide-react";
import { tema } from "../lib/temaClocap";
import { ModalDoPainel } from "./ModalDoPainel";

type Props = {
  registrarAporte: (id: string, valor: number) => void; aportes: number[];
  socioIds: string[]; acumulados: number[]; saldo: number; compensados: number[]; registrar: (parcelas:number[], ajuste?: {id:string; valor:number}) => void;
  operacao: string; socios: string[]; percentuais: number[]; salvarSocios: (nomes: string[], percentuais: number[], ids: string[]) => void;
  recebido: number; aReceber: number; pago: number; aPagar: number; dinheiro: (valor: number) => string; simbolo: string;
};
type Linha = { id: string; nome: string; percentual: string };
const linha = (nome = "", percentual = ""): Linha => ({ id:crypto.randomUUID(), nome, percentual });

function dividir(total: number, pontos: number[]) {
  const peso = pontos.reduce((s,p) => s+p,0);
  const partes = pontos.map(p => Math.floor(total * p / peso));
  const sobra = total - partes.reduce((a,b) => a+b, 0);
  const ordem = pontos.map((p,i) => ({i, resto: total * p % peso})).sort((a,b) => b.resto-a.resto);
  for (const {i} of ordem.slice(0,sobra)) partes[i]!++;
  return partes;
}

export function PagamentosSocios({compensados, registrarAporte, aportes, socioIds, acumulados, saldo, registrar, operacao, socios, percentuais, salvarSocios, recebido, aReceber, pago, aPagar, dinheiro, simbolo}: Props) {
  const chave = "clocap.financeiro.reserva.v1." + operacao;
  const [reserva, definirReserva] = useState(() => Number(localStorage.getItem(chave) ?? 0));
  const [rascunho, editar] = useState<Linha[] | null>(null);
  const [aporteAberto, abrirAporte] = useState(false);
  const [erro, avisar] = useState("");
  const disponivel = Math.max(0, Math.min(saldo, recebido - pago - aPagar - reserva));
  const [manual, ajustar] = useState<string | null>(null);
  const [aviso, informar] = useState("");
  const valor = manual ?? (disponivel / 100).toFixed(2);
  const centavos = Math.round(Number(valor) * 100);
  const pontos = percentuais.map(p => Math.round(p * 100));
  const valido = socios.length > 0 && pontos.length === socios.length && pontos.reduce((a,b) => a+b,0) === 10000;
  const [compensar, habilitar] = useState(false);
  const [beneficiario, escolher] = useState("");
  const [quantia, escreverQuantia] = useState("");
  const indice = socioIds.indexOf(beneficiario);
  const restante = (i: number) => Math.max(0,(aportes[i] ?? 0) - (compensados[i] ?? 0));
  const base = valido && Number.isSafeInteger(centavos) && centavos > 0 ? dividir(centavos,pontos) : [];
  const limite = indice >= 0 && base.length ? Math.min(restante(indice), centavos - base[indice]!) : 0;
  const extra = Math.round(Number(quantia) * 100);
  const ajusteValido = extra > 0 && extra <= limite;
  const parcelas = [...base];
  if (compensar && ajusteValido) {
    const descontos = dividir(extra, base.map((v,i) => i === indice ? 0 : v));
    parcelas.forEach((v,i) => { parcelas[i] = i === indice ? v + extra : v - descontos[i]!; });
  }
  const podeDividir = base.length > 0 && centavos <= saldo && (!compensar || ajusteValido);
  const caixa = tema.cartao + " min-w-0 space-y-4 p-5";
  return <section aria-label="Pagamentos" className="grid min-w-0 grid-cols-1 gap-4 lg:grid-cols-2 lg:grid-rows-[auto_1fr]">
    <div className={caixa + " lg:col-start-1 lg:row-start-1"}>
      <form className="flex flex-wrap items-end gap-2" onSubmit={e => {
        e.preventDefault();
        const quantia = Math.round(Number(new FormData(e.currentTarget).get("reserva")) * 100);
        try { localStorage.setItem(chave, String(quantia)); definirReserva(quantia); ajustar(null); informar(""); avisar(""); }
        catch { avisar("Não foi possível salvar a reserva neste navegador."); }
      }}>
        <label className={tema.rotulo + " min-w-0 flex-1 basis-40"}>Manter em caixa ({simbolo})<input name="reserva" className={tema.campo + " mt-1"} type="number" min="0" step="0.01" required defaultValue={reserva / 100}/></label>
        <button className={tema.botaoSecundario}>Aplicar reserva</button>
      </form>{erro && !rascunho && !aporteAberto && <p role="alert">{erro}</p>}
    </div>
    <section className={caixa + " lg:col-start-1 lg:row-start-2"}>
      <header className="flex flex-wrap items-center justify-between gap-2"><h2 className="text-base font-semibold">Sócios</h2>
        <div className="flex flex-wrap gap-2"><button className={tema.botaoPrimario} disabled={!socios.length} onClick={() => { avisar(""); abrirAporte(true); }}>
          <Plus size={14}/>Registrar aporte</button>
        <button className={tema.botaoSecundario} onClick={() => { avisar(""); editar(socios.length ? socios.map((n,i) => ({ ...linha(n,percentuais[i]?.toString()), id:socioIds[i]! })) : [linha()]); }}>
          <Pencil size={14}/>{socios.length ? "Editar sócios" : "Adicionar sócios"}</button></div></header>
      {socios.length ? <div className="overflow-x-auto"><table className="w-full text-left text-sm"><thead className="bg-slate-50 text-xs text-slate-600">
        <tr><th className="p-2">Nome</th><th className="p-2 text-right">Participação</th><th className="p-2 text-right">Aportado</th><th className="p-2 text-right">Recebido</th><th className="p-2 text-right" title="Recebido menos aportado">Balanço</th></tr></thead>
        <tbody>{socios.map((nome,i) => {
          const aportado = aportes[i] ?? 0;
          const recebidoSocio = acumulados[i] ?? 0;
          const balanco = recebidoSocio - aportado;
          const cor = balanco > 0 ? "text-emerald-700" : balanco < 0 ? "text-rose-700" : "text-slate-500";
          return <tr key={socioIds[i]} className="border-b border-slate-100"><th scope="row" className="p-2 font-medium">{nome}</th>
          <td className="p-2 text-right">{percentuais[i] == null ? "—" : percentuais[i].toLocaleString("pt-BR") + "%"}</td>
          <td className="p-2 text-right tabular-nums">{dinheiro(aportado)}</td>
          <td className="p-2 text-right tabular-nums">{dinheiro(recebidoSocio)}</td>
          <td className={"whitespace-nowrap p-2 text-right font-medium tabular-nums " + cor}>{balanco > 0 ? "+" : ""}{dinheiro(balanco)}</td></tr>;
        })}</tbody></table></div>
        : <p className="text-sm text-slate-500">Nenhum sócio cadastrado nesta operação.</p>}
    </section>
    <section className={caixa + " lg:col-start-2 lg:row-start-1 lg:row-span-2"}><h2 className="text-base font-semibold">Resumo do período</h2>
      {[{titulo:"Receitas", itens:[["Recebido",recebido],["A receber",aReceber]]}, {titulo:"Despesas",itens:[["Pago",pago],["A pagar",aPagar]]}].map(grupo =>
        <div key={grupo.titulo} className="space-y-2 border-b border-slate-100 pb-3"><h3 className="text-sm font-semibold">{grupo.titulo}</h3>
          <dl>{grupo.itens.map(([nome,valor]) => <div className="flex justify-between gap-2 py-1" key={nome}><dt className="text-slate-600">{nome}</dt><dd className="font-medium tabular-nums">{dinheiro(Number(valor))}</dd></div>)}</dl>
        </div>)}
      <form className="space-y-2 rounded-xl bg-[#e7f1ff] p-4" onSubmit={e => {
        e.preventDefault();
        if (!podeDividir) return;
        try {
          registrar(parcelas, compensar ? {id:beneficiario, valor:extra} : undefined);
          habilitar(false); escolher(""); escreverQuantia("");
          ajustar("0.00"); avisar(""); informar("Divisão registrada: " + dinheiro(centavos));
        } catch (falha) { avisar(falha instanceof Error ? falha.message : "Não foi possível registrar a divisão."); }
      }}>
        <label className={tema.rotulo}>Valor a dividir ({simbolo})
          <input className={tema.campo + " mt-1"} type="number" step=".01" min=".01" max={Math.max(0,saldo)/100}
            required value={valor} onChange={e=>{ ajustar(e.target.value); informar(""); }}/>
        </label>
        <p className="text-xs text-slate-600">Disponível no período após despesas e reserva: {dinheiro(disponivel)}.</p>
        <label className="flex items-center gap-2 py-1 font-medium">
          <input type="checkbox" checked={compensar} onChange={e=>{ habilitar(e.target.checked); informar(""); }}/>Compensar aporte
        </label>
        {compensar && <div className="space-y-3 rounded-lg bg-white p-3">
          <label className={tema.rotulo}>Sócio que receberá a compensação
            <select className={tema.campo} value={beneficiario} required onChange={e=>{ escolher(e.target.value); escreverQuantia(""); }}>
              <option value="" disabled>Selecione o sócio</option>
              {socios.map((nome,i) => restante(i) > 0 && <option key={socioIds[i]} value={socioIds[i]}>{nome}</option>)}
            </select>
          </label>
          {indice >= 0 ? <>
            <label className={tema.rotulo}>Valor a compensar ({simbolo})
              <input className={tema.campo} type="number" step=".01" min=".01" max={limite/100} required value={quantia} onChange={e=>escreverQuantia(e.target.value)}/>
            </label>
            <p className="text-xs text-slate-600">Limite nesta divisão: {dinheiro(limite)}.</p>
          </> : !socios.some((_,i)=>restante(i)>0) && <p>Nenhum aporte pendente de compensação.</p>}
          {ajusteValido && <div><h4 className="font-medium">Prévia da divisão</h4><dl>{socios.map((nome,i) =>
            <div key={socioIds[i]} className="flex justify-between gap-2 py-1"><dt>{nome}</dt><dd className="tabular-nums">{dinheiro(parcelas[i]!)}</dd></div>)}</dl></div>}
        </div>}
        <button className={tema.botaoPrimario} disabled={!podeDividir}>Dividir</button>
        {centavos > saldo && centavos > 0 && <p className="text-sm">Saldo em caixa da operação: {dinheiro(saldo)}.</p>}
        {!valido && <p className="text-sm">Cadastre os sócios com participações que somem 100%.</p>}
        {aviso && <p role="status">{aviso}</p>}
      </form>
    </section>
    {aporteAberto && <ModalDoPainel title="Registrar aporte" onClose={() => { abrirAporte(false); avisar(""); }}>
      <form onSubmit={e => {
        e.preventDefault();
        const dados = new FormData(e.currentTarget);
        try {
          registrarAporte(String(dados.get("socio")), Math.round(Number(dados.get("valor")) * 100));
          abrirAporte(false); avisar("");
        } catch { avisar("Não foi possível registrar o aporte. Confira o sócio e o valor."); }
      }}>
        <div className="corpo-modal campos-modal">
          <label className={tema.rotulo}>Sócio<select required name="socio" className={tema.campo} defaultValue={socios.length === 1 ? socioIds[0] : ""}>
            <option value="" disabled>Selecione o sócio</option>
            {socios.map((nome,i) => <option key={socioIds[i]} value={socioIds[i]}>{nome}</option>)}</select></label>
          <label className={tema.rotulo}>Valor do aporte ({simbolo})<input required name="valor" type="number" min=".01" step=".01" className={tema.campo}/></label>
          {erro && <p role="alert">{erro}</p>}
        </div>
        <footer className="rodape-modal"><button type="button" className={tema.botaoSecundario} onClick={() => { abrirAporte(false); avisar(""); }}>Cancelar</button>
          <button className={tema.botaoPrimario}>Salvar aporte</button></footer>
      </form>
    </ModalDoPainel>}
    {rascunho && <ModalDoPainel title="Sócios da operação" onClose={() => editar(null)}>
      <form onSubmit={e => {
        e.preventDefault();
        if (rascunho.some(r => !r.nome.trim())) { avisar("Informe o nome de cada sócio."); return; }
        if (rascunho.length && rascunho.reduce((s,r) => s + Math.round(Number(r.percentual)*100),0) !== 10000) {
          avisar("A soma das participações deve ser 100%."); return;
        }
        try { salvarSocios(rascunho.map(r=>r.nome.trim()),rascunho.map(r=>Number(r.percentual)),rascunho.map(r=>r.id)); editar(null); avisar(""); }
        catch { avisar("Não foi possível salvar os sócios neste navegador."); }
      }}>
        <div className="corpo-modal space-y-3">{rascunho.map((r,i) => <div className="flex items-end gap-2" key={r.id}>
          <label className={tema.rotulo + " min-w-0 flex-1"}>Nome<input required className={tema.campo} value={r.nome} onChange={e=>editar(rascunho.map((s,j)=>i===j?{...s,nome:e.target.value}:s))}/></label>
          <label className={tema.rotulo + " w-24"}>Participação (%)<input required className={tema.campo} type="number" min="0" max="100" step=".01" value={r.percentual} onChange={e=>editar(rascunho.map((s,j)=>i===j?{...s,percentual:e.target.value}:s))}/></label>
          <button type="button" className={tema.botaoIcone} aria-label={"Remover sócio "+(i+1)} onClick={()=>editar(rascunho.filter((_,j)=>j!==i))}><Trash2 size={15}/></button>
        </div>)}<button type="button" className={tema.botaoSecundario} onClick={()=>editar([...rascunho,linha()])}><Plus size={15}/>Adicionar sócio</button>
          {erro && <p role="alert" className="text-rose-700">{erro}</p>}</div>
        <footer className="rodape-modal"><button type="button" className={tema.botaoSecundario} onClick={()=>editar(null)}>Cancelar</button><button className={tema.botaoPrimario}>Salvar sócios</button></footer>
      </form></ModalDoPainel>}
  </section>;
}
