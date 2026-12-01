import type { Mudanca } from "../lib/listasApi";
import { descreverMudanca } from "../lib/listasLogica";

interface MudancasEmLinhasProps {
  mudancas: Mudanca[];
  limite?: number;
}

export function MudancasEmLinhas({ mudancas, limite = mudancas.length }: MudancasEmLinhasProps) {
  const faltam = mudancas.length - limite;
  return (
    <ul className="space-y-0.5 font-mono text-[11px]">
      {mudancas.slice(0, limite).map((m, i) => (
        <li key={i} className={m.sinal === "+" ? "text-green-400" : "text-red-400"}>
          {descreverMudanca(m)}
        </li>
      ))}
      {faltam > 0 && (
        <li className="text-gray-500">…e mais {faltam} {faltam === 1 ? "mudança" : "mudanças"}</li>
      )}
    </ul>
  );
}
