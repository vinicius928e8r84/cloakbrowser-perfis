import { CalendarClock, Loader2 } from "lucide-react";
import { useState } from "react";
import { aquecimentoApi, type TipoDeCronograma } from "../lib/aquecimentoApi";

interface CronogramaDoPerfilProps {
  profileId: string;
  valor: TipoDeCronograma | null;
  onMudou: (novo: TipoDeCronograma | null) => void;
  onErro: (mensagem: string | null) => void;
}

export function CronogramaDoPerfil({ profileId, valor, onMudou, onErro }: CronogramaDoPerfilProps) {
  const [salvando, setSalvando] = useState(false);
  const [escolhido, setEscolhido] = useState<TipoDeCronograma | null>(null);
  const mostrado = salvando ? escolhido : valor;

  const mudar = async (texto: string) => {
    const novo = texto === "" ? null : (texto as TipoDeCronograma);
    setEscolhido(novo);
    setSalvando(true);
    onErro(null);
    try {
      const estado = await aquecimentoApi.definirCronograma(profileId, novo);
      onMudou(estado.cronograma);
    } catch (erro) {
      onErro(erro instanceof Error ? erro.message : "Não consegui guardar o cronograma.");
    } finally {
      setSalvando(false);
    }
  };

  return (
    <label
      className="flex items-center gap-1 text-xs text-gray-400"
      title="O Manager aquece o perfil sozinho, uma vez por dia, em qualquer Mac com o Manager aberto. Fica guardado no perfil."
    >
      {salvando ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <CalendarClock className="h-3.5 w-3.5" />}
      <select
        aria-label="Cronograma de aquecimento"
        className="input w-auto py-0.5 text-xs"
        value={mostrado ?? ""}
        disabled={salvando}
        onChange={(e) => mudar(e.target.value)}
      >
        <option value="">Sem cronograma</option>
        <option value="novo">Perfil novo: um por dia até aquecer</option>
        <option value="manter">Manter aquecido: um por dia</option>
      </select>
    </label>
  );
}
