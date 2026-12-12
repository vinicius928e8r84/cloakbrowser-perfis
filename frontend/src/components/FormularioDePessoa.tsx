import { useState } from "react";
import { Info } from "lucide-react";
import { ModalDoPainel } from "./ModalDoPainel";
import { crmApi, type PessoaDoCrm } from "../lib/crmApi";
import { tema } from "../lib/temaClocap";

interface Props {
  pessoa?: PessoaDoCrm | null;
  onFechar: () => void;
  onSalvo: () => void;
}

export function FormularioDePessoa({ pessoa, onFechar, onSalvo }: Props) {
  const [nome, setNome] = useState(pessoa?.nome ?? "");
  const [email, setEmail] = useState(pessoa?.email ?? "");
  const [papel, setPapel] = useState(pessoa?.papel ?? "operador");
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
      onSalvo();
    } catch (falha) {
      setErro(falha instanceof Error ? falha.message : "Não consegui salvar a pessoa.");
    } finally {
      setSalvando(false);
    }
  }

  return (
    <ModalDoPainel claro title={pessoa ? "Editar pessoa" : "Cadastrar pessoa"} onClose={onFechar}>
      <form className="space-y-4 p-5" onSubmit={(evento) => void submeter(evento)}>
        <label className={tema.rotulo}>
          Nome
          <input className={`${tema.campo} mt-1`} value={nome} maxLength={80} required placeholder="Nome completo" onChange={(evento) => setNome(evento.target.value)} />
        </label>
        <label className={tema.rotulo}>
          E-mail
          <input type="email" readOnly={!!pessoa} className={`${tema.campo} mt-1`} value={email} required placeholder="E-mail de contato" onChange={(evento) => setEmail(evento.target.value)} />
        </label>
        <label className={tema.rotulo}>
          Papel
          <select className={`${tema.campo} mt-1`} value={papel} onChange={(evento) => setPapel(evento.target.value)}>
            <option value="operador">Membro</option>
            <option value="admin">Administrador</option>
          </select>
        </label>
        {!pessoa && <label className={tema.rotulo}>
          Senha inicial
          <input type="password" className={`${tema.campo} mt-1`} value={senha} minLength={8} placeholder="Opcional" onChange={(evento) => setSenha(evento.target.value)} />
        </label>}
        <div className="flex items-start gap-2.5 rounded-[11px] bg-[#f0f6ff] px-4 py-3 text-[13px] text-[#385b81]">
          <Info size={17} aria-hidden="true" className="mt-0.5 shrink-0" />
          <p>Este cadastro guarda a pessoa no servidor local do Mac e não envia convites.</p>
        </div>
        {erro && <p role="alert" className="text-[13px] text-[#bf3854]">{erro}</p>}
        <div className="flex justify-end gap-2 border-t border-[#e4e7ed] pt-4">
          <button type="button" className={tema.botaoSecundario} onClick={onFechar}>Cancelar</button>
          <button type="submit" className={tema.botaoPrimario} disabled={salvando}>{salvando ? "Salvando" : "Salvar"}</button>
        </div>
      </form>
    </ModalDoPainel>
  );
}
