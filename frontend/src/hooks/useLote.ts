import { useCallback, useEffect, useMemo, useState } from "react";
import { loteApi, type EstadoDoLote, type ItemDoLote, type OpcoesLote } from "../lib/loteApi";

const INTERVALO_MS = 2000;
const SEM_LOTE: EstadoDoLote = { existe: false, ativo: false, itens: [] };

export function useLote() {
  const [estado, setEstado] = useState<EstadoDoLote>(SEM_LOTE);
  const [dispensado, setDispensado] = useState(false);

  const olhar = useCallback(async () => {
    try {
      setEstado(await loteApi.ler());
    } catch {
      return;
    }
  }, []);

  useEffect(() => {
    olhar();
  }, [olhar]);

  useEffect(() => {
    if (!estado.ativo) return;
    const timer = setInterval(olhar, INTERVALO_MS);
    return () => clearInterval(timer);
  }, [estado.ativo, olhar]);

  const iniciar = useCallback(async (perfis: string[], opcoes?: OpcoesLote) => {
    const novo = await loteApi.iniciar(perfis, opcoes);
    setDispensado(false);
    setEstado(novo);
  }, []);

  const pararDepois = useCallback(async () => setEstado(await loteApi.pararDepois()), []);
  const pararAgora = useCallback(async () => setEstado(await loteApi.pararAgora()), []);
  const dispensar = useCallback(() => setDispensado(true), []);

  const visivel = estado.existe && !(dispensado && !estado.ativo);
  const paraALista = useMemo(() => {
    const itens: Record<string, ItemDoLote> = {};
    if (visivel) estado.itens.forEach((item) => (itens[item.perfil_id] = item));
    return { itens, ativo: estado.ativo, iniciar };
  }, [estado, visivel, iniciar]);

  const avisoAoSair = estado.ativo
    ? "\n\nHá um lote de aquecimento andando. Sair para o lote como 'Parar agora', e ele não continua depois."
    : "";

  return { estado, visivel, iniciar, pararDepois, pararAgora, dispensar, paraALista, avisoAoSair };
}
