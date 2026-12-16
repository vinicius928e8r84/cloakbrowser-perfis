import { Pencil, Trash2, UserMinus } from "lucide-react";
import type { crmApi, PessoaDoCrm } from "../lib/crmApi";
import { iniciais } from "../lib/temaClocap";
import { rotuloDoPapel } from "../lib/papeisDaConta";
import { MenuDeAcoes } from "./MenuDeAcoes";

type Props = {
  pessoa: PessoaDoCrm;
  ator: Awaited<ReturnType<typeof crmApi.sessao>>["pessoa"];
  ocupado: boolean;
  retirar?: () => void;
  editar: (p: PessoaDoCrm) => void;
  excluir: (p: PessoaDoCrm) => void;
};

export function AcoesDoMembro({ pessoa, ator, ocupado, editar, excluir, retirar }: Props) {
  const proprio = !!ator && pessoa.id === ator.id;
  const gerenciar = ator && ["admin", "fundador"].includes(ator.papel) && pessoa.papel !== "fundador" &&
    (pessoa.papel !== "admin" || (ator.papel === "fundador" && !ator.virtual));
  return <>
    <span className="avatar-equipe" aria-hidden="true">{iniciais(pessoa.nome)}</span>
    <div className="min-w-0 flex-1">
      <div className="text-sm font-medium">{pessoa.nome}</div>
      <div className="auxiliar-equipe text-xs">{rotuloDoPapel(pessoa.papel)}</div>
    </div>
    <MenuDeAcoes rotulo={`Opções de ${pessoa.nome}`} itens={[
      { title: "Editar membro", icon: Pencil, disabled: ocupado || !(proprio || gerenciar), action: () => editar(pessoa) },
      ...(retirar ? [{ title: "Remover do grupo", icon: UserMinus, action: retirar, perigo: true, separador: true }] : []),
      { title: "Excluir membro", icon: Trash2, perigo: true, separador: !retirar,
        disabled: ocupado || proprio || !gerenciar, action: () => excluir(pessoa) },
    ]} />
  </>;
}
