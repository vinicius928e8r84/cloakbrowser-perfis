import { useEffect, useState } from "react";
import { createPortal } from "react-dom";
import { Loader2 } from "lucide-react";
import { entradaApi, type FolhaDeRecuperacao, type ResumoDaEntrada, type SituacaoDaEntrada } from "../lib/entradaApi";
import { servidorApi, type ResultadoDoTeste } from "../lib/servidorApi";
import type { ConferenciaDeVersao } from "../lib/versaoCombinadaApi";
import { useMoverPasta } from "./useMoverPasta";
import { VersaoCombinada } from "./VersaoCombinada";

export interface PropsDoPasso {
  situacao: SituacaoDaEntrada;
  onPronto: (pronto: boolean) => void;
}

function mensagemDoErro(err: unknown, padrao: string): string {
  return err instanceof Error ? err.message : padrao;
}

export function PassoNome({ situacao, onPronto, nome, onNome }: PropsDoPasso & { nome: string; onNome: (n: string) => void }) {
  useEffect(() => onPronto(nome.trim().length > 0), [nome, onPronto]);
  return (
    <div className="space-y-2">
      <label className="label" htmlFor="entrada-nome">
        Nome deste Mac
      </label>
      <input
        id="entrada-nome"
        className="input"
        value={nome}
        maxLength={60}
        onChange={(e) => onNome(e.target.value)}
        placeholder={situacao.nome_do_mac}
      />
      <p className="text-xs text-gray-500">
        É o nome que o outro Mac vai ver no cadeado de um perfil que está em uso aqui. O padrão é o nome do computador.
      </p>
    </div>
  );
}

export function PassoPasta({ situacao, onPronto }: PropsDoPasso) {
  const { folder, busy, error, moved, move } = useMoverPasta();
  const parada = !folder || folder.blocked;
  useEffect(() => onPronto(!parada), [parada, onPronto]);
  return (
    <div className="space-y-3 text-xs">
      <p>
        Pasta de dados: <span className="font-mono">{folder?.path ?? "…"}</span>
      </p>
      {folder && !folder.blocked && (
        <p role="status" className="text-green-400">
          A pasta de dados está fora de nuvem e de rede. Senhas e cookies não saem deste Mac.
        </p>
      )}
      {folder?.blocked && (
        <div role="alert" className="space-y-2 text-red-300">
          <p>{folder.message}</p>
          {moved ? (
            <p role="status" className="text-green-300">
              {moved.message}
            </p>
          ) : (
            <button
              onClick={() => move()}
              disabled={busy || folder.pinned_by_env}
              className="btn-primary flex items-center gap-1.5 disabled:opacity-50"
            >
              {busy && <Loader2 className="h-3.5 w-3.5 animate-spin" />}
              <span>{busy ? "Copiando e conferindo…" : "Mover a pasta de dados"}</span>
            </button>
          )}
          {error && <p>{error}</p>}
        </div>
      )}
      {situacao.filevault === "desligado" && (
        <p role="status" className="text-amber-400">
          O FileVault deste Mac está desligado. Quem pegar o disco lê senhas e cookies dos perfis. Ligue em Ajustes do Sistema ›
          Privacidade e Segurança › FileVault. Isso não bloqueia a entrada.
        </p>
      )}
      <p className="text-gray-500">
        Se você usa Time Machine, ligue a criptografia do backup: sem ela, as senhas e os cookies vão sem proteção para o disco de backup.
      </p>
    </div>
  );
}

