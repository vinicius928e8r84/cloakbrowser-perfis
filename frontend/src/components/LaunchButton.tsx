import { Play, Loader2 } from "lucide-react";
import { useEffect, useState } from "react";
import { aberturaApi, rotuloDaAbertura, type AndamentoDaAbertura } from "../lib/aberturaApi";

interface LaunchButtonProps {
  profileId: string;
  status: "running" | "stopped";
  emAutomacao?: boolean;
  onObserve?: () => Promise<void>;
  onLaunch: () => Promise<void>;
}

const INTERVALO_DA_ABERTURA_MS = 500;

export function LaunchButton({ profileId, status, emAutomacao, onObserve, onLaunch }: LaunchButtonProps) {
  const [loading, setLoading] = useState(false);
  const [abertura, setAbertura] = useState<AndamentoDaAbertura | null>(null);

  useEffect(() => {
    if (!loading || status === "running") return;
    let vivo = true;
    const olhar = () => {
      aberturaApi.ler(profileId).then((a) => vivo && setAbertura(a)).catch(() => {});
    };
    const timer = setInterval(olhar, INTERVALO_DA_ABERTURA_MS);
    return () => {
      vivo = false;
      clearInterval(timer);
    };
  }, [loading, status, profileId]);

  const handleClick = async () => {
    setLoading(true);
    try {
      if (status === "running" && emAutomacao) {
        await onObserve?.();
      } else {
        await onLaunch();
      }
    } catch (err) {
      // Launch/license errors are surfaced by the top LaunchErrorBanner (set in
      // App.handleLaunch); nothing to render here.
      console.error("Action failed:", err);
    } finally {
      setLoading(false);
      setAbertura(null);
    }
  };

  const aberto = status === "running";
  const podeCancelar = loading && (abertura?.etapa === "trava" || abertura?.etapa === "baixando");
  return <>
    <button disabled={loading || (aberto && !emAutomacao)} onClick={handleClick}
      className="btn-secondary flex items-center gap-1.5 disabled:opacity-50">
      {loading && !aberto ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Play size={15} />}
      {loading && !aberto ? rotuloDaAbertura(abertura) ?? "Abrindo…" : "Abrir Perfil"}
    </button>
    {podeCancelar && <button onClick={() => aberturaApi.cancelar(profileId).catch(() => {})} className="btn-secondary">Cancelar</button>}
  </>;
}
