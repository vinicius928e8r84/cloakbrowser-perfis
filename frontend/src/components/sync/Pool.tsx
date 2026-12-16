import { Segmentado } from "../Segmentado";
import { useState } from "react";
import { ArrowDown, ArrowUp, Plus, ShoppingCart, Trash2 } from "lucide-react";
import { tema } from "../../lib/temaClocap";
import { ModalDoPainel } from "../ModalDoPainel";
import { Bloco, Campo, Metricas, RodapeSync, Selo } from "./ui";
import { hora, type TelaProps } from "./modelo";

export function Pool({ dados, salvar }: TelaProps) {
  const [aba, tab] = useState("Checkouts"),
    [modal, abrir] = useState(""),
    [nome, setNome] = useState("");
  const [plano, editar] = useState(dados.plano);
  function evento(texto: string) {
    return [hora() + " · " + texto, ...dados.historico];
  }
  function novoPlano() {
    editar(dados.plano.length ? [...dados.plano] : dados.pool.map((loja) => ({ loja, minutos: 60 })));
    abrir("plano");
  }
  return (
    <>
      <div className="flex flex-wrap items-center justify-between gap-3">
        <Segmentado rotulo="Seções do pool" className="ui-abas-operacao" itens={["Checkouts", "Plano de rotação", "Desempenho do pool"]} valor={aba} alterar={tab} />
        {aba === "Checkouts" && (
          <button
            className={tema.botaoPrimario}
            onClick={() => {
              setNome("");
              abrir("adicionar");
            }}
          >
            <Plus size={16} />
            Adicionar checkout
          </button>
        )}
      </div>
      {aba === "Checkouts" && (
        <>
          <div className="ui-checkouts grid gap-4">
            {dados.pool.map((loja) => (
              <div key={loja} className={tema.cartao + " space-y-4 p-5"}>
                <div className="flex items-center gap-3">
                  <span className="icone-tile">
                    <ShoppingCart size={18} />
                  </span>
                  <h2 className="grow font-semibold">{loja}</h2>
                  <Selo cor={loja === dados.ativo ? "verde" : "cinza"}>
                    {loja === dados.ativo ? "Ativo" : "Reserva"}
                  </Selo>
                </div>
                <div className="flex flex-wrap items-center gap-2">
                  <button
                    disabled={loja === dados.ativo}
                    className={tema.botaoSecundario}
                    onClick={() =>
                      salvar({
                        ...dados,
                        ativo: loja,
                        historico: evento("Checkout ativo alterado para " + loja),
                      })
                    }
                  >
                    Ativar checkout
                  </button>
                  <button
                    className={tema.botaoIcone}
                    aria-label={"Remover " + loja}
                    disabled={loja === dados.ativo}
                    onClick={() => {
                      setNome(loja);
                      abrir("remover");
                    }}
                  >
                    <Trash2 size={16} />
                  </button>
                </div>
              </div>
            ))}
          </div>
          <Bloco titulo="Histórico de rotação">
            {dados.historico.length ? (
              <ul className="lista-de-resultados">{dados.historico.map((h, i) => <li key={i}>{h}</li>)}</ul>
            ) : (
              <p>Nenhuma troca registrada nesta prévia.</p>
            )}
          </Bloco>
        </>
      )}
      {aba === "Plano de rotação" && (
        <Bloco titulo="Plano de rotação">
          {dados.plano.length ? (
            <>
              <Selo cor={dados.rodando ? "verde" : "cinza"}>
                {dados.rodando ? "Habilitado na prévia" : "Pausado"}
              </Selo>
              <ol className="lista-de-resultados">
                {dados.plano.map((p, i) => (
                  <li key={i} className="flex items-center justify-between gap-3">
                    <span className="min-w-0 break-words">{i + 1}. {p.loja}</span>
                    <span className="shrink-0 text-right tabular-nums">{p.minutos} min</span>
                  </li>
                ))}
              </ol>
              <div className="flex flex-wrap gap-2">
                <button className={tema.botaoSecundario} onClick={novoPlano}>
                  Editar plano
                </button>
                <button
                  className={tema.botaoSecundario}
                  onClick={() => salvar({ ...dados, rodando: !dados.rodando })}
                >
                  {dados.rodando ? "Pausar" : "Habilitar"} plano
                </button>
                <button className={tema.botaoSecundario} onClick={() => abrir("excluir")}>
                  Excluir plano
                </button>
              </div>
            </>
          ) : (
            <>
              <p>
                Escolha a ordem dos checkouts e o tempo de cada parada. O modelo inicial usa uma hora por
                checkout.
              </p>
              <button className={tema.botaoPrimario} onClick={novoPlano}>
                <Plus size={16} />
                Adicionar plano
              </button>
            </>
          )}
        </Bloco>
      )}
      {aba === "Desempenho do pool" && (
        <>
          <Metricas
            valores={[
              ["Redirects", 0],
              ["Taxa de sucesso", "—"],
              ["Checkouts no pool", dados.pool.length],
              ["Faturamento", "R$ 0,00"],
            ]}
          />
          <Bloco titulo="Últimos 7 dias">
            <ul className="lista-de-resultados">
              {dados.pool.map((loja) => (
                <li key={loja} className="flex flex-wrap items-center justify-between gap-2">
                  <strong className="min-w-0 break-words">{loja}</strong>
                  <span className="ml-auto text-right tabular-nums">0 redirects · 0 pedidos</span>
                </li>
              ))}
            </ul>
          </Bloco>
        </>
      )}
      {modal && (
        <ModalDoPainel
          tamanho={modal === "plano" ? "amplo" : "compacto"}
          title={
            {
              adicionar: "Adicionar checkout",
              plano: "Configurar paradas",
              remover: "Remover checkout",
              excluir: "Excluir plano",
            }[modal] ?? ""
          }
          onClose={() => abrir("")}
        >
          {modal === "adicionar" ? (
            <>
              <div className="corpo-modal grid gap-4">
                <Campo label="Nome do checkout de teste">
                  <input className={tema.campo} value={nome} onChange={(e) => setNome(e.target.value)} />
                </Campo>
              </div>
              <RodapeSync fechar={() => abrir("")}>
                <button
                  className={tema.botaoPrimario}
                  disabled={!nome.trim() || dados.pool.includes(nome.trim())}
                  onClick={() => {
                    salvar({ ...dados, pool: [...dados.pool, nome.trim()] });
                    abrir("");
                  }}
                >
                  Adicionar
                </button>
              </RodapeSync>
            </>
          ) : modal === "plano" ? (
            <>
              <div className="corpo-modal grid gap-4">
                {plano.map((p, i) => (
                  <div key={i} className="grid gap-3 rounded-xl bg-[#f6f7fa] p-3 sm:grid-cols-2">
                    <Campo label={"Checkout da parada " + (i + 1)}>
                      <select
                        className={tema.campo}
                        value={p.loja}
                        onChange={(e) =>
                          editar(plano.map((s, j) => (j === i ? { ...s, loja: e.target.value } : s)))
                        }
                      >
                        {dados.pool.map((s) => (
                          <option key={s}>{s}</option>
                        ))}
                      </select>
                    </Campo>
                    <Campo label="Duração em minutos">
                      <input
                        type="number"
                        min="1"
                        className={tema.campo}
                        value={p.minutos}
                        onChange={(e) =>
                          editar(
                            plano.map((s, j) => (j === i ? { ...s, minutos: Number(e.target.value) } : s)),
                          )
                        }
                      />
                    </Campo>
                    <div className="col-span-full flex flex-wrap items-center justify-end gap-2">
                      {[-1, 1].map((dir) => (
                        <button
                          key={dir}
                          aria-label={dir < 0 ? "Subir parada" : "Descer parada"}
                          className={tema.botaoIcone}
                          disabled={!plano[i + dir]}
                          onClick={() => {
                            const copia = [...plano];
                            copia[i] = copia[i + dir]!;
                            copia[i + dir] = p;
                            editar(copia);
                          }}
                        >
                          {dir < 0 ? <ArrowUp size={16} /> : <ArrowDown size={16} />}
                        </button>
                      ))}
                      <button
                        className={tema.botaoIcone}
                        aria-label="Remover parada"
                        disabled={plano.length === 1}
                        onClick={() => editar(plano.filter((_, j) => i !== j))}
                      >
                        <Trash2 size={16} />
                      </button>
                    </div>
                  </div>
                ))}
                <button
                  className={tema.botaoSecundario}
                  onClick={() => editar([...plano, { loja: dados.ativo, minutos: 60 }])}
                >
                  Adicionar parada
                </button>
              </div>
              <RodapeSync fechar={() => abrir("")}>
                <button
                  className={tema.botaoPrimario}
                  disabled={plano.some((p) => !Number.isInteger(p.minutos) || p.minutos < 1)}
                  onClick={() => {
                    salvar({ ...dados, plano });
                    abrir("");
                  }}
                >
                  Salvar plano
                </button>
              </RodapeSync>
            </>
          ) : (
            <>
              <div className="corpo-modal grid gap-4">
                <p>
                  {modal === "excluir"
                    ? "Excluir o plano desta operação?"
                    : "Remover " + nome + " do pool e das paradas?"}
                </p>
              </div>
              <RodapeSync fechar={() => abrir("")}>
                <button
                  className={tema.botaoPerigo}
                  onClick={() => {
                    const paradas = modal === "excluir" ? [] : dados.plano.filter((p) => p.loja !== nome);
                    salvar({
                      ...dados,
                      plano: paradas,
                      rodando: !!paradas.length && dados.rodando,
                      pool: modal === "remover" ? dados.pool.filter((p) => p !== nome) : dados.pool,
                    });
                    abrir("");
                  }}
                >
                  Confirmar
                </button>
              </RodapeSync>
            </>
          )}
        </ModalDoPainel>
      )}
    </>
  );
}
