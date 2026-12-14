import { useState } from "react";
import { createPortal } from "react-dom";
import { Plus, Check } from "lucide-react";
import { tema } from "../lib/temaClocap";
import { PainelSeletorLoja } from "./SeletorLoja";
import { ModalDoPainel } from "./ModalDoPainel";

export function ContaDaDespesa({ metodo, inicial = "" }: { metodo: string; inicial?: string }) {
  const chave = "clocap.financeiro.contas.v1." + metodo;
  const ler = (): string[] => JSON.parse(localStorage.getItem(chave) ?? "[]");
  const [contas, definir] = useState(ler);
  const [conta, selecionar] = useState(inicial);
  const [adicionando, abrir] = useState(false);
  const [nome, escrever] = useState("");
  const [erro, avisar] = useState("");
  return <div className="min-w-0 [&_button.input]:h-8! [&_button.input]:py-0!">
    <PainelSeletorLoja campo="Conta" resumo={conta || "Selecione a conta"} bloqueado={!metodo} pesquisavel={contas.length > 6}>
      {(coincide, _filtrando, fechar) => <>
        {contas.filter(n => coincide(n)).map(n => <button type="button" key={n} aria-pressed={conta === n}
          className="flex w-full items-center justify-between rounded-lg px-2.5 py-2 text-left text-sm hover:bg-[#f2f4f7]"
          onClick={() => { selecionar(n); fechar(); }}>{n}{conta === n && <Check size={14}/>}</button>)}
        <button type="button" className="flex w-full items-center gap-2 rounded-lg px-2.5 py-2 text-left text-sm font-medium text-[#0672ea] hover:bg-[#e7f1ff]"
          onClick={() => { fechar(); escrever(""); avisar(""); abrir(true); }}><Plus size={15}/>Adicionar conta</button>
      </>}
    </PainelSeletorLoja>
    <input type="hidden" name="conta" value={conta}/>
    {adicionando && createPortal(<ModalDoPainel title="Adicionar conta" onClose={() => abrir(false)}>
      <form onSubmit={e => {
        e.preventDefault(); e.stopPropagation();
        const texto = nome.trim();
        if (!texto) { avisar("Informe o nome da conta."); return; }
        try {
          const atuais = ler();
          const existente = atuais.find(n => n.localeCompare(texto, "pt-BR", { sensitivity:"accent" }) === 0);
          const lista = existente ? atuais : [...atuais, texto];
          localStorage.setItem(chave, JSON.stringify(lista));
          definir(lista); selecionar(existente ?? texto); abrir(false);
        } catch { avisar("Não foi possível salvar a conta neste navegador."); }
      }}>
        <div className="corpo-modal campos-modal"><label className={tema.rotulo}>Nome da conta
          <input className={tema.campo} required value={nome} onChange={e => escrever(e.target.value)}/>
        </label>{erro && <p role="alert">{erro}</p>}</div>
        <footer className="rodape-modal"><button type="button" className={tema.botaoSecundario} onClick={() => abrir(false)}>Cancelar</button>
          <button className={tema.botaoPrimario}>Salvar conta</button></footer>
      </form>
    </ModalDoPainel>, document.body)}
  </div>;
}
