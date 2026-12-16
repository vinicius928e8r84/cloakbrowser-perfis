import { useState, useEffect, useRef, type FormEvent } from "react";
import { History, ArrowDownToLine, ArrowUpFromLine, Search, Plus, Layers, Pencil, Eye, RotateCcw, LockKeyhole, FileBox, X } from "lucide-react";
import { api, data, erro, liberar, perfilUrl, reservar, volume, type Avisar, type Painel, type Perfil, type Trava, type Versao } from "./api";
import { Dialogo } from "./Dialogo";

type Janela = { modo: "edicao" | "historico" | "arquivo"; p?: Perfil; trava?: Trava };
type Props = { painel: Painel; atualizar: Avisar };
const cores = ["azul", "lilas", "verde", "laranja"];

export function Perfis({ painel, atualizar }: Props) {
  const [filtro, filtrar] = useState("");
  const busca = useRef<HTMLInputElement>(null);
  function limpar() {
    filtrar("");
    busca.current?.focus({ preventScroll: true });
  }
  const [modal, abrir] = useState<Janela>();
  const [pendente, esperar] = useState(false);
  const [falha, avisar] = useState("");
  const lista = painel.perfis.filter(p => [p.nome,p.tags,p.equipe].join(" ").toLowerCase().includes(filtro.trim().toLowerCase()));
  async function editar(p: Perfil) {
    if (!p.editar) return abrir({ modo: "edicao", p });
    esperar(true);
    avisar("");
    try {
      const { dados, reserva, base } = await reservar(p);
      abrir({modo: "edicao", p: dados, trava: { reserva, base }});
    } catch(e) { avisar(erro(e)); } finally { esperar(false); }
  }
  return <section className="caixa">
    <header className="linha ferramentas"><div><h2>Perfis na nuvem <span className="numero">{painel.perfis.length}</span></h2></div>
      <div className="acoes"><div className="busca" onKeyDown={e => {
        if (e.key === "Escape" && filtro && !e.nativeEvent.isComposing) { e.preventDefault(); limpar(); }
      }}>
        <Search aria-hidden="true"/><input ref={busca} type="search" aria-label="Buscar perfis" value={filtro}
          onChange={e => filtrar(e.target.value)} placeholder="Buscar perfil" autoComplete="off"/>
        {filtro && <button type="button" className="icone" aria-label="Limpar busca" onClick={limpar}><X/></button>}
      </div>
      <button className="primario" onClick={() => abrir({modo:"edicao"})}><Plus />Novo perfil</button></div>
    </header>
    {falha && <p role="alert">{falha}</p>}
    <div className="tabela cab"><span>Perfil</span><span>Grupo</span><span>Última alteração</span><span>Estado</span><span>Ações</span></div>
    {!lista.length && <div className="vazio"><Layers size={30}/><h3>{filtro ? "Nenhum perfil encontrado" : "Seu primeiro perfil na nuvem"}</h3>
      <p>{filtro ? "Tente outro nome ou grupo." : "Crie um perfil para salvar versões e compartilhar com sua equipe."}</p></div>}
    {lista.map((p,i) => <div className="tabela registro" key={p.id}>
      <div className="par"><span className={"tile " + cores[i%4]}><Layers /></span><div className="corte"><strong title={p.nome}>{p.nome}</strong>
        <small>{p.tags || (p.meu ? "Meu perfil" : p.editar ? "Edição" : "Leitura")}</small></div></div>
      <span>{p.equipe || "Pessoal"}</span><div>{data(p.quando)}<small>Versão {p.atual}</small></div>
      <span className={"estado " + (p.ocupado ? "ocupado" : "")}>{p.ocupado ? <><LockKeyhole />Em uso</> : "Sincronizado"}</span>
      <div className="acoes compactas">
        <button className="icone" title={p.editar ? "Editar perfil" : "Ver perfil"} aria-label={(p.editar ? "Editar " : "Ver ")+p.nome}
          disabled={pendente || (p.editar && p.ocupado)} onClick={() => editar(p)}>{p.editar ? <Pencil/> : <Eye/>}</button>
        <button className="icone" title="Pacote do perfil" aria-label={"Pacote de "+p.nome} onClick={() => abrir({modo:"arquivo",p})}><FileBox/></button>
        <button className="icone" title="Histórico" aria-label={"Histórico de "+p.nome} onClick={() => abrir({modo:"historico",p})}><History/></button>
      </div>
    </div>)}
    {modal && <Operacao janela={modal} painel={painel} atualizar={m => { abrir(undefined); avisar(""); atualizar(m); }} />}
  </section>;
}

