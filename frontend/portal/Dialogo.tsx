import type { ReactNode } from "react";
import { ModalDoPainel } from "../src/components/ModalDoPainel";

type Props = { titulo: string; sair: () => void; children: ReactNode; compacto?: boolean };

export function Dialogo({ titulo, sair, children, compacto }: Props) {
  return <ModalDoPainel title={titulo} onClose={sair} className={compacto ? "compacto" : ""}>
    <div className="campos-modal">{children}</div>
  </ModalDoPainel>;
}
