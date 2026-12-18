import { useState } from "react";
import { atualizacaoApi, emAndamento, type EstadoDaAtualizacao, type Novidade } from "../lib/atualizacaoApi";
import { tema } from "../lib/temaClocap";

export function OfertaClocap({ estado }: { estado: EstadoDaAtualizacao }) {
  const [aguarde, esperar] = useState(false);
  const [erro, informar] = useState("");
  const nova = estado.oferta;
  if (!nova || emAndamento(estado)) return null;
  async function instalar(versao: string) {
    esperar(true);
    informar("");
    try {
      await atualizacaoApi.instalar(versao);
    } catch (e) {
      informar(e instanceof Error ? e.message : "Não consegui iniciar a atualização.");
    } finally {
      esperar(false);
    }
  }
  return <div className="grid gap-2 text-sm">
    <strong>Clocap {nova.versao} · {nova.obrigatoria ? "Atualização obrigatória" : "Atualização disponível"}</strong>
    {nova.notas && <details><summary>O que mudou</summary><p className="whitespace-pre-wrap wrap-anywhere">{nova.notas}</p></details>}
    {estado.instalavel ? <button type="button" className={`${tema.botaoPrimario} justify-self-start`}
      disabled={aguarde || estado.conferindo} onClick={() => void instalar(nova.versao)}>Atualizar agora</button>
      : <a className="text-(--ui-link)" href={nova.url} target="_blank" rel="noreferrer">Baixar para instalar manualmente</a>}
    {erro && <p role="alert">{erro}</p>}
  </div>;
}

export function CanalVinicius() {
  const [versao, mostrar] = useState<Novidade>();
  const [erro, informar] = useState("");
  const [buscando, buscar] = useState(false);
  async function consultar() {
    buscar(true);
    informar("");
    try {
      mostrar(await atualizacaoApi.vinicius());
    } catch (e) {
      informar(e instanceof Error ? e.message : "Canal indisponível.");
    } finally {
      buscar(false);
    }
  }
  return <div className="grid gap-2 text-sm">
    <strong>Canal do Vinicius</strong>
    <p className="text-(--ui-auxiliar)">Consulte as mudanças do projeto original sem substituir o Clocap.</p>
    <button type="button" disabled={buscando} onClick={() => void consultar()} className={`${tema.botaoSecundario} justify-self-start`}>
      {buscando ? "Consultando…" : "Consultar novidades do Vinicius"}
    </button>
    {versao && <><a className="text-(--ui-link)" href={versao.url} target="_blank" rel="noreferrer">Ver alterações · {versao.versao}</a>
      <p className="whitespace-pre-wrap wrap-anywhere">{versao.notas}</p></>}
    {erro && <p role="alert">{erro}</p>}
  </div>;
}
