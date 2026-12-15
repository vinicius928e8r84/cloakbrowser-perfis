import { ChevronDown } from "lucide-react";
import { useState } from "react";
import { ModalDoPainel } from "./ModalDoPainel";

export function ProcessosDoPerfil() {
  const [detalhe, setDetalhe] = useState<"SSN" | "EIN" | null>(null);
  return (
    <section aria-label="Processos" className="grid gap-3 text-sm">
      {["Perfil", "Logins", "Usuário", "Loja"].map(nome => (
        <details key={nome} className="group rounded-[15px] border border-border">
          <summary className="flex cursor-pointer list-none items-center justify-between gap-3 rounded-[15px] px-5 py-4 font-medium [&::-webkit-details-marker]:hidden">
            {nome}<ChevronDown aria-hidden="true" size={16} className="transition-transform group-open:rotate-180" />
          </summary>
          {nome === "Usuário" ? (
            <div className="grid gap-3 border-t border-border p-5">
              {(["SSN", "EIN"] as const).map(documento => (
                <div key={documento} className="flex items-center gap-4">
                  <span className="w-10 font-medium">{documento}</span>
                  <button type="button" className="btn-secondary" aria-label={`Detalhes de ${documento}`}
                    onClick={() => setDetalhe(documento)}>Detalhes</button>
                </div>
              ))}
            </div>
          ) : <div className="min-h-16 border-t border-border" />}
        </details>
      ))}
      {detalhe && <ModalDoPainel title={`Detalhes de ${detalhe}`} claro={false} onClose={() => setDetalhe(null)}>
        <div className="min-h-24" />
      </ModalDoPainel>}
    </section>
  );
}