export function PassoServidor({ onPronto }: PropsDoPasso) {
  const [endereco, setEndereco] = useState("");
  const [conta, setConta] = useState("");
  const [carregou, setCarregou] = useState(false);
  const [testando, setTestando] = useState(false);
  const [resultado, setResultado] = useState<ResultadoDoTeste | null>(null);
  const [erro, setErro] = useState<string | null>(null);

  useEffect(() => {
    servidorApi
      .ler()
      .then((config) => {
        setEndereco(config.endereco);
        setConta(config.conta);
      })
      .catch((err) => setErro(mensagemDoErro(err, "Não consegui ler o servidor guardado.")))
      .finally(() => setCarregou(true));
  }, []);

  useEffect(() => onPronto(resultado?.estado === "ok"), [resultado, onPronto]);

  const testar = async () => {
    setTestando(true);
    setErro(null);
    setResultado(null);
    try {
      await servidorApi.gravar({ endereco: endereco.trim(), conta: conta.trim() });
      setResultado(await servidorApi.testarConexao());
    } catch (err) {
      setErro(mensagemDoErro(err, "Não consegui testar a conexão."));
    } finally {
      setTestando(false);
    }
  };

  return (
    <div className="space-y-3">
      <div>
        <label className="label" htmlFor="entrada-endereco">
          Endereço do servidor
        </label>
        <input
          id="entrada-endereco"
          className="input font-mono"
          autoComplete="off"
          spellCheck={false}
          disabled={!carregou}
          value={endereco}
          onChange={(e) => setEndereco(e.target.value)}
        />
      </div>
      <div>
        <label className="label" htmlFor="entrada-conta">
          Conta de arquivos
        </label>
        <input
          id="entrada-conta"
          className="input font-mono"
          autoComplete="off"
          spellCheck={false}
          disabled={!carregou}
          value={conta}
          onChange={(e) => setConta(e.target.value)}
        />
        <p className="mt-1 text-xs text-gray-500">Não tem senha: a entrada vem do login da rede privada.</p>
      </div>
      <button
        onClick={testar}
        disabled={!carregou || testando || !endereco.trim() || !conta.trim()}
        className="btn-secondary flex items-center gap-1.5"
      >
        {testando && <Loader2 className="h-3.5 w-3.5 animate-spin" />}
        <span>Testar conexão</span>
      </button>
      {resultado && (
        <p role="status" data-estado={resultado.estado} className={`text-xs ${resultado.estado === "ok" ? "text-green-400" : "text-amber-400"}`}>
          {resultado.mensagem}
        </p>
      )}
      {erro && (
        <p role="alert" className="text-xs text-red-400">
          {erro}
        </p>
      )}
    </div>
  );
}

export function PassoVersoes({ onPronto }: PropsDoPasso) {
  const [conferencia, setConferencia] = useState<ConferenciaDeVersao | null>(null);
  const [tentativa, setTentativa] = useState(0);
  const parada = !conferencia || conferencia.estado === "difere" || conferencia.estado === "sem_servidor";
  useEffect(() => onPronto(!parada), [parada, onPronto]);
  const conferirDeNovo = () => {
    setConferencia(null);
    setTentativa((atual) => atual + 1);
  };
  return (
    <div className="space-y-3">
      <VersaoCombinada key={tentativa} onConferencia={setConferencia} />
      {conferencia?.estado === "sem_servidor" && (
        <div role="alert" className="space-y-2 text-xs text-amber-300">
          <p>
            O servidor não respondeu. A versão combinada e a senha do restic ficam no servidor, então a entrada espera por ele. Quando ele
            voltar, confira de novo. Se preferir, use "Agora não" e termine a entrada depois pela faixa: nada deste Mac é apagado.
          </p>
          <button onClick={conferirDeNovo} className="btn-secondary">
            Conferir de novo
          </button>
        </div>
      )}
      {conferencia?.estado === "difere" && (
        <p role="alert" className="text-xs text-red-300">
          Este Mac não está na versão combinada. Iguale a versão antes de continuar.
        </p>
      )}
      {conferencia?.estado === "sem_combinada" && (
        <p className="text-xs text-gray-500">
          Se este for o primeiro Mac, combine a versão depois de testar. Você pode continuar agora.
        </p>
      )}
    </div>
  );
}

export function FolhaParaImprimir({ folha }: { folha: FolhaDeRecuperacao }) {
  return createPortal(
    <section id="folha-impressa" className="hidden bg-white p-8 text-black print:block">
      <style>{"@media print { #root { display: none !important; } }"}</style>
      <h1 className="text-xl font-bold">Folha de recuperação do CloakBrowser Manager</h1>
      <p className="mt-4">Guarde esta folha num lugar seguro, fora do computador.</p>
      <dl className="mt-4 space-y-2 font-mono text-sm">
        <div>
          <dt className="font-sans font-semibold">Senha do restic</dt>
          <dd>{folha.senha_do_restic}</dd>
        </div>
        <div>
          <dt className="font-sans font-semibold">Endereço do servidor</dt>
          <dd>{folha.endereco}</dd>
        </div>
        <div>
          <dt className="font-sans font-semibold">Conta de arquivos</dt>
          <dd>{folha.conta}</dd>
        </div>
      </dl>
    </section>,
    document.body,
  );
}

