import { useCallback, useEffect, useState } from "react";
import { Loader2 } from "lucide-react";
import { api } from "../lib/api";
import {
  versaoCombinadaApi,
  type ConferenciaDeVersao,
  type NovidadesDeVersao,
} from "../lib/versaoCombinadaApi";

const AVISO_DE_VOLTA =
  "A versão combinada é mais nova do que a deste Mac. Perfis abertos na versão nova podem não abrir na antiga.";

const COR_DO_ESTADO: Record<ConferenciaDeVersao["estado"], string> = {
  desligado: "text-gray-400",
  sem_servidor: "text-amber-400",
  sem_combinada: "text-amber-400",
  sem_chave: "text-amber-400",
  igual: "text-green-400",
  difere: "text-red-400",
};

function mensagemDoErro(err: unknown, padrao: string): string {
  return err instanceof Error ? err.message : padrao;
}

interface VersaoCombinadaProps {
  onConferencia?: (conferencia: ConferenciaDeVersao) => void;
}

export function VersaoCombinada({ onConferencia }: VersaoCombinadaProps = {}) {
  const [conferencia, setConferencia] = useState<ConferenciaDeVersao | null>(null);
  const [novidades, setNovidades] = useState<NovidadesDeVersao | null>(null);
  const [ocupado, setOcupado] = useState<"combinar" | "baixar" | null>(null);
  const [confirmando, setConfirmando] = useState(false);
  const [erro, setErro] = useState<string | null>(null);

  const conferir = useCallback(async () => {
    try {
      const atual = await versaoCombinadaApi.conferir();
      setConferencia(atual);
      onConferencia?.(atual);
    } catch (err) {
      setErro(mensagemDoErro(err, "Não consegui conferir a versão combinada."));
    }
  }, [onConferencia]);

  useEffect(() => {
    conferir();
    versaoCombinadaApi
      .novidades()
      .then(setNovidades)
      .catch(() => setNovidades(null));
  }, [conferir]);

  const rodar = async (qual: "combinar" | "baixar", acao: () => Promise<ConferenciaDeVersao>) => {
    setOcupado(qual);
    setErro(null);
    try {
      const atual = await acao();
      setConferencia(atual);
      onConferencia?.(atual);
      setConfirmando(false);
    } catch (err) {
      setErro(mensagemDoErro(err, "Não consegui concluir."));
    } finally {
      setOcupado(null);
    }
  };

  const combinar = () => {
    if (conferencia?.volta && !confirmando) {
      setConfirmando(true);
      return;
    }
    rodar("combinar", () => versaoCombinadaApi.combinar(confirmando));
  };

  if (!conferencia) {
    return erro ? (
      <p role="alert" className="text-xs text-red-400">
        {erro}
      </p>
    ) : null;
  }
  if (conferencia.estado === "desligado") return null;

  const atrasado = novidades?.navegador_atrasado;
  const navegador = conferencia.pecas.find((p) => p.peca === "navegador");
  const manager = conferencia.pecas.find((p) => p.peca === "manager");
  const podeCombinar =
    conferencia.estado !== "sem_servidor" && conferencia.estado !== "sem_chave" && !ocupado;

  return (
    <div className="space-y-3 border-t border-gray-800 pt-4">
      <h3 className="text-sm font-semibold">Versão combinada</h3>

      <dl className="grid grid-cols-[auto,1fr] gap-x-4 gap-y-1 text-xs">
        <dt className="text-gray-500">Manager deste Mac</dt>
        <dd className="font-mono">{conferencia.local.manager}</dd>
        <dt className="text-gray-500">Navegador deste Mac</dt>
        <dd className="font-mono">{conferencia.local.navegador ?? "nenhum baixado"}</dd>
        {conferencia.combinada && (
          <>
            <dt className="text-gray-500">Combinada</dt>
            <dd className="font-mono">
              Manager {conferencia.combinada.manager} · navegador {conferencia.combinada.navegador}
              <span className="font-sans text-gray-500"> (por {conferencia.combinada.por})</span>
            </dd>
          </>
        )}
      </dl>

      <p role="status" data-estado={conferencia.estado} className={`text-xs ${COR_DO_ESTADO[conferencia.estado]}`}>
        {conferencia.mensagem}
      </p>

      {confirmando && (
        <p role="alert" className="text-xs text-amber-400">
          {AVISO_DE_VOLTA}
        </p>
      )}

      <div className="flex flex-wrap items-center gap-3">
        <button onClick={combinar} disabled={!podeCombinar} className="btn-secondary flex items-center gap-1.5">
          {ocupado === "combinar" && <Loader2 className="h-3.5 w-3.5 animate-spin" />}
          <span>{confirmando ? "Combinar mesmo assim" : "Combinar esta versão"}</span>
        </button>
        {confirmando && (
          <button onClick={() => setConfirmando(false)} className="btn-secondary">
            Cancelar
          </button>
        )}
        {navegador?.acao === "baixar_navegador" && (
          <button
            onClick={() => rodar("baixar", versaoCombinadaApi.baixarNavegador)}
            disabled={!!ocupado}
            className="btn-secondary flex items-center gap-1.5"
          >
            {ocupado === "baixar" && <Loader2 className="h-3.5 w-3.5 animate-spin" />}
            <span>Baixar a versão combinada</span>
          </button>
        )}
        {manager?.url && (
          <button onClick={() => api.openExternal(manager.url!).catch(() => {})} className="btn-secondary">
            Baixar o Manager combinado
          </button>
        )}
      </div>

      {novidades?.navegador_novo && (
        <p role="status" className="text-xs text-gray-300">
          Há um navegador novo do CloakBrowser ({novidades.navegador_novo}). O navegador deste Mac só muda
          para a versão combinada.
        </p>
      )}
      {atrasado?.aviso && (
        <p role="alert" data-aviso="navegador-velho" className="text-xs text-amber-400">
          O navegador combinado ({atrasado.combinada}) está há {atrasado.dias} dias atrás do mais novo da
          chave Pro ({atrasado.ultimo}).{" "}
          {atrasado.este_mac_tem_o_novo
            ? 'Este Mac já tem o novo: teste e use "Combinar esta versão".'
            : 'Quando um Mac tiver o novo e for testado, use "Combinar esta versão" nele.'}
        </p>
      )}
      {novidades?.manager_novo && (
        <p role="status" className="text-xs text-gray-300">
          Há um Manager novo ({novidades.manager_novo}). Com a atualização automática ligada, ele entra
          sozinho quando os perfis fecharem.
          {novidades.url_do_manager && (
            <button
              onClick={() => api.openExternal(novidades.url_do_manager!).catch(() => {})}
              className="ml-2 underline"
            >
              Ver a versão no GitHub
            </button>
          )}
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
