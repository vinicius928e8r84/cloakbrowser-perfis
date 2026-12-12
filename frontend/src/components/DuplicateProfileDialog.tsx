import { useState } from "react";
import type { Profile } from "../lib/api";
import { ModalDoPainel } from "./ModalDoPainel";

export function DuplicateProfileDialog({ duplicateProfile, onDuplicate, onCopied, onClose }: {
  duplicateProfile: Profile;
  onDuplicate: (id: string, includeBrowserState: boolean) => Promise<Profile | undefined>;
  onCopied: (copy: Profile) => void;
  onClose: () => void;
}) {
  const [copyBrowserState, setCopyBrowserState] = useState(false);
  const [duplicating, setDuplicating] = useState(false);
  return (
      <ModalDoPainel title={`Duplicar perfil · ${duplicateProfile.name}`} onClose={() => { if (!duplicating) onClose(); }}>
        <form className="space-y-4 p-5" onSubmit={async (event) => {
          event.preventDefault();
          if (duplicating || duplicateProfile.trava) return;
          setDuplicating(true);
          try {
            const copy = await onDuplicate(duplicateProfile.id, copyBrowserState && duplicateProfile.status === "stopped");
            if (copy) {
              onCopied(copy);
              onClose();
            }
          } finally { setDuplicating(false); }
        }}>
          <label className="flex items-center gap-2 text-sm">
            <input type="checkbox" checked={copyBrowserState && duplicateProfile.status === "stopped"} disabled={duplicating || duplicateProfile.status !== "stopped"}
              onChange={(event) => setCopyBrowserState(event.target.checked)} />
            Incluir cookies, histórico e sessões do navegador
          </label>
          {duplicateProfile.status === "running" && <p className="text-xs text-slate-400">Feche o navegador para incluir os dados da sessão.</p>}
          <div className="flex justify-end gap-2">
            <button className="btn-secondary" type="button" disabled={duplicating} onClick={() => onClose()}>Cancelar</button>
            <button className="btn-primary" type="submit" disabled={duplicating || Boolean(duplicateProfile.trava)}>Duplicar</button>
          </div>
        </form>
      </ModalDoPainel>
  );
}
