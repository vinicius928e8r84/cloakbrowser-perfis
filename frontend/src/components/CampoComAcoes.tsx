import { Check, Copy, Eye, EyeOff } from "lucide-react";
import { useId, useState, type ComponentProps, type ReactNode } from "react";

interface CampoProps {
  rotulo: string;
  valor: string;
  protegido?: boolean;
  children: (id: string, revelar: boolean) => ReactNode;
}

const botao = "btn-secondary flex h-9 w-9 shrink-0 items-center justify-center p-0 disabled:opacity-40";

export function CampoComAcoes({ rotulo, valor, protegido, children }: CampoProps) {
  const id = useId();
  const [revelar, setRevelar] = useState(false);
  const [status, setStatus] = useState<"copiado" | "erro" | null>(null);
  const IconeVisibilidade = revelar ? EyeOff : Eye;
  const IconeCopia = status === "copiado" ? Check : Copy;
  const acaoVisibilidade = `${revelar ? "Ocultar" : "Mostrar"} ${rotulo}`;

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
        {protegido && (
          <button type="button" className={botao} aria-label={acaoVisibilidade} title={acaoVisibilidade}
            aria-controls={id} onClick={() => setRevelar(!revelar)}>
            <IconeVisibilidade aria-hidden="true" className="h-4 w-4" />
          </button>
        )}
        <button type="button" className={botao} disabled={!valor} aria-label={`Copiar ${rotulo}`}
          title={status === "copiado" ? "Copiado" : `Copiar ${rotulo}`} onClick={() => void copiar()}>
          <IconeCopia aria-hidden="true" className="h-4 w-4" />
        </button>
      </div>
      <span role="status" className={status === "erro" ? "text-xs text-red-400" : "sr-only"}>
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
