import { useState, type ReactNode } from "react";
import {
  Activity,
  DatabaseBackup,
  GitBranch,
  HardDrive,
  KeyRound,
  Laptop,
  Network,
  Server,
  type LucideIcon,
} from "lucide-react";
import { ModalDoPainel } from "../src/components/ModalDoPainel";
import { tema } from "../src/lib/temaClocap";

export type Infra = {
  endereco: string;
  conectado: boolean;
  versao: string;
  anterior: string;
  maquinas: string[];
  gb: number;
  capacidade: number;
  latencia: number;
  disponibilidade: string;
  backups: string[];
};

type Acao =
  | "Servidor privado"
  | "Versão combinada"
  | "Computadores autorizados"
  | "Folha de recuperação"
  | "Monitoramento da API"
  | "Backups gerais";

function Linha({
  icone: Icon,
  titulo,
  cor,
  detalhe,
  children,
}: {
  icone: LucideIcon;
  titulo: string;
  cor?: string;
  detalhe: ReactNode;
  children?: ReactNode;
}) {
  return (
    <div className="ui-linha">
      <span className="icone-tile" data-cor={cor}>
        <Icon size={19} />
      </span>
      <span>
        {titulo}
        <small>{detalhe}</small>
      </span>
      {children}
    </div>
  );
}

