import { ModalDoPainel } from "./ModalDoPainel";
import { useCallback, useEffect, useState } from "react";
import { Loader2 } from "lucide-react";
import { listasApi, type RespostaDasListas, type VersaoDaLista } from "../lib/listasApi";
import { dataEHora } from "../lib/listasLogica";
import { MudancasEmLinhas } from "./MudancasEmLinhas";

const LINHAS_POR_VERSAO = 6;

interface VersoesAnterioresProps {
  versaoDaTela: number;
  somenteLeitura: boolean;
  naoSalvas: number;
  onFechar: () => void;
  onVoltou: (resposta: RespostaDasListas, numero: number) => void;
}

function mensagemDoErro(err: unknown, padrao: string): string {
  return err instanceof Error ? err.message : padrao;
}

function aviso(naoSalvas: number): string {
  if (naoSalvas === 0) return "";
  return naoSalvas === 1
    ? " A mudança não salva que está na tela será descartada."
    : ` As ${naoSalvas} mudanças não salvas que estão na tela serão descartadas.`;
}

export function VersoesAnteriores({ versaoDaTela, somenteLeitura, naoSalvas, onFechar, onVoltou }: VersoesAnterioresProps) {
  const [versoes, setVersoes] = useState<VersaoDaLista[] | null>(null);
  const [erro, setErro] = useState<string | null>(null);
  const [escolhida, setEscolhida] = useState<number | null>(null);
  const [gravando, setGravando] = useState(false);

  const carregar = useCallback(() => {
    listasApi
      .versoes()
      .then((achadas) => setVersoes(achadas.versoes))
      .catch((err) => setErro(mensagemDoErro(err, "Não consegui ler as versões anteriores.")));
  }, []);

  useEffect(carregar, [carregar]);

  const voltar = async (numero: number) => {
    setGravando(true);
    setErro(null);
    try {
      onVoltou(await listasApi.voltar(numero, versaoDaTela), numero);
      carregar();
    } catch (err) {
      setErro(mensagemDoErro(err, "Não consegui voltar a essa versão."));
      carregar();
    } finally {
      setGravando(false);
      setEscolhida(null);
    }
  };

  return (
    <ModalDoPainel tamanho="amplo" title="Versões anteriores" onClose={() => { if (!gravando) onFechar(); }}>
    <aside aria-label="Versões anteriores" className="corpo-modal space-y-3">
      <p className="text-xs text-gray-500">
        Cada salvar é uma versão, guardada para sempre. “Voltar a esta” grava uma versão nova igual a ela; nada é apagado.
      </p>
      {erro && (
        <p role="alert" className="rounded border border-amber-500/30 bg-amber-500/10 px-3 py-2 text-xs text-amber-400">
          {erro}
        </p>
      )}
      {!versoes && !erro && <p className="text-xs text-gray-500">Carregando as versões…</p>}
      <ul className="space-y-2">
        {versoes?.map((v) => (
          <li key={v.versao} aria-label={`Versão ${v.versao}`} className="space-y-1.5 rounded border border-border bg-surface-2 p-2 text-xs">
            <div className="flex justify-between gap-2">
              <strong>Versão {v.versao}</strong>
              <span className="text-gray-500">
                {dataEHora(v.quando)} · {v.mac}
              </span>
            </div>
            {v.atual && <span className="text-green-400">a atual</span>}
            {v.primeira ? (
              <p className="text-gray-400">Primeira versão, com as sugestões do Manager</p>
            ) : v.mudancas.length === 0 ? (
              <p className="text-gray-400">Sem mudanças nas listas.</p>
            ) : (
              <MudancasEmLinhas mudancas={v.mudancas} limite={LINHAS_POR_VERSAO} />
            )}
            {!v.atual && !somenteLeitura && escolhida !== v.versao && (
              <button className="btn-secondary" disabled={gravando} onClick={() => setEscolhida(v.versao)}>
                Restaurar
              </button>
            )}
            {escolhida === v.versao && (
              <ModalDoPainel tamanho="compacto" title="Restaurar lista?" onClose={() => { if (!gravando) setEscolhida(null); }}>
                <div role="alertdialog" aria-label={`Restaurar versão ${v.versao}`}>
                  <div className="corpo-modal space-y-3 text-sm">
                    <p className="font-medium">Voltar à versão {v.versao}?</p>
                    <p className="text-gray-400">
                      As listas ficam como na versão {v.versao} e isso é gravado como uma versão nova. A versão de agora
                      continua guardada.{aviso(naoSalvas)}
                    </p>
                  </div>
                  <footer className="rodape-modal">
                    <button type="button" className="btn-secondary" disabled={gravando} onClick={() => setEscolhida(null)}>
                      Cancelar
                    </button>
                    <button type="button" className="btn-primary" disabled={gravando} onClick={() => voltar(v.versao)}>
                      {gravando && <Loader2 className="h-3.5 w-3.5 animate-spin" />}
                      <span>Restaurar</span>
                    </button>
                  </footer>
                </div>
              </ModalDoPainel>
            )}
          </li>
        ))}
      </ul>
    </aside>
    </ModalDoPainel>
  );
}
