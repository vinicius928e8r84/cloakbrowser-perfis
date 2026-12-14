import { useEffect, useState } from "react";
import { aquecimentoApi, type EstadoDoAquecimento } from "../lib/aquecimentoApi";
import { CronogramaDoPerfil } from "./CronogramaDoPerfil";
import { UrlsDoAquecimento } from "./UrlsDoAquecimento";

export function AgendaDoPerfil({ id }: { id: string }) {
  const [estado, definir] = useState<EstadoDoAquecimento>();
  const [erro, avisar] = useState<string | null>(null);
  const [total, contar] = useState(0);
  useEffect(() => {
    let ativo = true;
    aquecimentoApi.ler(id).then(info => { if (ativo) definir(info); })
      .catch(() => { if (ativo) avisar("Não foi possível ler o cronograma."); });
    return () => { ativo = false; };
  }, [id]);
  return <>
    <section className="bloco-painel">
      <h3>Cronograma</h3>
      {estado && <>
        <div className="linha-painel justify-between flex-wrap">
          <span>Frequência</span>
          <CronogramaDoPerfil profileId={id} valor={estado.cronograma} onErro={avisar}
            onMudou={cronograma => definir({ ...estado, cronograma })} />
        </div>
        <UrlsDoAquecimento resumido total={total} onAvailable={contar} />
      </>}
      {erro && <p role="alert" className="text-sm text-red-700">{erro}</p>}
    </section>
    <section className="bloco-painel">
      <h3>Histórico</h3>
      <p className="text-sm text-[#717885]">{estado?.ultimo?.mensagem || estado?.marca?.texto || "Nenhum registro disponível."}</p>
    </section>
  </>;
}
