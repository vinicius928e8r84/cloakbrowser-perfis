import { useCallback, useEffect, useState } from "react";
import { atualizacaoApi, type EstadoDaAtualizacao } from "../lib/atualizacaoApi";

export function useAtualizacao(intervaloMs: number) {
  const [estado, setEstado] = useState<EstadoDaAtualizacao | null>(null);

  const recarregar = useCallback(
    () => atualizacaoApi.estado().then(setEstado).catch(() => setEstado(null)),
    [],
  );

  useEffect(() => {
    recarregar();
    const timer = setInterval(recarregar, intervaloMs);
    return () => clearInterval(timer);
  }, [recarregar, intervaloMs]);

  return { estado, setEstado, recarregar };
}
