import { abrirAbaixo } from "../lib/abrirAbaixo";
import { formatSize } from "../lib/profileFileSize";
export { formatSize } from "../lib/profileFileSize";
export { ProfileFilesSection } from "./ProfileFilesSection";
import { Download, FileDown, FileText, FileUp, Folder, Loader2, Trash2, X } from "lucide-react";
import { useEffect, useLayoutEffect, useRef, useState, type Dispatch, type SetStateAction } from "react";
import { api } from "../lib/api";
import { tema } from "../lib/temaClocap";
import { capturarAnexos, processarAnexos, type DraftAttachment, type SelecaoAnexo } from "../lib/anexosDoPerfil";
import { SeletorDeAnexos } from "./SeletorDeAnexos";

export type { DraftAttachment } from "../lib/anexosDoPerfil";
export { useProfileFiles } from "../hooks/useProfileFiles";
export type { Transfer } from "../hooks/useProfileFiles";
import type { ProfileFile } from "../lib/api";

export function ProfileFilesDraft({
  profileName, attachments, onChange, preparing, onPreparing, disabled, nativePicker,
}: {
  profileName: string;
  attachments: DraftAttachment[];
  onChange: Dispatch<SetStateAction<DraftAttachment[]>>;
  preparing: boolean;
  onPreparing: (preparing: boolean) => void;
  disabled: boolean;
  nativePicker?: boolean;
}) {
  const [error, setError] = useState("");
  const busy = disabled || preparing;
  const adicionar = async (itens: SelecaoAnexo[]) => {
    if (busy || !itens.length) return;
    setError("");
    onPreparing(true);
    try {
      const erros = await processarAnexos(itens, (item) => onChange((anteriores) => [...anteriores, item]));
      setError(erros.join(" "));
    } finally {
      onPreparing(false);
    }
  };
  const anexar = async () => {
    setError("");
    onPreparing(true);
    try {
      const { files, errors } = await api.pickDraftFiles();
      onChange((anteriores) => [...anteriores, ...files]);
      setError(errors.join(" "));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Não foi possível anexar os itens.");
    } finally {
      onPreparing(false);
    }
  };

  return (
    <section aria-label="Arquivos" className="arquivos-rascunho"
      onDrop={(event) => { event.preventDefault(); void adicionar(capturarAnexos(event.dataTransfer)); }}
      onDragOver={(event) => {
        if (event.dataTransfer.types.includes("Files")) event.preventDefault();
      }}>
      <h3 className="flex items-center gap-2 text-sm font-semibold">
        <Folder size={17} aria-hidden="true" /> {profileName.trim() || "Novo perfil"}
      </h3>
      <div className="flex flex-wrap items-center gap-3">
        {nativePicker ? (
          <button type="button" className={tema.botaoSecundario}
            disabled={busy} onClick={() => void anexar()}>
            {preparing ? <Loader2 className="size-4 animate-spin" /> : <FileUp className="size-4" />}
            {preparing ? "Anexando…" : "Anexar"}
          </button>
        ) : <SeletorDeAnexos disabled={busy} singleButton={nativePicker === false}
          onSelect={(itens) => void adicionar(itens)} />}
        <span className="instrucao-anexos">Arraste arquivos e pastas para cá.</span>
      </div>
      {preparing && !nativePicker && <p role="status" className="text-sm text-gray-400">Preparando pastas…</p>}
      {error && <p role="alert" className="text-sm text-red-400">{error}</p>}
      {attachments.length > 0 ? (
        <ul className="ui-lista arvore-anexos">
          {attachments.map((attachment, index) => (
            <li key={index} className="ui-linha linha-anexo">
              {attachment.kind === "folder" ? <Folder size={17} aria-hidden="true" /> : <FileText size={17} aria-hidden="true" />}
              <span className="nome-anexo" title={attachment.file.name}>
                {attachment.kind === "folder" ? attachment.file.name.replace(/\.zip$/i, "") : attachment.file.name}
              </span>
              <span className="ui-resumo">{formatSize(attachment.file.size)}</span>
              <button type="button" className={tema.botaoIcone} disabled={busy}
                aria-label={`Remover da seleção: ${attachment.file.name}`}
                onClick={() => onChange((previous) => previous.filter((item) => item !== attachment))}>
                <X className="size-4" />
              </button>
            </li>
          ))}
        </ul>
      ) : !preparing && <p className="aviso-anexo">Nenhum arquivo selecionado.</p>}
    </section>
  );
}

interface ProfileFilesButtonProps {
  profileId: string;
  profileName: string;
  files: ProfileFile[];
  uploading: boolean;
  error: string | null;
  onUpload: (files: File[]) => Promise<void>;
  onRemove: (fileId: string) => Promise<void>;
  onRefresh: () => Promise<void>;
  onClearError: () => void;
}

