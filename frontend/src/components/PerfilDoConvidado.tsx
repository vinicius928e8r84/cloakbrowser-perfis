import { useState } from "react";
import { Copy } from "lucide-react";
import { tema } from "../lib/temaClocap";
import { ModalDoPainel } from "./ModalDoPainel";

export type IdentificacaoConvite = { nome?: string; email?: string; papel?: string };

function Identificacao({ pessoa }: { pessoa: IdentificacaoConvite }) {
  const patente = pessoa.papel === "fundador" ? "Fundador" : pessoa.papel === "admin" ? "Admin" : "Usuário";
  return <dl className="grid grid-cols-[auto_1fr] gap-x-4 gap-y-2 text-sm">
    <dt>Nome</dt><dd className="break-words font-medium">{pessoa.nome}</dd>
    <dt>E-mail</dt><dd className="break-all font-medium">{pessoa.email || "Não informado"}</dd>
    <dt>Patente</dt><dd className="font-medium">{patente}</dd>
  </dl>;
}

export function PerfilDoConvidado({ convite, fechar }: {
  convite: IdentificacaoConvite & { codigo?: string | null; convidadoPor?: IdentificacaoConvite | null };
  fechar: () => void;
}) {
  const [aviso, setAviso] = useState("");
  async function copiar(codigo: string) {
    try {
      await navigator.clipboard.writeText(codigo);
      setAviso("Código copiado.");
    } catch {
      setAviso("Selecione o código para copiá-lo manualmente.");
    }
  }
  return <ModalDoPainel title="Perfil do convidado" onClose={fechar}>
    <div className="corpo-modal space-y-4">
      <Identificacao pessoa={convite} />
      <div>
        <h3 className="text-sm font-semibold">Código de convite</h3>
        {convite.codigo ? <div className="flex items-center gap-2">
          <code className="select-all">{convite.codigo}</code>
          <button type="button" aria-label="Copiar código" className={tema.botaoIcone} onClick={() => void copiar(convite.codigo!)}><Copy size={16} /></button>
        </div> : <p className="text-sm">Código indisponível.</p>}
        {aviso && <p role="status" className="text-sm">{aviso}</p>}
      </div>
      <section className="space-y-2 border-t border-[#eaecf0] pt-4">
        <h3 className="font-semibold">Quem convidou</h3>
        {convite.convidadoPor ? <Identificacao pessoa={convite.convidadoPor} /> : <p className="text-sm">Sem registro de quem convidou.</p>}
      </section>
    </div>
  </ModalDoPainel>;
}
