import { ModalDoPainel } from "./ModalDoPainel";
import { useState } from "react";
import { tema } from "../lib/temaClocap";
import { Loader2 } from "lucide-react";
import { useMoverPasta } from "./useMoverPasta";

export function PastaDeDados({ fechar }: { fechar?: () => void }) {
  const { folder, busy, error, moved, move } = useMoverPasta();
  const [other, setOther] = useState("");

  if (!folder) return fechar ? <ModalDoPainel title="Pasta de dados" onClose={fechar}>
    <p className="corpo-modal" role="status">{error || "Carregando pasta…"}</p>
  </ModalDoPainel> : null;

  const acao = (
    <button
      onClick={() => move(other.trim() || undefined)}
      disabled={busy || folder.pinned_by_env}
      className={tema.botaoPrimario}
    >
      {busy && <Loader2 className="h-3.5 w-3.5 animate-spin" />}
      <span>{other.trim() ? "Mover para esta pasta" : "Mover a pasta de dados"}</span>
    </button>
  );

  const conteudo = (
    <div className="space-y-3">
      {fechar && <p className="text-sm">Pasta atual<small className="block break-all">{folder.path}</small></p>}
      {folder.blocked && <p className="text-xs text-red-400">{folder.message}</p>}
      {folder.next_path && !moved && (
        <p className="text-xs text-gray-400">
          Já escolhida para a próxima vez:{" "}
          <span className="select-all break-all font-mono">{folder.next_path}</span>. Feche
          e abra o Manager de novo para usar.
        </p>
      )}
      {moved ? (
        <p role="status" className="text-xs text-green-300">
          {moved.message}
        </p>
      ) : (
        <>
          <label className="label" htmlFor="outra-pasta">
            Escolher outra pasta
          </label>
          <div className="flex flex-wrap items-center gap-2">
            <input
              id="outra-pasta"
              className="input font-mono text-xs"
              autoComplete="off"
              spellCheck={false}
              value={other}
              onChange={(e) => setOther(e.target.value)}
              placeholder={folder.standard_path}
            />
            {!fechar && acao}
          </div>
          <p className="text-xs text-gray-500">
            Escreva o caminho completo de uma pasta nova ou vazia, fora de nuvem e de rede. Em
            branco, vai para a pasta padrão. Copia tudo, confere e deixa a pasta atual
            intacta. Feche todos os perfis antes.
          </p>
          {folder.pinned_by_env && (
            <p className="text-xs text-gray-400">
              A pasta está fixada por uma variável de ambiente; tire a variável para mudar por
              aqui.
            </p>
          )}
        </>
      )}
      {error && <p className="text-xs text-red-400">{error}</p>}
    </div>
  );
  if (!fechar) return conteudo;
  return <ModalDoPainel title={busy ? "Movendo pasta" : "Pasta de dados"} onClose={() => { if (!busy) fechar(); }}>
    <div className="corpo-modal">
      {busy ? <div role="status" className="space-y-4">
        <p>Copiando e conferindo arquivos…</p>
        <progress className="w-full" aria-label="Transferência dos arquivos" />
        <p>Mantenha este Mac ligado até o fim da transferência.</p>
      </div> : conteudo}
    </div>
    {!busy && !moved && <footer className="rodape-modal">
      <button type="button" className={tema.botaoSecundario} onClick={fechar}>Cancelar</button>
      {acao}
    </footer>}
  </ModalDoPainel>;
}
