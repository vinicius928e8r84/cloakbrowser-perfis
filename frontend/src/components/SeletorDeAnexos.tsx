import { FileUp, FolderPlus } from "lucide-react";
import { useRef, useState } from "react";
import { selecionarArquivos, selecionarPastas, type SelecaoAnexo } from "../lib/anexosDoPerfil";

export function SeletorDeAnexos({ disabled, onSelect, singleButton = false }: {
  disabled: boolean;
  onSelect: (itens: SelecaoAnexo[]) => void;
  singleButton?: boolean;
}) {
  const arquivos = useRef<HTMLInputElement>(null);
  const pastas = useRef<HTMLInputElement>(null);
  const [expanded, setExpanded] = useState(false);
  const choices = (
    <>
      <button type="button" className="btn-secondary inline-flex items-center gap-2" disabled={disabled}
        onClick={() => { setExpanded(false); arquivos.current?.click(); }}>
        <FileUp size={16} aria-hidden="true" /> {singleButton ? "Arquivos" : "Anexar arquivos"}
      </button>
      <button type="button" className="btn-secondary inline-flex items-center gap-2" disabled={disabled}
        onClick={() => { setExpanded(false); pastas.current?.click(); }}>
        <FolderPlus size={16} aria-hidden="true" /> {singleButton ? "Pastas" : "Anexar pastas"}
      </button>
    </>
  );
  return (
    <>
      <input ref={arquivos} type="file" multiple className="hidden" aria-label="Selecionar anexos" disabled={disabled}
        onChange={(event) => {
          const itens = selecionarArquivos(Array.from(event.currentTarget.files ?? []));
          event.currentTarget.value = "";
          if (itens.length) onSelect(itens);
        }} />
      <input ref={pastas} type="file" multiple {...{ webkitdirectory: "" }} className="hidden"
        aria-label="Selecionar pastas" disabled={disabled} onChange={(event) => {
          const itens = selecionarPastas(Array.from(event.currentTarget.files ?? []));
          event.currentTarget.value = "";
          if (itens.length) onSelect(itens);
        }} />
      {singleButton ? (
        <div className="relative" onKeyDown={(event) => { if (event.key === "Escape") setExpanded(false); }}>
          <button type="button" className="btn-secondary inline-flex items-center gap-2" disabled={disabled}
            aria-expanded={expanded} onClick={() => setExpanded((open) => !open)}>
            <FileUp className="size-4" aria-hidden="true" /> Anexar
          </button>
          {expanded && !disabled && (
            <div className="absolute left-0 top-full z-10 mt-1 grid gap-1 rounded-lg border border-border bg-surface-2 p-1">
              {choices}
            </div>
          )}
        </div>
      ) : choices}
    </>
  );
}
