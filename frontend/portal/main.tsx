import { useEffect, useState, useRef, useCallback, type FormEvent } from "react";
import { createRoot } from "react-dom/client";
import { Cloud, CloudCheck, CloudOff, LogOut, UsersRound, MonitorSmartphone, HardDrive, History, RefreshCw,
  ArrowRight, CircleCheck, ShieldCheck, Shield, Layers, CreditCard, ChevronRight, Server } from "lucide-react";
import marca from "../public/clocap.svg";
import { rotuloDoPapel } from "../src/lib/papeisDaConta";
import { api, erro, hora, volume, type Conta, type Painel, type Aparelho } from "./api";
import { Perfis } from "./Perfis";
import { Equipe, Dispositivos } from "./Equipe";
import { Infraestrutura, type Infra } from "./Infra";
import "./portal.css";

const local = location.protocol === "http:";
const logo = <div className="marca"><img src={marca} alt="" width="34" height="34"/>Clocap <span>Browser</span></div>;
const menu = [
  { id: "nuvem", titulo: "Sincronização", icone: Cloud },
  { id: "perfis", titulo: "Perfis", icone: Layers },
  { id: "grupos", titulo: "Grupos", icone: UsersRound },
  { id: "dispositivos", titulo: "Dispositivos", icone: MonitorSmartphone },
  { id: "plano", titulo: "Assinatura", icone: CreditCard },
];
const admin = { id: "infra", titulo: "Infraestrutura", icone: Server };
function Login({ entrar }: {entrar: (p: Conta)=>void}) {
  const [erroLogin, avisar] = useState("");
  const [enviando, esperar] = useState(false);
  async function enviar(e: FormEvent<HTMLFormElement>){
    e.preventDefault(); esperar(true);
    const d = new FormData(e.currentTarget);
    const sistema = /Mac/.test(navigator.platform) ? "Mac" : /Win/.test(navigator.platform) ? "Windows" : "Web";
    try {
      entrar(await api<Conta>("/sessao","POST",{ email: d.get("email"), senha: d.get("senha"), manter: d.has("manter"), aparelho:"Navegador · "+sistema }));
    }catch(e){avisar(erro(e));}finally{esperar(false);}
  }
  return <main className="entrada"><form className="caixa" onSubmit={enviar}>{logo}
    <h1>Entrar no Clocap</h1><p>Acesse os perfis da sua conta.</p>
    <label>E-mail<input type="email" name="email" autoComplete="username" required maxLength={254}/></label>
    <label>Senha<input type="password" name="senha" autoComplete="current-password" required maxLength={200}/></label>
    <label className="par"><input type="checkbox" name="manter"/>Manter conectado</label>
    {erroLogin && <p role="alert">{erroLogin}</p>}
    <button className="primario" disabled={enviando}>{enviando ? "Entrando…" : "Entrar"}<ArrowRight/></button>
  </form></main>;
}

