import type { CSSProperties } from "react";
import { CampoComAcoes } from "./CampoComAcoes";

export function RecuperacaoShopify({ valor, disabled, onChange }: {
  valor: string; disabled: boolean; onChange: (valor: string) => void;
}) {
  return <div className="sm:col-span-2">
    <CampoComAcoes rotulo="Códigos de recuperação da Shopify" valor={valor} protegido>
      {(id, revelar) => <textarea id={id} className="input font-mono" rows={3} value={valor}
        style={{ WebkitTextSecurity: revelar ? "none" : "disc" } as CSSProperties}
        autoComplete="off" spellCheck={false} disabled={disabled} placeholder="Cole um código por linha"
        onChange={event => onChange(event.target.value)} />}
    </CampoComAcoes>
    <p className="mt-1 text-xs">Códigos de emergência fornecidos pela Shopify. Salve o perfil para guardá-los.</p>
  </div>;
}
