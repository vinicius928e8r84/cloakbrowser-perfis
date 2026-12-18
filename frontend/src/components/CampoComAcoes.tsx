import { BotaoDeCopia, BotaoDeVisibilidade } from "./AcoesDoCampo";
import { useId, useState, type ComponentProps, type ReactNode } from "react";

import { useAvisoDeCopia } from "../hooks/useAvisoDeCopia";

export function BarraComAcoes({ protegido, children, acoes }: { protegido?: boolean; children: ReactNode; acoes: ReactNode }) {
  return (
    <div className="campo-acoes-internas" data-protegido={protegido || undefined}>
      <div className="min-w-0">{children}</div>
      <div className="acoes-do-campo flex items-center gap-1">{acoes}</div>
    </div>
  );
}

interface CampoProps {
  rotulo: string;
  valor: string;
  protegido?: boolean;
  children: (id: string, revelar: boolean) => ReactNode;
}

export function CampoComAcoes({ rotulo, valor, protegido, children }: CampoProps) {
  const id = useId();
  const [revelar, setRevelar] = useState(false);
  const [status, setStatus] = useAvisoDeCopia<"copiado" | "erro" | null>(null);

  async function copiar() {
    try {
      await navigator.clipboard.writeText(valor);
      setStatus("copiado", true);
    } catch {
      setStatus("erro");
    }
  }

  return (
    <div className="relative min-w-0">
      <label className="label" htmlFor={id}>{rotulo}</label>
      <BarraComAcoes protegido={protegido} acoes={<>
          {protegido && <BotaoDeVisibilidade campo={id} rotulo={rotulo} visivel={revelar}
            onClick={() => setRevelar(!revelar)} />}
          <BotaoDeCopia rotulo={`Copiar ${rotulo}`} disabled={!valor} copiado={status === "copiado"} onClick={copiar} />
      </>}>
        <div onChange={() => setStatus(null)}>{children(id, revelar)}</div>
      </BarraComAcoes>
      <span role="status" className={status === "erro" ? "text-xs text-(--ui-destrutivo)" : "sr-only"}>
        {status === "copiado" ? "Copiado." : status === "erro" ? "Não foi possível copiar." : ""}
      </span>
    </div>
  );
}

type EntradaProps = Omit<ComponentProps<"input">, "id" | "value"> & { rotulo: string; value: string };

export function EntradaComAcoes({ rotulo, value, type, ...props }: EntradaProps) {
  const protegido = type === "password";
  return (
    <CampoComAcoes rotulo={rotulo} valor={value} protegido={protegido}>
      {(id, revelar) => <input {...props} id={id} value={value} type={protegido && revelar ? "text" : type} />}
    </CampoComAcoes>
  );
}
