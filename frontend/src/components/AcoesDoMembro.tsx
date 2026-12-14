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
  return <details className="group rounded-lg border border-[#e4e7ed] bg-white text-sm">
    <summary className="flex cursor-pointer list-none items-center justify-between gap-2 px-3 py-2 font-medium">
      {pessoa.nome}<ChevronDown size={14} aria-hidden="true" className="group-open:rotate-180"/>
    </summary>
    <div className="grid gap-1 border-t border-[#e4e7ed] p-1">
      <button type="button" className="flex items-center gap-2 rounded px-2 py-1.5 hover:bg-gray-50 disabled:opacity-50"
        disabled={ocupado || !(proprio || gerenciar)} onClick={() => editar(pessoa)}><Pencil size={14}/>Editar membro</button>
      <button type="button" className="flex items-center gap-2 rounded px-2 py-1.5 text-red-700 hover:bg-red-50 disabled:opacity-50"
        disabled={ocupado || proprio || !gerenciar} onClick={() => excluir(pessoa)}><Trash2 size={14}/>Excluir membro</button>
    </div>
  </details>;
}
