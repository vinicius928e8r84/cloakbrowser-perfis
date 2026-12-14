import { useState, useSyncExternalStore } from "react";
import { Layers } from "lucide-react";
import { SeletorDoTopo } from "./SeletorDoTopo";

type Loja = { id: string; nome: string };
export type Operacao = { id: string; tipo: string; nome: string; vitrine: Loja | null; checkout: Loja };
export const chave = "clocap.operacoes.v2";

export const demonstracao: Operacao = {
  id: "demo-local", tipo: "Shopify", nome: "Demonstração local",
  vitrine: { id: "demo-vitrine", nome: "Vitrine Demo" },
  checkout: { id: "demo-checkout", nome: "Checkout Demo A" },
};

export const segundaDemo: Operacao = {
  id: "demo-reserva", tipo: "Shopify", nome: "Demonstração 2",
  vitrine: { id: "demo-vitrine-b", nome: "Vitrine Demo B" },
  checkout: { id: "demo-checkout-b", nome: "Checkout Demo B" },
};
const chaveAtiva = "clocap.operacaoAtiva.v1";

export function lerOperacoes(): Operacao[] {
  const atuais = localStorage.getItem(chave);
  const lista: Operacao[] = atuais !== null ? JSON.parse(atuais)
    : [demonstracao, segundaDemo, ...JSON.parse(localStorage.getItem("clocap.operacoes.v1") ?? "[]")];
  return lista.map(o => ({ ...o, tipo: o.tipo === "Checkout" ? "Shopify" : o.tipo }));
}

function observarAtiva(atualizar: () => void) {
  window.addEventListener(chaveAtiva, atualizar);
  window.addEventListener("storage", atualizar);
  return () => {
    window.removeEventListener(chaveAtiva, atualizar);
    window.removeEventListener("storage", atualizar);
  };
}
const lerAtiva = () => localStorage.getItem(chaveAtiva) ?? "";

export function useOperacoes() {
  const [operacoes, setOperacoes] = useState(lerOperacoes);
  const ativa = useSyncExternalStore(observarAtiva, lerAtiva);
  const todas = operacoes;
  const selecionada = todas.find(o => o.id === ativa);
  function selecionar(proxima: string) {
    localStorage.setItem(chaveAtiva, proxima);
    window.dispatchEvent(new Event(chaveAtiva));
  }
  return { todas, selecionada, selecionar, setOperacoes };
}

export function SeletorDeOperacoes({ todas, selecionada, selecionar }: ReturnType<typeof useOperacoes>) {
  return <SeletorDoTopo rotulo={selecionada?.nome ?? "Todas as operações"}>
      {fechar => <section aria-label="Filtro de operações" className="corpo-modal lista-grupos">
        {[{ id: "", nome: "Todas as operações" }, ...todas].map(opcao => <button key={opcao.id} type="button"
          aria-current={opcao.id === (selecionada?.id ?? "") || undefined} className="linha-painel todos-grupos"
          onClick={() => { selecionar(opcao.id); fechar(); }}>
          <span className="icone-tile"><Layers size={18} /></span><span>{opcao.nome}</span>
        </button>)}
      </section>}
    </SeletorDoTopo>;
}

export function SeletorDeOperacoesDaSecao() {
  const operacoes = useOperacoes();
  return <SeletorDeOperacoes {...operacoes} />;
}
