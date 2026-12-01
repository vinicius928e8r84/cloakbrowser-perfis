import { ArchiveRestore, Archive } from "lucide-react";
import type { Profile } from "../lib/api";

function field(label: string, value: string | null) {
  return (
    <div key={label}>
      <dt className="text-xs text-gray-500">{label}</dt>
      <dd className="text-sm text-gray-200 break-words">{value || "—"}</dd>
    </div>
  );
}

export function UnarchiveButton({ onUnarchive }: { onUnarchive: () => void }) {
  return (
    <button onClick={onUnarchive} className="btn-primary flex items-center gap-1.5">
      <ArchiveRestore className="h-3.5 w-3.5" />
      <span>Desarquivar</span>
    </button>
  );
}

export function ArchivedProfileDetail({ profile }: { profile: Profile }) {
  const when = new Date(profile.archived_at ?? "").toLocaleDateString("pt-BR");
  return (
    <div className="max-w-xl p-6 space-y-4">
      <div className="flex items-center gap-2 text-sm text-gray-400">
        <Archive className="h-4 w-4" />
        <span>Perfil arquivado em {when}. Só leitura: para abrir ou mudar, desarquive.</span>
      </div>
      <dl className="space-y-3">
        {field("Nome", profile.name)}
        {field("Proxy", profile.proxy)}
        {field("Idioma", profile.locale)}
        {field("Fuso horário", profile.timezone)}
        {field("Etiquetas", profile.tags.map((t) => t.tag).join(", "))}
        {field("Notas", profile.notes)}
      </dl>
    </div>
  );
}
