import { createContext, useContext, useEffect, useState, type ReactNode } from "react";
import { request } from "./api";

export type Plano = "essencial" | "plus" | "pro";
type Faturamento = {
  plano: Plano;
  conta: boolean;
  admin?: boolean;
  grupos_de_convite?: string[];
  limites?: { perfis: number | null; pessoas: number | null; conexoes: number | null; operacoes: number | null };
  carregado?: boolean;
};

const acessoLocal: Faturamento = { plano: "pro", conta: false };
const ContextoDoPlano = createContext(acessoLocal);

export function PlanoDaConta({ children }: { children: ReactNode }) {
  const [faturamento, setFaturamento] = useState(acessoLocal);
  useEffect(() => {
    const controller = new AbortController();
    request<Faturamento>("/api/faturamento", { signal: controller.signal })
      .then(dados => {
        if (!controller.signal.aborted && ["essencial", "plus", "pro"].includes(dados.plano)) {
          setFaturamento({ ...dados, carregado: true });
        }
      })
      .catch(() => {});
    return () => controller.abort();
  }, []);
  return <ContextoDoPlano.Provider value={faturamento}>{children}</ContextoDoPlano.Provider>;
}

export function usePlano() {
  return useContext(ContextoDoPlano);
}
