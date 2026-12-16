import { useState, type FormEvent } from "react";
import { ApiError, request } from "../lib/api";
import { crmApi } from "../lib/crmApi";
import { tema } from "../lib/temaClocap";
import { ModalDoPainel } from "./ModalDoPainel";

const sinal = "clocap.conta.alterada";
export const caminhoDoLogin = "/entrar";
export const caminhoDoCadastro = "/criar-conta";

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

export function EntrarNaConta({ fechar, primeira = false, trocar = false, cadastro = false }: {
  fechar?: () => void;
  primeira?: boolean;
  trocar?: boolean;
  cadastro?: boolean;
}) {
  const [erro, avisar] = useState("");
  const [ocupado, bloquear] = useState(false);
  const [convite, setConvite] = useState(false);
  const novaSenha = primeira || convite || cadastro;
  async function enviar(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    if (ocupado) return;
    const dados = new FormData(e.currentTarget);
    const email = String(dados.get("email")).trim();
    const senha = String(dados.get("senha"));
    const nome = String(dados.get("nome") ?? "").trim();
    if (cadastro && !nome) return avisar("Informe seu nome.");
    if (cadastro && senha !== dados.get("confirmar")) return avisar("As senhas não coincidem.");
    bloquear(true);
    avisar("");
    try {
      if (primeira || (cadastro && !convite)) await crmApi.primeiraConta(nome, email, senha);
      else {
        if (convite) {
          await request("/api/convidados/privilegiados/aceitar", {
            method: "POST", body: JSON.stringify({ nome: cadastro ? nome : undefined, email, senha, codigo: dados.get("codigo") }),
          });
          setConvite(false);
        }
        await crmApi.entrar(email, senha, dados.has("manter_conectado"));
      }
      avisarTroca();
      if (fechar) window.location.reload();
      else window.location.replace("/");
    } catch (falha) {
      if (cadastro && !convite && falha instanceof ApiError && falha.status === 409) {
        avisar("Peça um código de convite a quem gerencia as contas e marque “Usar código de convite”.");
      } else {
        avisar(falha instanceof Error ? falha.message : "Não foi possível concluir. Tente novamente.");
      }
      bloquear(false);
    }
  }
  const opcaoDeConvite = <>
    <label className="flex items-center gap-2">
      <input type="checkbox" checked={convite} onChange={e => setConvite(e.target.checked)} /> Usar código de convite
    </label>
    {convite && <label className={tema.rotulo}>Código de convite
      <input className={tema.campo} name="codigo" required maxLength={9} placeholder="XXXX-XXXX" />
    </label>}
  </>;
  const formulario = (
    <form onSubmit={enviar}>
      <div className="corpo-modal campos-modal">
        {fechar && !primeira && opcaoDeConvite}
        {(primeira || cadastro) && <label className={tema.rotulo}>Nome
          <input className={tema.campo} name="nome" autoComplete="name" autoFocus={cadastro} maxLength={120} required />
        </label>}
        <label className={tema.rotulo}>E-mail
          <input type="email" className={tema.campo} name="email" autoComplete="username" autoFocus={!fechar && !cadastro} maxLength={254} required />
        </label>
        <label className={tema.rotulo}>Senha
          <input className={tema.campo} name="senha" type="password" required maxLength={200}
            minLength={novaSenha ? 10 : 1} autoComplete={novaSenha ? "new-password" : "current-password"} />
        </label>
        {cadastro && <>
          <label className={tema.rotulo}>Repita a senha
            <input className={tema.campo} name="confirmar" type="password" minLength={10} maxLength={200} autoComplete="new-password" required />
          </label>
          {opcaoDeConvite}
        </>}
        {!novaSenha && <label className="flex items-center gap-2 text-sm">
          <input type="checkbox" role="switch" name="manter_conectado" disabled={ocupado} />
          Manter conectado
        </label>}
        {!fechar && <p className="text-sm text-[#535c6a]">
          {cadastro ? "Já tem uma conta? " : "Ainda não tem uma conta? "}
          <a className="font-medium text-[#075fc5] underline underline-offset-4" href={cadastro ? caminhoDoLogin : caminhoDoCadastro}>
            {cadastro ? "Voltar para entrar" : "Criar conta"}
          </a>
        </p>}
        {erro && <p role="alert" className="text-sm text-red-400">{erro}</p>}
      </div>
      <footer className="rodape-modal">
        {fechar && <button type="button" className={tema.botaoSecundario} disabled={ocupado} onClick={fechar}>Cancelar</button>}
        <button className={tema.botaoPrimario} disabled={ocupado}>{ocupado ? "Aguarde…" : primeira || cadastro ? "Criar conta" : "Entrar"}</button>
      </footer>
    </form>
  );

  if (fechar) {
    return <ModalDoPainel tamanho="compacto" title={primeira ? "Criar primeira conta Admin" : trocar ? "Trocar de conta" : "Entrar com e-mail"}
      onClose={() => { if (!ocupado) fechar(); }}>{formulario}</ModalDoPainel>;
  }

  return <main className="acesso-clocap min-h-dvh grid place-items-center bg-[#f6f7fa] p-4">
    <section className="w-full max-w-[420px] rounded-[20px] border border-border bg-white text-[#191d26] shadow-sm">
      <header className="flex flex-col items-center gap-3">
        <img src="/clocap.svg" alt="" width="44" height="44" />
        <h1 className="text-center font-semibold">{cadastro ? "Criar conta no Clocap" : "Entrar no Clocap"}</h1>
      </header>
      {formulario}
    </section>
  </main>;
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
  return <ModalDoPainel tamanho="compacto" title={obrigatoria ? "Substitua a senha temporária" : "Alterar senha"} onClose={() => { if (!ocupado) fechar(); }}>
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
