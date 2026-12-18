import { ExternalLink, Flame, Hand, Loader2, Square } from "lucide-react";
import { useCallback, useEffect, useRef, useState } from "react";
import { aquecimentoApi, rotuloDoAquecimento, type EstadoDoAquecimento } from "../lib/aquecimentoApi";
import { CronogramaDoPerfil } from "./CronogramaDoPerfil";

interface BotaoAquecerProps {
  profileId: string;
  rodando: boolean;
  naBarra?: boolean;
  erro?: string;
  onErro: (mensagem: string | null) => void;
  onResultado: (mensagem: string) => void;
}

const INTERVALO_MS = 2000;

export function BotaoAquecer({ profileId, rodando, naBarra = false, erro, onErro, onResultado }: BotaoAquecerProps) {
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

  const pararAgente = naBarra && <button disabled={!estado?.andamento}
    onClick={() => aquecimentoApi.parar(profileId).catch(erro => onErro(erro instanceof Error ? erro.message : "Não consegui parar o agente."))}
    className="btn-danger flex items-center gap-1.5 disabled:opacity-50">
    <Square size={15} />Parar agente
  </button>;

  const aviso = erro && <p className="text-sm text-red-600" role="alert">{erro}</p>;
  if (rodando && !estado?.andamento && !naBarra) return <div className="corpo-modal">
    {aviso || "Feche o perfil antes de iniciar o aquecimento."}
  </div>;

  if (rodando && !estado?.andamento) return <>{pararAgente}{estado && <span className="text-xs">{estado.marca?.texto || "Sem aquecimento em andamento"}</span>}</>;

  const marca = estado?.marca?.texto;
  const marcaNaTela = marca && (
    <span className={estado?.marca.aquecido ? "text-xs text-green-400" : "text-xs text-gray-400"}>{marca}</span>
  );

  if (estado?.andamento) {
    return (
      <>
        {pararAgente}
        {!naBarra && <div className="corpo-modal">{aviso || rotuloDoAquecimento(estado.andamento)}</div>}
        {naBarra && <button disabled className="btn-secondary opacity-60 cursor-not-allowed flex items-center gap-1.5">
          <Loader2 className="h-3.5 w-3.5 animate-spin" />
          <span>{rotuloDoAquecimento(estado.andamento)}</span>
        </button>}
        <div className={naBarra ? "contents" : "rodape-modal"}>
          {!naBarra && estado.andamento.pode_mostrar_janela && (
            <button className="btn-secondary flex items-center gap-1.5" onClick={() =>
              aquecimentoApi.mostrar(profileId).catch(erro => onErro(erro instanceof Error ? erro.message : "Não consegui abrir a janela."))
            }>
              <ExternalLink className="h-3.5 w-3.5" />
              Abrir perfil
            </button>
          )}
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
          {!naBarra && <button onClick={() => aquecimentoApi.parar(profileId).catch(() => {})} className="btn-danger flex items-center gap-1.5">
            <Square className="h-3.5 w-3.5" />
            <span>Parar agora</span>
          </button>}
        </div>
      </>
    );
  }

  return (
    <>
      {pararAgente}
      <div className={naBarra ? "contents" : "corpo-modal campos-modal"}>
        {marcaNaTela}
        {!naBarra && estado?.ultimo?.contou === false && <p role="status">{estado.ultimo.mensagem}</p>}
        <CronogramaDoPerfil
          profileId={profileId}
          valor={estado?.cronograma ?? null}
          onMudou={(cronograma) => setEstado((atual) => (atual ? { ...atual, cronograma } : atual))}
          onErro={onErro}
        />
        {aviso}
      </div>
      <div className={naBarra ? "contents" : "rodape-modal"}>
        <button
          onClick={aquecer}
          disabled={pedindo}
          className={naBarra ? "btn-secondary" : "btn-primary"}
          title="Visita alguns sites do país do perfil, como uma pessoa, para o perfil ganhar histórico"
        >
          {pedindo ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Flame className="h-3.5 w-3.5" />}
          <span>{pedindo ? "Preparando…" : estado?.ultimo?.janela_fechada ? "Aquecer de novo" : "Aquecer"}</span>
        </button>
      </div>
    </>
  );
}
