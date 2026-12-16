import { useEffect, useRef, type ReactNode } from "react";
import { X } from "lucide-react";

export function Dialogo({ titulo, sair, children }: {titulo: string; sair: () => void; children: ReactNode}) {
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    const d = ref.current!;
    d.showModal();
    return () => d.close();
  }, []);
  return <dialog ref={ref} aria-label={titulo} onCancel={e => {e.preventDefault(); sair();}}>
    <div className="linha"><h2>{titulo}</h2><button className="icone" aria-label="Fechar" onClick={sair}><X /></button></div>
    {children}
  </dialog>;
}
