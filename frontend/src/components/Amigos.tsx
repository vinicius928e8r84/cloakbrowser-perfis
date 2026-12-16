import { useEffect, useState, type FormEvent } from "react";
import { request } from "../lib/api";
import { amizadesAlteradas } from "../lib/crmApi";
import { tema } from "../lib/temaClocap";

type Contato = { id: string; nome: string; email: string };
type Lista = { autenticado: boolean; amigos: Contato[]; enviadas: Contato[]; recebidas: Contato[] };

export function Amigos() {
  const [lista, setLista] = useState<Lista>();
  const [aberto, setAberto] = useState(false);
  const [apelido, setApelido] = useState("");
  const [email, setEmail] = useState("");
  const [erro, setErro] = useState("");
  const [aviso, setAviso] = useState("");
  const [ocupado, setOcupado] = useState(false);
  useEffect(() => {
    const controller = new AbortController();
    request<Lista>("/api/amigos", { signal: controller.signal }).then(setLista).catch(() => {
      if (!controller.signal.aborted) setErro("Não foi possível carregar os amigos.");
    });
    return () => controller.abort();
  }, []);
  async function alterar(url: string, metodo: string, dados: object, sucesso: string) {
    setOcupado(true); setErro(""); setAviso("");
    try {
      setLista(await request<Lista>(url, { method: metodo, body: JSON.stringify(dados) }));
      setAviso(sucesso);
      if (metodo === "PUT") window.dispatchEvent(new Event(amizadesAlteradas));
      if (metodo === "POST") { setApelido(""); setEmail(""); setAberto(false); }
    } catch (e) { setErro(e instanceof Error ? e.message : "Não foi possível salvar."); }
    finally { setOcupado(false); }
  }
  function enviar(e: FormEvent) {
    e.preventDefault();
    if (!ocupado) void alterar("/api/amigos", "POST", { apelido: apelido.trim(), email: email.trim() }, "Solicitação enviada.");
  }
  return <section className="space-y-3">
    <header className="flex flex-wrap items-center justify-between gap-3">
      <h2 className="ui-titulo-ajuste">Amigos</h2>
      <button type="button" className={aberto ? tema.botaoSecundario : tema.botaoPrimario} aria-expanded={aberto}
        disabled={ocupado} onClick={() => setAberto(!aberto)}>{aberto ? "Cancelar" : "Adicionar amigo"}</button>
    </header>
    {aberto && <form data-expansao="" className="ui-bloco-ajuste space-y-4" onSubmit={enviar}>
      <div className="dupla-campos">
        <label className={tema.rotulo}>Apelido do amigo<input className={tema.campo} required maxLength={120}
          value={apelido} onChange={e => setApelido(e.target.value)} /></label>
        <label className={tema.rotulo}>E-mail cadastrado<input className={tema.campo} type="email" required maxLength={254}
          value={email} onChange={e => setEmail(e.target.value)} /></label>
      </div>
      <div className="ui-acoes-ajuste"><button className={tema.botaoPrimario} disabled={!lista?.autenticado || ocupado || !apelido.trim() || !email.trim()}>Enviar solicitação de amizade</button></div>
    </form>}
    {erro && <p role="alert" className="text-sm text-red-700">{erro}</p>}
    {aviso && <p role="status" className="text-sm text-green-700">{aviso}</p>}
    {!lista && !erro && <p role="status">Carregando amigos…</p>}
    {lista && (lista.autenticado ? <>
      {!aberto && !lista.amigos.length && <p className="texto-vazio">Você ainda não tem amigos.</p>}
      {(["amigos", "recebidas", "enviadas"] as const).map(grupo => lista[grupo].length > 0 && <section key={grupo}>
        {grupo !== "amigos" && <h3 className="font-semibold">{grupo === "recebidas" ? "Solicitações recebidas" : "Solicitações enviadas"}</h3>}
        <ul className="ui-lista">{lista[grupo].map(c => <li key={c.id} className="ui-linha flex-wrap">
          <span className="min-w-0 flex-1 break-words">{c.nome}<small className="break-all">{c.email}</small></span>
          {grupo === "enviadas" && <span className="etiqueta-painel">Pendente</span>}
          {grupo === "recebidas" && [true, false].map(aceitar => <button key={String(aceitar)} type="button"
            className={aceitar ? tema.botaoPrimario : tema.botaoSecundario} disabled={ocupado}
            onClick={() => void alterar("/api/amigos/" + c.id, "PUT", { aceitar }, aceitar ? "Amizade aceita." : "Solicitação recusada.")}>
            {aceitar ? "Aceitar" : "Recusar"}</button>)}
        </li>)}</ul>
      </section>)}
    </> : <p className="texto-vazio">Entre com sua conta para ver seus amigos e enviar solicitações.</p>)}
  </section>;
}