export function ProfileFilesButton({
  profileId,
  profileName,
  files,
  uploading,
  error,
  onUpload,
  onRemove,
  onRefresh,
  onClearError,
}: ProfileFilesButtonProps) {
  const [open, setOpen] = useState(false);
  const panelRef = useRef<HTMLDivElement>(null);
  const listaRef = useRef<HTMLDivElement>(null);
  const triggerRef = useRef<HTMLButtonElement>(null);
  const inputRef = useRef<HTMLInputElement>(null);

  useLayoutEffect(() => {
    if (!open || !triggerRef.current || !listaRef.current) return;
    return abrirAbaixo(triggerRef.current, listaRef.current, { fim: true, fechar: () => setOpen(false) });
  }, [open]);

  useEffect(() => {
    if (!open) return;
    const onPointerDown = (e: MouseEvent) => {
      if (!panelRef.current?.contains(e.target as Node)) setOpen(false);
    };
    const onKey = (e: KeyboardEvent) => {
      if (e.key !== "Escape") return;
      setOpen(false);
      triggerRef.current?.focus();
    };
    document.addEventListener("mousedown", onPointerDown);
    document.addEventListener("keydown", onKey);
    return () => {
      document.removeEventListener("mousedown", onPointerDown);
      document.removeEventListener("keydown", onKey);
    };
  }, [open]);

  // A download started in the browser lands here on its own; poll so it appears while open.
  useEffect(() => {
    if (!open) return;
    void onRefresh();
    const timer = setInterval(() => void onRefresh(), 2000);
    return () => clearInterval(timer);
  }, [open, onRefresh]);

  const pick = async (list: FileList | null) => {
    const chosen = list ? Array.from(list) : [];
    if (chosen.length) await onUpload(chosen);
    if (inputRef.current) inputRef.current.value = "";
  };

  return (
    <div ref={panelRef} className="relative flex items-center">
      <input
        ref={inputRef}
        type="file"
        className="hidden"
        multiple
        onChange={(e) => pick(e.target.files)}
        data-testid="profile-file-input"
      />
      <button
        ref={triggerRef}
        type="button"
        onClick={() => setOpen((v) => !v)}
        aria-haspopup="dialog"
        aria-expanded={open}
        aria-label={`Profile files, ${files.length} ${files.length === 1 ? "file" : "files"}`}
        title="Files available to this profile"
        className={`${tema.botaoIcone} relative`}
      >
        {uploading ? (
          <Loader2 className="h-3.5 w-3.5 animate-spin" />
        ) : (
          <FileUp className="h-3.5 w-3.5" />
        )}
        {files.length > 0 && !uploading && (
          <span
            aria-hidden="true"
            className="absolute -right-1 -top-1 rounded-full bg-accent px-1 text-[9px] font-medium leading-[14px] text-white"
          >
            {files.length}
          </span>
        )}
      </button>

      {open && (
        <div
          role="dialog"
          aria-label="Profile files"
          ref={listaRef} className="ui-popover arquivos-sessao"
        >
          <div data-cabecalho className="flex items-center justify-between border-b border-border px-3 py-2">
            <span className="text-sm font-medium">Files for this profile</span>
            <button
              type="button"
              onClick={() => {
                setOpen(false);
                triggerRef.current?.focus();
              }}
              className={tema.botaoIcone + " p-1"}
              aria-label="Close"
            >
              <X className="h-3.5 w-3.5" />
            </button>
          </div>

          {error && (
            <div className="flex items-start justify-between gap-2 border-b border-border bg-red-600/10 px-3 py-2">
              <span className="text-xs text-red-400">{error}</span>
              <button
                type="button"
                onClick={onClearError}
                className={tema.botaoIcone + " p-1"}
                aria-label="Dismiss error"
              >
                <X className="h-3.5 w-3.5" />
              </button>
            </div>
          )}

          <div className="arquivos-da-sessao">
            {files.length === 0 ? (
              <p className="px-3 py-4 text-xs text-gray-500">
                No files yet. Upload one, drop it onto the screen, or download one in the browser.
              </p>
            ) : (
              files.map((file) => (
                <div key={file.id} className="linha-arquivo-sessao flex items-center gap-2 px-3 py-2">
                  {file.kind === "download" ? (
                    <FileDown className="h-3.5 w-3.5 shrink-0 text-gray-500" aria-label="Downloaded by the browser" />
                  ) : (
                    <FileUp className="h-3.5 w-3.5 shrink-0 text-gray-500" aria-label="Uploaded" />
                  )}
                  <div className="min-w-0 flex-1">
                    <div className="truncate text-sm" title={file.name}>
                      {file.name}
                    </div>
                    <div className="text-xs text-gray-500">
                      {file.state === "pending" ? (
                        <span className="text-accent">Downloading...</span>
                      ) : file.state === "failed" ? (
                        <span className="text-red-400">Download failed</span>
                      ) : (
                        formatSize(file.size)
                      )}
                    </div>
                  </div>
                  {file.state === "ready" && (
                    <a
                      href={api.profileFileUrl(profileId, file.id)}
                      className={tema.botaoIcone + " p-1"}
                      title="Download to this computer"
                    >
                      <Download className="h-3.5 w-3.5" />
                    </a>
                  )}
                  <button
                    type="button"
                    onClick={() => onRemove(file.id)}
                    className={tema.botaoIcone + " p-1 acao-excluir"}
                    title="Remove from the profile"
                    aria-label={`Remove ${file.name}`}
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                  </button>
                </div>
              ))
            )}
          </div>

          <div className="border-t border-border px-3 py-2">
            <button
              type="button"
              onClick={() => inputRef.current?.click()}
              disabled={uploading}
              className={tema.botaoPrimario + " w-full"}
            >
              <FileUp className="h-3.5 w-3.5" />
              <span>{uploading ? "Uploading..." : "Upload a file"}</span>
            </button>
            <p className="mt-2 text-[11px] leading-snug text-gray-500">
              In the page's file dialog, pick{" "}
              <span className="text-gray-400">Uploads — {profileName}</span> in the sidebar.
            </p>
          </div>
        </div>
      )}
    </div>
  );
}
