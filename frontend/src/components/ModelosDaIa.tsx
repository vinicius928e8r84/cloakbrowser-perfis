import { useEffect, useState } from "react";
import { BrainCircuit, Flame, Image, MessageSquare, PanelsTopLeft, Store } from "lucide-react";
import { request } from "../lib/api";

interface Funcao {
  id: string;
  nome: string;
  selecionado: string | null;
  opcoes: { id: string; nome: string; provedor: string }[];
}

const provedores: Record<string, string> = { openai: "OpenAI", deepseek: "DeepSeek", claude: "Anthropic" };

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

  return (
    <section className="space-y-4">
      <h3 className="text-sm font-semibold">Modelos</h3>
      {!funcoes && !erro && <p role="status" className="text-sm text-gray-400">Carregando modelos…</p>}
      {funcoes?.map((funcao, i) => {
        const Icon = [MessageSquare, PanelsTopLeft, Image, Store, Flame][i] ?? BrainCircuit;
        return <div key={funcao.id} className="linha-painel escolha-modelo">
          <span className="icone-tile" data-cor={i % 5}><Icon size={19} /></span>
          <label className="min-w-0 flex-1" htmlFor={"modelo-" + funcao.id}>
            {funcao.nome}
            <small>{funcao.id === "aquecimento" ? "Interesses e cidade do perfil" : "Configure a chave do provedor em APIs."}</small>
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
      {aviso && <p role="status" className="text-sm text-gray-300">{aviso}</p>}
      {erro && <p role="alert" className="text-sm text-red-400">{erro}</p>}
    </section>
  );
}
