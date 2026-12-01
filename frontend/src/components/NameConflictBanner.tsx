import { AlertTriangle, X } from "lucide-react";
import type { NameConflict } from "../hooks/useProfiles";

export function NameConflictBanner({
  conflict,
  onUnarchive,
  onDismiss,
}: {
  conflict: NameConflict;
  onUnarchive: (id: string) => void;
  onDismiss: () => void;
}) {
  return (
    <div
      role="alert"
      className="flex items-center justify-center gap-2 px-4 py-1.5 text-xs bg-red-500/10 border-b border-red-500/30 text-red-300"
    >
      <AlertTriangle className="h-3.5 w-3.5 flex-shrink-0" />
      <span>{conflict.message}</span>
      {conflict.archived && (
        <button
          onClick={() => onUnarchive(conflict.archived!.id)}
          className="font-medium underline underline-offset-2 hover:text-red-200"
        >
          Desarquivar {conflict.archived.name}
        </button>
      )}
      <button
        onClick={onDismiss}
        className="ml-1 p-0.5 text-red-400/70 hover:text-red-200"
        title="Fechar"
        aria-label="Fechar aviso de nome repetido"
      >
        <X className="h-3.5 w-3.5" />
      </button>
    </div>
  );
}
