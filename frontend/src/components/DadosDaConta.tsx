import { useEffect, useState, type FormEvent } from "react";
import { crmApi } from "../lib/crmApi";
import { tema } from "../lib/temaClocap";
import { avisarTroca } from "./EntrarNaConta";

type Conta = Awaited<ReturnType<typeof crmApi.sessao>>["pessoa"];

export function DadosDaConta() {
  const [conta, setConta] = useState<Conta>(null);
  const [nome, setNome] = useState("");
  const [email, setEmail] = useState("");
  const [primeira, setPrimeira] = useState(false);
  const [unificarLocal, setUnificarLocal] = useState(false);
  const [carregando, setCarregando] = useState(true);
  const [aberto, setAberto] = useState(false);
  const [senha, setSenha] = useState("");
  const [confirmacao, setConfirmacao] = useState("");
  const [ocupado, setOcupado] = useState(false);
  const [erro, setErro] = useState("");
  const [aviso, setAviso] = useState("");
  useEffect(() => {
    let ativo = true;
    crmApi.sessao().then(async ({ pessoa, pode_unificar_local }) => {
      const inicial = pessoa?.virtual ? (await crmApi.listarPessoas()).itens.length === 0 : false;
      if (!ativo) return;
      setConta(pessoa);
      setPrimeira(inicial);
      setUnificarLocal(inicial && !!pode_unificar_local);
      setNome(pessoa?.virtual ? "" : pessoa?.nome ?? "");
      setEmail(pessoa?.virtual ? "" : pessoa?.email ?? "");
    }).catch(() => { if (ativo) setErro("Não consegui carregar os dados da conta."); })
      .finally(() => { if (ativo) setCarregando(false); });
    return () => { ativo = false; };
  }, []);
  async function salvar(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (ocupado) return;
    setErro(""); setAviso("");
    if (primeira && senha !== confirmacao) return setErro("As senhas não coincidem.");
    setOcupado(true);
    try {
      if (primeira) {
        await crmApi.primeiraConta(nome.trim(), email.trim(), senha);
        avisarTroca();
        window.location.reload();
      } else if (conta?.id && !conta.virtual) {
        await crmApi.atualizarPessoa(conta.id, { nome: nome.trim() });
        setAviso("Dados da conta salvos.");
      }
    } catch (e) { setErro(e instanceof Error ? e.message : "Não consegui salvar a conta."); }
    finally { setOcupado(false); }
  }
  async function salvarSenha(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (ocupado) return;
    setErro(""); setAviso("");
    if (senha !== confirmacao) return setErro("As senhas não coincidem.");
    setOcupado(true);
    try {
      await crmApi.redefinirSenha(senha);
      setSenha(""); setConfirmacao(""); setAberto(false); setAviso("Senha salva.");
    } catch (e) { setErro(e instanceof Error ? e.message : "Não consegui salvar a senha."); }
    finally { setOcupado(false); }
  }
  const camposSenha = <div className="dupla-campos">
    <label className={tema.rotulo}>Nova senha
      <input className={tema.campo} type="password" autoComplete="new-password" required minLength={primeira ? 10 : undefined} maxLength={200} value={senha} onChange={e => setSenha(e.target.value)} />
    </label>
    <label className={tema.rotulo}>Repetir senha
      <input className={tema.campo} type="password" autoComplete="new-password" required maxLength={200} value={confirmacao} onChange={e => setConfirmacao(e.target.value)} />
    </label>
  </div>;
  const editavel = primeira || (!!conta && !conta.virtual);
  return <section className="space-y-3">
    <h2 className="ui-titulo-ajuste">Usuário</h2>
    {carregando ? <p role="status">Carregando conta…</p> : <>
      {unificarLocal && <p className="ui-contexto-ajuste">Seus perfis e arquivos ficarão vinculados à conta Admin. Depois do cadastro, entre com seu e-mail e senha.</p>}
      {conta?.virtual && !unificarLocal && <p className="ui-contexto-ajuste">{primeira ? "Cadastre seu nome, e-mail e senha para criar sua conta Admin." : "Entre com sua conta no menu de acesso para visualizar seus dados e redefinir a senha."}</p>}
      <div className="ui-lista">
        <form onSubmit={salvar} className="ui-conteudo-ajuste space-y-4">
          <div className="dupla-campos">
            <label className={tema.rotulo}>Nome do usuário
              <input className={tema.campo} autoComplete="name" value={nome} onChange={e => setNome(e.target.value)} required maxLength={120} disabled={!editavel || ocupado} />
            </label>
            <label className={tema.rotulo}>E-mail do usuário
              <input className={tema.campo} type="email" autoComplete="username" value={email} onChange={e => setEmail(e.target.value)} required maxLength={254} readOnly={!primeira} disabled={!editavel || ocupado} />
            </label>
          </div>
          {primeira && camposSenha}
          <div className="ui-acoes-ajuste">
            <button className={tema.botaoPrimario} disabled={!editavel || ocupado}>{ocupado ? "Salvando…" : primeira ? "Criar minha conta" : "Salvar dados da conta"}</button>
          </div>
        </form>
        {!primeira && <details className="ui-expansivel" open={aberto}>
          <summary role="button" aria-disabled={!editavel || ocupado} aria-expanded={aberto}
            onClick={event => {
              event.preventDefault();
              if (!editavel || ocupado) return;
              setAberto(!aberto); setSenha(""); setConfirmacao(""); setErro(""); setAviso("");
            }}><span>Redefinir senha</span></summary>
          {aberto && <div><form onSubmit={salvarSenha} className="space-y-4">
            {camposSenha}
            <div className="ui-acoes-ajuste">
              <button className={tema.botaoPrimario} disabled={ocupado}>{ocupado ? "Salvando…" : "Salvar senha"}</button>
            </div>
          </form></div>}
        </details>}
      </div>
    </>}
    {erro && <p role="alert" className="text-sm text-red-700">{erro}</p>}
    {aviso && <p role="status" className="text-sm text-green-700">{aviso}</p>}
  </section>;
}
