import { useArquivosDaLoja } from "./ArquivosDaLoja";
import { RenomearAnexo } from "./RenomearAnexo";
import { ModalDoPainel } from "./ModalDoPainel";
import { useConfirmacao } from "./useConfirmacao";
import { Download, FileText, FileUp, Folder, FolderOpen, Pencil } from "lucide-react";
import { Fragment, useEffect, useState, type ReactNode } from "react";
import { useProfileFiles } from "../hooks/useProfileFiles";
import { api, type ProfileFile, type ProfileFolderEntry } from "../lib/api";
import { capturarAnexos, processarAnexos, type SelecaoAnexo } from "../lib/anexosDoPerfil";
import { tema } from "../lib/temaClocap";
import { formatSize } from "../lib/profileFileSize";
import { SeletorDeAnexos } from "./SeletorDeAnexos";
import { AcoesDoAnexo, NomeDoAnexo } from "./AcoesDoAnexo";

function FolderContents({ profileId, fileId, path = "", nativePicker, children }: {
  children?: ReactNode;
  profileId: string; fileId: string; path?: string; nativePicker: boolean;
}) {
  const [edicao, editar] = useState<ProfileFolderEntry>();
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

  const editEntry = async (entry: ProfileFolderEntry, name: string) => {
    setActionError("");
    const updated = await api.renameAttachmentEntry(profileId, fileId, entry.path, name);
    setEntries(previous => previous?.map(item => !item.report && item.path === entry.path ? updated : item)
      .sort((a, b) => Number(b.directory) - Number(a.directory) || a.name.localeCompare(b.name)));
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

  if (error) return <p role="alert" className="aviso-anexo">Não foi possível abrir a pasta.</p>;
  if (!entries) return <p role="status" className="aviso-anexo">Carregando…</p>;
  return (
    <div className="conteudo-pasta" onDragOver={(event) => {
      if (event.dataTransfer.types.includes("Files")) event.preventDefault();
    }} onDrop={(event) => {
      event.preventDefault();
      event.stopPropagation();
      void attachHere(capturarAnexos(event.dataTransfer));
    }}>
      {dialogo}
      {edicao && <RenomearAnexo inicial={edicao.name} pasta={edicao.directory}
        salvar={nome => editEntry(edicao, nome)} fechar={() => editar(undefined)} />}
      {actionError && <p role="alert" className="aviso-anexo">{actionError}</p>}
      {children}
      {entries.length === 0 ? (!children && <p className="aviso-anexo">Pasta vazia.</p>) : (
        <ul className="arvore-anexos">
          {entries.map(entry => (
            <LinhaDeAnexo key={entry.report ? `report:${entry.path}` : `attachment:${entry.path}`}
              destino={entry.directory ? { profileId, fileId, path: entry.path } : undefined}
              nome={entry.name} resumo={entry.report ? "Relatório" : undefined}
              previa={!entry.directory && !entry.report && <NomeDoAnexo profileId={profileId} fileId={fileId} path={entry.path} name={entry.name} />}
              acoes={entry.report ? (
                <a className={tema.botaoIcone} href={api.profileReportUrl(profileId, fileId)} download={entry.name}
                  title="Baixar relatório" aria-label={`Baixar relatório ${entry.name}`}>
                  <Download size={16} aria-hidden="true" />
                </a>
              ) : (
                <AcoesDoAnexo profileId={profileId} fileId={fileId} path={entry.path} name={entry.name}
                  pasta={entry.directory} nativePicker={nativePicker} disabled={busy}
                  onEdit={() => editar(entry)} onTrash={() => trashEntry(entry)} />
              )}>
              {entry.directory && !entry.report && (
                <FolderContents profileId={profileId} fileId={fileId} path={entry.path} nativePicker={nativePicker} />
              )}
            </LinhaDeAnexo>
          ))}
        </ul>
      )}
      <div className="acoes-pasta">
        {nativePicker ? (
          <button type="button" className={tema.botaoSecundario} disabled={busy} onClick={() => void attachHere()}>
            <FileUp size={16} aria-hidden="true" /> Anexar aqui
          </button>
        ) : <SeletorDeAnexos disabled={busy} onSelect={(itens) => void attachHere(itens)} />}
      </div>
    </div>
  );
}

function LinhaDeAnexo({ nome, resumo, acoes, children, previa, destino }: {
  destino?: { profileId: string; fileId: string; path: string };
  nome: string; resumo?: string; acoes: ReactNode; children?: ReactNode; previa?: ReactNode;
}) {
  const [aberta, abrir] = useState(false);
  const [versao, atualizar] = useState(0);
  const [aviso, avisar] = useState("");
  const Icone = aberta ? FolderOpen : Folder;
  const dados = <>
    {previa || <span className="nome-anexo" title={nome}>{nome}</span>}
    {resumo && <span className="ui-resumo">{resumo}</span>}
  </>;

  if (!children) return (
    <li className="ui-linha linha-anexo">
      <FileText size={17} aria-hidden="true" />
      {dados}
      {acoes}
    </li>
  );

  return (
    <li className="linha-pasta" onDrop={async event => {
      event.preventDefault();
      event.stopPropagation();
      if (!destino) return;
      const { profileId, fileId, path } = destino;
      const painel = event.currentTarget.querySelector("details");
      const itens = capturarAnexos(event.dataTransfer);
      if (!itens.length) return;
      if (painel) painel.open = true;
      avisar("Enviando…");
      const erros = await processarAnexos(itens, async ({ file, kind }) => {
        await api.uploadProfileFile(profileId, file, kind, { folderId: fileId, path });
      });
      avisar(erros.join(" "));
      atualizar(v => v + 1);
    }}>
      <details className="ui-expansivel" onToggle={event => abrir(event.currentTarget.open)}>
        <summary>
          <Icone size={17} aria-hidden="true" />
          {dados}
        </summary>
        {aviso && <p role="status" className="aviso-anexo">{aviso}</p>}
        {aberta && <Fragment key={versao}>{children}</Fragment>}
      </details>
      <div className="acao-pasta">{acoes}</div>
    </li>
  );
}

function attachmentName(file: ProfileFile) {
  if (file.default_folder && file.name === "User") return "Usuário";
  return file.kind === "folder" && file.content_type === "application/zip"
    ? file.name.replace(/\.zip$/i, "") || file.name
    : file.name;
}

export function ProfileFilesSection({ profileId, profileName, nativePicker, gerando }: {
  gerando?: boolean;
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

  const [edicao, editar] = useState<ProfileFile | "principal">();
  async function renomear(novo: string) {
    setFolderError("");
    if (edicao === "principal") setFolderName((await api.renameProfileFileFolder(profileId, novo)).name);
    else if (edicao) await rename(edicao.id, novo);
  }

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

  const trashFile = async (file: ProfileFile) => {
    if (!await confirmar("Mover para a Lixeira?", `Mover “${attachmentName(file)}” (${formatSize(file.size)}) para a Lixeira?`, "Mover")) return;
    setBusy(true);
    try {
      await remove(file.id, true);
    } finally {
      setBusy(false);
    }
  };

  const loja = useArquivosDaLoja(profileId, gerando);
  const gerados = loja.quantidade === 1 ? "1 arquivo gerado" : `${loja.quantidade} arquivos gerados`;
  const pastaLoja = files.find(file => file.kind === "folder" && file.state === "ready" && attachmentName(file).toLowerCase() === "loja");
  const pastas = files.filter(file => file.kind === "folder").length;
  const documentos = files.length - pastas;
  const contagem = [
    pastas && `${pastas} ${pastas === 1 ? "pasta" : "pastas"}`,
    documentos && `${documentos} ${documentos === 1 ? "arquivo" : "arquivos"}`,
  ].filter(Boolean).join(" · ");

  return (
    <section aria-label="Arquivos" className="arquivos-perfil" onDrop={(event) => { event.preventDefault(); void anexarLote(capturarAnexos(event.dataTransfer)); }}
      onDragOver={(event) => {
        if (event.dataTransfer.types.includes("Files")) event.preventDefault();
      }}>
      {dialogo}
      {edicao && <RenomearAnexo inicial={edicao === "principal" ? folderName ?? profileName : attachmentName(edicao)}
        pasta={edicao === "principal" || edicao.kind === "folder"} salvar={renomear} fechar={() => editar(undefined)} />}
      <div className="cabecalho-arquivos">
        <div className="pasta-principal">
          <h3>{folderName && folderName !== profileName ? folderName : "Pasta principal"}</h3>
          <button type="button" className={tema.botaoIcone} title="Renomear pasta" aria-label="Renomear pasta"
            disabled={busy || uploading || folderName === undefined} aria-haspopup="dialog" onClick={() => editar("principal")}>
            <Pencil size={15} aria-hidden="true" />
          </button>
          {contagem && <span>{contagem}</span>}
        </div>
        <div className="acoes-arquivos">
          <a className={tema.botaoSecundario} href={api.profileFileFolderUrl(profileId)} download={`${folderName || profileName}.zip`}>
            <Download size={16} aria-hidden="true" /> Baixar ZIP
          </a>
          <button type="button" className={tema.botaoPrimario} disabled={busy || uploading}
            onClick={() => abrirAnexo(true)}><FileUp size={16} aria-hidden="true" /> Adicionar arquivo</button>
        </div>
      </div>
      {anexando && <ModalDoPainel className="adicionar-anexo" title="Adicionar arquivo" onClose={() => abrirAnexo(false)}>
        <div className="corpo-modal" onDrop={e => {
          e.preventDefault();
          e.stopPropagation();
          const itens = capturarAnexos(e.dataTransfer);
          if (itens.length) { abrirAnexo(false); void anexarLote(itens); }
        }}>
          <div className="soltar-anexo">
            <FileUp size={22} aria-hidden="true" />
            <p>Arraste arquivos ou pastas para cá.</p>
          </div>
        </div>
        <footer className="rodape-modal">
          <button type="button" className={tema.botaoSecundario} onClick={() => abrirAnexo(false)}>Cancelar</button>
          {nativePicker ? <button type="button" className={tema.botaoPrimario}
            onClick={() => { abrirAnexo(false); void attach(); }}>Escolher arquivos ou pastas</button> :
            <SeletorDeAnexos noRodape disabled={busy || uploading}
              onSelect={itens => { abrirAnexo(false); void anexarLote(itens); }} />}
        </footer>
      </ModalDoPainel>}
      {error && <p role="alert" className="aviso-anexo">{error}</p>}
      {folderError && <p role="alert" className="aviso-anexo">{folderError}</p>}
      {transfers.filter((transfer) => transfer.state === "failed").map((transfer) => (
        <p key={transfer.id} role="alert" className="aviso-anexo">
          {transfer.name} — {transfer.error}
        </p>
      ))}
      {!loaded && <p role="status" className="aviso-anexo">Carregando arquivos…</p>}
      {loaded && !error && !files.length && !loja.conteudo && <p className="aviso-anexo">Nenhum arquivo salvo neste perfil.</p>}
      {files.length > 0 && (
        <ul className="ui-lista arvore-anexos">
          {files.map(file => {
            const pronta = file.state === "ready";
            const pasta = file.kind === "folder";
            const nome = pronta ? attachmentName(file) : file.name;
            const resumo = pronta ? formatSize(file.size)
              : file.state === "pending" ? "Download em andamento" : "Download indisponível";
            return (
              <LinhaDeAnexo key={file.id} nome={nome}
                destino={pronta && pasta ? { profileId, fileId: file.id, path: "" } : undefined}
                resumo={file === pastaLoja && loja.quantidade ? `${gerados}${file.size ? ` · ${resumo} em anexos` : ""}` : resumo}
                previa={pronta && !pasta && <NomeDoAnexo profileId={profileId} fileId={file.id} name={nome} />}
                acoes={pronta && (file.default_folder ? (
                  <a className={tema.botaoIcone} href={api.profileFileUrl(profileId, file.id)} download={`${nome}.zip`}
                    title="Baixar ZIP" aria-label={`Baixar ${nome}`}>
                    <Download size={16} aria-hidden="true" />
                  </a>
                ) : (
                  <AcoesDoAnexo profileId={profileId} fileId={file.id} name={nome}
                    pasta={pasta} nativePicker={nativePicker} disabled={busy || uploading}
                    onEdit={() => editar(file)} onTrash={() => trashFile(file)} />
                ))}>
                {pronta && pasta && <FolderContents profileId={profileId} fileId={file.id} nativePicker={nativePicker}>
                  {file === pastaLoja && loja.conteudo}
                </FolderContents>}
              </LinhaDeAnexo>
            );
          })}
        </ul>
      )}
      {loaded && !pastaLoja && loja.conteudo && <details className="ui-expansivel"><summary>Loja</summary>{loja.conteudo}</details>}
      <p className="instrucao-anexos">Arraste arquivos ou pastas sobre a pasta de destino ou solte aqui para adicionar ao perfil.</p>
    </section>
  );
}
