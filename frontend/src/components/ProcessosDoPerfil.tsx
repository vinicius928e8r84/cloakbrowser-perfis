import { Check, ChevronDown, CircleX, Clock3 } from "lucide-react";
import { useState } from "react";
import { ModalDoPainel } from "./ModalDoPainel";
import type { UserInfo } from "../lib/api";

export function ProcessosDoPerfil({ userInfo, onChange, disabled }: {
  userInfo: UserInfo;
  onChange: (dados: UserInfo) => void;
  disabled?: boolean;
}) {
  const [detalhe, setDetalhe] = useState<"SSN" | "EIN" | null>(null);
  const concluidos = [userInfo.ssn, userInfo.ein].filter(valor => valor?.trim()).length;
  const campo = detalhe === "SSN" ? "ssn" : "ein";
  const encontrado = Boolean(userInfo[campo]?.trim());
  const procurado = Boolean(userInfo.documentos_procurados?.[campo]);
  const situacao = encontrado ? "encontrado" : procurado ? "não encontrado" : "ainda não procurado";
  const Icone = encontrado ? Check : procurado ? CircleX : Clock3;
  return (
    <section aria-label="Processos" className="grid gap-3 text-sm">
      {["Perfil", "Logins", "Usuário", "Loja"].map(nome => (
        <details key={nome} className="group rounded-[15px] border border-border">
          <summary className="flex cursor-pointer list-none items-center justify-between gap-3 rounded-[15px] px-5 py-4 font-medium [&::-webkit-details-marker]:hidden">
            <span className="flex items-center gap-2"><span>{nome}</span>
              {nome === "Usuário" && <>
                <span className="text-xs text-slate-400" aria-label={`Processos de Usuário: ${concluidos} de 2 concluídos`}>{concluidos}/2</span>
                {concluidos === 2 && <Check role="img" aria-label="Processos de Usuário concluídos" size={16} className="text-emerald-500" />}
              </>}
            </span><ChevronDown aria-hidden="true" size={16} className="transition-transform group-open:rotate-180" />
          </summary>
          {nome === "Usuário" ? (
            <div className="grid gap-3 border-t border-border p-5">
              {(["SSN", "EIN"] as const).map(documento => (
                <div key={documento} className="flex items-center gap-4">
                  <span role="img" aria-label={`${documento} ${userInfo[documento === "SSN" ? "ssn" : "ein"]?.trim() ? "informado" : "não informado"}`}
                    className={`size-2.5 shrink-0 rounded-full ${userInfo[documento === "SSN" ? "ssn" : "ein"]?.trim() ? "bg-emerald-500" : "bg-red-500"}`} />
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
        <div className="grid min-h-24 gap-4 p-5">
          <p role="status" className="flex items-center gap-3">
            <Icone size={18} aria-hidden="true" className={encontrado ? "text-emerald-500" : procurado ? "text-red-500" : "text-slate-400"} />
            <span>{detalhe} {situacao}</span>
          </p>
          {!encontrado && <label className="flex items-center gap-3">
            <input type="checkbox" checked={procurado} disabled={disabled} className="size-4"
              onChange={event => onChange({ documentos_procurados: { ...userInfo.documentos_procurados, [campo]: event.target.checked } })} />
            <span>{detalhe} já foi procurado</span>
          </label>}
          <button type="button" className="btn-secondary justify-self-start" disabled title="Aguardando definição da procura">
            Procurar {detalhe}
          </button>
        </div>
      </ModalDoPainel>}
    </section>
  );
}
