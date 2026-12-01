import { useCallback, useEffect, useState } from "react";
import { Loader2, X } from "lucide-react";
import { entradaApi, type ResumoDaEntrada, type SituacaoDaEntrada } from "../lib/entradaApi";
import {
  PassoNome,
  PassoPasta,
  PassoPerfis,
  PassoPronto,
  PassoSenha,
  PassoServidor,
  PassoVersoes,
} from "./PassosDaEntrada";

const PASSOS = [
  { id: "nome", titulo: "Nome do Mac" },
  { id: "pasta", titulo: "Pasta de dados" },
  { id: "servidor", titulo: "Servidor" },
  { id: "versoes", titulo: "Versões" },
  { id: "senha", titulo: "Senha do restic" },
  { id: "perfis", titulo: "Perfis" },
  { id: "pronto", titulo: "Pronto" },
] as const;

interface Props {
  situacao: SituacaoDaEntrada;
  onAgoraNao: () => void;
  onConcluida: () => void;
}

export function AssistenteDeEntrada({ situacao, onAgoraNao, onConcluida }: Props) {
  const [indice, setIndice] = useState(0);
  const [pronto, setPronto] = useState(false);
  const [nome, setNome] = useState(situacao.nome_do_mac);
  const [resumo, setResumo] = useState<ResumoDaEntrada | null>(null);
  const [ocupado, setOcupado] = useState(false);
  const [erro, setErro] = useState<string | null>(null);
  const passo = PASSOS[indice] ?? PASSOS[0];

  useEffect(() => {
    if (passo.id !== "perfis" && passo.id !== "pronto") return;
    setResumo(null);
    entradaApi
      .resumo()
      .then(setResumo)
      .catch((err) => setErro(err instanceof Error ? err.message : "Não consegui montar o resumo."));
  }, [passo.id]);

  const marcarPronto = useCallback((valor: boolean) => setPronto(valor), []);

  const continuar = async () => {
    setOcupado(true);
    setErro(null);
    try {
      if (passo.id === "nome") await entradaApi.gravarNome(nome);
      setPronto(false);
      setIndice((atual) => atual + 1);
    } catch (err) {
      setErro(err instanceof Error ? err.message : "Não consegui guardar.");
    } finally {
      setOcupado(false);
    }
  };

  const concluir = async () => {
    setOcupado(true);
    setErro(null);
    try {
      await entradaApi.concluir();
      onConcluida();
    } catch (err) {
      setErro(err instanceof Error ? err.message : "Não consegui concluir a entrada.");
    } finally {
      setOcupado(false);
    }
  };

  const propsDoPasso = { situacao, onPronto: marcarPronto };

  return (
    <div className="fixed inset-0 z-[60] flex items-center justify-center bg-black/60 p-4">
      <div
        role="dialog"
        aria-label="Entrada no compartilhamento"
        className="flex max-h-full w-full max-w-xl flex-col rounded-lg border border-border bg-surface-1 shadow-xl"
      >
        <div className="flex items-center justify-between border-b border-border px-4 py-3">
          <div>
            <h2 className="text-sm font-semibold">Entrada no compartilhamento</h2>
            <p className="text-xs text-gray-500">
              Passo {indice + 1} de {PASSOS.length}: {passo.titulo}
            </p>
          </div>
          <button onClick={onAgoraNao} className="text-gray-500 hover:text-gray-300" aria-label="Fechar" title="Agora não">
            <X className="h-4 w-4" />
          </button>
        </div>

        <div className="min-h-0 flex-1 overflow-y-auto p-4">
          {passo.id === "nome" && <PassoNome {...propsDoPasso} nome={nome} onNome={setNome} />}
          {passo.id === "pasta" && <PassoPasta {...propsDoPasso} />}
          {passo.id === "servidor" && <PassoServidor {...propsDoPasso} />}
          {passo.id === "versoes" && <PassoVersoes {...propsDoPasso} />}
          {passo.id === "senha" && <PassoSenha {...propsDoPasso} onPular={continuar} />}
          {passo.id === "perfis" && <PassoPerfis {...propsDoPasso} resumo={resumo} />}
          {passo.id === "pronto" && <PassoPronto resumo={resumo} />}
          {erro && (
            <p role="alert" className="mt-3 text-xs text-red-400">
              {erro}
            </p>
          )}
        </div>

        <div className="flex items-center justify-between gap-2 border-t border-border px-4 py-3">
          <button onClick={onAgoraNao} className="text-xs text-gray-500 hover:text-gray-300">
            Agora não
          </button>
          <div className="flex gap-2">
            {indice > 0 && passo.id !== "pronto" && (
              <button onClick={() => {
                  setPronto(false);
                  setIndice(indice - 1);
                }} disabled={ocupado} className="btn-secondary">
                Voltar
              </button>
            )}
            {passo.id === "pronto" ? (
              <button onClick={concluir} disabled={ocupado || !resumo} className="btn-primary flex items-center gap-1.5">
                {ocupado && <Loader2 className="h-3.5 w-3.5 animate-spin" />}
                <span>Ir para os perfis</span>
              </button>
            ) : (
              <button onClick={continuar} disabled={ocupado || !pronto} className="btn-primary flex items-center gap-1.5">
                {ocupado && <Loader2 className="h-3.5 w-3.5 animate-spin" />}
                <span>Continuar</span>
              </button>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
