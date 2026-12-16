import { abrirAbaixo } from "../lib/abrirAbaixo";
import { FileUp, FolderPlus } from "lucide-react";
import { useId, useLayoutEffect, useRef, useState } from "react";
import { selecionarArquivos, selecionarPastas, type SelecaoAnexo } from "../lib/anexosDoPerfil";

export function SeletorDeAnexos({ disabled, onSelect, singleButton = false, noRodape = false }: {
  disabled: boolean;
  onSelect: (itens: SelecaoAnexo[]) => void;
  singleButton?: boolean;
  noRodape?: boolean;
}) {
  const arquivos = useRef<HTMLInputElement>(null);
  const pastas = useRef<HTMLInputElement>(null);
  const [expanded, setExpanded] = useState(false);
  const gatilho = useRef<HTMLButtonElement>(null);
  const lista = useRef<HTMLDivElement>(null);
  const id = useId();
  useLayoutEffect(() => {
    if (disabled) setExpanded(false);
    if (!expanded || !gatilho.current || !lista.current) return;
    const soltar = abrirAbaixo(gatilho.current, lista.current, { fechar: () => setExpanded(false) });
    const fora = (e: Event) => {
      if (e.target instanceof Node && !gatilho.current?.parentElement?.contains(e.target)) setExpanded(false);
    };
    document.addEventListener("pointerdown", fora, true);
    document.addEventListener("focusin", fora);
    return () => {
      document.removeEventListener("pointerdown", fora, true);
      document.removeEventListener("focusin", fora);
      soltar();
    };
  }, [expanded, disabled]);
  const classe = singleButton ? "" : "btn-secondary inline-flex items-center gap-2";
  const anexarArquivos = (
    <button type="button" className={noRodape ? "btn-primary" : classe} disabled={disabled}
      onClick={() => { setExpanded(false); arquivos.current?.click(); }}>
      <FileUp size={16} aria-hidden="true" /> {singleButton ? "Arquivos" : "Anexar arquivos"}
    </button>
  );
  const anexarPastas = (
    <button type="button" className={classe} disabled={disabled}
      onClick={() => { setExpanded(false); pastas.current?.click(); }}>
      <FolderPlus size={16} aria-hidden="true" /> {singleButton ? "Pastas" : "Anexar pastas"}
    </button>
  );
  const choices = noRodape ? <>{anexarPastas}{anexarArquivos}</> : <>{anexarArquivos}{anexarPastas}</>;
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
        <div className="relative" onKeyDown={(event) => {
          if (expanded && event.key === "Escape") {
            event.preventDefault();
            event.stopPropagation();
            setExpanded(false);
            gatilho.current?.focus({ preventScroll: true });
          }
        }}>
          <button type="button" className="btn-secondary inline-flex items-center gap-2" disabled={disabled}
            ref={gatilho} aria-controls={expanded ? id : undefined} aria-expanded={expanded} onClick={() => setExpanded((open) => !open)}>
            <FileUp className="size-4" aria-hidden="true" /> Anexar
          </button>
          {expanded && !disabled && (
            <div role="group" aria-label="Anexar" ref={lista} id={id} className="ui-menu ui-anexar">
              {choices}
            </div>
          )}
        </div>
      ) : choices}
    </>
  );
}
