import { useState } from "react";
import { Loader2 } from "lucide-react";
import { useAtualizacao } from "../hooks/useAtualizacao";
import { atualizacaoApi, type ParteDaAtualizacao } from "../lib/atualizacaoApi";

const INTERVALO_MS = 5000;

const COR_DA_FASE: Record<ParteDaAtualizacao["fase"], string> = {
  em_dia: "text-green-400",
  baixando: "text-accent",
  pronta: "text-accent",
  aplicando: "text-accent",
  erro: "text-red-400",
  indisponivel: "text-amber-400",
  sem_chave: "text-amber-400",
};

function Parte({ nome, parte }: { nome: string; parte: ParteDaAtualizacao }) {
  const texto = parte.mensagem || "Em dia.";
  return (
    <p role="status" data-fase={parte.fase} className={`text-xs ${COR_DA_FASE[parte.fase]}`}>
      <span className="text-gray-500">{nome}: </span>
      {texto}
    </p>
  );
}

export function AtualizacaoAutomatica() {
  const { estado, setEstado, recarregar } = useAtualizacao(INTERVALO_MS);
  const [conferindo, setConferindo] = useState(false);
  const [erro, setErro] = useState<string | null>(null);

  const agir = async (acao: () => Promise<typeof estado>) => {
    setErro(null);
    try {
      setEstado(await acao());
    } catch (err) {
      setErro(err instanceof Error ? err.message : "Não consegui concluir.");
    }
  };

  const conferir = async () => {
    setConferindo(true);
    await agir(atualizacaoApi.conferir);
    setTimeout(() => {
      recarregar();
      setConferindo(false);
    }, 1500);
  };

  if (!estado) return null;

  return (
    <div className="space-y-2 border-t border-gray-800 pt-4">
      <h3 className="text-sm font-semibold">Atualização automática</h3>
      <label className="flex items-center gap-2 text-sm" htmlFor="atualizacao-automatica">
        <input
          id="atualizacao-automatica"
          type="checkbox" role="switch"
          checked={estado.automatica}
          onChange={(e) => agir(() => atualizacaoApi.gravar(e.target.checked))}
        />
        <span>Atualizar este Mac sozinho</span>
      </label>
      <p className="text-xs text-gray-500">
        O Manager confere de tempos em tempos se há versão nova, baixa, confere o SHA-256 e a integridade do app, e
        só troca quando nenhum perfil está aberto. O navegador segue a versão combinada.
      </p>
      {estado.automatica && (
        <>
          <Parte nome="Manager" parte={estado.manager} />
          <Parte nome="Navegador" parte={estado.navegador} />
          <button onClick={conferir} disabled={conferindo} className="btn-secondary flex items-center gap-1.5">
            {conferindo && <Loader2 className="h-3.5 w-3.5 animate-spin" />}
            <span>Conferir agora</span>
          </button>
        </>
      )}
      {erro && (
        <p role="alert" className="text-xs text-red-400">
          {erro}
        </p>
      )}
    </div>
  );
}
