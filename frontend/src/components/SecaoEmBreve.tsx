import type { LucideIcon } from "lucide-react";
import { tema } from "../lib/temaClocap";

interface Props {
  titulo: string;
  descricao: string;
  icone: LucideIcon;
  acao?: { rotulo: string; onClick: () => void };
}

export function SecaoEmBreve({ titulo, descricao, icone: Icone, acao }: Props) {
  return (
    <div className="space-y-5">
      <h1 className="text-[31px] font-semibold leading-tight tracking-tight text-[#191d26]">{titulo}</h1>
      <section className={`${tema.cartao} max-w-xl p-8 text-center`}>
        <span className="mx-auto grid size-12 place-items-center rounded-[12px] bg-[#eaf3ff]">
          <Icone size={22} aria-hidden="true" className="text-[#0672ea]" />
        </span>
        <h2 className="mt-4 text-[16px] font-semibold text-[#191d26]">{titulo} ainda não tem tela</h2>
        <p className="mt-1 text-[13px] text-[#717885]">{descricao}</p>
        {acao && (
          <button type="button" className={`${tema.botaoSecundario} mx-auto mt-4`} onClick={acao.onClick}>{acao.rotulo}</button>
        )}
      </section>
    </div>
  );
}
