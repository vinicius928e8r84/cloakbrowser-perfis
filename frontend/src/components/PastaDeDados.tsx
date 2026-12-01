import { useState } from "react";
import { Loader2 } from "lucide-react";
import { useMoverPasta } from "./useMoverPasta";

export function PastaDeDados() {
  const { folder, busy, error, moved, move } = useMoverPasta();
  const [other, setOther] = useState("");

  if (!folder) return null;

  return (
    <div className="space-y-2">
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
          <div className="flex items-center gap-2">
            <input
              id="outra-pasta"
              className="input font-mono text-xs"
              autoComplete="off"
              spellCheck={false}
              value={other}
              onChange={(e) => setOther(e.target.value)}
              placeholder={folder.standard_path}
            />
            <button
              onClick={() => move(other.trim() || undefined)}
              disabled={busy || folder.pinned_by_env}
              className="btn-secondary flex shrink-0 items-center gap-1.5 disabled:opacity-50"
            >
              {busy && <Loader2 className="h-3.5 w-3.5 animate-spin" />}
              <span>{other.trim() ? "Mover para esta pasta" : "Mover a pasta de dados"}</span>
            </button>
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
}
