import { useCallback, useEffect, useState } from "react";
import { Loader2 } from "lucide-react";
import {
  compartilhamentoApi,
  type MacTirado,
  type SituacaoDoCompartilhamento,
} from "../lib/compartilhamentoApi";
import type { FolhaDeRecuperacao } from "../lib/entradaApi";
import { FolhaParaImprimir } from "./PassosDaEntrada";

function mensagemDoErro(err: unknown, padrao: string): string {
  return err instanceof Error ? err.message : padrao;
}

function dia(iso: string): string {
  const data = new Date(iso);
  return Number.isNaN(data.getTime()) ? "" : data.toLocaleDateString("pt-BR");
}

export function PainelDoCompartilhamento() {
  const [situacao, setSituacao] = useState<SituacaoDoCompartilhamento | null>(null);
  const [erro, setErro] = useState<string | null>(null);
  const [confirmando, setConfirmando] = useState<string | null>(null);
  const [tirado, setTirado] = useState<MacTirado | null>(null);
  const [pedindoSenha, setPedindoSenha] = useState(false);
  const [senhaDoMac, setSenhaDoMac] = useState("");
  const [folha, setFolha] = useState<FolhaDeRecuperacao | null>(null);

  const conferir = useCallback(async () => {
    try {
      setSituacao(await compartilhamentoApi.conferir());
    } catch (err) {
      setErro(mensagemDoErro(err, "Não consegui conferir o compartilhamento."));
    }
  }, []);

  useEffect(() => {
    conferir();
  }, [conferir]);

  const tirar = async (id: string) => {
    setErro(null);
    try {
      setTirado(await compartilhamentoApi.tirar(id));
      setConfirmando(null);
      await conferir();
    } catch (err) {
      setErro(mensagemDoErro(err, "Não consegui tirar esse Mac."));
    }
  };

  const imprimir = async () => {
    setErro(null);
    try {
      setFolha(await compartilhamentoApi.folha(senhaDoMac));
      setPedindoSenha(false);
      setTimeout(() => window.print(), 50);
    } catch (err) {
      setErro(mensagemDoErro(err, "Não consegui montar a folha."));
    } finally {
      setSenhaDoMac("");
    }
  };

  const dispensar = async () => {
    await compartilhamentoApi.dispensarAvisoDaSenha().catch(() => undefined);
    await conferir();
  };

  if (!situacao) {
    return erro ? (
      <p role="alert" className="text-xs text-red-400">
        {erro}
      </p>
    ) : (
      <p className="flex items-center gap-1.5 text-xs text-gray-500">
        <Loader2 className="h-3.5 w-3.5 animate-spin" />
        <span>Conferindo o servidor…</span>
      </p>
    );
  }
  if (!situacao.ligado) return null;

  return (
    <div className="space-y-4">
      {situacao.filevault === "desligado" && (
        <p className="text-xs text-amber-400">O FileVault deste Mac está desligado.</p>
      )}
      {situacao.servidor === false && (
        <p role="status" className="text-xs text-amber-400">
          {situacao.motivo}
        </p>
      )}
      {situacao.disco?.aviso && (
        <p role="alert" className="text-xs text-amber-400">
          {situacao.disco.aviso}
        </p>
      )}
      {situacao.senha_refeita && (
        <p role="status" className="flex items-center gap-3 text-xs text-amber-400">
          <span>{situacao.senha_refeita.mensagem}</span>
          <button onClick={dispensar} className="btn-secondary">
            Entendi
          </button>
        </p>
      )}

      <div>
        <h4 className="text-sm font-semibold">Macs que entraram</h4>
        {situacao.servidor !== false && !situacao.macs?.length && (
          <p className="mt-1 text-xs text-gray-500">Nenhum Mac concluiu a entrada ainda.</p>
        )}
        <ul className="mt-2 space-y-2">
          {(situacao.macs ?? []).map((mac) => (
            <li key={mac.id} className="rounded border border-border p-2 text-xs">
              <div className="flex items-center gap-3">
                <span className="font-medium text-gray-200">{mac.nome}</span>
                {mac.este && <span className="text-gray-500">este Mac</span>}
                <span className="text-gray-500">entrou em {dia(mac.desde)}</span>
                {mac.fora && (
                  <span className="rounded bg-surface-2 px-2 py-0.5 text-amber-400">
                    Fora{mac.fora_em ? ` desde ${dia(mac.fora_em)}` : ""}
                  </span>
                )}
                {!mac.este && !mac.fora && confirmando !== mac.id && (
                  <button
                    onClick={() => setConfirmando(mac.id)}
                    className="btn-secondary ml-auto"
                    aria-label={`Tirar um Mac: ${mac.nome}`}
                  >
                    Tirar um Mac
                  </button>
                )}
              </div>
              {confirmando === mac.id && (
                <div className="mt-2 space-y-2">
                  <p>
                    Marcar {mac.nome} como fora? O Manager só marca; quem tira o aparelho da rede privada é você.
                    Nenhum perfil é apagado.
                  </p>
                  <div className="flex gap-3">
                    <button onClick={() => tirar(mac.id)} className="btn-primary">
                      Marcar como fora
                    </button>
                    <button onClick={() => setConfirmando(null)} className="btn-secondary">
                      Cancelar
                    </button>
                  </div>
                </div>
              )}
            </li>
          ))}
        </ul>
        {tirado && (
          <p role="status" className="mt-2 text-xs text-amber-400">
            {tirado.instrucao}
          </p>
        )}
      </div>

      <div className="space-y-2">
        {!pedindoSenha && (
          <button onClick={() => setPedindoSenha(true)} className="btn-secondary">
            Imprimir a folha
          </button>
        )}
        {pedindoSenha && (
          <form
            className="space-y-2"
            onSubmit={(e) => {
              e.preventDefault();
              imprimir();
            }}
          >
            <label className="label" htmlFor="senha-do-mac">
              Senha deste Mac
            </label>
            <input
              id="senha-do-mac"
              type="password"
              className="input"
              autoComplete="off"
              value={senhaDoMac}
              onChange={(e) => setSenhaDoMac(e.target.value)}
            />
            <p className="text-xs text-gray-500">
              A folha leva a senha do restic. Por isso o Manager pede a senha que você usa para entrar neste Mac.
            </p>
            <div className="flex gap-3">
              <button type="submit" disabled={!senhaDoMac} className="btn-primary">
                Continuar
              </button>
              <button
                type="button"
                onClick={() => {
                  setPedindoSenha(false);
                  setSenhaDoMac("");
                }}
                className="btn-secondary"
              >
                Cancelar
              </button>
            </div>
          </form>
        )}
      </div>

      {folha && <FolhaParaImprimir folha={folha} />}
      {erro && (
        <p role="alert" className="text-xs text-red-400">
          {erro}
        </p>
      )}
    </div>
  );
}
