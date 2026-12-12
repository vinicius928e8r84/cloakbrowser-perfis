import { useEffect, useRef, useState } from "react";
import { api, ApiError, type ProxyTestResult } from "../lib/api";

export function useGeoDoProxy(aplicar: (geo: ProxyTestResult, apenasVazios: boolean) => void) {
  const [testingProxy, setTestingProxy] = useState(false);
  const [proxyTest, setProxyTest] = useState<ProxyTestResult | null>(null);
  const pendente = useRef<{ timer?: ReturnType<typeof setTimeout>; controller?: AbortController }>({});

  function cancelar() {
    clearTimeout(pendente.current.timer);
    pendente.current.controller?.abort();
    pendente.current = {};
  }

  useEffect(() => cancelar, []);

  function limparConsulta() {
    cancelar();
    setTestingProxy(false);
    setProxyTest(null);
  }

  function consultarProxy(valor: string, { atraso = 0, apenasVazios = false } = {}) {
    limparConsulta();
    const proxy = valor.trim();
    if (!proxy) return;
    const controller = new AbortController();
    pendente.current.controller = controller;
    setTestingProxy(true);
    const consultar = async () => {
      try {
        const dados = await api.testProxy(proxy, controller.signal);
        if (controller.signal.aborted) return;
        const pais = dados.country;
        const idioma = !dados.locale && pais && /^[A-Z]{2}$/.test(pais)
          ? new Intl.Locale(`und-${pais}`).maximize().language
          : undefined;
        const localizado = idioma ? { ...dados, locale: `${idioma}-${pais}` } : dados;
        setProxyTest(localizado);
        if (localizado.ok) aplicar(localizado, apenasVazios);
      } catch (erro) {
        if (controller.signal.aborted) return;
        setProxyTest({
          ok: false,
          error: erro instanceof ApiError && erro.status === 400
            ? "Confira o formato do proxy."
            : "Não consegui detectar a localização pelo proxy.",
        });
      } finally {
        if (!controller.signal.aborted) setTestingProxy(false);
      }
    };
    if (atraso) pendente.current.timer = setTimeout(() => void consultar(), atraso);
    else void consultar();
  }

  return { testingProxy, proxyTest, consultarProxy, limparConsulta };
}
