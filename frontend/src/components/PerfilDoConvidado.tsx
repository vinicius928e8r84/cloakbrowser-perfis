import { useAvisoDeCopia } from "../hooks/useAvisoDeCopia";
import { rotuloDoPapel } from "../lib/papeisDaConta";
import { BarraComAcoes } from "./CampoComAcoes";
import { BotaoDeCopia } from "./AcoesDoCampo";
import { ModalDoPainel } from "./ModalDoPainel";

const codigoCopiado = "Código copiado.";

export type IdentificacaoConvite = { nome?: string; email?: string; papel?: string };

function Identificacao({ pessoa }: { pessoa: IdentificacaoConvite }) {
  const patente = rotuloDoPapel(pessoa.papel);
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
  const [aviso, setAviso] = useAvisoDeCopia("");
  async function copiar(codigo: string) {
    try {
      await navigator.clipboard.writeText(codigo);
      setAviso(codigoCopiado, true);
    } catch {
      setAviso("Selecione o código para copiá-lo manualmente.");
    }
  }
  return <ModalDoPainel title="Perfil do convidado" onClose={fechar}>
    <div className="corpo-modal space-y-4">
      <Identificacao pessoa={convite} />
      <div>
        <h3 className="text-sm font-semibold">Código de convite</h3>
        {convite.codigo ? <BarraComAcoes acoes={
          <BotaoDeCopia rotulo="Copiar código" copiado={aviso === codigoCopiado} onClick={() => void copiar(convite.codigo!)} />
        }>
          <code className="input block select-all break-all">{convite.codigo}</code>
        </BarraComAcoes> : <p className="text-sm">Código indisponível.</p>}
        {aviso && <p role="status" className="text-sm">{aviso}</p>}
      </div>
      <section className="space-y-2 border-t border-[#eaecf0] pt-4">
        <h3 className="font-semibold">Quem convidou</h3>
        {convite.convidadoPor ? <Identificacao pessoa={convite.convidadoPor} /> : <p className="text-sm">Sem registro de quem convidou.</p>}
      </section>
    </div>
  </ModalDoPainel>;
}
