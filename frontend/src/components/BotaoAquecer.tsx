import { Flame, Hand, Loader2, Square } from "lucide-react";
import { useCallback, useEffect, useRef, useState } from "react";
import { aquecimentoApi, rotuloDoAquecimento, type EstadoDoAquecimento } from "../lib/aquecimentoApi";
import { CronogramaDoPerfil } from "./CronogramaDoPerfil";

interface BotaoAquecerProps {
  profileId: string;
  rodando: boolean;
  onErro: (mensagem: string | null) => void;
  onResultado: (mensagem: string) => void;
}

const INTERVALO_MS = 2000;

export function BotaoAquecer({ profileId, rodando, onErro, onResultado }: BotaoAquecerProps) {
  const [estado, setEstado] = useState<EstadoDoAquecimento | null>(null);
  const [pedindo, setPedindo] = useState(false);
  const aquecendo = pedindo || estado?.andamento != null;

  const olhar = useCallback(async () => {
    try {
      setEstado(await aquecimentoApi.ler(profileId));
    } catch {
      return;
    }
  }, [profileId]);

  useEffect(() => {
    olhar();
  }, [olhar]);

  useEffect(() => {
    if (!aquecendo) return;
    const timer = setInterval(olhar, INTERVALO_MS);
    return () => clearInterval(timer);
  }, [aquecendo, olhar]);

  const viuAndamento = useRef(false);
  useEffect(() => {
    if (estado?.andamento) {
      viuAndamento.current = true;
    } else if (viuAndamento.current && estado?.ultimo) {
      viuAndamento.current = false;
      onResultado(estado.ultimo.mensagem);
    }
  }, [estado, onResultado]);

  const aquecer = async () => {
    setPedindo(true);
    onErro(null);
    try {
      setEstado(await aquecimentoApi.aquecer(profileId));
    } catch (erro) {
      onErro(erro instanceof Error ? erro.message : "Não consegui aquecer o perfil.");
    } finally {
      setPedindo(false);
    }
  };

  if (rodando && !estado?.andamento) return null;

  const marca = estado?.marca.texto;
  const marcaNaTela = marca && (
    <span className={estado?.marca.aquecido ? "text-xs text-green-400" : "text-xs text-gray-400"}>{marca}</span>
  );

  if (estado?.andamento) {
    return (
      <>
        <button disabled className="btn-secondary opacity-60 cursor-not-allowed flex items-center gap-1.5">
          <Loader2 className="h-3.5 w-3.5 animate-spin" />
          <span>{rotuloDoAquecimento(estado.andamento)}</span>
        </button>
        {estado.andamento.fase === "pausado" && (
          <button
            onClick={() => aquecimentoApi.assumir(profileId).catch(() => {})}
            className="btn-secondary flex items-center gap-1.5"
            title="Passa a usar esta janela como um perfil aberto comum. O aquecimento não conta."
          >
            <Hand className="h-3.5 w-3.5" />
            <span>Assumir esta janela</span>
          </button>
        )}
        <button onClick={() => aquecimentoApi.parar(profileId).catch(() => {})} className="btn-danger flex items-center gap-1.5">
          <Square className="h-3.5 w-3.5" />
          <span>Parar agora</span>
        </button>
      </>
    );
  }

  return (
    <>
      {marcaNaTela}
      <CronogramaDoPerfil
        profileId={profileId}
        valor={estado?.cronograma ?? null}
        onMudou={(cronograma) => setEstado((atual) => (atual ? { ...atual, cronograma } : atual))}
        onErro={onErro}
      />
      <button
        onClick={aquecer}
        disabled={pedindo}
        className="btn-secondary flex items-center gap-1.5"
        title="Visita alguns sites do país do perfil, como uma pessoa, para o perfil ganhar histórico"
      >
        {pedindo ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Flame className="h-3.5 w-3.5" />}
        <span>{pedindo ? "Preparando…" : estado?.ultimo?.janela_fechada ? "Aquecer de novo" : "Aquecer"}</span>
      </button>
    </>
  );
}
