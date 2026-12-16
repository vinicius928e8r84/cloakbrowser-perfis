import { ModalDoPainel } from "./ModalDoPainel";
import { useCallback, useEffect, useState } from "react";
import { Loader2 } from "lucide-react";
import { tema } from "../lib/temaClocap";
import { ApiError } from "../lib/api";
import {
  listasApi,
  type ListaDoPais,
  type ListasComuns,
  type RespostaDasListas,
} from "../lib/listasApi";
import {
  PAISES,
  contarMudancas,
  copiar,
  copiarLista,
  dataEHora,
  estaVazia,
  horaDe,
  listaVazia,
  listarMudancas,
  nomeDoPais,
} from "../lib/listasLogica";
import { loteApi } from "../lib/loteApi";
import { AvisoDoOutroMac, type ConflitoDeSalvar } from "./AvisoDoOutroMac";
import { TabelaDaLista } from "./TabelaDaLista";
import { VersoesAnteriores } from "./VersoesAnteriores";

function mensagemDoErro(err: unknown, padrao: string): string {
  return err instanceof Error ? err.message : padrao;
}

function contagem(lista: ListaDoPais | undefined): string {
  return lista ? `${lista.sites.length} · ${lista.buscas.length}` : "usa a geral";
}

export function ListasDeAquecimento() {
  const [resposta, setResposta] = useState<RespostaDasListas | null>(null);
  const [tela, setTela] = useState<ListasComuns | null>(null);
  const [pais, setPais] = useState("geral");
  const [salvando, setSalvando] = useState(false);
  const [escolhendoPais, setEscolhendoPais] = useState(false);
  const [enderecos, definirEnderecos] = useState("");
  const [paisNovo, setPaisNovo] = useState("");
  const [tirando, setTirando] = useState(false);
  const [erro, setErro] = useState<string | null>(null);
  const [painelAberto, setPainelAberto] = useState(false);
  const [conflito, setConflito] = useState<ConflitoDeSalvar | null>(null);
  const [doOutroMac, setDoOutroMac] = useState<RespostaDasListas | null>(null);
  const [voltou, setVoltou] = useState<string | null>(null);
  const [falhas, setFalhas] = useState<Record<string, { falhas: number; de: number }>>({});

  const receber = useCallback((nova: RespostaDasListas) => {
    setResposta(nova);
    setTela(nova.listas ? copiar(nova.listas) : null);
  }, []);

  useEffect(() => {
    listasApi
      .ler()
      .then(receber)
      .catch((err) => setErro(mensagemDoErro(err, "Não consegui ler as listas.")));
  }, [receber]);

  useEffect(() => {
    loteApi
      .sitesQueFalham()
      .then((r) => setFalhas(r.sites))
      .catch(() => setFalhas({}));
  }, []);

  if (!resposta) {
    return (
      <div className="space-y-2">
        <Titulo />
        {erro ? (
          <p role="alert" className="text-xs text-red-400">
            {erro}
          </p>
        ) : (
          <p className="text-xs text-gray-500">Carregando as listas…</p>
        )}
      </div>
    );
  }

  const base = resposta.listas;
  const somenteLeitura = resposta.somente_leitura || !tela || !base;
  const mudancas = tela && base ? contarMudancas(base, tela) : 0;
  const lista = tela?.[pais] ?? listaVazia();
  const livres = Object.keys(PAISES).filter((codigo) => codigo !== "geral" && !tela?.[codigo]);

  const mudarLista = (nova: ListaDoPais) => tela && setTela({ ...tela, [pais]: nova });

  const salvar = async () => {
    if (!tela) return;
    setSalvando(true);
    setErro(null);
    setVoltou(null);
    try {
      receber(await listasApi.salvar(resposta.versao ?? 0, tela));
      setConflito(null);
    } catch (err) {
      const outro = err instanceof ApiError && err.status === 409 ? await buscarOutraVersao() : null;
      if (outro && base) {
        setDoOutroMac(outro);
        setConflito({
          mac: outro.mac ?? "Outro Mac",
          hora: horaDe(outro.quando),
          minhas: listarMudancas(base, tela),
          recarregado: false,
        });
      } else {
        setErro(mensagemDoErro(err, "Não consegui salvar as listas."));
      }
    } finally {
      setSalvando(false);
    }
  };

  const buscarOutraVersao = async () => {
    try {
      const nova = await listasApi.ler();
      return nova.estado === "ok" && (nova.versao ?? 0) > (resposta.versao ?? 0) ? nova : null;
    } catch {
      return null;
    }
  };

  const recarregar = () => {
    if (!doOutroMac) return;
    receber(doOutroMac);
    setConflito(conflito && { ...conflito, recarregado: true });
  };

  const aoVoltar = (nova: RespostaDasListas, numero: number) => {
    receber(nova);
    setConflito(null);
    setVoltou(`Voltou à versão ${numero}. Isso virou a versão ${nova.versao}.`);
  };

  const criarPais = () => {
    if (!tela || !paisNovo) return;
    const unicos = new Set(enderecos.split(/\r?\n/).map(texto => texto.trim()).filter(Boolean));
    const sites = [...unicos].map(texto => ({ texto, tipo: "notícias" }));
    setTela({ ...tela, [paisNovo]: { ...listaVazia(), sites } });
    setPais(paisNovo);
    setEscolhendoPais(false);
    setPaisNovo("");
  };

  const tirarPais = () => {
    if (!tela) return;
    const resto = { ...tela };
    delete resto[pais];
    setTela(resto);
    setPais("geral");
    setTirando(false);
  };

  return (
    <div className="flex gap-4">
      <div className="min-w-0 flex-1 space-y-3">
        <div className="flex items-center justify-between gap-2">
          <Titulo />
          {resposta.estado === "ok" && (
            <button className={tema.botaoSecundario} onClick={() => setPainelAberto(true)}>
              Versões anteriores
            </button>
          )}
        </div>
        <p className="text-xs text-gray-500">
          {resposta.estado === "ok"
            ? `Última mudança: ${resposta.mac}, ${dataEHora(resposta.quando)}`
            : resposta.copiada_em && `Cópia guardada neste Mac em ${dataEHora(resposta.copiada_em)}`}
        </p>
        {resposta.estado !== "ok" && (
          <p role="status" className="rounded border border-amber-500/30 bg-amber-500/10 px-3 py-2 text-xs text-amber-400">
            {resposta.mensagem}
          </p>
        )}
        {voltou && (
          <p role="status" className="rounded border border-green-500/30 bg-green-500/10 px-3 py-2 text-xs text-green-400">
            {voltou}
          </p>
        )}
        {conflito && (
          <AvisoDoOutroMac
            conflito={conflito}
            onRecarregar={recarregar}
            onPronto={() => setConflito(null)}
            onVerVersoes={() => setPainelAberto(true)}
          />
        )}
        {erro && (
          <p role="alert" className="rounded border border-amber-500/30 bg-amber-500/10 px-3 py-2 text-xs text-amber-400">
            {erro}
          </p>
        )}

        {tela && (
          <div className="grade-listas">
            <div className="paises-listas">
              {Object.keys(tela).map((codigo) => (
                <button
                  key={codigo}
                  onClick={() => {
                    setPais(codigo);
                    setTirando(false);
                  }}
                  aria-current={codigo === pais ? "true" : undefined}
                  className={`flex w-full justify-between gap-2 rounded px-2 py-1.5 text-left text-xs ${
                    codigo === pais ? "bg-surface-3 text-gray-100" : "text-gray-400 hover:bg-surface-2"
                  }`}
                >
                  <span>{nomeDoPais(codigo)}</span>
                  <span className="whitespace-nowrap text-gray-500">{contagem(tela[codigo])}</span>
                </button>
              ))}
              <p className="px-2 text-[11px] text-gray-600">sites · buscas</p>
              {!somenteLeitura && !escolhendoPais && (
                <button
                  className={tema.botaoSecundario + " w-full"}
                  onClick={() => {
                    definirEnderecos("");
                    setEscolhendoPais(true);
                    setPaisNovo(livres[0] ?? "");
                  }}
                  disabled={livres.length === 0}
                >
                  <span aria-hidden="true">Nova lista</span><span className="sr-only">+ País</span>
                </button>
              )}
              {escolhendoPais && (
                <ModalDoPainel title="Nova lista" onClose={() => setEscolhendoPais(false)}>
                <div className="corpo-modal campos-modal">
                  <label><span className="label">País</span>
                  <select
                    className="input"
                    aria-label="País da lista nova"
                    value={paisNovo}
                    onChange={(e) => setPaisNovo(e.target.value)}
                  >
                    {livres.map((codigo) => (
                      <option key={codigo} value={codigo}>
                        {nomeDoPais(codigo)}
                      </option>
                    ))}
                  </select></label>
                  <label><span className="label">Endereços</span>
                    <textarea className="input" rows={4} value={enderecos} placeholder="Um endereço por linha"
                      onChange={e => definirEnderecos(e.target.value)} />
                  </label>
                </div>
                  <footer className="rodape-modal">
                    <button className={tema.botaoSecundario} onClick={() => setEscolhendoPais(false)}>
                      Cancelar
                    </button>
                    <button className={tema.botaoPrimario} onClick={criarPais}>
                      Criar a lista
                    </button>
                  </footer>
                </ModalDoPainel>
              )}
            </div>

            <div className="min-w-0 flex-1 space-y-3">
              <div className="flex items-center justify-between gap-2">
                <span className="text-sm font-medium">{nomeDoPais(pais)}</span>
                {pais !== "geral" && !somenteLeitura && (
                  <button
                    className="text-xs text-gray-500 underline hover:text-red-400"
                    onClick={() => setTirando(true)}
                  >
                    Tirar a lista deste país
                  </button>
                )}
              </div>
              {tirando && (
                <div role="alertdialog" className="rounded border border-border bg-surface-2 p-3 text-xs">
                  <p>
                    Tirar a lista de {nomeDoPais(pais)}? Os perfis com proxy desse país voltam a usar a lista
                    geral. A lista continua guardada nas versões anteriores.
                  </p>
                  <div className="mt-2 flex gap-2">
                    <button className={tema.botaoSecundario} onClick={() => setTirando(false)}>
                      Cancelar
                    </button>
                    <button className={tema.botaoPerigo} onClick={tirarPais}>
                      Tirar a lista
                    </button>
                  </div>
                </div>
              )}
              {pais !== "geral" && estaVazia(lista) && (
                <div className="rounded border border-border bg-surface-2 p-3 text-xs text-gray-400">
                  <p>
                    Esta lista está vazia, então os perfis com proxy de {nomeDoPais(pais)} seguem usando a
                    geral.
                  </p>
                  {!somenteLeitura && (
                    <button
                      className={tema.botaoSecundario + " mt-2"}
                      onClick={() => tela.geral && mudarLista(copiarLista(tela.geral))}
                    >
                      Copiar da lista geral
                    </button>
                  )}
                </div>
              )}
              <TabelaDaLista
                key={pais}
                lista={lista}
                base={base?.[pais]}
                somenteLeitura={somenteLeitura}
                falhas={falhas}
                onMudar={mudarLista}
              />
            </div>
          </div>
        )}

        <div className="flex flex-wrap items-center justify-between gap-2 border-t border-border pt-3">
          <span className="text-xs text-gray-400">
            {somenteLeitura
              ? "Só para ler"
              : mudancas
                ? `${mudancas} ${mudancas === 1 ? "mudança não salva" : "mudanças não salvas"}`
                : "Nada a salvar"}
          </span>
          <div className="flex gap-2">
            <button
              className={tema.botaoSecundario}
              disabled={somenteLeitura || mudancas === 0 || salvando}
              onClick={() => {
                receber(resposta);
                setErro(null);
              }}
            >
              Descartar
            </button>
            <button
              className={tema.botaoPrimario}
              disabled={somenteLeitura || mudancas === 0 || salvando}
              onClick={salvar}
            >
              {salvando && <Loader2 className="h-3.5 w-3.5 animate-spin" />}
              <span>Salvar</span>
            </button>
          </div>
        </div>
      </div>
      {painelAberto && (
        <VersoesAnteriores
          versaoDaTela={resposta.versao ?? 0}
          somenteLeitura={somenteLeitura}
          naoSalvas={mudancas}
          onFechar={() => setPainelAberto(false)}
          onVoltou={aoVoltar}
        />
      )}
    </div>
  );
}

function Titulo() {
  return (
    <div className="flex items-center gap-2">
      <h3 className="ui-titulo-ajuste">Aquecimento</h3>
      <span className="rounded bg-surface-2 px-2 py-0.5 text-xs text-gray-400">
        igual nos dois Macs
      </span>
    </div>
  );
}
