import { useLayoutEffect, useRef, type ReactNode } from "react";
import { X } from "lucide-react";

type Cabecalho = {
  title: string;
  onClose: () => void;
};

export function CabecalhoModal({ title, onClose, flutuante }: Cabecalho & {
  flutuante?: boolean;
}) {
  return (
    <header data-cabecalho={flutuante ? "" : undefined} className="cabecalho-modal">
      <h2>{title}</h2>
      <button type="button" className="ui-icone p-1" aria-label="Fechar" onClick={onClose}>
        <X size={16} aria-hidden="true" />
      </button>
    </header>
  );
}

export function ModalDoPainel({ title, children, onClose, tamanho = "padrao", className = "" }: Cabecalho & {
  children: ReactNode;
  tamanho?: "compacto" | "padrao" | "amplo";
  className?: string;
}) {
  const ref = useRef<HTMLDialogElement>(null);
  useLayoutEffect(() => {
    const dialog = ref.current;
    if (!dialog) return;
    const anterior = document.activeElement;
    const anteriorAberto = Array.from(document.querySelectorAll<HTMLDialogElement>("dialog.modal-painel[open]"))
      .find(outro => outro !== dialog && !outro.hasAttribute("data-coberto"));
    anteriorAberto?.setAttribute("data-coberto", "");
    if (typeof dialog.showModal === "function") dialog.showModal();
    else dialog.open = true;
    dialog.querySelector<HTMLInputElement>(".campos-modal input:not([type=hidden]):enabled")?.focus({ preventScroll: true });
    return () => {
      anteriorAberto?.removeAttribute("data-coberto");
      dialog.close?.();
      if (anterior instanceof HTMLElement && anterior.isConnected) anterior.focus({ preventScroll: true });
    };
  }, []);

  return (
    <dialog
      ref={ref}
      aria-label={title}
      onCancel={(event) => { event.preventDefault(); event.stopPropagation(); onClose(); }}
      data-tamanho={tamanho}
      className={`modal-painel fixed inset-0 m-auto overflow-y-auto rounded-[20px] ${className}`}
    >
      <CabecalhoModal title={title} onClose={onClose} />
      {children}
    </dialog>
  );
}
