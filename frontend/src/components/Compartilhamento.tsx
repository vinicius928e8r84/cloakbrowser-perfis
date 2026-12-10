import { useEffect, useState } from "react";
import { Loader2 } from "lucide-react";
import { servidorApi, type ResultadoDoTeste } from "../lib/servidorApi";
import { EVENTO_DA_ENTRADA } from "../lib/entradaApi";
import { versaoCombinadaApi } from "../lib/versaoCombinadaApi";
import { AtualizacaoAutomatica } from "./AtualizacaoAutomatica";
import { PainelDoCompartilhamento } from "./PainelDoCompartilhamento";
import { VersaoCombinada } from "./VersaoCombinada";

const COR_DO_ESTADO: Record<ResultadoDoTeste["estado"], string> = {
  ok: "text-green-400",
  fora_da_rede: "text-amber-400",
  servidor_sem_resposta: "text-amber-400",
};

export function Compartilhamento() {
  const [endereco, setEndereco] = useState("");
  const [conta, setConta] = useState("");
  const [carregou, setCarregou] = useState(false);
  const [testando, setTestando] = useState(false);
  const [resultado, setResultado] = useState<ResultadoDoTeste | null>(null);
  const [erro, setErro] = useState<string | null>(null);
  const [ligado, setLigado] = useState(false);

  useEffect(() => {
    versaoCombinadaApi
      .lerOpcao()
      .then((opcao) => setLigado(opcao.ligado))
      .catch(() => setLigado(false));
  }, []);

  const mudarOpcao = async (valor: boolean) => {
    setErro(null);
    try {
      setLigado((await versaoCombinadaApi.gravarOpcao(valor)).ligado);
      window.dispatchEvent(new Event(EVENTO_DA_ENTRADA));
    } catch (err) {
      setErro(err instanceof Error ? err.message : "Não consegui guardar a opção.");
    }
  };

  useEffect(() => {
    servidorApi
      .ler()
      .then((config) => {
        setEndereco(config.endereco);
        setConta(config.conta);
      })
      .catch((err) =>
        setErro(err instanceof Error ? err.message : "Não consegui ler o servidor guardado."),
      )
      .finally(() => setCarregou(true));
  }, []);

  const testar = async () => {
    setTestando(true);
    setErro(null);
    setResultado(null);
    try {
      await servidorApi.gravar({ endereco: endereco.trim(), conta: conta.trim() });
      setResultado(await servidorApi.testarConexao());
    } catch (err) {
      setErro(err instanceof Error ? err.message : "Não consegui testar a conexão.");
    } finally {
      setTestando(false);
    }
  };

  const faltaPreencher = !endereco.trim() || !conta.trim();

  return (
    <div className="space-y-4">
      <h3 className="text-sm font-semibold">Compartilhamento</h3>

      <div>
        <label className="flex items-center gap-2 text-sm" htmlFor="compartilhamento-ligado">
          <input
            id="compartilhamento-ligado"
            type="checkbox"
            checked={ligado}
            onChange={(e) => mudarOpcao(e.target.checked)}
          />
          <span>Usar o compartilhamento neste Mac</span>
        </label>
        <p className="mt-1 text-xs text-gray-500">
          Desligado, o Manager funciona como sempre e não fala com o servidor. Ligue só para o teste com os
          dois Macs.
        </p>
      </div>

      <div>
        <label className="label" htmlFor="servidor-endereco">
          Endereço do servidor
        </label>
        <input
          id="servidor-endereco"
          className="input font-mono"
          autoComplete="off"
          spellCheck={false}
          disabled={!carregou}
          value={endereco}
          onChange={(e) => setEndereco(e.target.value)}
        />
        <p className="mt-1 text-xs text-gray-500">
          O nome do servidor na rede privada. Fica só neste Mac.
        </p>
      </div>

      <div>
        <label className="label" htmlFor="servidor-conta">
          Conta de arquivos
        </label>
        <input
          id="servidor-conta"
          className="input font-mono"
          autoComplete="off"
          spellCheck={false}
          disabled={!carregou}
          value={conta}
          onChange={(e) => setConta(e.target.value)}
        />
        <p className="mt-1 text-xs text-gray-500">
          A conta do servidor que guarda os perfis. Não tem senha: a entrada vem da rede privada.
        </p>
      </div>

      <div className="flex items-center gap-3">
        <button
          onClick={testar}
          disabled={!carregou || testando || faltaPreencher}
          className="btn-secondary flex items-center gap-1.5"
        >
          {testando && <Loader2 className="h-3.5 w-3.5 animate-spin" />}
          <span>Testar conexão</span>
        </button>
      </div>

      {resultado && (
        <p
          role="status"
          data-estado={resultado.estado}
          className={`text-xs ${COR_DO_ESTADO[resultado.estado]}`}
        >
          {resultado.mensagem}
        </p>
      )}
      {erro && (
        <p role="alert" className="text-xs text-red-400">
          {erro}
        </p>
      )}

      {ligado && <PainelDoCompartilhamento />}

      <VersaoCombinada key={ligado ? "ligado" : "desligado"} />

      {ligado && <AtualizacaoAutomatica />}
    </div>
  );
}
