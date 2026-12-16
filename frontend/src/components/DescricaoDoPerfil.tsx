import { useState, type FormEvent } from "react";
import type { Profile } from "../lib/api";
import { ModalDoPainel } from "./ModalDoPainel";

export function DescricaoDoPerfil({ profile, onSave, onClose }: {
  profile: Profile;
  onSave: (notes: string | null) => Promise<boolean>;
  onClose: () => void;
}) {
  const [draft, setDraft] = useState(profile.notes ?? "");
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const readOnly = Boolean(profile.archived_at || profile.trava);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (readOnly || saving) return;
    setSaving(true);
    setError("");
    try {
      if (await onSave(draft.trim() ? draft : null)) onClose();
      else setError("Não foi possível salvar a descrição.");
    } catch {
      setError("Não foi possível salvar a descrição.");
    } finally {
      setSaving(false);
    }
  }

  return (
    <ModalDoPainel title="Descrição do perfil" tamanho="compacto" onClose={() => { if (!saving) onClose(); }}>
      <form onSubmit={submit}>
        <div className="corpo-modal campos-modal">
          <strong>{profile.name}</strong>
          <label>
            <span className="sr-only">Descrição</span>
            <textarea autoFocus rows={4} value={draft} readOnly={readOnly || saving}
              onChange={(event) => setDraft(event.target.value)} placeholder="Escreva uma descrição para este perfil"
              className="input min-h-[114px] resize-y leading-relaxed" />
          </label>
          {error && <p role="alert" className="text-sm text-red-300">{error}</p>}
        </div>
        {!readOnly && <footer className="rodape-modal">
          <button type="button" className="btn-secondary" disabled={saving} onClick={onClose}>Cancelar</button>
          <button type="submit" className="btn-primary" disabled={saving}>{saving ? "Salvando…" : "Salvar"}</button>
        </footer>}
      </form>
    </ModalDoPainel>
  );
}
