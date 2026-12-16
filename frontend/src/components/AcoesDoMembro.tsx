import { ChevronDown, Pencil, Trash2 } from "lucide-react";
import type { crmApi, PessoaDoCrm } from "../lib/crmApi";

type Props = {
  pessoa: PessoaDoCrm;
  ator: Awaited<ReturnType<typeof crmApi.sessao>>["pessoa"];
  ocupado: boolean;
  editar: (p: PessoaDoCrm) => void;
  excluir: (p: PessoaDoCrm) => void;
};

export function AcoesDoMembro({ pessoa, ator, ocupado, editar, excluir }: Props) {
  const proprio = !!ator && pessoa.id === ator.id;
  const gerenciar = ator && ["admin", "fundador"].includes(ator.papel) && pessoa.papel !== "fundador" &&
    (pessoa.papel !== "admin" || (ator.papel === "fundador" && !ator.virtual));
  return <details className="acoes-membro">
    <summary>
      {pessoa.nome}<ChevronDown size={16} aria-hidden="true" />
    </summary>
    <div className="grid gap-2 p-2">
      <button type="button" className="btn-secondary"
        disabled={ocupado || !(proprio || gerenciar)} onClick={() => editar(pessoa)}><Pencil size={16} aria-hidden="true" />Editar membro</button>
      <button type="button" className="btn-danger"
        disabled={ocupado || proprio || !gerenciar} onClick={() => excluir(pessoa)}><Trash2 size={16} aria-hidden="true" />Excluir membro</button>
    </div>
  </details>;
}
