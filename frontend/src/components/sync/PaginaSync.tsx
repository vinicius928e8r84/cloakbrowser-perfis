import { useState } from "react";
import { Layers } from "lucide-react";
import { useOperacoes, type Operacao } from "../SeletorDeOperacoes";
import type { itensSync } from "../MenuDaHome";
import { Comparacao, Mapeamento, Produtos } from "./Catalogo";
import { Script, Sincronizacao } from "./Execucao";
import { Pool } from "./Pool";
import { inicial, type Dados } from "./modelo";
import { Selo } from "./ui";

type Secao = (typeof itensSync)[number]["name"];
const telas = {
  Produtos,
  Mapeamento,
  Comparação: Comparacao,
  Sincronização: Sincronizacao,
  "Checkout Pool": Pool,
  Script,
};
function OperacaoSync({ secao, op }: { secao: Secao; op: Operacao }) {
  const chave = "clocap.sync.preview.v1." + op.id;
  const [dados, set] = useState<Dados>(() => {
    try {
      const salvo = sessionStorage.getItem(chave);
      if (salvo) return JSON.parse(salvo);
    } catch {
      /* Abre a demonstração inicial. */
    }
    return inicial(op);
  });
  const [erro, avisar] = useState("");
  function salvar(proximos: Dados) {
    try {
      sessionStorage.setItem(chave, JSON.stringify(proximos));
      set(proximos);
      avisar("");
    } catch {
      avisar("Não foi possível salvar a alteração nesta sessão.");
    }
  }
  const Tela = telas[secao];
  return (
    <>
      {erro && <p role="alert">{erro}</p>}
      <Tela dados={dados} op={op} salvar={salvar} />
    </>
  );
}
export function PaginaSync({ secao }: { secao: Secao }) {
  const { selecionada } = useOperacoes();
  return (
    <section className="pagina-painel space-y-5 text-sm text-[#303643]">
      <header className="titulo-painel flex flex-wrap items-center justify-between gap-3">
        <h1>{secao}</h1>
        <Selo cor="cinza">Prévia local</Selo>
      </header>
      {selecionada ? (
        <OperacaoSync key={selecionada.id} op={selecionada} secao={secao} />
      ) : (
        <div className="grid justify-items-center gap-3 rounded-[15px] border border-[#eaecf0] px-4 py-12 text-center">
          <span className="icone-tile">
            <Layers size={22} />
          </span>
          <h2 className="text-lg font-semibold">Selecione uma operação</h2>
          <p className="text-[#687080]">
            Escolha uma operação no seletor do topo. Para explorar os dados de exemplo, use Demonstração
            local.
          </p>
        </div>
      )}
    </section>
  );
}
