import { ModalDoPainel } from "./ModalDoPainel";
import { useConfirmacao } from "./useConfirmacao";
import { Download, FileUp, Folder, Pencil, Trash2 } from "lucide-react";
import { useEffect, useState } from "react";
import { useProfileFiles } from "../hooks/useProfileFiles";
import { api, type ProfileFile, type ProfileFolderEntry } from "../lib/api";
import { capturarAnexos, processarAnexos, type SelecaoAnexo } from "../lib/anexosDoPerfil";
import { formatSize } from "../lib/profileFileSize";
import { SeletorDeAnexos } from "./SeletorDeAnexos";

function FolderContents({ profileId, fileId, path = "", nativePicker }: {
  profileId: string; fileId: string; path?: string; nativePicker: boolean;
}) {
  const [entries, setEntries] = useState<ProfileFolderEntry[]>();
  const [error, setError] = useState(false);
  const [actionError, setActionError] = useState("");
  const { confirmar, dialogo } = useConfirmacao();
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
    if (!await confirmar("Mover para a Lixeira?", `Mover “${entry.name}”${contents} para a Lixeira?`, "Mover")) return;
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
      {dialogo}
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
  const { confirmar, dialogo } = useConfirmacao();
  const [busy, setBusy] = useState(false);
  const [folderError, setFolderError] = useState("");
  const [folderName, setFolderName] = useState<string>();

  const [anexando, abrirAnexo] = useState(false);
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
    if (!await confirmar("Mover para a Lixeira?", `Mover “${attachmentName(file)}” (${formatSize(file.size)}) para a Lixeira?`, "Mover")) return;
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
      {dialogo}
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
        <button type="button" className="btn-secondary inline-flex items-center gap-2" disabled={busy || uploading}
          onClick={() => abrirAnexo(true)}><FileUp size={16} /> Adicionar arquivo</button>
        {anexando && <ModalDoPainel title="Adicionar arquivo" onClose={() => abrirAnexo(false)}>
          <div className="corpo-modal" onDrop={e => {
            e.preventDefault();
            e.stopPropagation();
            const itens = capturarAnexos(e.dataTransfer);
            if (itens.length) { abrirAnexo(false); void anexarLote(itens); }
          }}>
            <div className="flex min-h-52 flex-col items-center justify-center gap-4 rounded-[14px] border border-dashed border-border">
              <FileUp size={26} aria-hidden="true" />
              <p>Arraste um arquivo aqui</p>
              {nativePicker ? <button type="button" className="btn-secondary"
                onClick={() => { abrirAnexo(false); void attach(); }}>Escolher arquivos ou pastas</button> :
                <SeletorDeAnexos disabled={busy || uploading} onSelect={itens => { abrirAnexo(false); void anexarLote(itens); }} />}
            </div>
          </div>
          <footer className="rodape-modal"><button type="button" className="btn-secondary" onClick={() => abrirAnexo(false)}>Cancelar</button></footer>
        </ModalDoPainel>}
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
