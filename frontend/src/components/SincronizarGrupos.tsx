import { useEffect, useState } from "react";
import type { Profile } from "../lib/api";
import { atualizarGrupos, gruposAnteriores, importarGrupos, limparGrupos } from "../lib/localGroups";
import { tema } from "../lib/temaClocap";

export function SincronizarGrupos({ perfis, admin }: { perfis: Profile[]; admin: boolean }) {
  const [anteriores, definir] = useState(gruposAnteriores);
  const [erro, avisar] = useState("");
  const [pronto, preparar] = useState<boolean>();
  const [importando, iniciar] = useState(false);
  useEffect(() => {
    let ativo = true;
    async function atualizar() {
      if (document.hidden) return;
      try {
        await atualizarGrupos();
        if (ativo) preparar(true);
      } catch {
        if (ativo) preparar(false);
      }
    }
    void atualizar();
    const timer = window.setInterval(atualizar, 15000);
    window.addEventListener("focus", atualizar);
    document.addEventListener("visibilitychange", atualizar);
    return () => {
      ativo = false;
      clearInterval(timer);
      window.removeEventListener("focus", atualizar);
      document.removeEventListener("visibilitychange", atualizar);
      limparGrupos();
    };
  }, []);

  async function importar() {
    if (!anteriores || importando) return;
    iniciar(true);
    try {
      await importarGrupos(anteriores, perfis);
      definir(undefined);
    } catch (e) {
      avisar(e instanceof Error ? e.message : "Não foi possível importar os grupos.");
    } finally { iniciar(false); }
  }
  if (pronto === false) return <p role="status" className="info-painel mx-6 my-2">Não consegui atualizar os grupos. Vou tentar novamente.</p>;
  if (!anteriores || !admin || !pronto) return null;
  return <div className="info-painel mx-6 my-2 flex items-center gap-3">
    <span>Há grupos antigos neste navegador. A importação inclui os membros e pode dar acesso às tarefas das equipes.</span>
    <button className={tema.botaoSecundario} onClick={importar} disabled={importando}>Importar grupos</button>
    <button className={tema.botaoSecundario} onClick={() => definir(undefined)}>Depois</button>
    {erro && <p role="alert">{erro}</p>}
  </div>;
}
