import { Download, Eye, Pencil, Trash2 } from "lucide-react";
import { useEffect, useState } from "react";
import { api } from "../lib/api";
import { MenuDeAcoes } from "./MenuDeAcoes";
import { ModalDoPainel } from "./ModalDoPainel";

type Anexo = { profileId: string; fileId: string; path?: string; name: string };
type Previa = { tipo: "texto" | "imagem" | "pdf" | "erro"; valor: string };

function PreviaDoAnexo({ profileId, fileId, path, name, onClose }: Anexo & { onClose: () => void }) {
  const [previa, setPrevia] = useState<Previa>();
  useEffect(() => {
    const controller = new AbortController();
    let url: string | undefined;
    async function carregar() {
      const response = await api.previewProfileFile(profileId, fileId, path, controller.signal);
      const tipo = response.headers.get("content-type")?.split(";")[0];
      if (tipo === "text/plain") {
        const texto = await response.text();
        if (!controller.signal.aborted) setPrevia({ tipo: "texto", valor: texto });
        return;
      }
      const imagem = tipo?.startsWith("image/");
      if (!imagem && (tipo !== "application/pdf" || !navigator.pdfViewerEnabled)) {
        throw new Error("O navegador não oferece prévia para este formato.");
      }
      const arquivo = await response.blob();
      if (controller.signal.aborted) return;
      url = URL.createObjectURL(arquivo);
      setPrevia({ tipo: imagem ? "imagem" : "pdf", valor: url });
    }
    void carregar().catch((erro: unknown) => {
      if (!controller.signal.aborted) setPrevia({
        tipo: "erro", valor: erro instanceof Error ? erro.message : "Não foi possível abrir o arquivo.",
      });
    });
    return () => {
      controller.abort();
      if (url) URL.revokeObjectURL(url);
    };
  }, [profileId, fileId, path]);

  return (
    <ModalDoPainel title={name} className="previa-anexo" onClose={onClose} tamanho="amplo">
      <div className="corpo-modal">
        {!previa && <p role="status">Abrindo arquivo…</p>}
        {previa?.tipo === "erro" && <p role="alert">{previa.valor}</p>}
        {previa?.tipo === "texto" && <pre className="max-h-[65dvh] overflow-auto whitespace-pre-wrap break-words">{previa.valor}</pre>}
        {previa?.tipo === "imagem" && <img className="mx-auto max-h-[72dvh] max-w-full object-contain" src={previa.valor}
          alt={name} onError={() => setPrevia({ tipo: "erro", valor: "Não foi possível visualizar esta imagem." })} />}
        {previa?.tipo === "pdf" && <iframe title={name} src={previa.valor} className="h-[70dvh] w-full" />}
      </div>
    </ModalDoPainel>
  );
}

export function NomeDoAnexo(props: Anexo) {
  const [aberto, mostrar] = useState(false);
  return <>
    <button className="nome-anexo" type="button" aria-label={`Pré-visualizar ${props.name}`} aria-haspopup="dialog"
      title={props.name} onClick={() => mostrar(true)}>{props.name}</button>
    {aberto && <PreviaDoAnexo {...props} onClose={() => mostrar(false)} />}
  </>;
}

export function AcoesDoAnexo({ profileId, fileId, path, name, pasta, nativePicker, disabled, onEdit, onTrash }: Anexo & {
  pasta: boolean; nativePicker: boolean; disabled: boolean; onEdit: () => unknown; onTrash: () => unknown;
}) {
  const [previa, setPrevia] = useState(false);
  const [abrindo, setAbrindo] = useState(false);
  function baixar() {
    const link = document.createElement("a");
    link.href = path === undefined ? api.profileFileUrl(profileId, fileId) : api.attachmentEntryUrl(profileId, fileId, path);
    link.download = pasta && !/\.zip$/i.test(name) ? `${name}.zip` : name;
    document.body.append(link);
    link.click();
    link.remove();
  }

  async function abrir() {
    setAbrindo(true);
    try {
      if (nativePicker && (await api.openProfileFile(profileId, fileId, path)).opened) return;
      setPrevia(true);
    } catch {
      setPrevia(true);
    } finally {
      setAbrindo(false);
    }
  }

  return (
    <>
      <MenuDeAcoes rotulo={`Ações de ${name}`} desativado={abrindo} itens={[
        ...(!pasta ? [{ title: nativePicker ? "Abrir no Mac" : "Abrir arquivo", icon: Eye, action: abrir }] : []),
        { title: "Editar nome", icon: Pencil, action: onEdit, disabled },
        { title: pasta ? "Baixar ZIP" : "Baixar", icon: Download, action: baixar },
        { title: "Excluir", icon: Trash2, action: onTrash, disabled, perigo: true, separador: true },
      ]} />
      {previa && <PreviaDoAnexo profileId={profileId} fileId={fileId} path={path} name={name} onClose={() => setPrevia(false)} />}
    </>
  );
}
