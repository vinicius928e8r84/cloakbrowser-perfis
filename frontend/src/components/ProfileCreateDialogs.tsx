import { Pencil, Zap } from "lucide-react";
import type { ComponentProps } from "react";
import type { SystemStatus } from "../lib/api";
import { ModalDoPainel } from "./ModalDoPainel";
import { NovoPerfilAutomatico } from "./NovoPerfilAutomatico";
import { ProfileForm } from "./ProfileForm";

export function ProfileCreateDialogs({
  view, setView, criando, error, handleCreate, importarLote, systemStatus, profileActions, setProfileActions,
}: {
  view: string;
  setView: (view: "empty" | "create-choice" | "create" | "create-auto") => void;
  criando: () => boolean;
  error: string | null;
  handleCreate: (...args: Parameters<ComponentProps<typeof ProfileForm>["onSave"]>) => Promise<boolean>;
  importarLote: ComponentProps<typeof NovoPerfilAutomatico>["onImport"];
  systemStatus: SystemStatus | null;
  profileActions: HTMLDivElement | null;
  setProfileActions: (element: HTMLDivElement | null) => void;
}) {
  return <>
    {view === "create-choice" && (
      <ModalDoPainel title="Novo perfil" onClose={() => setView("empty")}>
        <div className="grid grid-cols-2 gap-3 p-5">
          <button type="button" onClick={() => setView("create")}
            className="flex min-h-24 flex-col items-start justify-center gap-3 rounded-xl border border-border bg-surface-2 p-4 text-left text-sm font-semibold hover:border-teal-500 focus-visible:outline-teal-300">
            <Pencil size={20} aria-hidden="true" className="text-teal-300" />
            Manual
          </button>
          <button type="button" onClick={() => setView("create-auto")}
            className="flex min-h-24 flex-col items-start justify-center gap-3 rounded-xl border border-border bg-surface-2 p-4 text-left text-sm font-semibold hover:border-teal-500 focus-visible:outline-teal-300">
            <Zap size={20} aria-hidden="true" className="text-teal-300" />
            Automático
          </button>
        </div>
      </ModalDoPainel>
    )}

    {view === "create-auto" && (
      <ModalDoPainel title="Novo perfil · Automático" onClose={() => { if (!criando()) setView("empty"); }} wide>
        {error && <p role="alert" className="px-5 pt-3 text-sm text-red-300">{error}</p>}
        <NovoPerfilAutomatico onCreate={handleCreate} onImport={importarLote} onBack={() => setView("create-choice")}
          nativePicker={systemStatus?.host_os === "macos" && ["127.0.0.1", "localhost", "[::1]"].includes(window.location.hostname)} />
      </ModalDoPainel>
    )}

    {view === "create" && (
      <ModalDoPainel title="Novo perfil" onClose={() => { if (!criando()) setView("empty"); }}
        actionRef={setProfileActions} wide>
        {error && <p role="alert" className="px-5 pt-3 text-sm text-red-300">{error}</p>}
        <ProfileForm
          profile={null}
          headerActions={profileActions}
          hostOs={systemStatus?.host_os ?? null}
          viewerMode={systemStatus?.viewer_mode ?? null}
          onSave={handleCreate}
          onCancel={() => setView("empty")}
        />
      </ModalDoPainel>
    )}

  </>;
}
