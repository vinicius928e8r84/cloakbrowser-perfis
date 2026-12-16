import { BotaoDeCopia, BotaoDeVisibilidade } from "./AcoesDoCampo";
import { useId, useState, type ComponentProps, type ReactNode } from "react";

interface CampoProps {
  rotulo: string;
  valor: string;
  protegido?: boolean;
  children: (id: string, revelar: boolean) => ReactNode;
}

export function CampoComAcoes({ rotulo, valor, protegido, children }: CampoProps) {
  const id = useId();
  const [revelar, setRevelar] = useState(false);
  const [status, setStatus] = useState<"copiado" | "erro" | null>(null);

  async function copiar() {
    try {
      await navigator.clipboard.writeText(valor);
      setStatus("copiado");
    } catch {
      setStatus("erro");
    }
  }

  return (
    <div className="min-w-0">
      <label className="label" htmlFor={id}>{rotulo}</label>
      <div className="flex items-center gap-1">
        <div className="min-w-0 flex-1" onChange={() => setStatus(null)}>{children(id, revelar)}</div>
        {protegido && <BotaoDeVisibilidade campo={id} rotulo={rotulo} visivel={revelar}
          onClick={() => setRevelar(!revelar)} />}
        <BotaoDeCopia rotulo={`Copiar ${rotulo}`} disabled={!valor} copiado={status === "copiado"} onClick={copiar} />
      </div>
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
