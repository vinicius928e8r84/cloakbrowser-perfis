import { useEffect, useRef, useState } from "react";
import { ApiError, type Profile } from "../lib/api";
import { consultarSaude, type Pedido, type Saude } from "../lib/saudeConexao";

export function useSaudeConexao(perfil: Profile, aberto: boolean) {
  const [estado, definir] = useState<{ chave: string; dados: Saude }>();
  const [erro, avisar] = useState("");
  const [ocupado, ocupar] = useState(false);
  const chave = [perfil.id, perfil.status, perfil.last_opened_at].join("/");
  const atual = useRef<AbortController | null>(null);
  const dados = estado?.chave === chave ? estado.dados : undefined;
  const rodando = perfil.status === "running" && !perfil.archived_at;

  useEffect(() => {
    avisar("");
    ocupar(false);
    return () => atual.current?.abort();
  }, [chave]);

  useEffect(() => {
    if (!rodando || ocupado) return;
    const c = new AbortController();
    let timer: number;
    async function consultar() {
      try {
        const novo = await consultarSaude(perfil.id, undefined, c.signal);
        if (!c.signal.aborted) {
          definir({ chave, dados: novo });
          avisar(e => e === "Falha ao consultar o monitor." ? "" : e);
        }
      } catch {
        if (!c.signal.aborted) { definir(undefined); avisar("Falha ao consultar o monitor."); }
      } finally {
        if (!c.signal.aborted) timer = window.setTimeout(consultar, aberto ? 5000 : 60000);
      }
    }
    void consultar();
    return () => { c.abort(); window.clearTimeout(timer); };
  }, [perfil.id, chave, rodando, aberto, ocupado]);

  async function executar(pedido: Pedido) {
    if (!rodando || ocupado) return;
    const c = new AbortController();
    atual.current = c;
    ocupar(true);
    avisar("");
    try {
      const novo = await consultarSaude(perfil.id, pedido, c.signal);
      if (!c.signal.aborted) definir({ chave, dados: novo });
    } catch (erro) {
      if (!c.signal.aborted) avisar(erro instanceof ApiError && erro.status === 409
        ? erro.message : "Não foi possível executar o diagnóstico.");
    } finally {
      if (!c.signal.aborted) ocupar(false);
    }
  }

  return { dados, erro, ocupado, executar, rodando };
}