function Portal({ conta, sair }: { conta:Conta; sair:()=>void }){
  const itens = conta.privado ? [admin,menu[3]!] : menu;
  const [aba, ir] = useState(itens[0]!);
  const [painel, mostrar] = useState<Painel>();
  const [sessoes, listar] = useState<Aparelho[]>([]);
  const [infra, definir] = useState<Infra>();
  const [falha, avisar] = useState("");
  const [sucesso, dizer] = useState("");
  const [auto, automatico] = useState(() => localStorage.getItem("clocap.atualizacao") !== "manual");
  const [ocupado, esperar] = useState(false);
  const ordem = useRef(0);
  const sync = useCallback(async (msg="")=>{
    const n = ++ordem.current;
    esperar(true);
    try {
      const [dados,disps] = await Promise.all([conta.privado ? api<Infra>("/administracao") : api<Painel>("/painel"),
        api<Aparelho[]>("/dispositivos")]);
      if (n !== ordem.current) return;
      if ("grupos" in dados) mostrar(dados); else definir(dados);
      listar(disps); avisar(""); if (msg) dizer(msg);
    }catch(e){ if (n === ordem.current) avisar(erro(e)); }
    finally { if (n === ordem.current) esperar(false); }
  },[conta.privado]);
  useEffect(()=>{
    sync();
    if (!auto) {
      const checar = setInterval(() => api("/sessao").catch(e => avisar(erro(e))),30000);
      return () => clearInterval(checar);
    }
    const atualizar = () => { if (!document.hidden) sync(); };
    const t=setInterval(atualizar,15000);
    window.addEventListener("focus",atualizar);
    return ()=> {clearInterval(t); window.removeEventListener("focus",atualizar);};
  },[auto,sync]);
  useEffect(()=>{if(sucesso){const t=setTimeout(()=>dizer(""),3500);return ()=>clearTimeout(t);}},[sucesso]);
  const patente=rotuloDoPapel(conta.papel);
  return <div className="portal">
    <aside>{logo}
      <nav><small>ESPAÇO DE TRABALHO</small>
        {itens.map(item=><button key={item.id} aria-current={aba.id===item.id?"page":undefined} onClick={()=>{ir(item);sync();}}>
          <item.icone/>{item.titulo}</button>)}
      </nav>
      <div className="pessoa par"><span className="avatar">{conta.nome[0]?.toUpperCase()}</span>
        <div className="corte"><strong>{conta.nome}</strong><small>{patente}</small></div>
        <button className="icone" title="Sair da conta" onClick={()=>api("/sessao","DELETE").then(sair).catch(e=>avisar(erro(e)))}><LogOut/></button>
      </div>
    </aside>
    <main><header className="topo linha"><div className="par"><Cloud size={17}/>Clocap <ChevronRight size={14}/><b>{conta.privado?"Administração":"Nuvem"}</b></div>
      {local && <span className="teste">Ambiente de teste</span>}</header>
      <div className="conteudo">
        <div className="linha titulo"><div><h1>{aba.titulo}</h1><p>{({
          nuvem:"Acompanhe seus perfis e as cópias salvas na sua conta.",
          perfis:"Abra um perfil para editar ou consultar versões anteriores.",
          dispositivos:"Gerencie os navegadores com acesso à sua conta.",
          plano:"Consulte os limites e a validade do seu plano.",
          grupos:"Escolha quem pode ver e editar os perfis da equipe.",
          infra:"Acesso privado de fundadores."
        } as Record<string,string>)[aba.id]}</p></div>
          <button onClick={()=>sync("Dados atualizados.")} disabled={ocupado}><RefreshCw className={ocupado?"girando":""}/>{aba.id==="nuvem"?"Sincronizar agora":"Atualizar"}</button></div>
        {falha && <p role="alert">{falha}</p>}
        {sucesso && <div className="aviso" role="status"><CircleCheck/>{sucesso}</div>}
        {aba.id==="nuvem" && painel && <>
          <section className="caixa resumo">
            <div className="linha">
              <div className="par"><span className="destaque">{falha?<CloudOff/>:<CloudCheck/>}</span>
                <div><h2>{falha?"Falha na conexão":auto?"Sincronização ativa":"Sincronização manual"}</h2>
                  <p>Última sincronização às {hora(painel.agora)}</p></div></div>
              <label className="chave">Automática<input type="checkbox" role="switch" checked={auto} onChange={e=>{automatico(e.target.checked); localStorage.setItem("clocap.atualizacao",e.target.checked?"auto":"manual");}}/></label>
            </div>
            <div className="metricas">
              <div><span><HardDrive/>Armazenamento</span><strong>{volume(painel.uso)} <em>de {volume(painel.cota)}</em></strong>
                <progress value={painel.uso} max={painel.cota}/></div>
              <div><span><History/>Versões salvas</span><strong>{painel.perfis.reduce((s,p)=>s+(p.meu?p.atual:0),0)}</strong>
                <small>A cada alteração salva</small></div>
              <div><span><MonitorSmartphone/>Dispositivos</span><strong>{sessoes.length}</strong>
                <button className="link" onClick={()=>ir(menu[3]!)}>Gerenciar <ArrowRight/></button></div>
            </div>
          </section>
        </>}
        {painel && (aba.id==="nuvem" || aba.id==="perfis") && <Perfis painel={painel} atualizar={sync}/>}
        {painel && aba.id==="grupos" && <Equipe painel={painel} atualizar={sync}/>}
        {aba.id==="dispositivos" && <Dispositivos itens={sessoes} atualizar={sync}/>}
        {painel && aba.id==="plano" && <section className="caixa">
          <div className="par"><span className="tile azul"><ShieldCheck/></span><h2>{patente}</h2></div>
          <div className="linha divisao">Perfis próprios <strong>{painel.perfis.filter(p=>p.meu).length} de {painel.plano.perfis ?? "ilimitados"}</strong></div>
          <div className="linha divisao">Armazenamento <strong>{volume(painel.uso)} de {volume(painel.cota)}</strong></div>
          <div className="linha divisao">Validade <strong>{conta.ate ? conta.ate.split("-").reverse().join("/") : "Sem vencimento"}</strong></div>
        </section>}
        {infra && aba.id==="infra" && <Infraestrutura info={infra} atualizar={sync}/>}
        <div className="nota"><Shield/>{local ? "Teste isolado no Mac. Os perfis do app instalado permanecem separados." : "Os dados dos perfis são armazenados com criptografia."}</div>
      </div>
    </main>
  </div>;
}

function App() {
  const [conta, mudar]=useState<Conta|null>();
  useEffect(()=>{
    const fim=()=>mudar(null);
    window.addEventListener("fim-sessao",fim);
    api<Conta>("/sessao").then(mudar).catch(fim);
    return ()=>window.removeEventListener("fim-sessao",fim);
  },[]);
  return conta === undefined ? null : conta ? <Portal conta={conta} sair={()=>mudar(null)}/> : <Login entrar={mudar}/>;
}

createRoot(document.getElementById("root")!).render(<App/>);
