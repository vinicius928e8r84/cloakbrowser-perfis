import { ChevronDown, ChevronRight } from "lucide-react";
import { useId, useState } from "react";
import type { UserInfo } from "../lib/api";
import { tema } from "../lib/temaClocap";
import { ModalDoPainel } from "./ModalDoPainel";

const documentos = [
  { campo: "ssn", nome: "SSN", descricao: "Número de Seguro Social" },
  { campo: "ein", nome: "EIN", descricao: "Número de identificação do empregador" },
] as const;

type Documento = typeof documentos[number];

function situacao(dados: UserInfo, campo: Documento["campo"]) {
  if (dados[campo]?.trim()) return "encontrado";
  return dados.documentos_procurados?.[campo] ? "não encontrado" : "ainda não procurado";
}

export function ProcessosDoPerfil({ userInfo, onChange, disabled }: {
  userInfo: UserInfo;
  onChange: (dados: UserInfo) => void;
  disabled?: boolean;
}) {
  const id = useId();
  const [detalhe, setDetalhe] = useState<Documento | null>(null);
  const [recolhido, setRecolhido] = useState(false);
  const concluidos = documentos.filter(({ campo }) => situacao(userInfo, campo) === "encontrado").length;
  const total = documentos.length;
  const listaId = id + "documentos";

  return (
    <section aria-label="Processos" className="processos-perfil">
      <div className="cabecalho-processos">
        <h3>Usuário</h3>
        <div>
          <span>{concluidos} de {total} documentos</span>
          <progress value={concluidos} max={total} aria-label="Documentos informados"
            aria-valuetext={`${concluidos} de ${total} concluídos`} />
          <button type="button" className="recolher-processos" aria-expanded={!recolhido} aria-controls={listaId}
            aria-label={recolhido ? "Mostrar documentos do usuário" : "Recolher documentos do usuário"}
            onClick={() => setRecolhido(!recolhido)}>
            {recolhido ? <ChevronRight size={16} aria-hidden="true" /> : <ChevronDown size={16} aria-hidden="true" />}
          </button>
        </div>
      </div>
      <ul id={listaId} className="ui-lista" aria-label="Documentos do usuário" hidden={recolhido}>
        {documentos.map(documento => {
          const estado = situacao(userInfo, documento.campo);
          return (
            <li key={documento.campo}>
              <button type="button" className="ui-linha documento-usuario" aria-haspopup="dialog" aria-describedby={id + documento.campo}
                aria-label={`Detalhes de ${documento.nome}`} onClick={() => setDetalhe(documento)}>
                <span className="nome-documento">
                  <span>{documento.nome}</span>
                  <span>{documento.descricao}</span>
                </span>
                <span id={id + documento.campo} className="estado-documento" data-informado={estado === "encontrado"}>
                  {estado === "encontrado" ? "Informado" : estado === "não encontrado" ? "Não encontrado" : "Pendente"}
                </span>
                <ChevronRight size={16} aria-hidden="true" />
              </button>
            </li>
          );
        })}
      </ul>
      {detalhe && <ModalDoPainel title={`Detalhes de ${detalhe.nome}`} className="modal-processo" tamanho="compacto" onClose={() => setDetalhe(null)}>
        <div className="corpo-modal">
          <p role="status">{detalhe.nome} {situacao(userInfo, detalhe.campo)}</p>
          <p>A busca consulta apenas os dados da seção Usuário deste perfil.</p>
        </div>
        <footer className="rodape-modal">
          <button type="button" className={tema.botaoSecundario} onClick={() => setDetalhe(null)}>Voltar</button>
          <button type="button" className={tema.botaoPrimario} disabled={disabled}
            onClick={() => onChange({ documentos_procurados: { ...userInfo.documentos_procurados, [detalhe.campo]: true } })}>
            Procurar {detalhe.nome}
          </button>
        </footer>
      </ModalDoPainel>}
    </section>
  );
}
