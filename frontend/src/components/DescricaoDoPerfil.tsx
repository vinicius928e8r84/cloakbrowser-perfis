import { Check, FileText } from "lucide-react";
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
    <ModalDoPainel wide title={`${readOnly ? "Descrição" : "Editando descrição"} · ${profile.name}`} onClose={() => { if (!saving) onClose(); }}>
      <form className="space-y-4 bg-[#101827] p-5" onSubmit={submit}>
        <label className="grid gap-2 text-sm font-medium text-slate-300">
          <span className="flex items-center gap-2"><FileText size={16} className="text-teal-300" /> Descrição</span>
          <textarea autoFocus rows={9} value={draft} readOnly={readOnly || saving}
            onChange={(event) => setDraft(event.target.value)} placeholder="Escreva uma descrição para este perfil"
            className="input min-h-40 resize-y rounded-lg bg-slate-950/50 leading-relaxed" />
        </label>
        {error && <p role="alert" className="text-sm text-red-300">{error}</p>}
        <div className="flex justify-end gap-2 border-t border-slate-700 pt-4">
          <button type="button" className="btn-secondary" disabled={saving} onClick={onClose}>{readOnly ? "Fechar" : "Cancelar"}</button>
          {!readOnly && <button type="submit" className="btn-primary flex items-center gap-2" disabled={saving}><Check size={16} /> {saving ? "Salvando…" : "Salvar"}</button>}
        </div>
      </form>
    </ModalDoPainel>
  );
}