function Operacao({ janela, painel, atualizar }: Props & { janela: Janela }) {
  const { p, trava, modo } = janela;
  const [versoes, definir] = useState<Versao[]>([]);
  const [falha, avisar] = useState("");
  const [ocupado, esperar] = useState(false);
  const [confirmar, confirmarVersao] = useState<number>();
  const [perdeu, perder] = useState(false);
  const arquivo = useRef<HTMLInputElement>(null);
  const leitura = p && !p.editar;
  useEffect(() => {
    if (!p) return;
    if (modo === "historico") api<Versao[]>(perfilUrl(p)+"/versoes").then(definir).catch(e => avisar(erro(e)));
    if (!trava) return;
    const soltar = () => { fetch("/v1"+perfilUrl(p)+"/liberar", {method:"POST",keepalive:true,
      headers:{"X-Clocap":"web","Content-Type":"application/json"}, body:JSON.stringify(trava)}).catch(()=>undefined); };
    window.addEventListener("pagehide", soltar);
    const timer = setInterval(() => api(perfilUrl(p)+"/renovar","POST",trava)
      .catch(e => { perder(true); avisar(erro(e)); }), 45000);
    return () => { clearInterval(timer); window.removeEventListener("pagehide", soltar); };
  }, [p,trava,modo]);
  async function sair() {
    if (ocupado) return;
    esperar(true);
    if (p && trava) await liberar(p,trava).catch(() => undefined);
    atualizar("");
  }
  async function agir(fn: () => Promise<unknown>, msg: string) {
    if (ocupado) return;
    esperar(true); avisar("");
    try { await fn(); atualizar(msg); }
    catch (e) { avisar(erro(e)); esperar(false); }
  }
  function salvar(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const form = new FormData(e.currentTarget);
    const dados = { nome: form.get("nome"), tags: form.get("tags"), notas: form.get("notas"),
      grupo: p && !p.meu ? p.grupo : form.get("grupo") || null };
    agir(() => p ? api(perfilUrl(p),"PUT",{...trava,dados}) : api("/perfis","POST",dados), "Perfil salvo na nuvem.");
  }
  async function publicar(fn: (perfil: Perfil, t: Trava) => Promise<unknown>) {
    if (!p) return;
    const {base, reserva} = await reservar(p);
    try {
      if (base !== p.atual) throw new Error("Há uma versão mais recente. Feche e confira a lista.");
      await fn(p,{base,reserva});
    } catch(e) {
      await liberar(p,{base,reserva}).catch(() => undefined);
      throw e;
    }
  }
  return <Dialogo titulo={modo === "historico" ? "Histórico de versões" : modo === "arquivo" ? "Pacote do perfil" :
    !p ? "Novo perfil" : leitura ? "Ver perfil" : "Editar perfil"} sair={sair}>
    {modo === "edicao" && <form onSubmit={salvar}>
      <fieldset disabled={leitura || ocupado}>
        <label>Nome do perfil<input name="nome" required maxLength={120} defaultValue={p?.nome} placeholder="Nome do projeto" /></label>
        {(!p || p.meu) && <label>Grupo<select name="grupo" defaultValue={p?.grupo ?? ""}>
          <option value="">Pessoal · só você</option>
          {painel.grupos.filter(g => g.meu).map(g => <option key={g.id} value={g.id}>{g.nome}</option>)}
        </select></label>}
        <label>Etiquetas<input name="tags" maxLength={240} defaultValue={p?.tags} placeholder="Separe com vírgulas" /></label>
        <label>Notas<textarea name="notas" maxLength={8000} rows={4} defaultValue={p?.notas} /></label>
      </fieldset>
      <p>Ao compartilhar, o grupo poderá ver os dados e o pacote atual do perfil.</p>
      <footer><button type="button" onClick={sair}>{leitura ? "Fechar" : "Cancelar"}</button>{!leitura && <button disabled={ocupado || perdeu} className="primario">Salvar e sincronizar</button>}</footer>
    </form>}
    {modo === "historico" && p && <>
      <p>{p.nome} · A recuperação cria uma nova versão e preserva as anteriores.</p>
      {versoes.map(v => <div className="linha divisao" key={v.numero}>
        <div><strong>Versão {v.numero}{v.numero===p.atual ? " · Atual" : ""}</strong><small>{v.autor} · {data(v.quando)}</small></div>
        <div className="acoes">{!!v.arquivo && <a title="Baixar pacote" href={"/v1"+perfilUrl(p)+"/pacote?n="+v.numero}><ArrowDownToLine/></a>}
        {v.numero !== p.atual && p.meu && <button disabled={ocupado} onClick={() => confirmar === v.numero ?
          agir(() => publicar((f,t) => api(perfilUrl(f)+"/versoes/"+v.numero+"/restaurar","POST",t)), "Versão recuperada.") : confirmarVersao(v.numero)}>
          <RotateCcw/>{confirmar === v.numero ? "Confirmar" : "Restaurar"}</button>}</div>
      </div>)}
    </>}
    {modo === "arquivo" && p && <>
      <p>{p.nome} · {p.tamanho ? volume(p.tamanho) : "Nenhum arquivo enviado"}</p>
      {!!p.tamanho && <a href={"/v1"+perfilUrl(p)+"/pacote?n="+p.atual}><ArrowDownToLine/>Baixar pacote atual</a>}
      {p.editar && <form onSubmit={e => {
        e.preventDefault();
        const f = arquivo.current?.files?.[0];
        if (!f || !f.size || f.size>32*1024**2) return avisar("Escolha um arquivo de até 32 MiB.");
        agir(() => publicar((perfil,t) => api(perfilUrl(perfil)+"/pacote?base="+t.base,"PUT",f,t.reserva)), "Pacote salvo em uma nova versão.");
      }}>
        <label>Arquivo de backup<input type="file" ref={arquivo} required /></label>
        <p>Envie um arquivo de até 32 MiB. O site guarda o conteúdo sem executá-lo. Não inclua senhas ou sessões de navegador.</p>
        <footer><button type="button" onClick={sair}>Cancelar</button><button className="primario" disabled={ocupado}><ArrowUpFromLine/>Enviar pacote</button></footer>
      </form>}
    </>}
    {falha && <div role="alert">{falha}</div>}
  </Dialogo>;
}
