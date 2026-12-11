import { Download, FileDown, FileUp, Folder, Loader2, Pencil, Trash2, X } from "lucide-react";
import { useCallback, useEffect, useRef, useState, type Dispatch, type SetStateAction } from "react";
import { api } from "../lib/api";
import { capturarAnexos, processarAnexos, type DraftAttachment, type SelecaoAnexo } from "../lib/anexosDoPerfil";
import { SeletorDeAnexos } from "./SeletorDeAnexos";

export type { DraftAttachment } from "../lib/anexosDoPerfil";
import type { ProfileFile, ProfileFolderEntry } from "../lib/api";

export function formatSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  const units = ["KB", "MB", "GB"];
  let value = bytes / 1024;
  let unit = 0;
  while (value >= 1024 && unit < units.length - 1) {
    value /= 1024;
    unit += 1;
  }
  return `${value.toFixed(value < 10 ? 1 : 0)} ${units[unit]}`;
}

function sameFiles(a: ProfileFile[], b: ProfileFile[]): boolean {
  return (
    a.length === b.length &&
    a.every((file, i) => {
      const other = b[i];
      return (
        !!other &&
        file.id === other.id &&
        file.state === other.state &&
        file.size === other.size &&
        file.name === other.name
      );
    })
  );
}

/** One file on its way into a profile. Survives the panel being closed. */
export interface Transfer {
  id: string;
  name: string;
  state: "uploading" | "done" | "failed";
  error?: string;
  file: File;
  kind?: "folder";
}

