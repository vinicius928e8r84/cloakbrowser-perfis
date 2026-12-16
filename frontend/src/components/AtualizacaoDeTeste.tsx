import { useEffect, useState } from "react";
import { Download } from "lucide-react";
import { tema } from "../lib/temaClocap";
import { CartaoDeAtualizacao } from "./CartaoDeAtualizacao";

const PREFERENCIA = "clocap.previa.atualizacao-automatica";
const NOVA_VERSAO = "1.1.0";
const mensagens = {
  disponivel: "",
  baixando: "Baixando a nova versão…",
  reinstalando: "Reinstalando o Clocap Browser…",
  concluida: "Atualização simulada concluída.",
};

export function AtualizacaoDeTeste({ aoInstalar }: { aoInstalar: (versao: string) => void }) {
  const [automatica, definirAutomatica] = useState(() => sessionStorage.getItem(PREFERENCIA) === "ligada");
  const [fase, definirFase] = useState<keyof typeof mensagens>("disponivel");
  const emAndamento = fase === "baixando" || fase === "reinstalando";

  useEffect(() => {
    if (fase !== "baixando" && fase !== "reinstalando") return;
    const espera = window.setTimeout(() => {
      if (fase === "baixando") {
        definirFase("reinstalando");
      } else {
        aoInstalar(NOVA_VERSAO);
        definirFase("concluida");
      }
    }, 1100);
    return () => window.clearTimeout(espera);
  }, [aoInstalar, fase]);

  return <CartaoDeAtualizacao ligada={automatica} bloqueada={emAndamento} descricao="Simulação na prévia web"
    mudar={ligada => {
      sessionStorage.setItem(PREFERENCIA, ligada ? "ligada" : "desligada");
      definirAutomatica(ligada);
    }}>
    {automatica && <div className="flex flex-wrap items-center gap-(--ui-espaco-acao)">
      {fase === "disponivel" ? <>
        <span className="flex-1">Versão {NOVA_VERSAO} disponível<small className="ui-contexto-ajuste">Versão fictícia para teste</small></span>
        <button type="button" className={tema.botaoSecundario} onClick={() => definirFase("baixando")}>
          <Download size={16} aria-hidden="true" /> Baixar e reinstalar
        </button>
      </> : <span role="status">{mensagens[fase]}</span>}
    </div>}
  </CartaoDeAtualizacao>;
}
