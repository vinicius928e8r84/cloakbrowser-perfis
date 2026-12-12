import { Check } from "lucide-react";
import type { FormEvent } from "react";
import type { Profile } from "../lib/api";
import { estiloDaEtiqueta, Etiqueta } from "./LinhaDaHome";
import { ModalDoPainel } from "./ModalDoPainel";

const tagColors = [
  ["Azul", "#38a9e2"],
  ["Roxo", "#9b79f0"],
  ["Laranja", "#d96a30"],
  ["Verde", "#79b875"],
  ["Amarelo", "#efbd28"],
  ["Turquesa", "#36b9a7"],
  ["Lima", "#c0dd54"],
  ["Rosa", "#ce388c"],
  ["Cinza", "#94a3b8"],
] as const;
export function ProfileTagDialog({
  tagProfile, tags, name, color, busy, message, setName, setColor, setBusy, setMessage, createTag, toggleTag, onClose,
}: {
  tagProfile?: Profile;
  tags: Profile["tags"];
  name: string;
  color: string;
  busy: boolean;
  message: string;
  setName: (name: string) => void;
  setColor: (color: string) => void;
  setBusy: (busy: boolean) => void;
  setMessage: (message: string) => void;
  createTag: (event: FormEvent<HTMLFormElement>) => Promise<void>;
  toggleTag: (label: Profile["tags"][number]) => Promise<boolean>;
  onClose: () => void;
}) {
  return (
      <ModalDoPainel title={tagProfile ? `Tags de ${tagProfile.name}` : "Adicionar tag"} wide onClose={() => { if (!busy) onClose(); }}>
        <form className="space-y-5 p-5" onSubmit={createTag}>
          <div className="flex flex-wrap items-end gap-4 rounded-xl border border-slate-700 bg-slate-900/65 p-4">
            <label className="grid min-w-44 flex-1 gap-1.5 text-sm text-slate-200">
              Nome da tag
              <span className="flex items-center gap-2">
                <span aria-hidden="true" className="size-3 shrink-0 rounded-sm" style={{ backgroundColor: color }} />
                <input className="input" value={name} maxLength={60} required onChange={(event) => setName(event.target.value)} />
              </span>
            </label>
            <fieldset>
              <legend className="mb-1.5 text-sm text-slate-200">Cor</legend>
              <div className="flex flex-wrap gap-2.5">
                {tagColors.map(([label, value]) => (
                  <button key={value} type="button" aria-label={label} aria-pressed={color === value} title={label}
                    onClick={() => setColor(value)} style={{ backgroundColor: value }}
                    className="grid size-7 place-items-center rounded-md text-slate-950 ring-offset-2 ring-offset-slate-900 hover:brightness-110 focus-visible:outline-2 focus-visible:outline-offset-2 aria-pressed:ring-2 aria-pressed:ring-teal-200">
                    {color === value && <Check size={16} aria-hidden="true" />}
                  </button>
                ))}
              </div>
            </fieldset>
          </div>
          <fieldset>
            <legend className="mb-2 text-sm font-medium text-slate-300">Tags existentes</legend>
            {tags.length ? (
              <div className="flex flex-wrap items-center gap-2">
                {tags.map((label) => tagProfile ? (
                  <button key={label.tag} type="button" disabled={busy} style={estiloDaEtiqueta(label.color)}
                    aria-pressed={tagProfile.tags.some(({ tag }) => tag === label.tag)}
                    className="inline-flex items-center rounded-full border px-2.5 py-1 hover:brightness-125 aria-pressed:ring-1 aria-pressed:ring-teal-300"
                    onClick={async () => {
                      setBusy(true);
                      try {
                        if (!(await toggleTag(label))) setMessage("Não foi possível alterar as tags do perfil.");
                      } finally { setBusy(false); }
                    }}>
                    <Etiqueta {...label} insideChip />
                  </button>
                ) : <Etiqueta key={label.tag} {...label} />)}
              </div>
            ) : <p className="text-sm text-slate-400">Nenhuma tag neste grupo.</p>}
          </fieldset>
          {message && <p role="alert" className="text-sm text-amber-200">{message}</p>}
          <div className="flex justify-end gap-2 border-t border-slate-700 pt-4">
            <button type="button" className="btn-secondary" disabled={busy} onClick={onClose}>Cancelar</button>
            <button type="submit" className="btn-primary" disabled={busy}>Criar tag</button>
          </div>
        </form>
      </ModalDoPainel>
  );
}