/** Files attached to one profile, shared by the toolbar panel and the drop target. */
export function useProfileFiles(profileId: string, includeDefaultFolders = false) {
  const [files, setFiles] = useState<ProfileFile[]>([]);
  const [loaded, setLoaded] = useState(false);
  const [transfers, setTransfers] = useState<Transfer[]>([]);
  const [error, setError] = useState<string | null>(null);
  // A list response that started before a mutation describes a world that no longer exists.
  const mutations = useRef(0);
  const listing = useRef(false);

  const refresh = useCallback(async () => {
    if (listing.current) return; // single-flight: a slow poll must not stack up
    listing.current = true;
    const generation = mutations.current;
    try {
      const next = await api.listProfileFiles(profileId, includeDefaultFolders);
      if (generation !== mutations.current) return;
      // Replacing the array on every poll re-renders rows the user is aiming at. Only
      // publish a genuinely different list.
      setFiles((prev) => (sameFiles(prev, next) ? prev : next));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to list files");
    } finally {
      listing.current = false;
      setLoaded(true);
    }
  }, [profileId, includeDefaultFolders]);

  const uploadFiles = useCallback(
    async (chosen: File[], kind?: "folder") => {
      setError(null);
      // Sequential on purpose: each upload is bounded server-side and the order is the
      // order the user dropped them in.
      for (const file of chosen) {
        const id = `${Date.now()}-${file.name}-${Math.random().toString(36).slice(2, 8)}`;
        setTransfers((prev) => [...prev, { id, name: file.name, state: "uploading", file, kind }]);
        mutations.current += 1;
        try {
          const added = await api.uploadProfileFile(profileId, file, kind);
          setFiles((prev) => [added, ...prev.filter((f) => f.id !== added.id)]);
          setTransfers((prev) => prev.map((t) => (t.id === id ? { ...t, state: "done" } : t)));
        } catch (err) {
          const message = err instanceof Error ? err.message : "Upload failed";
          setTransfers((prev) =>
            prev.map((t) => (t.id === id ? { ...t, state: "failed", error: message } : t)),
          );
        } finally {
          // Bump on settle as well as on start: a poll issued while this upload was in
          // flight would otherwise land afterwards and erase the row it just added.
          mutations.current += 1;
        }
      }
    },
    [profileId],
  );

  const dismissTransfer = useCallback(
    (id: string) => setTransfers((prev) => prev.filter((t) => t.id !== id)),
    [],
  );

  const retryTransfer = useCallback(
    async (id: string) => {
      const transfer = transfers.find((t) => t.id === id);
      if (!transfer) return;
      dismissTransfer(id);
      await uploadFiles([transfer.file], transfer.kind);
    },
    [transfers, dismissTransfer, uploadFiles],
  );

  // A finished upload announces itself, then gets out of the way. Failures stay put.
  useEffect(() => {
    const done = transfers.filter((t) => t.state === "done");
    if (done.length === 0) return;
    const timer = setTimeout(
      () => setTransfers((prev) => prev.filter((t) => t.state !== "done")),
      6000,
    );
    return () => clearTimeout(timer);
  }, [transfers]);

  const uploading = transfers.some((t) => t.state === "uploading");

  const remove = useCallback(
    async (fileId: string, recoverable = false) => {
      try {
        setError(null);
        mutations.current += 1;
        await api.deleteProfileFile(profileId, fileId, recoverable);
        setFiles((prev) => prev.filter((f) => f.id !== fileId));
      } catch (err) {
        setError(err instanceof Error ? err.message : "Delete failed");
      } finally {
        mutations.current += 1;
      }
    },
    [profileId],
  );

  const rename = async (fileId: string, name: string) => {
    setError(null);
    mutations.current += 1;
    try {
      const updated = await api.renameProfileFile(profileId, fileId, name);
      setFiles((prev) => prev.map((file) => file.id === fileId ? updated : file));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Não foi possível renomear o item.");
    } finally {
      mutations.current += 1;
    }
  };

  useEffect(() => {
    refresh();
  }, [refresh]);

  const pickNative = async () => {
    try {
      const result = await api.pickProfileFiles(profileId);
      const added = new Set(result.files.map((file) => file.id));
      setFiles((previous) => [...result.files, ...previous.filter((file) => !added.has(file.id))]);
      return result.errors;
    } finally {
      mutations.current += 1;
    }
  };

  return {
    files, loaded, transfers, uploading, error, refresh,
    uploadFiles, remove, rename, pickNative, dismissTransfer, retryTransfer,
    clearError: () => setError(null),
  };
}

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
    <section aria-label="Arquivos" className="space-y-3 rounded-lg border border-dashed border-slate-600 p-3"
      onDrop={(event) => { event.preventDefault(); void adicionar(capturarAnexos(event.dataTransfer)); }}
      onDragOver={(event) => {
        if (event.dataTransfer.types.includes("Files")) event.preventDefault();
      }}>
      <h3 className="flex items-center gap-2 border-b border-border pb-3 text-sm font-semibold">
        <Folder className="size-4 shrink-0" /> {profileName.trim() || "Novo perfil"}
      </h3>
      <div className="flex flex-wrap items-center gap-3">
        {nativePicker ? (
          <button type="button" className="btn-secondary inline-flex items-center gap-2"
            disabled={busy} onClick={() => void anexar()}>
            {preparing ? <Loader2 className="size-4 animate-spin" /> : <FileUp className="size-4" />}
            {preparing ? "Anexando…" : "Anexar"}
          </button>
        ) : <SeletorDeAnexos disabled={busy} singleButton={nativePicker === false}
          onSelect={(itens) => void adicionar(itens)} />}
        <span className="text-xs text-gray-400">Arraste vários arquivos e pastas juntos para cá.</span>
      </div>
      {preparing && !nativePicker && <p role="status" className="text-sm text-gray-400">Preparando pastas…</p>}
      {error && <p role="alert" className="text-sm text-red-400">{error}</p>}
      {attachments.length > 0 ? (
        <ul className="divide-y divide-border">
          {attachments.map((attachment, index) => (
            <li key={index} className="flex items-center justify-between gap-2 py-2 text-sm">
              <span className="flex items-center gap-2 break-all">
                {attachment.kind === "folder" && <Folder size={16} aria-hidden="true" />}
                {attachment.kind === "folder" ? attachment.file.name.replace(/\.zip$/i, "") : attachment.file.name}
              </span>
              <button type="button" className="btn-secondary" disabled={busy}
                aria-label={`Remover da seleção: ${attachment.file.name}`}
                onClick={() => onChange((previous) => previous.filter((item) => item !== attachment))}>
                <X className="size-4" />
              </button>
            </li>
          ))}
        </ul>
      ) : !preparing && <p className="text-sm text-gray-400">Nenhum arquivo selecionado.</p>}
    </section>
  );
}

