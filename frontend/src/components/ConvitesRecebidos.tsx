import { useEffect, useState } from "react";
import { request } from "../lib/api";
import { atualizarGrupos } from "../lib/localGroups";
import { tema } from "../lib/temaClocap";

type ConviteDeGrupo = { codigo: string; grupo: string; convidado_por: string };
const rota = "/api/convidados/privilegiados/grupos";

export function ConvitesRecebidos() {
  const [convites, setConvites] = useState<ConviteDeGrupo[]>([]);
  const [ocupado, setOcupado] = useState<string>();
  const [mensagem, setMensagem] = useState("");
  const [erro, setErro] = useState("");
  useEffect(() => {
    const controller = new AbortController();
    request<ConviteDeGrupo[]>(rota + "/recebidos", { signal: controller.signal })
      .then(dados => { if (!controller.signal.aborted && Array.isArray(dados)) setConvites(dados); })
      .catch(() => {});
    return () => controller.abort();
  }, []);

  async function aceitar(convite: ConviteDeGrupo) {
    setOcupado(convite.codigo);
    setErro("");
    try {
      await request(`${rota}/${encodeURIComponent(convite.codigo)}/aceitar`, { method: "POST" });
      setConvites(lista => lista.filter(item => item.codigo !== convite.codigo));
      setMensagem(`Você agora faz parte de ${convite.grupo}.`);
      await atualizarGrupos().catch(() => {});
    } catch (falha) {
      setErro(falha instanceof Error ? falha.message : "Não consegui aceitar o convite.");
    } finally { setOcupado(undefined); }
  }

  if (!convites.length && !mensagem && !erro) return null;
  return <section className="space-y-3">
    <h3 className="ui-titulo-ajuste">Convites de grupo recebidos</h3>
    <div className="ui-lista empty:hidden">
      {convites.map(convite => <div key={convite.codigo} className="ui-linha flex-wrap justify-between">
        <div><p className="font-medium">{convite.grupo}</p><p className="text-sm text-[#697180]">Convite de {convite.convidado_por}</p></div>
        <button type="button" className={tema.botaoPrimario} disabled={!!ocupado}
          onClick={() => void aceitar(convite)}>Aceitar convite <span className="sr-only">para {convite.grupo}</span></button>
      </div>)}
    </div>
    {mensagem && <p role="status" className="text-[#08794c]">{mensagem}</p>}
    {erro && <p role="alert" className="text-red-400">{erro}</p>}
  </section>;
}
