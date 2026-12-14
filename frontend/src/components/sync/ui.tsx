import { Search } from "lucide-react";
import type { ReactNode } from "react";
import { tema } from "../../lib/temaClocap";
export function Abas({
  itens,
  valor,
  alterar,
}: {
  itens: string[];
  valor: string;
  alterar: (v: string) => void;
}) {
  return (
    <div className="flex w-fit max-w-full flex-wrap gap-1 rounded-xl bg-[#f1f3f6] p-1">
      {itens.map((i) => (
        <button
          key={i}
          aria-pressed={valor === i}
          className={
            "rounded-lg px-3 py-2 text-sm font-medium " + (valor === i ? tema.abaAtiva : tema.abaInativa)
          }
          onClick={() => alterar(i)}
        >
          {i}
        </button>
      ))}
    </div>
  );
}
export function Busca({
  valor,
  alterar,
  dica = "Buscar produto",
}: {
  valor: string;
  alterar: (v: string) => void;
  dica?: string;
}) {
  return (
    <label className="flex h-10 items-center gap-2 rounded-[10px] border border-[#e4e7ed] px-3 text-[#687080]">
      <Search size={16} />
      <input
        type="search"
        aria-label={dica}
        placeholder={dica}
        className="min-w-0 bg-transparent text-sm"
        value={valor}
        onChange={(e) => alterar(e.target.value)}
      />
    </label>
  );
}
export function Bloco({ titulo, children }: { titulo: string; children: ReactNode }) {
  return (
    <section className={tema.cartao + " space-y-4 p-5"}>
      <h2 className="font-semibold">{titulo}</h2>
      {children}
    </section>
  );
}
export function Selo({ children, cor = "azul" }: { children: ReactNode; cor?: string }) {
  const cores: Record<string, string> = {
    azul: "bg-[#e7f1ff] text-[#1269d6]",
    verde: "bg-[#e2f6ec] text-[#08794c]",
    amarelo: "bg-[#fff0dd] text-[#975510]",
    cinza: "bg-[#f1f3f6] text-[#586170]",
  };
  return (
    <span className={"inline-flex rounded-full px-2.5 py-1 text-xs font-medium " + cores[cor]}>
      {children}
    </span>
  );
}
export function Metricas({ valores }: { valores: [string, string | number][] }) {
  return (
    <div className="grid grid-cols-[repeat(auto-fit,minmax(120px,1fr))] gap-3">
      {valores.map(([nome, n]) => (
        <div key={nome} className={tema.cartao + " p-4"}>
          <p className="text-xs text-[#687080]">{nome}</p>
          <strong className="mt-1 block text-2xl tracking-tight">{n}</strong>
        </div>
      ))}
    </div>
  );
}
export function Campo({ label, children }: { label: string; children: ReactNode }) {
  return (
    <label className={tema.rotulo + " grid gap-1.5"}>
      {label}
      {children}
    </label>
  );
}
