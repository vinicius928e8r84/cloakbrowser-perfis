import { useEffect, useState } from "react";

export function useAvisoDeCopia<T>(inicial: T) {
  const [aviso, mudarAviso] = useState({ valor: inicial, copiado: false });

  useEffect(() => {
    if (!aviso.copiado) return;
    const timer = window.setTimeout(() => mudarAviso({ valor: inicial, copiado: false }), 3000);
    return () => window.clearTimeout(timer);
  }, [aviso, inicial]);

  function definirAviso(valor: T, copiado = false) {
    mudarAviso({ valor, copiado });
  }

  return [aviso.valor, definirAviso] as const;
}
