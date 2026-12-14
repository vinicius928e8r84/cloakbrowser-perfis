import { useState, type FormEvent } from "react";
import { request } from "../lib/api";
import { crmApi } from "../lib/crmApi";
import { tema } from "../lib/temaClocap";
import { ModalDoPainel } from "./ModalDoPainel";

const sinal = "clocap.conta.alterada";

export function avisarTroca() {
  try { localStorage.setItem(sinal, crypto.randomUUID()); } catch {}
}

export function observarTroca() {
  const receber = (e: StorageEvent) => {
    if (e.key === sinal) window.location.reload();
  };
  window.addEventListener("storage", receber);
  return () => window.removeEventListener("storage", receber);
}

export function EntrarNaConta({ fechar, primeira, trocar }: { fechar: () => void; primeira: boolean; trocar: boolean }) {
  const [erro, avisar] = useState("");
  const [ocupado, bloquear] = useState(false);
  const [convite, setConvite] = useState(false);
  async function enviar(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    if (ocupado) return;
    const dados = new FormData(e.currentTarget);
    const email = String(dados.get("email")).trim();
    const senha = String(dados.get("senha"));
    bloquear(true);
    avisar("");
    try {
      if (primeira) await crmApi.primeiraConta(String(dados.get("nome")).trim(), email, senha);
      else {
        if (convite) {
          await request("/api/convidados/privilegiados/aceitar", { method: "POST", body: JSON.stringify({ email, senha, codigo: dados.get("codigo") }) });
          setConvite(false);
        }
        await crmApi.entrar(email, senha);
      }
      avisarTroca();
      window.location.reload();
    } catch (falha) {
      avisar(falha instanceof Error ? falha.message : "Não foi possível entrar. Tente novamente.");
      bloquear(false);
    }
  }
  return <ModalDoPainel title={primeira ? "Criar primeiro fundador" : trocar ? "Trocar de conta" : "Entrar com e-mail"}
    onClose={() => { if (!ocupado) fechar(); }}>
    <form onSubmit={enviar}>
      <div className="corpo-modal campos-modal">
        {!primeira && <label><input type="checkbox" checked={convite} onChange={e => setConvite(e.target.checked)} /> Usar código de convite</label>}
        {convite && <label className={tema.rotulo}>Código de convite<input className={tema.campo} name="codigo" required maxLength={9} placeholder="XXXX-XXXX" /></label>}
        {primeira && <label className={tema.rotulo}>Nome
          <input className={tema.campo} name="nome" autoComplete="name" maxLength={120} required />
        </label>}
        <label className={tema.rotulo}>E-mail
          <input type="email" className={tema.campo} name="email" autoComplete="username" maxLength={254} required />
        </label>
        <label className={tema.rotulo}>Senha
          <input className={tema.campo} name="senha" type="password" required maxLength={200}
            minLength={primeira || convite ? 10 : 1} autoComplete={primeira || convite ? "new-password" : "current-password"} />
        </label>
        {erro && <p role="alert" className="text-sm text-red-700">{erro}</p>}
      </div>
      <footer className="rodape-modal">
        <button type="button" className={tema.botaoSecundario} disabled={ocupado} onClick={fechar}>Cancelar</button>
        <button className={tema.botaoPrimario} disabled={ocupado}>{ocupado ? "Aguarde…" : primeira ? "Criar conta" : "Entrar"}</button>
      </footer>
    </form>
  </ModalDoPainel>;
}

export function AlterarSenha({ obrigatoria, fechar }: { obrigatoria: boolean; fechar: () => void }) {
  const [erro, avisar] = useState("");
  const [ocupado, bloquear] = useState(false);
  async function enviar(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    if (ocupado) return;
    const dados = new FormData(e.currentTarget);
    const nova = String(dados.get("nova"));
    if (nova !== dados.get("confirmar")) return avisar("As senhas não coincidem.");
    if (nova === dados.get("atual")) return avisar("Escolha uma senha diferente da atual.");
    bloquear(true);
    try {
      await crmApi.trocarSenha(String(dados.get("atual")), nova);
      avisarTroca();
      window.location.reload();
    } catch (e) {
      avisar(e instanceof Error ? e.message : "Não consegui atualizar a senha.");
      bloquear(false);
    }
  }
  return <ModalDoPainel title={obrigatoria ? "Substitua a senha temporária" : "Alterar senha"} onClose={() => { if (!ocupado) fechar(); }}>
    <form onSubmit={enviar}>
      <div className="corpo-modal campos-modal">
        <label className={tema.rotulo}>Senha atual
          <input type="password" className={tema.campo} name="atual" autoComplete="current-password" required />
        </label>
        <label className={tema.rotulo}>Nova senha
          <input type="password" className={tema.campo} name="nova" autoComplete="new-password" minLength={10} maxLength={200} required placeholder="Pelo menos 10 caracteres" />
        </label>
        <label className={tema.rotulo}>Confirmar nova senha
          <input type="password" className={tema.campo} name="confirmar" autoComplete="new-password" required />
        </label>
        {erro && <p role="alert" className="text-sm text-red-700">{erro}</p>}
      </div>
      <footer className="rodape-modal">
        <button type="button" className={tema.botaoSecundario} disabled={ocupado} onClick={fechar}>{obrigatoria ? "Sair da conta" : "Cancelar"}</button>
        <button className={tema.botaoPrimario} disabled={ocupado}>Salvar senha</button>
      </footer>
    </form>
  </ModalDoPainel>;
}
