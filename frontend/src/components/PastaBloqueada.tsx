import { AlertTriangle, Loader2 } from "lucide-react";
import { useMoverPasta } from "./useMoverPasta";

export function PastaBloqueada() {
  const { folder, busy, error, moved, move } = useMoverPasta();

  if (!folder?.blocked) return null;

  return (
    <div
      role="alert"
      className="border-b border-red-500/30 bg-red-500/10 px-4 py-3 text-xs text-red-200"
    >
      <div className="flex items-start gap-2">
        <AlertTriangle className="mt-0.5 h-4 w-4 flex-shrink-0" />
        <div className="space-y-2">
          <p className="font-medium">{folder.message}</p>
          <p>
            Senhas e cookies dos perfis não devem ficar numa pasta de nuvem ou de rede. Os
            perfis aparecem na lista, mas abrir, aquecer e compartilhar ficam parados até
            você mover a pasta de dados.
          </p>
          {moved ? (
            <p role="status" className="text-green-300">
              {moved.message}
            </p>
          ) : (
            <>
              <p>
                Mover copia tudo para <span className="font-mono">{folder.standard_path}</span>,
                confere que nada faltou e passa a usar a pasta nova. A pasta antiga continua
                intacta: se ela está na nuvem, os perfis continuam lá, e você a apaga à mão
                quando quiser. Feche todos os perfis antes.
              </p>
              <button
                onClick={() => move()}
                disabled={busy || folder.pinned_by_env}
                className="btn-primary flex items-center gap-1.5 disabled:opacity-50"
              >
                {busy && <Loader2 className="h-3.5 w-3.5 animate-spin" />}
                <span>{busy ? "Copiando e conferindo…" : "Mover a pasta de dados"}</span>
              </button>
              {folder.pinned_by_env && (
                <p>
                  A pasta está fixada por uma variável de ambiente; tire a variável e abra o
                  Manager de novo.
                </p>
              )}
            </>
          )}
          {error && <p className="text-red-300">{error}</p>}
        </div>
      </div>
    </div>
  );
}
