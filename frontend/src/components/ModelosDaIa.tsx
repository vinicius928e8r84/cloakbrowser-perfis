import { useEffect, useState } from "react";
import { request } from "../lib/api";

interface Funcao {
  id: string;
  nome: string;
  selecionado: string | null;
  aviso?: string;
  opcoes: { id: string; nome: string; provedor: string }[];
}

const provedores: Record<string, string> = { openai: "OpenAI", deepseek: "DeepSeek", claude: "Anthropic", venice: "Venice AI" };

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
              {funcao.id === "aquecimento" && <small>Interesses e cidade do perfil</small>}
            </label>
            <select id={`modelo-${funcao.id}`} className="input" value={funcao.selecionado ?? ""}
              disabled={salvando !== null} onChange={(e) => void escolher(funcao, e.target.value)}>
              {funcao.id !== "aquecimento" && <option value="">Escolher modelo</option>}
              {Object.entries(provedores).map(([id, nome]) => {
                const opcoes = funcao.opcoes.filter((opcao) => opcao.provedor === id);
                return opcoes.length > 0 && (
                  <optgroup label={nome} key={id}>
                    {opcoes.map((opcao) => <option value={opcao.id} key={opcao.id}>{opcao.nome}</option>)}
                  </optgroup>
                );
              })}
            </select>
          </div>;
        })}
      </div>
      {funcoes?.some(f => f.id !== "aquecimento") && <p className="ui-contexto-ajuste">Configure a chave do provedor em APIs.</p>}
      {avisoCatalogo && <p role="status" className="ui-contexto-ajuste">{avisoCatalogo}</p>}
      {aviso && <p role="status" className="text-sm text-gray-300">{aviso}</p>}
      {erro && <p role="alert" className="text-sm text-red-400">{erro}</p>}
    </section>
  );
}