export function PassoSenha({ situacao, onPronto, onPular }: PropsDoPasso & { onPular: () => void }) {
  const [papel, setPapel] = useState<"primeiro" | "outro" | null>(situacao.senha_neste_mac ? situacao.papel : null);
  const [trabalhando, setTrabalhando] = useState(false);
  const [folha, setFolha] = useState<FolhaDeRecuperacao | null>(null);
  const [erro, setErro] = useState<string | null>(null);

  useEffect(() => onPronto(papel !== null), [papel, onPronto]);

  const conferir = async () => {
    setTrabalhando(true);
    setErro(null);
    try {
      setPapel((await entradaApi.juntarSenha()).papel);
    } catch (err) {
      setErro(mensagemDoErro(err, "Não consegui conferir o servidor."));
    } finally {
      setTrabalhando(false);
    }
  };

  const imprimir = async () => {
    setErro(null);
    try {
      setFolha(await entradaApi.folha());
      setTimeout(() => window.print(), 50);
    } catch (err) {
      setErro(mensagemDoErro(err, "Não consegui montar a folha."));
    }
  };

  return (
    <div className="space-y-3 text-xs">
      {papel === null && (
        <>
          <p>
            O Manager olha o servidor. Se ele estiver vazio, este é o primeiro Mac: o Manager cria a senha do restic e guarda no servidor e no
            Keychain deste Mac. Se já tiver perfis, este é o outro Mac: o Manager lê a senha do servidor e guarda no Keychain. Você não digita nada.
          </p>
          <button onClick={conferir} disabled={trabalhando} className="btn-primary flex items-center gap-1.5">
            {trabalhando && <Loader2 className="h-3.5 w-3.5 animate-spin" />}
            <span>Conferir o servidor</span>
          </button>
        </>
      )}
      {papel === "primeiro" && (
        <>
          <p role="status" className="text-green-400">
            Este é o primeiro Mac. Criei a senha do restic e guardei no servidor e no Keychain deste Mac.
          </p>
          <p>A folha de recuperação leva a senha do restic, o endereço do servidor e a conta de arquivos. Imprima e guarde fora do computador, ou pule.</p>
          <div className="flex gap-3">
            <button onClick={imprimir} className="btn-secondary">
              Imprimir a folha
            </button>
            <button onClick={onPular} className="btn-secondary">
              Pular
            </button>
          </div>
        </>
      )}
      {papel === "outro" && (
        <p role="status" className="text-green-400">
          Este é o outro Mac. Li a senha do restic no servidor e guardei no Keychain deste Mac, sem você digitar nada.
        </p>
      )}
      {folha && <FolhaParaImprimir folha={folha} />}
      {erro && (
        <p role="alert" className="text-red-400">
          {erro}
        </p>
      )}
    </div>
  );
}

export function PassoPerfis({ onPronto, resumo }: PropsDoPasso & { resumo: ResumoDaEntrada | null }) {
  useEffect(() => onPronto(resumo !== null), [resumo, onPronto]);
  if (!resumo) return <p className="text-xs text-gray-500">Contando os perfis…</p>;
  return (
    <div className="space-y-2 text-xs">
      <p>
        Este Mac tem <strong>{resumo.perfis_neste_mac}</strong> {resumo.perfis_neste_mac === 1 ? "perfil" : "perfis"}.
      </p>
      <p className="text-gray-500">
        Eles continuam aqui e nada é apagado. Ao terminar a entrada, eles sobem por trás para o servidor, um de cada vez, e você pode seguir usando o Mac.
      </p>
    </div>
  );
}

export function PassoPronto({ resumo }: { resumo: ResumoDaEntrada | null }) {
  if (!resumo) return <p className="text-xs text-gray-500">Juntando o resumo…</p>;
  const versao = resumo.versao;
  return (
    <div className="space-y-3">
      <p role="status" className="text-sm text-green-400">
        Pronto: este Mac entrou no compartilhamento.
      </p>
      <dl className="grid grid-cols-[auto,1fr] gap-x-4 gap-y-1 text-xs">
        <dt className="text-gray-500">Nome do Mac</dt>
        <dd>{resumo.nome_do_mac}</dd>
        <dt className="text-gray-500">Servidor</dt>
        <dd>{resumo.servidor.conectado ? "conectado" : "sem resposta agora"}</dd>
        <dt className="text-gray-500">Versão combinada</dt>
        <dd>{versao.mensagem}</dd>
        <dt className="text-gray-500">Perfis subindo</dt>
        <dd>
          {resumo.perfis_subindo === 0
            ? "nenhum"
            : `${resumo.perfis_subindo} ${resumo.perfis_subindo === 1 ? "perfil sobe" : "perfis sobem"} por trás depois que você entrar`}
        </dd>
        <dt className="text-gray-500">Perfis do outro Mac</dt>
        <dd>ainda não aparecem aqui</dd>
      </dl>
    </div>
  );
}
