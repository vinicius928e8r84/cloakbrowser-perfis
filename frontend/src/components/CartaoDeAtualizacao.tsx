import { useId, type ReactNode } from "react";

export function CartaoDeAtualizacao({ ligada, mudar, bloqueada, rotulo, descricao, children }: {
  ligada: boolean;
  mudar: (ligada: boolean) => void;
  bloqueada?: boolean;
  rotulo?: string;
  descricao: string;
  children?: ReactNode;
}) {
  const id = useId();
  const titulo = "Atualização automática";
  return (
    <section aria-labelledby={id} className="ui-bloco-ajuste grid gap-(--ui-espaco-campo)">
      <div className="grid grid-cols-[minmax(0,1fr)_auto] items-center gap-x-4 gap-y-2">
        <h3 id={id} className="text-sm font-semibold">{titulo}</h3>
        <input id={id + "-controle"} type="checkbox" role="switch" aria-label={rotulo ?? titulo} aria-describedby={id + "-descricao"}
          checked={ligada} disabled={bloqueada} onChange={e => mudar(e.target.checked)} />
        <div className="col-span-2 grid gap-1">
          {rotulo && <label htmlFor={id + "-controle"} className="text-sm">{rotulo}</label>}
          <p id={id + "-descricao"} className="text-sm/5 text-(--ui-auxiliar)">{descricao}</p>
        </div>
      </div>
      {children}
    </section>
  );
}
