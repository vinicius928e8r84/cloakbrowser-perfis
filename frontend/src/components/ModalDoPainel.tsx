import { useLayoutEffect, useRef, type ReactNode } from "react";
import { X } from "lucide-react";

export function ModalDoPainel({ title, children, onClose, wide = false, claro = true, className = "", actionRef }: {
  title: string;
  children: ReactNode;
  onClose: () => void;
  wide?: boolean;
  className?: string;
  claro?: boolean;
  actionRef?: (node: HTMLDivElement | null) => void;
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
      onCancel={(event) => { event.preventDefault(); onClose(); }}
      className={`${claro ? "modal-painel" : ""} ${className} fixed inset-0 m-auto max-h-[90dvh] w-[calc(100%-2rem)] overflow-y-auto rounded-[20px] border shadow-2xl backdrop:bg-[#0f1620]/45 ${claro ? "border-[#e4e7ed] bg-white text-[#191d26]" : "border-slate-700 bg-[#141c29] text-slate-100"} ${wide ? "max-w-3xl" : "max-w-md"}`}
    >
      <header className={`sticky top-0 z-10 flex items-center justify-between border-b px-5 py-4 ${claro ? "border-[#e4e7ed] bg-white" : "border-slate-700 bg-[#141c29]"}`}>
        <h2 className={`text-[21px] ${claro ? "font-semibold text-[#191d26]" : "font-semibold"}`}>{title}</h2>
        <div className="ml-2 flex shrink-0 items-center gap-2">
          {actionRef && <div ref={actionRef} />}
          <button type="button" className={claro ? "grid size-8 place-items-center rounded-[8px] text-[#414856] hover:bg-[#eff1f5]" : "btn-secondary"} aria-label="Fechar" onClick={onClose}><X size={16} /></button>
        </div>
      </header>
      {children}
    </dialog>
  );
}
