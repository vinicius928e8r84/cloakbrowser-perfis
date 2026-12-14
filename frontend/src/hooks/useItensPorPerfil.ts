import { useEffect, useState } from "react";
import type { Profile } from "../lib/api";

export function useItensPorPerfil<T>(perfis: Profile[], consultar: (id: string) => Promise<T>) {
  const ids = JSON.stringify(perfis.map(p => p.id));
  const [itens, setItens] = useState<Map<string, T>>(new Map());
  const [falhas, setFalhas] = useState<string[]>([]);
  const [carregando, setCarregando] = useState(true);
  const [revisao, setRevisao] = useState(0);
  useEffect(() => {
    let ativo = true;
    const fila: string[] = JSON.parse(ids);
    let indice = 0;
    const resultado = new Map<string, T>();
    const erros: string[] = [];
    setCarregando(true);
    setFalhas([]);
    async function carregar() {
      while (ativo && indice < fila.length) {
        const id = fila[indice++];
        if (!id) continue;
        try { resultado.set(id, await consultar(id)); }
        catch { erros.push(id); }
      }
    }
    void Promise.all(Array.from({ length: Math.min(4, fila.length) }, carregar)).then(() => {
      if (!ativo) return;
      setItens(resultado);
      setFalhas(erros);
      setCarregando(false);
    });
    return () => { ativo = false; };
  }, [ids, revisao, consultar]);

  return { itens, falhas, carregando, recarregar: () => setRevisao(n => n + 1) };
}
