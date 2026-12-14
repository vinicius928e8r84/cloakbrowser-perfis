import { ChevronRight, Pencil, Zap } from "lucide-react";
import type { ComponentProps } from "react";
import type { ProfileCreateData, SystemStatus } from "../lib/api";
import { ModalDoPainel } from "./ModalDoPainel";
import { NovoPerfilAutomatico } from "./NovoPerfilAutomatico";

export function ProfileCreateDialogs({
  view, setView, criando, error, handleCreate, importarLote, systemStatus, somenteManual = false,
}: {
  view: string;
  setView: (view: "empty" | "create-choice" | "create" | "create-auto") => void;
  criando: () => boolean;
  error: string | null;
  handleCreate: (dados: ProfileCreateData, finish?: (id: string) => Promise<boolean>, abrirLoja?: boolean) => Promise<boolean>;
  importarLote: ComponentProps<typeof NovoPerfilAutomatico>["onImport"];
  systemStatus: SystemStatus | null;
  somenteManual?: boolean;
}) {
  return <>
    {view === "create-choice" && (
      <ModalDoPainel title="Novo perfil" onClose={() => setView("empty")}>
        <div className="corpo-modal grid gap-3 opcoes-perfil">
          <button type="button" className="linha-painel" aria-label="Manual" onClick={() => setView("create")}>
            <span className="icone-tile"><Pencil size={19} /></span>
            <span>Criar manualmente<small>Defina os dados e as preferências do perfil.</small></span>
            <ChevronRight size={16} />
          </button>
          {!somenteManual && <button type="button" className="linha-painel" aria-label="Automático" onClick={() => setView("create-auto")}>
            <span className="icone-tile" data-cor="1"><Zap size={19} /></span>
            <span>Criar automaticamente<small>Importe uma pasta ou arquivos de perfis.</small></span>
            <ChevronRight size={16} />
          </button>}
        </div>
      </ModalDoPainel>
    )}

    {!somenteManual && view === "create-auto" && (
      <ModalDoPainel title="Novo perfil · Automático" onClose={() => { if (!criando()) setView("empty"); }} wide>
        {error && <p role="alert" className="px-5 pt-3 text-sm text-red-300">{error}</p>}
        <NovoPerfilAutomatico onCreate={(dados, concluir, abrirLoja) => handleCreate({ ...dados, modo_criacao: "automatico" }, concluir, abrirLoja)}
          onImport={importarLote} onBack={() => setView("create-choice")}
          nativePicker={systemStatus?.host_os === "macos" && ["127.0.0.1", "localhost", "[::1]"].includes(window.location.hostname)} />
      </ModalDoPainel>
    )}

  </>;
}
