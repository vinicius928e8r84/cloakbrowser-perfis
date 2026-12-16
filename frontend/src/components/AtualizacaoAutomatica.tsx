import { useState } from "react";
import { Loader2 } from "lucide-react";
import { useAtualizacao } from "../hooks/useAtualizacao";
import { atualizacaoApi, type ParteDaAtualizacao } from "../lib/atualizacaoApi";
import { tema } from "../lib/temaClocap";
import { CartaoDeAtualizacao } from "./CartaoDeAtualizacao";

const INTERVALO_MS = 5000;

const COR_DA_FASE: Record<ParteDaAtualizacao["fase"], string> = {
  em_dia: "text-(--ui-sucesso)",
  baixando: "text-(--ui-link)",
  pronta: "text-(--ui-link)",
  aplicando: "text-(--ui-link)",
  erro: "text-(--ui-destrutivo)",
  indisponivel: "text-(--ui-alerta)",
  sem_chave: "text-(--ui-alerta)",
};

function Parte({ nome, parte }: { nome: string; parte: ParteDaAtualizacao }) {
  const texto = parte.mensagem || "Em dia.";
  return (
    <p role="status" data-fase={parte.fase} className={`text-sm/5 [overflow-wrap:anywhere] ${COR_DA_FASE[parte.fase]}`}>
      <span className="text-(--ui-texto)">{nome}: </span>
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
    <CartaoDeAtualizacao ligada={estado.automatica} mudar={valor => void agir(() => atualizacaoApi.gravar(valor))}
      rotulo="Atualizar este Mac sozinho"
      descricao="O Manager confere de tempos em tempos se há versão nova, baixa, confere o SHA-256 e a integridade do app, e só troca quando nenhum perfil está aberto. O navegador segue a versão combinada.">
      {estado.automatica && (
        <>
          <div className="flex flex-wrap gap-x-6 gap-y-2">
            <Parte nome="Manager" parte={estado.manager} />
            <Parte nome="Navegador" parte={estado.navegador} />
          </div>
          <button onClick={conferir} disabled={conferindo} type="button" className={`${tema.botaoSecundario} justify-self-start`}>
            {conferindo && <Loader2 className="h-3.5 w-3.5 animate-spin" />}
            <span>Conferir agora</span>
          </button>
        </>
      )}
      {erro && (
        <p role="alert" className="text-sm/5 text-(--ui-destrutivo)">
          {erro}
        </p>
      )}
    </CartaoDeAtualizacao>
  );
}
