import { useState, type FormEvent } from "react";
import { Laptop, Plus, UsersRound, ShieldCheck, UserRoundMinus, LogOut } from "lucide-react";
import { api, data, erro, type Aparelho, type Avisar, type Grupo, type Painel } from "./api";
import { Dialogo } from "./Dialogo";

export function Dispositivos({ itens, atualizar }: { itens: Aparelho[]; atualizar: Avisar }) {
  const [alvo, selecionar] = useState<Aparelho>();
  const [falha, avisar] = useState("");
  return <section className="caixa"><h2>Sessões conectadas</h2>
    {itens.map(d => <div className="linha divisao" key={d.id}><div className="par"><span className="tile azul"><Laptop/></span>
      <div><strong>{d.aparelho}</strong><small>Último uso em {data(d.ultimo_uso_em || d.criado_em)}</small></div></div>
      {d.atual ? <span className="estado">Este dispositivo</span> : <button onClick={() => selecionar(d)}><LogOut/>Desconectar</button>}
    </div>)}
    {alvo && <Dialogo compacto titulo="Desconectar dispositivo?" sair={() => selecionar(undefined)}>
      <p>O acesso de {alvo.aparelho} será encerrado. Alterações ainda não enviadas poderão se perder.</p>
      <footer><button onClick={() => selecionar(undefined)}>Cancelar</button><button className="perigo" onClick={async () => {
        try {await api("/dispositivos/"+alvo.id,"DELETE"); selecionar(undefined); atualizar("Dispositivo desconectado.");}
        catch(e){avisar(erro(e));}
      }}>Confirmar</button></footer>{falha && <p role="alert">{falha}</p>}
    </Dialogo>}
  </section>;
}

export function Equipe({ painel, atualizar }: { painel: Painel; atualizar: Avisar }) {
  const [modal, abrir] = useState<{g?: Grupo; id?: string}>();
  const [falha, avisar] = useState("");
  const [ocupado, esperar] = useState(false);
  function fechar(){abrir(undefined); avisar("");}
  async function salvar(e: FormEvent<HTMLFormElement>){
    e.preventDefault();
    const form = Object.fromEntries(new FormData(e.currentTarget));
    esperar(true);
    try {
      if (modal?.g) {
        const rota = "/grupos/"+modal.g.id+"/membros";
        if (modal.id) await api(rota+"/"+modal.id,"DELETE");
        else await api(rota,"PUT",form);
      } else await api("/grupos","POST",form);
      fechar(); atualizar("Grupo atualizado.");
    } catch(e){avisar(erro(e));} finally {esperar(false);}
  }
  const criar = painel.plano.nome !== "essencial";
  return <section className="caixa"><div className="linha"><h2>Grupos <span className="numero">{painel.grupos.length}</span></h2>
    {criar && <button className="primario" onClick={() => abrir({})}><Plus/>Novo grupo</button>}</div>
    {!painel.grupos.length && <div className="vazio"><UsersRound/><h3>Sem grupos por enquanto</h3>
      <p>{criar ? "Crie um grupo e escolha quem poderá ver ou editar os perfis." : "Os grupos compartilhados com você aparecerão aqui."}</p></div>}
    {painel.grupos.map(g => <div key={g.id} className="divisao">
      <div className="linha"><div className="par"><span className="tile lilas"><UsersRound/></span>
        <div><strong>{g.nome}</strong><small>{g.meu ? "Você gerencia" : g.nivel === "ver" ? "Leitura" : "Edição"} · {painel.perfis.filter(p=>p.grupo===g.id).length} perfil(is)</small></div></div>
        {g.meu && criar && <button onClick={() => abrir({g})}><Plus/>Acesso</button>}</div>
      {g.membros.map(m => <div className="linha membro" key={m.id}><span>{m.nome}</span>
        <span className="acoes"><ShieldCheck/>{m.nivel === "editar" ? "Edição" : "Leitura"}
          <button className="icone" title="Remover acesso" onClick={() => abrir({g,id:m.id})}><UserRoundMinus/></button></span>
      </div>)}
    </div>)}
    {modal && <Dialogo compacto titulo={modal.id ? "Remover acesso?" : modal.g ? "Definir acesso" : "Novo grupo"} sair={fechar}>
      <form onSubmit={salvar}>
        {modal.id ? <p>A pessoa perderá acesso aos perfis deste grupo. Os arquivos que ela já baixou continuam com ela.</p> :
          modal.g ? <><label>E-mail da conta Clocap<input type="email" name="email" maxLength={254} required/></label>
            <label>Permissão<select name="nivel"><option value="ver">Ver e baixar</option><option value="editar">Ver, baixar e editar</option></select></label>
            <p>A permissão vale para todos os perfis em {modal.g.nome}. Se a conta já faz parte do grupo, a nova permissão substitui a anterior.</p></> :
            <label>Nome do grupo<input name="nome" required maxLength={72}/></label>}
        {falha && <p role="alert">{falha}</p>}
        <footer><button type="button" onClick={fechar}>Cancelar</button><button className={modal.id ? "perigo" : "primario"} disabled={ocupado}>
          {modal.id ? "Remover acesso" : "Salvar"}</button></footer>
      </form></Dialogo>}
  </section>;
}
