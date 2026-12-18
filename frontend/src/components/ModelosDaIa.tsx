import { useEffect, useState } from "react";
import { request } from "../lib/api";
import { PainelSeletorLoja } from "./SeletorLoja";
import { OpcoesDeModelo, type Modelo } from "./OpcoesDeModelo";

interface Funcao {
  id: string;
  nome: string;
  selecionado: string | null;
  aviso?: string;
  opcoes: Modelo[];
}

export function ModelosDaIa() {
  const [funcoes, setFuncoes] = useState<Funcao[] | null>(null);
  const [salvando, setSalvando] = useState<string | null>(null);
  const [aviso, setAviso] = useState("");
  const [erro, setErro] = useState("");

  useEffect(() => {
    request<Funcao[]>("/api/modelos").then(setFuncoes).catch(() => setErro("Não consegui carregar os modelos."));
  }, []);

  async function escolher(funcao: Funcao, modelo: string) {
    setSalvando(funcao.id);
    setAviso("");
    setErro("");
    try {
      const { selecionado } = await request<Pick<Funcao, "selecionado">>(`/api/modelos/${funcao.id}`, {
        method: "PUT", body: JSON.stringify({ modelo: modelo || null }),
      });
      setFuncoes((lista) => lista?.map((item) => item.id === funcao.id ? { ...item, selecionado } : item) ?? null);
      setAviso(`Modelo salvo para ${funcao.nome}.`);
    } catch {
      setErro("Não consegui salvar a escolha do modelo.");
    } finally {
      setSalvando(null);
    }
  }

  const avisoCatalogo = funcoes?.find(funcao => funcao.aviso)?.aviso;

  return (
    <section className="space-y-4">
      <h2 className="ui-titulo-ajuste">Modelos</h2>
      {!funcoes && !erro && <p role="status" className="text-sm text-gray-400">Carregando modelos…</p>}
      <div className="ui-lista empty:hidden">
        {funcoes?.map(funcao => {
          return <div key={funcao.id} className="ui-linha ui-modelo">
            <label className="min-w-0 flex-1" htmlFor={"modelo-" + funcao.id}>
              {funcao.nome}
            </label>
            <PainelSeletorLoja campo={funcao.nome} rotuloExterno={`modelo-${funcao.id}`}
              resumo={funcao.opcoes.find(m => m.id === funcao.selecionado)?.nome ??
                (!funcao.opcoes.length ? "Nenhum modelo disponível" : funcao.id === "arquivos" ? "Usar modelo de Copys" : "Escolher modelo")}
              bloqueado={salvando !== null || !funcao.opcoes.length} pesquisavel={false}>
              {(_, __, fechar) => <OpcoesDeModelo modelos={funcao.opcoes} selecionado={funcao.selecionado}
                permiteLimpar={funcao.id !== "aquecimento"} escolher={id => {
                  fechar();
                  if (id !== (funcao.selecionado ?? "")) void escolher(funcao, id);
                }} />}
            </PainelSeletorLoja>
          </div>;
        })}
      </div>
      {funcoes?.some(f => f.id !== "aquecimento") && <p className="ui-contexto-ajuste">Configure a chave do provedor em APIs.</p>}
      {funcoes?.some(f => f.id === "arquivos") && <p className="ui-contexto-ajuste">
        Arquivos escreve os capítulos dos PDFs da loja. Sem seleção, usa o modelo de Copys.
      </p>}
      {avisoCatalogo && <p role="status" className="ui-contexto-ajuste">{avisoCatalogo}</p>}
      {aviso && <p role="status" className="text-sm text-gray-300">{aviso}</p>}
      {erro && <p role="alert" className="text-sm text-red-400">{erro}</p>}
    </section>
  );
}
