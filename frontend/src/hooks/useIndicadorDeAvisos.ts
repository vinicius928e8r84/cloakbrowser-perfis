import { useCallback, useEffect, useRef, useState } from "react";
import { crmApi } from "../lib/crmApi";

export function useIndicadorDeAvisos(pessoa?: string) {
  const [total, definir] = useState(0);
  const numero = useRef(0);
  const receber = useCallback((quantidade: number) => {
    numero.current++;
    definir(quantidade);
  }, []);
  useEffect(() => {
    definir(0);
    if (!pessoa) return;
    async function conferir() {
      if (document.hidden) return;
      const atual = ++numero.current;
      try {
        const resposta = await crmApi.notificacoes();
        if (atual === numero.current) definir(resposta.itens.length);
      } catch { return; }
    }
    void conferir();
    const timer = window.setInterval(conferir, 15000);
    window.addEventListener("focus", conferir);
    document.addEventListener("visibilitychange", conferir);
    return () => {
      numero.current++;
      clearInterval(timer);
      window.removeEventListener("focus", conferir);
      document.removeEventListener("visibilitychange", conferir);
    };
  }, [pessoa]);
  return { total, receber };
}
