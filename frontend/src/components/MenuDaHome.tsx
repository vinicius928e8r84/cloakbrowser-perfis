import {
  Factory,
  Files,
  PanelsTopLeft,
  Settings2,
  SquareCheck,
  Store,
  Target,
  Trash2,
  Users,
} from "lucide-react";
import { iniciais } from "../lib/temaClocap";

const grupos = [
  {
    nome: "Gestão",
    itens: [
      { name: "Overview", rotulo: "Perfis", Icon: PanelsTopLeft },
      { name: "Tarefas", rotulo: "Tarefas", Icon: SquareCheck },
      { name: "Metas", rotulo: "Metas", Icon: Target },
      { name: "Pessoas", rotulo: "Pessoas", Icon: Users },
    ],
  },
  {
    nome: "Comércio",
    itens: [
      { name: "Lojas", rotulo: "Lojas", Icon: Store },
      { name: "Store Factory", rotulo: "Store Factory", Icon: Factory },
      { name: "Documentos", rotulo: "Documentos", Icon: Files },
    ],
  },
] as const;

export type SecaoDaHome = "Overview" | (typeof grupos)[number]["itens"][number]["name"];

interface Props {
  section: SecaoDaHome;
  onSelect: (section: SecaoDaHome) => void;
  onSettings: () => void;
  recolhida?: boolean;
  lixeira?: { quantidade: number; aberta: boolean; onOpen: () => void };
  tarefasEmAberto?: number;
  conta?: { nome: string; papel: string };
}

export function MenuDaHome({ section, onSelect, onSettings, recolhida = false, lixeira, tarefasEmAberto, conta }: Props) {
  function item(nome: SecaoDaHome, rotulo: string, Icon: typeof PanelsTopLeft, contador?: number) {
    const ativo = nome === section && !lixeira?.aberta;
    return (
      <button
        key={nome}
        type="button"
        aria-label={rotulo}
        aria-current={ativo ? "page" : undefined}
        title={rotulo}
        onClick={() => onSelect(nome)}
        className={`flex h-[41px] w-full items-center gap-3 rounded-[10px] px-3 text-sm transition-colors focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#0672ea] ${
          ativo ? "bg-[#e2eeff] font-semibold text-[#086ce1]" : "font-medium text-[#414856] hover:bg-[#eff1f5]"
        } ${recolhida ? "justify-center px-0" : ""}`}
      >
        <Icon size={18} aria-hidden="true" className="shrink-0" />
        {!recolhida && <span className="truncate">{rotulo}</span>}
        {!recolhida && contador !== undefined && contador > 0 && (
          <span className="ml-auto rounded-[7px] bg-[#e9ebf0] px-1.5 py-0.5 text-[12px] font-medium text-[#687080]">{contador}</span>
        )}
      </button>
    );
  }

  return (
    <aside
      aria-label="Navegação lateral"
      className={`flex shrink-0 flex-col border-r border-[#e4e7ed] bg-[#f6f7fa] ${recolhida ? "w-[72px]" : "w-[236px]"}`}
    >
      <div className={`flex h-[78px] items-center gap-3 px-[14px] ${recolhida ? "justify-center px-0" : ""}`}>
        <img src="/clocap.svg" width="34" height="34" alt="" />
        {!recolhida && <span className="text-[17px] font-semibold tracking-tight text-[#191d26]">Clocap Browser</span>}
      </div>

      <nav aria-label="Seções do painel" className="flex min-h-0 flex-1 flex-col gap-1 overflow-y-auto px-[14px] pb-2">
        {grupos.map(({ nome, itens }, indice) => (
          <div key={nome} className="space-y-1">
            {nome === "Comércio" && (
              <p className={`px-3 pb-1 pt-5 text-[12px] font-semibold text-[#7b8492] ${recolhida ? "sr-only" : ""}`}>{nome}</p>
            )}
            {indice === 1 && recolhida && <div className="mx-2 my-2 border-t border-[#e4e7ed]" />}
            {itens.map(({ name, rotulo, Icon }) => item(name, rotulo, Icon, name === "Tarefas" ? tarefasEmAberto : undefined))}
          </div>
        ))}
      </nav>

      <div className="mt-auto space-y-1 border-t border-[#e4e7ed] px-[14px] pb-3 pt-3">
        {lixeira && (
          <button
            type="button"
            aria-label="Lixeira"
            aria-pressed={lixeira.aberta}
            title="Lixeira"
            onClick={lixeira.onOpen}
            className={`flex h-[41px] w-full items-center gap-3 rounded-[10px] px-3 text-sm font-medium transition-colors ${
              lixeira.aberta ? "bg-[#e2eeff] font-semibold text-[#086ce1]" : "text-[#414856] hover:bg-[#eff1f5]"
            } ${recolhida ? "justify-center px-0" : ""}`}
          >
            <Trash2 size={18} aria-hidden="true" className="shrink-0" />
            {!recolhida && <span>Lixeira</span>}
            {!recolhida && lixeira.quantidade > 0 && (
              <span className="ml-auto text-[12px] font-medium text-[#828a97]">{lixeira.quantidade}</span>
            )}
          </button>
        )}
        <button
          type="button"
          aria-label="Configurações"
          title="Configurações"
          onClick={onSettings}
          className={`flex h-[41px] w-full items-center gap-3 rounded-[10px] px-3 text-sm font-medium text-[#414856] hover:bg-[#eff1f5] ${recolhida ? "justify-center px-0" : ""}`}
        >
          <Settings2 size={18} aria-hidden="true" className="shrink-0" />
          {!recolhida && <span>Configurações</span>}
        </button>

        {conta && !recolhida && (
          <div className="mt-2 flex items-center gap-3 border-t border-[#e4e7ed] px-1 pt-3">
            <span className="grid size-[34px] shrink-0 place-items-center rounded-full bg-[#dceaff] text-[12px] font-semibold text-[#1269d6]">
              {iniciais(conta.nome)}
            </span>
            <span className="min-w-0 flex-1">
              <span className="block truncate text-[13px] font-semibold text-[#262e38]">{conta.nome}</span>
              <span className="block truncate text-[12px] text-[#717885]">{conta.papel}</span>
            </span>
          </div>
        )}
      </div>
    </aside>
  );
}
