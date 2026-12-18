import { ChevronDown, ChevronRight } from "lucide-react";
import { useId, useState, type ReactNode } from "react";

export function SecaoDoProcesso({ nome, concluidos, total, unidade = "etapas", rotulo, progresso, abertaInicialmente = false, children }: {
  abertaInicialmente?: boolean;
  nome: string; concluidos: number; total: number; unidade?: string;
  rotulo?: string; progresso?: string; children: ReactNode;
}) {
  const id = useId();
  const [recolhido, setRecolhido] = useState(!abertaInicialmente);
  const conteudo = rotulo ?? `processos de ${nome}`;
  return <section aria-label={`Processos de ${nome}`} className="processos-perfil">
    <div className="cabecalho-processos">
      <h3>{nome}</h3>
      <div>
        <span>{concluidos} de {total} {unidade}</span>
        <progress value={concluidos} max={total || 1} aria-label={progresso ?? `Progresso de ${nome}`}
          aria-valuetext={`${concluidos} de ${total} concluídos`} />
        <button type="button" className="recolher-processos" aria-expanded={!recolhido} aria-controls={id}
          aria-label={`${recolhido ? "Mostrar" : "Recolher"} ${conteudo}`}
          onClick={() => setRecolhido(!recolhido)}>
          {recolhido ? <ChevronRight size={16} aria-hidden="true" /> : <ChevronDown size={16} aria-hidden="true" />}
        </button>
      </div>
    </div>
    <div id={id} hidden={recolhido} data-expansao="">{children}</div>
  </section>;
}
