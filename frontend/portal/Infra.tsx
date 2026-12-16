import { useState } from "react";
import { api, data, erro, volume, type Avisar } from "./api";
import { Dialogo } from "./Dialogo";
import { rotuloDoPapel } from "../src/lib/papeisDaConta";

type Cliente = { id:string; nome:string; papel:string; ate:string|null; ativo:boolean };
export type Infra = { contas: Cliente[]; disco:number; livre:number; backup:number|null; perfis:number; sessoes:number;
  reservas:number; eventos:{data:string; nome:string|null; acao:string}[] };

export function Infraestrutura({ info, atualizar }: { info: Infra; atualizar: Avisar }){
  const [alvo, editar] = useState<Cliente>();
  const [falha, avisar] = useState("");
  return <>
    <section className="caixa">
      <h2>Servidor</h2>
      <div className="metricas">
        <div>Espaço livre<strong>{volume(info.livre)} de {volume(info.disco)}</strong></div>
        <div>Sessões ativas<strong>{info.sessoes}</strong></div>
        <div>Perfis em uso<strong>{info.reservas} de {info.perfis}</strong></div>
        <div>Último backup<strong>{info.backup ? data(new Date(info.backup*1000).toISOString()) : "Ainda não realizado"}</strong></div>
      </div>
    </section>
    <section className="caixa"><h2>Contas e assinaturas</h2>
      {info.contas.map(c=><div key={c.id} className="linha divisao"><div><strong>{c.nome}</strong>
        <small>{rotuloDoPapel(c.papel)} · {c.ativo ? c.ate ? "Até "+c.ate : "Sem vencimento" : "Suspensa"}</small></div>
        {c.papel !== "fundador" && <button onClick={()=>editar(c)}>Gerenciar</button>}</div>)}
    </section>
    <section className="caixa"><h2>Atividade recente</h2>
      {info.eventos.map((e,i)=><div key={i} className="linha divisao"><span>{e.nome || "Sistema"} · {e.acao}</span><small>{data(e.data)}</small></div>)}
    </section>
    {alvo && <Dialogo titulo={alvo.nome} sair={()=>editar(undefined)}>
      <form onSubmit={async e=>{
        e.preventDefault();
        const d=new FormData(e.currentTarget);
        try {
          await api("/administracao/contas/"+alvo.id,"PUT",{ plano:d.get("plano"), ate:d.get("ate") || null, ativo:d.has("ativo") });
          editar(undefined); atualizar("Assinatura atualizada.");
        }catch(e){avisar(erro(e));}
      }}>
        <label>Plano<select name="plano" defaultValue={alvo.papel==="admin"?"pro":alvo.papel}>
          <option value="pro">Pro</option><option value="plus">Plus</option><option value="essencial">Essencial</option></select></label>
        <label>Válida até (UTC)<input type="date" name="ate" defaultValue={alvo.ate || ""}/></label>
        <label className="par"><input type="checkbox" name="ativo" defaultChecked={alvo.ativo}/>Conta ativa</label>
        <p>Salvar encerra as sessões dessa conta. O cliente precisará entrar novamente.</p>
        {falha && <p role="alert">{falha}</p>}
        <footer><button className="primario">Salvar assinatura</button></footer>
      </form>
    </Dialogo>}
  </>;
}
