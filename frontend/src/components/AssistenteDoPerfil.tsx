import { useState } from "react";
import { request } from "../lib/api";

interface Proposta {
  nome: string | null;
  notas: string | null;
  resumo: string;
  modelo: string;
}

export function AssistenteDoPerfil({ nome, notas, onAplicar }: {
  nome: string;
  notas: string;
  onAplicar: (alteracao: { name?: string; notes?: string }) => void;
}) {
  const [pedido, setPedido] = useState("");
  const [proposta, setProposta] = useState<Proposta | null>(null);
  const [base, setBase] = useState({ nome, notas });
  const [ocupado, setOcupado] = useState(false);
  const [erro, setErro] = useState("");
  const [aplicado, setAplicado] = useState(false);
  const desatualizada = base.nome !== nome || base.notas !== notas;

  async function sugerir() {
    if (!pedido.trim() || ocupado) return;
    setOcupado(true);
    setErro("");
    setAplicado(false);
    setProposta(null);
    setBase({ nome, notas });
    try {
      const resposta = await request<Proposta>("/api/assistente/perfil", {
        method: "POST", body: JSON.stringify({ pedido: pedido.trim(), nome, notas }),
      });
      setProposta(resposta);
    } catch (error) {
      setErro(error instanceof Error ? error.message : "Não consegui sugerir alterações.");
    } finally {
      setOcupado(false);
    }
  }

  function aplicar() {
    if (!proposta || desatualizada) return;
    onAplicar({
      ...(proposta.nome !== null ? { name: proposta.nome } : {}),
      ...(proposta.notas !== null ? { notes: proposta.notas } : {}),
    });
    setProposta(null);
    setAplicado(true);
  }

  return (
    <details className="space-y-3 rounded border border-border p-3">
      <summary className="cursor-pointer text-sm font-medium">Assistente do perfil</summary>
      <label className="label">O que você quer mudar?
        <textarea className="input mt-1" rows={2} maxLength={4000} value={pedido} disabled={ocupado}
          placeholder="Por exemplo, resuma as notas e sugira um nome mais claro"
          onChange={(e) => { setPedido(e.target.value); setProposta(null); setAplicado(false); }} />
      </label>
      <button type="button" className="btn-secondary" disabled={ocupado || !pedido.trim()} onClick={() => void sugerir()}>
        {ocupado ? "Aguardando modelo…" : "Sugerir alterações"}
      </button>
      {erro && <p role="alert" className="text-sm text-red-400">{erro}</p>}
      {proposta && (
        <div className="space-y-2 rounded border border-border p-3 text-sm">
          <p>{proposta.resumo}</p>
          {proposta.nome !== null && <p className="break-words"><strong>Novo nome</strong> · {proposta.nome}</p>}
          {proposta.notas !== null && <div><strong>Novas notas</strong><p className="whitespace-pre-wrap break-words">{proposta.notas || "Esvaziar as notas"}</p></div>}
          <p className="text-xs text-gray-400">Modelo usado · {proposta.modelo}</p>
          {desatualizada && <p role="status">O formulário mudou. Gere uma nova sugestão para continuar.</p>}
          {(proposta.nome !== null || proposta.notas !== null) && (
            <button type="button" className="btn-primary" disabled={desatualizada} onClick={aplicar}>Aplicar ao formulário</button>
          )}
        </div>
      )}
      {aplicado && <p role="status" className="text-sm">Alterações aplicadas ao formulário. Salve o perfil para confirmar.</p>}
    </details>
  );
}