function FolderContents({ profileId, fileId, path = "", nativePicker }: {
  profileId: string; fileId: string; path?: string; nativePicker: boolean;
}) {
  const [entries, setEntries] = useState<ProfileFolderEntry[]>();
  const [error, setError] = useState(false);
  const [actionError, setActionError] = useState("");
  const [busy, setBusy] = useState(false);
  useEffect(() => {
    let current = true;
    void api.listAttachmentFolder(profileId, fileId, path).then((result) => {
      if (current) setEntries(result);
    }).catch(() => {
      if (current) setError(true);
    });
    return () => { current = false; };
  }, [profileId, fileId, path]);

  const editEntry = async (entry: ProfileFolderEntry) => {
    const name = window.prompt("Digite o novo nome do item", entry.name)?.trim();
    if (!name || name === entry.name) return;
    setBusy(true);
    setActionError("");
    try {
      const updated = await api.renameAttachmentEntry(profileId, fileId, entry.path, name);
      setEntries((previous) => previous?.map((item) => !item.report && item.path === entry.path ? updated : item)
        .sort((a, b) => Number(b.directory) - Number(a.directory) || a.name.localeCompare(b.name)));
    } catch (err) {
      setActionError(err instanceof Error ? err.message : "Não foi possível renomear o item.");
    } finally {
      setBusy(false);
    }
  };

  const trashEntry = async (entry: ProfileFolderEntry) => {
    const contents = entry.directory ? " e todo o seu conteúdo" : "";
    if (!window.confirm(`Mover “${entry.name}”${contents} para a Lixeira?`)) return;
    setBusy(true);
    setActionError("");
    try {
      await api.trashAttachmentEntry(profileId, fileId, entry.path);
      setEntries((previous) => previous?.filter((item) => item.report || item.path !== entry.path));
    } catch (err) {
      setActionError(err instanceof Error ? err.message : "Não foi possível mover o item para a Lixeira.");
    } finally {
      setBusy(false);
    }
  };

  const attachHere = async (itens?: SelecaoAnexo[]) => {
    if (busy || itens?.length === 0) return;
    setBusy(true);
    setActionError("");
    const destination = { folderId: fileId, path };
    try {
      if (itens) {
        const erros = await processarAnexos(itens, async ({ file, kind }) => {
          await api.uploadProfileFile(profileId, file, kind, destination);
        });
        setActionError(erros.join(" "));
      } else {
        const result = await api.pickProfileFiles(profileId, destination);
        if (result.errors.length) setActionError(result.errors.join(" "));
      }
    } catch (err) {
      setActionError(err instanceof Error ? err.message : "Não foi possível anexar nesta pasta.");
    } finally {
      try {
        setEntries(await api.listAttachmentFolder(profileId, fileId, path));
      } catch {
        setActionError((previous) => previous || "Não foi possível atualizar a lista da pasta.");
      }
      setBusy(false);
    }
  };

  if (error) return <p role="alert" className="ml-4 text-sm text-red-400">Não foi possível abrir a pasta.</p>;
  if (!entries) return <p role="status" className="ml-4 text-sm text-gray-400">Carregando…</p>;
  return (
    <div className="ml-3 border-l border-border pl-3" onDragOver={(event) => {
      if (event.dataTransfer.types.includes("Files")) event.preventDefault();
    }} onDrop={(event) => {
      event.preventDefault();
      event.stopPropagation();
      void attachHere(capturarAnexos(event.dataTransfer));
    }}>
      <div className="my-1 flex flex-wrap gap-2">
        {nativePicker ? (
          <button type="button" className="btn-secondary inline-flex items-center gap-2"
            disabled={busy} onClick={() => void attachHere()}>
            <FileUp className="size-4" /> Anexar aqui
          </button>
        ) : <SeletorDeAnexos disabled={busy} onSelect={(itens) => void attachHere(itens)} />}
      </div>
      {entries.length === 0 && <p className="text-sm text-gray-400">Pasta vazia.</p>}
      <ul className="space-y-1 text-sm">
      {actionError && <li role="alert" className="text-red-400">{actionError}</li>}
      {entries.map((entry) => entry.report ? (
        <li key={`report:${entry.path}`} className="flex min-w-0 items-center gap-2">
          <span className="min-w-0 flex-1 break-words">{entry.name}</span>
          <a className="btn-secondary p-2" href={api.profileReportUrl(profileId, fileId)}
            title="Baixar relatório" aria-label={`Baixar relatório ${entry.name}`}>
            <Download className="size-4" />
          </a>
        </li>
      ) : (
        <li key={`attachment:${entry.path}`} className="flex min-w-0 flex-wrap items-start gap-2">
          <div className="min-w-0 flex-1">
            {entry.directory ? (
              <AttachmentFolder profileId={profileId} fileId={fileId} path={entry.path} label={entry.name}
                nativePicker={nativePicker} />
            ) : (
              <span className="block break-all py-1">{entry.name}</span>
            )}
          </div>
          <div className="flex shrink-0 gap-1">
            <button type="button" className="btn-secondary p-2" title="Renomear"
              aria-label={`Renomear ${entry.name}`} disabled={busy} onClick={() => void editEntry(entry)}>
              <Pencil className="size-4" />
            </button>
            <a className="btn-secondary p-2" href={api.attachmentEntryUrl(profileId, fileId, entry.path)}
              title={entry.directory ? "Baixar ZIP" : "Baixar arquivo"} aria-label={`Baixar ${entry.name}`}>
              <Download className="size-4" />
            </a>
            <button type="button" className="btn-secondary p-2" title="Mover para a Lixeira"
              aria-label={`Apagar ${entry.name}`} disabled={busy} onClick={() => void trashEntry(entry)}>
              <Trash2 className="size-4" />
            </button>
          </div>
        </li>
      ))}
      </ul>
    </div>
  );
}