export function Administracao({ dados }: { dados: Infra }) {
  const [modal, abrir] = useState<Acao | null>(null);
  const [endereco, salvar] = useState(dados.endereco);
  const [versao, combinar] = useState(dados.versao);
  const [maquinas, autorizar] = useState(dados.maquinas);
  const [backups, guardar] = useState(dados.backups);
  const [selecionado, selecionar] = useState("");
  const [rascunho, editar] = useState(dados.endereco);
  const [permitidas, escolher] = useState(dados.maquinas);
  const [aviso, informar] = useState("");
  const fechar = () => abrir(null);
  function acao(nome: Acao, texto: string) {
    return (
      <button
        type="button"
        className={tema.botaoSecundario}
        aria-haspopup="dialog"
        onClick={() => {
          informar("");
          selecionar(versao);
          editar(endereco);
          escolher(maquinas);
          abrir(nome);
        }}
      >
        {texto}
      </button>
    );
  }
  const editando =
    modal === "Servidor privado" || modal === "Versão combinada" || modal === "Computadores autorizados";
  function aplicar() {
    if (modal === "Servidor privado") salvar(rascunho.trim());
    if (modal === "Versão combinada") combinar(selecionado);
    if (modal === "Computadores autorizados") autorizar(permitidas);
    fechar();
  }
  return (
    <section className="previa-admin" aria-label="Administração do servidor">
      <header className="previa-titulo">
        <h2 className="ui-titulo-ajuste">Administração do servidor</h2>
        <span className="etiqueta-painel previa-rede" data-ativo={dados.conectado}>
          <Network size={14} />
          Tailscale {dados.conectado ? "conectado" : "desconectado"}
        </span>
      </header>
      <div className="ui-lista previa-painel">
        <Linha icone={Server} titulo="Servidor privado" detalhe={endereco}>
          {acao("Servidor privado", "Configurar")}
        </Linha>
        <Linha
          icone={GitBranch}
          cor="1"
          titulo="Versão combinada"
          detalhe={"Versão " + versao + " em uso na rede privada"}
        >
          {acao("Versão combinada", "Conferir")}
        </Linha>
        <Linha icone={Laptop} titulo="Computadores autorizados" detalhe={maquinas.length + " na rede privada"}>
          {acao("Computadores autorizados", "Gerenciar")}
        </Linha>
        <Linha icone={KeyRound} cor="3" titulo="Folha de recuperação" detalhe="Dados de acesso ao backup">
          {acao("Folha de recuperação", "Ver folha")}
        </Linha>
      </div>
      <div className="ui-lista previa-painel">
        <Linha
          icone={HardDrive}
          titulo="Armazenamento do servidor"
          detalhe={dados.gb + " GB de " + dados.capacidade + " GB utilizados"}
        >
          <progress max={dados.capacidade} value={dados.gb} aria-label="Uso total do servidor" />
        </Linha>
        <Linha
          icone={Activity}
          cor="2"
          titulo="Monitoramento da API"
          detalhe={"Online · Tempo de resposta de " + dados.latencia + " ms"}
        >
          {acao("Monitoramento da API", "Ver detalhes")}
        </Linha>
        <Linha icone={DatabaseBackup} cor="1" titulo="Backups gerais" detalhe={backups[0]}>
          {acao("Backups gerais", "Gerenciar backups")}
        </Linha>
      </div>
      {modal && (
        <ModalDoPainel
          title={modal}
          tamanho={modal === "Servidor privado" || modal === "Versão combinada" ? "compacto" : "padrao"}
          onClose={fechar}
        >
          <form
            onSubmit={(event) => {
              event.preventDefault();
              if (editando) aplicar();
            }}
          >
            <div className="corpo-modal campos-modal previa-detalhes">
              <p className="ui-contexto-ajuste">Simulação com dados de exemplo. As ações ficam só nesta tela.</p>
              {modal === "Servidor privado" && (
                <label className={tema.rotulo}>
                  <span className="label">Endereço do servidor</span>
                  <input
                    className={tema.campo}
                    required
                    pattern="[^\s\/]+"
                    maxLength={90}
                    value={rascunho}
                    onChange={(event) => editar(event.target.value)}
                    autoComplete="off"
                  />
                </label>
              )}
              {modal === "Versão combinada" && (
                <label className={tema.rotulo}>
                  <span className="label">Versão usada pelos computadores</span>
                  <select
                    className={tema.campo}
                    value={selecionado}
                    onChange={(event) => selecionar(event.target.value)}
                  >
                    {[dados.versao, dados.anterior].map((v) => (
                      <option key={v}>{v}</option>
                    ))}
                  </select>
                </label>
              )}
              {modal === "Computadores autorizados" && (
                <div className="ui-lista">
                  {dados.maquinas.map((nome) => (
                    <label key={nome} className="ui-linha">
                      <Laptop size={18} />
                      <span className="flex-1">{nome}</span>
                      <input
                        type="checkbox"
                        role="switch"
                        checked={permitidas.includes(nome)}
                        onChange={(event) =>
                          escolher(
                            event.target.checked ? [...permitidas, nome] : permitidas.filter((m) => m !== nome),
                          )
                        }
                      />
                    </label>
                  ))}
                </div>
              )}
              {modal === "Folha de recuperação" && (
                <div className="ui-lista">
                  <Linha icone={Server} titulo="Destino do backup" detalhe={endereco} />
                  <Linha icone={KeyRound} titulo="Chave de recuperação" detalhe="Oculta nesta demonstração" />
                </div>
              )}
              {modal === "Monitoramento da API" && (
                <div className="ui-lista">
                  <Linha
                    icone={Activity}
                    titulo="Disponibilidade nas últimas 24 horas"
                    detalhe={dados.disponibilidade}
                  />
                  <Linha icone={Network} titulo="Tempo de resposta" detalhe={dados.latencia + " ms"} />
                </div>
              )}
              {modal === "Backups gerais" && (
                <div className="ui-lista">
                  {backups.map((data, i) => (
                    <Linha key={i} icone={DatabaseBackup} titulo={data} detalhe="Backup completo">
                      <button
                        type="button"
                        className={tema.botaoSecundario}
                        onClick={() => informar("Restauração simulada · " + data)}
                      >
                        Restaurar
                      </button>
                    </Linha>
                  ))}
                </div>
              )}
              {aviso && <p role="status">{aviso}</p>}
            </div>
            {modal === "Backups gerais" && (
              <footer className="rodape-modal">
                <button
                  type="button"
                  className={tema.botaoPrimario}
                  onClick={() => {
                    guardar(["Hoje às " + new Date().toLocaleTimeString("pt-BR"), ...backups]);
                    informar("Backup simulado.");
                  }}
                >
                  Criar backup de teste
                </button>
              </footer>
            )}
            {editando && (
              <footer className="rodape-modal">
                <button type="button" className={tema.botaoSecundario} onClick={fechar}>
                  Cancelar
                </button>
                <button type="submit" className={tema.botaoPrimario}>
                  Salvar na prévia
                </button>
              </footer>
            )}
          </form>
        </ModalDoPainel>
      )}
    </section>
  );
}
