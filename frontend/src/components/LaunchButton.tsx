import { Play, Square, Loader2 } from "lucide-react";
import { useEffect, useState } from "react";
import { aberturaApi, rotuloDaAbertura, type AndamentoDaAbertura } from "../lib/aberturaApi";

interface LaunchButtonProps {
  profileId: string;
  status: "running" | "stopped";
  onLaunch: () => Promise<void>;
  onStop: () => Promise<void>;
}

const INTERVALO_DA_ABERTURA_MS = 500;

export function LaunchButton({ profileId, status, onLaunch, onStop }: LaunchButtonProps) {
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
      if (status === "running") {
        await onStop();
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

  if (loading) {
    const rotulo = rotuloDaAbertura(abertura);
    const label = status === "running" ? "Stopping..." : (rotulo ?? "Launching...");
    const podeCancelar = abertura?.etapa === "trava" || abertura?.etapa === "baixando";
    return (
      <>
        <button disabled className="btn-secondary opacity-60 cursor-not-allowed flex items-center gap-1.5">
          <Loader2 className="h-3.5 w-3.5 animate-spin" />
          <span>{label}</span>
        </button>
        {podeCancelar && (
          <button onClick={() => aberturaApi.cancelar(profileId).catch(() => {})} className="btn-secondary">
            Cancelar
          </button>
        )}
      </>
    );
  }

  if (status === "running") {
    return (
      <button onClick={handleClick} className="btn-danger flex items-center gap-1.5">
        <Square className="h-3.5 w-3.5" />
        <span>Stop</span>
      </button>
    );
  }

  return (
    <button onClick={handleClick} className="btn-primary flex items-center gap-1.5">
      <Play className="h-3.5 w-3.5" />
      <span>Launch</span>
    </button>
  );
}
