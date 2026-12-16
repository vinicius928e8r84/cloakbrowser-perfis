import { ChevronDown, Save } from "lucide-react";
import { rotuloDoPapel } from "../lib/papeisDaConta";
import { useState } from "react";
import { readGroups, emailKey, saveGroups } from "../lib/localGroups";
import { ModalDoPainel } from "./ModalDoPainel";
import { crmApi, type PessoaDoCrm } from "../lib/crmApi";
import { tema } from "../lib/temaClocap";

interface Props {
  ator?: Awaited<ReturnType<typeof crmApi.sessao>>["pessoa"];
  pessoa?: PessoaDoCrm | null;
  onFechar: () => void;
  onSalvo: (aviso?: string) => void;
}

export function FormularioDePessoa({ ator, pessoa, onFechar, onSalvo }: Props) {
  const [local] = useState(readGroups);
  const vinculados = pessoa ? local.groups.filter(g => local.members[g]?.some(m => emailKey(m.email) === emailKey(pessoa.email))) : [];
  const original = vinculados[0] ?? "";
  const [grupo, setGrupo] = useState(original);
  const [nome, setNome] = useState(pessoa?.nome ?? "");
  const [email, setEmail] = useState(pessoa?.email ?? "");
  const [papel, setPapel] = useState(pessoa?.papel ?? (ator?.papel === "fundador" ? "admin" : "operador"));
  const [redefinir, mostrarSenha] = useState(false);
  const [senha, setSenha] = useState("");
  const [erro, setErro] = useState("");
  const [salvando, setSalvando] = useState(false);

  async function submeter(evento: React.FormEvent<HTMLFormElement>) {
    evento.preventDefault();
    if (!nome.trim() || !email.trim()) {
      setErro("Informe nome e e-mail.");
      return;
    }
    setErro("");
    setSalvando(true);
    try {
      const dados = { nome: nome.trim(), email: email.trim(), papel };
      if (pessoa) await crmApi.atualizarPessoa(pessoa.id, { nome: dados.nome, ...(papel !== pessoa.papel && { papel }) });
      else await crmApi.criarPessoa({ ...dados, senha: senha || undefined });
      if (pessoa && redefinir) await crmApi.definirSenha(pessoa.id, senha);
      if (grupo !== original) {
        const atual = readGroups();
        const membros = atual.members[grupo] ?? [];
        if (grupo && !atual.groups.includes(grupo)) return onSalvo("Membro salvo. O grupo selecionado não existe mais.");
        if (original) {
          atual.members[original] = (atual.members[original] ?? []).filter(m => emailKey(m.email) !== emailKey(email));
        }
        if (grupo && !membros.some(m => emailKey(m.email) === emailKey(email))) {
          atual.members[grupo] = [...membros, { email: dados.email, role: "Membro", addedAt: new Date().toISOString() }];
        }
        try { await saveGroups(atual); }
        catch { return onSalvo("Membro salvo. Não foi possível salvar o grupo no servidor. Confira os vínculos na página Membros."); }
      }
      onSalvo();
    } catch (falha) {
      setErro(falha instanceof Error ? falha.message : "Não consegui salvar o membro.");
    } finally {
      setSalvando(false);
    }
  }

  return (
    <ModalDoPainel className="modal-equipe" title={pessoa ? "Editar membro" : "Cadastrar membro"} onClose={onFechar}>
      <form onSubmit={(evento) => void submeter(evento)}>
        <div className="corpo-modal campos-modal">
          <label className={tema.rotulo}>
            Nome
            <input className="input mt-1" value={nome} maxLength={80} required placeholder="Nome completo" onChange={(evento) => setNome(evento.target.value)} />
          </label>
          <label className={tema.rotulo}>
            E-mail
            <input type="email" readOnly={!!pessoa} className="input mt-1" value={email} required placeholder="E-mail de contato" onChange={(evento) => setEmail(evento.target.value)} />
          </label>
          {vinculados.length > 1 ? <p className="info-painel">Grupos do membro: {vinculados.join(", ")}.</p> : <label className={tema.rotulo}>
            Grupo
            <select className="input mt-1" value={grupo} onChange={e => setGrupo(e.target.value)}>
              <option value="">Sem grupo</option>
              {local.groups.map(g => <option key={g} value={g}>{g}</option>)}
            </select>
          </label>}
          <details open={!!pessoa}>
            <summary>{pessoa ? "Permissões" : "Papel e senha inicial"}<ChevronDown size={16} aria-hidden="true" /></summary>
            <label className={tema.rotulo}>
              Papel
              <select className="input mt-1" value={papel} disabled={!!pessoa && pessoa.id === ator?.id} onChange={(evento) => setPapel(evento.target.value)}>
                <option value="operador">{rotuloDoPapel("operador")}</option>
                {["plus", "essencial"].map(tipo => <option key={tipo} value={tipo}>{rotuloDoPapel(tipo)}</option>)}
                {(ator?.papel === "fundador" || pessoa?.papel === "fundador") && <option value="fundador">{rotuloDoPapel("fundador")}</option>}
                {(pessoa?.papel === "admin" || (ator && !ator.virtual && ["admin", "fundador"].includes(ator.papel))) && <option value="admin">{rotuloDoPapel("admin")}</option>}
              {pessoa?.papel === "leitor" && <option value="leitor">{rotuloDoPapel("leitor")}</option>}
              </select>
            </label>
            {pessoa && <label className="mt-3 flex items-center gap-2 text-sm">
              <input type="checkbox" checked={redefinir} onChange={e => { mostrarSenha(e.target.checked); setSenha(""); }} />
              Definir senha temporária e encerrar sessões desta pessoa
            </label>}
            {(!pessoa || redefinir) && <label className={tema.rotulo}>
              {pessoa ? "Senha temporária" : "Senha inicial"}
              <input type="password" autoComplete="new-password" className="input mt-1" value={senha} minLength={10} maxLength={200} required={redefinir} placeholder={pessoa ? "Pelo menos 10 caracteres" : "Opcional, mínimo de 10 caracteres"} onChange={(evento) => setSenha(evento.target.value)} />
            </label>}
          </details>
          {erro && <p role="alert" className="text-[13px] text-[#bf3854]">{erro}</p>}
        </div>
        <footer className="rodape-modal">
          <button type="button" className={tema.botaoSecundario} onClick={onFechar}>Cancelar</button>
          <button type="submit" className={tema.botaoPrimario} disabled={salvando}><Save size={16} aria-hidden="true" />{salvando ? "Salvando" : "Salvar"}</button>
        </footer>
      </form>
    </ModalDoPainel>
  );
}
