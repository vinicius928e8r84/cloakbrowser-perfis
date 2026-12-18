import { useEffect, useRef, useState } from "react";
import { request } from "../lib/api";
import type { EstadoProcessos } from "../lib/processosDoPerfil";

export function useProcessosDoPerfil(perfil?: string) {
  const [dados, setDados] = useState<EstadoProcessos>({});
  const [erro, setErro] = useState("");
  const [salvando, setSalvando] = useState(false);
  const versao = useRef(0);
  useEffect(() => {
    setDados({});
    setErro("");
    if (!perfil) return;
    let ativo = true;
    async function consultar() {
      const inicio = versao.current;
      try {
        const atual = await request<EstadoProcessos>(`/api/profiles/${perfil}/processos`);
        if (ativo && inicio === versao.current) { setDados(atual); setErro(""); }
      } catch {
        if (ativo) setErro("Não consegui atualizar o progresso. Tentando novamente…");
      }
    }
    void consultar();
    const timer = window.setInterval(() => void consultar(), 3000);
    return () => { ativo = false; window.clearInterval(timer); };
  }, [perfil]);

  async function marcar(etapa: string, concluida: boolean) {
    if (!perfil || salvando) return false;
    versao.current++;
    setSalvando(true);
    try {
      const atual = await request<EstadoProcessos>(`/api/profiles/${perfil}/processos`, {
        method: "PATCH", body: JSON.stringify({ etapa, estado: concluida ? "concluido" : "pendente", origem: "manual" }),
      });
      setDados(atual);
      setErro("");
      return true;
    } catch { setErro("Não consegui salvar a etapa. Tente novamente."); return false; }
    finally { versao.current++; setSalvando(false); }
  }
  return { dados, erro, salvando, marcar };
}
