import { useEffect, useRef, type ReactNode } from "react";
import { X } from "lucide-react";

export function ModalDoPainel({ title, children, onClose, wide = false, actionRef }: {
  title: string;
  children: ReactNode;
  onClose: () => void;
  wide?: boolean;
  actionRef?: (node: HTMLDivElement | null) => void;
}) {
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    const dialog = ref.current;
    if (!dialog) return;
    if (typeof dialog.showModal === "function") dialog.showModal();
    else dialog.open = true;
  }, []);

  return (
    <dialog
      ref={ref}
      aria-label={title}
      onCancel={(event) => { event.preventDefault(); onClose(); }}
      className={`fixed inset-0 m-auto max-h-[90dvh] w-[calc(100%-2rem)] overflow-y-auto rounded-2xl border border-slate-700 bg-[#141c29] text-slate-100 shadow-2xl backdrop:bg-slate-950/75 ${wide ? "max-w-3xl" : "max-w-md"}`}
    >
      <header className="sticky top-0 z-10 flex items-center justify-between border-b border-slate-700 bg-[#141c29] px-5 py-3">
        <h2 className="font-semibold">{title}</h2>
        <div className="ml-2 flex shrink-0 items-center gap-2">
          {actionRef && <div ref={actionRef} />}
          <button type="button" className="btn-secondary" aria-label="Fechar" onClick={onClose}><X size={16} /></button>
        </div>
      </header>
      {children}
    </dialog>
  );
}