function AttachmentFolder({ profileId, fileId, path, label, nativePicker }: {
  profileId: string; fileId: string; path?: string; label: string; nativePicker: boolean;
}) {
  const [open, setOpen] = useState(false);
  return (
    <details onToggle={(event) => setOpen(event.currentTarget.open)}>
      <summary className="cursor-pointer break-all py-1 text-sm">
        <Folder className="mx-1 inline size-4 align-text-bottom" /> {label}
      </summary>
      {open && <FolderContents profileId={profileId} fileId={fileId} path={path} nativePicker={nativePicker} />}
    </details>
  );
}

function attachmentName(file: ProfileFile) {
  return file.kind === "folder" && file.content_type === "application/zip"
    ? file.name.replace(/\.zip$/i, "") || file.name
    : file.name;
}

export function ProfileFilesSection({ profileId, profileName, nativePicker }: {
  profileId: string; profileName: string; nativePicker: boolean;
}) {
  const { files, loaded, transfers, uploading, error, uploadFiles, rename, remove, pickNative } = useProfileFiles(profileId, true);
  const [busy, setBusy] = useState(false);
  const [folderError, setFolderError] = useState("");
  const [folderName, setFolderName] = useState<string>();

  const attach = async () => {
    setBusy(true);
    setFolderError("");
    try {
      setFolderError((await pickNative()).join(" "));
    } catch (err) {
      setFolderError(err instanceof Error ? err.message : "Não foi possível abrir o seletor.");
    } finally {
      setBusy(false);
    }
  };

  useEffect(() => {
    let current = true;
    void api.getProfileFileFolder(profileId).then(({ name }) => {
      if (current) setFolderName(name);
    }).catch(() => {
      if (current) setFolderError("Não foi possível carregar o nome da pasta.");
    });
    return () => { current = false; };
  }, [profileId]);

  const renameFolder = async () => {
    const currentName = folderName ?? profileName;
    const name = window.prompt("Digite o novo nome da pasta", currentName)?.trim();
    if (!name || name === currentName) return;
    setBusy(true);
    setFolderError("");
    try {
      setFolderName((await api.renameProfileFileFolder(profileId, name)).name);
    } catch (err) {
      setFolderError(err instanceof Error ? err.message : "Não foi possível renomear a pasta.");
    } finally {
      setBusy(false);
    }
  };

  const anexarLote = async (itens: SelecaoAnexo[]) => {
    if (busy || uploading || !itens.length) return;
    setBusy(true);
    setFolderError("");
    try {
      const erros = await processarAnexos(itens, ({ file, kind }) => uploadFiles([file], kind));
      setFolderError(erros.join(" "));
    } finally {
      setBusy(false);
    }
  };

  const editFile = async (file: ProfileFile) => {
    const previous = attachmentName(file);
    const name = window.prompt("Digite o novo nome do item", previous)?.trim();
    if (!name || name === previous) return;
    setBusy(true);
    try {
      await rename(file.id, name);
    } finally {
      setBusy(false);
    }
  };

  const trashFile = async (file: ProfileFile) => {
    if (!window.confirm(`Mover “${attachmentName(file)}” (${formatSize(file.size)}) para a Lixeira?`)) return;
    setBusy(true);
    try {
      await remove(file.id, true);
    } finally {
      setBusy(false);
    }
  };

  return (
    <section aria-label="Arquivos" className="space-y-3" onDrop={(event) => { event.preventDefault(); void anexarLote(capturarAnexos(event.dataTransfer)); }}
      onDragOver={(event) => {
        if (event.dataTransfer.types.includes("Files")) event.preventDefault();
      }}>
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-border pb-3">
        <h3 className="flex min-w-0 items-center gap-2 text-sm font-semibold">
          <Folder className="size-4 shrink-0" />
          <span className="break-words">{folderName ?? profileName}</span>
        </h3>
        <div className="flex flex-wrap gap-2">
          <button type="button" className="btn-secondary inline-flex items-center gap-2"
            disabled={busy || uploading || folderName === undefined} onClick={() => void renameFolder()}>
            <Pencil className="size-4" /> Renomear pasta
          </button>
          <a className="btn-secondary inline-flex items-center gap-2" href={api.profileFileFolderUrl(profileId)}>
            <Download className="size-4" /> Baixar ZIP
          </a>
        </div>
      </div>
      <div className="flex flex-wrap items-center gap-3 rounded-lg border border-dashed border-slate-600 p-3">
        {nativePicker ? (
          <button type="button" className="btn-secondary inline-flex items-center gap-2"
            disabled={busy || uploading} onClick={() => void attach()}>
            {busy || uploading ? <Loader2 className="size-4 animate-spin" /> : <FileUp className="size-4" />}
            {busy || uploading ? "Anexando…" : "Anexar"}
          </button>
        ) : <SeletorDeAnexos disabled={busy || uploading} onSelect={(itens) => void anexarLote(itens)} />}
        <span className="text-xs text-gray-400">Arraste vários arquivos e pastas juntos para cá.</span>
      </div>

      {error && <p role="alert" className="text-sm text-red-400">{error}</p>}
      {folderError && <p role="alert" className="text-sm text-red-400">{folderError}</p>}
      {transfers.filter((transfer) => transfer.state === "failed").map((transfer) => (
        <p key={transfer.id} role="alert" className="break-words text-sm text-red-400">
          {transfer.name} — {transfer.error}
        </p>
      ))}
      {!loaded && <p role="status" className="text-sm text-gray-400">Carregando arquivos…</p>}
      {loaded && !error && files.length === 0 && (
        <p className="text-sm text-gray-400">Nenhum arquivo salvo neste perfil.</p>
      )}
      {files.length > 0 && (
        <ul className="divide-y divide-border">
          {files.map((file) => (
            <li key={file.id} className="flex items-start gap-3 py-2">
              <div className="min-w-0 flex-1">
                {file.kind === "folder" && file.state === "ready" ? (
                  <AttachmentFolder profileId={profileId} fileId={file.id} label={attachmentName(file)}
                    nativePicker={nativePicker} />
                ) : <p className="break-words text-sm">{file.name}</p>}
                <p className="text-xs text-gray-400">
                  {file.state === "ready" ? `${file.kind === "folder" ? "Pasta · " : ""}${formatSize(file.size)}`
                    : file.state === "pending" ? "Download em andamento" : "Download indisponível"}
                </p>
              </div>
              {file.state === "ready" && (
                <div className="flex shrink-0 gap-1">
                  {!file.default_folder && (
                    <button type="button" className="btn-secondary p-2" title="Renomear"
                      aria-label={`Renomear ${file.name}`} disabled={busy || uploading} onClick={() => void editFile(file)}>
                      <Pencil className="size-4" />
                    </button>
                  )}
                  <a className="btn-secondary p-2" href={api.profileFileUrl(profileId, file.id)}
                    title="Baixar" aria-label={`Baixar ${file.name}`}>
                    <Download className="size-4" />
                  </a>
                  {!file.default_folder && (
                    <button type="button" className="btn-secondary p-2" title="Mover para a Lixeira"
                      aria-label={`Apagar ${file.name}`} disabled={busy || uploading} onClick={() => void trashFile(file)}>
                      <Trash2 className="size-4" />
                    </button>
                  )}
                </div>
              )}
            </li>
          ))}
        </ul>
      )}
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
  const triggerRef = useRef<HTMLButtonElement>(null);
  const inputRef = useRef<HTMLInputElement>(null);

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
        className={`relative rounded p-1 focus:outline-none focus:ring-2 focus:ring-accent/50 ${
          open || files.length ? "text-accent" : "text-gray-500 hover:text-gray-300"
        }`}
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
          className="absolute right-0 top-full z-20 mt-1 w-80 rounded-md border border-border bg-surface-2 shadow-lg"
        >
          <div className="flex items-center justify-between border-b border-border px-3 py-2">
            <span className="text-xs font-medium text-gray-200">Files for this profile</span>
            <button
              type="button"
              onClick={() => {
                setOpen(false);
                triggerRef.current?.focus();
              }}
              className="rounded p-1 text-gray-500 hover:text-gray-300 focus:outline-none focus:ring-2 focus:ring-accent/50"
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
                className="rounded p-1 text-red-400 focus:outline-none focus:ring-2 focus:ring-accent/50"
                aria-label="Dismiss error"
              >
                <X className="h-3.5 w-3.5" />
              </button>
            </div>
          )}

          <div className="max-h-64 overflow-y-auto">
            {files.length === 0 ? (
              <p className="px-3 py-4 text-xs text-gray-500">
                No files yet. Upload one, drop it onto the screen, or download one in the browser.
              </p>
            ) : (
              files.map((file) => (
                <div key={file.id} className="flex items-center gap-2 px-3 py-2 hover:bg-surface-3">
                  {file.kind === "download" ? (
                    <FileDown className="h-3.5 w-3.5 shrink-0 text-gray-500" aria-label="Downloaded by the browser" />
                  ) : (
                    <FileUp className="h-3.5 w-3.5 shrink-0 text-gray-500" aria-label="Uploaded" />
                  )}
                  <div className="min-w-0 flex-1">
                    <div className="truncate text-xs text-gray-200" title={file.name}>
                      {file.name}
                    </div>
                    <div className="text-[11px] text-gray-500">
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
                      className="rounded p-1 text-gray-500 hover:text-gray-300 focus:outline-none focus:ring-2 focus:ring-accent/50"
                      title="Download to this computer"
                    >
                      <Download className="h-3.5 w-3.5" />
                    </a>
                  )}
                  <button
                    type="button"
                    onClick={() => onRemove(file.id)}
                    className="rounded p-1 text-gray-500 hover:text-red-400 focus:outline-none focus:ring-2 focus:ring-accent/50"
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
              className="btn-secondary flex w-full items-center justify-center gap-1.5"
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
