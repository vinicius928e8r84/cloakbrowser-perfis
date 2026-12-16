import { ModalDoPainel } from "./ModalDoPainel";
import { useState } from "react";
import { AlertTriangle, Loader2 } from "lucide-react";
import { useMoverPasta } from "./useMoverPasta";

export function PastaBloqueada() {
  const { folder, busy, error, moved, move } = useMoverPasta();

  const [aberto, abrir] = useState(true);
  if (!folder?.blocked) return null;

  if (!aberto) return <button className="w-full bg-red-50 p-3 text-sm text-red-700" onClick={() => abrir(true)}>
    {moved ? moved.message : "Pasta de dados bloqueada · Ver detalhes"}
  </button>;
  return (
    <ModalDoPainel title="Pasta de dados bloqueada" onClose={() => { if (!busy) abrir(false); }}>
    <div
      role="alert"
      className="corpo-modal leading-relaxed text-sm"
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
    {!moved && <footer className="rodape-modal">
      <button type="button" className="btn-secondary" disabled={busy} onClick={() => abrir(false)}>Cancelar</button>
      <button
        onClick={() => move()}
        disabled={busy || folder.pinned_by_env}
        className="btn-primary flex items-center gap-1.5 disabled:opacity-50"
      >
        {busy && <Loader2 className="h-3.5 w-3.5 animate-spin" />}
        <span>{busy ? "Copiando e conferindo…" : "Mover a pasta de dados"}</span>
      </button>
    </footer>}
    </ModalDoPainel>
  );
}
