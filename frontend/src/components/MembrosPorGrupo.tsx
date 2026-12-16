import { useState } from "react";
import { emailKey, readGroups, saveGroups, type LocalGroups } from "../lib/localGroups";
import type { PessoaDoCrm } from "../lib/crmApi";
import { iniciais, tema } from "../lib/temaClocap";
import { GestaoDeUsuarios } from "./GestaoDeUsuarios";
import { GestaoDeGrupos } from "./GestaoDeGrupos";
import { ModalDoPainel } from "./ModalDoPainel";

interface Props {
  pessoas: PessoaDoCrm[];
  local: LocalGroups;
  fechar: () => void;
}

export function MembrosPorGrupo({ pessoas, local, fechar }: Props) {
  const [grupo, setGrupo] = useState(local.groups[0] ?? "");
  const [avancado, setAvancado] = useState(false);
  const [alteracoes, setAlteracoes] = useState<Record<string, Record<string, boolean>>>({});
  const [erro, setErro] = useState("");
  const usuarios = new Map<string, { nome: string; cor: number }>();
  pessoas.forEach((p, i) => {
    if (p.ativo && p.email) usuarios.set(emailKey(p.email), { nome: p.nome, cor: i % 5 });
  });
  for (const u of local.users) {
    const email = emailKey(u.email);
    if (!usuarios.has(email)) usuarios.set(email, { nome: u.name || u.email, cor: usuarios.size % 5 });
  }
  const membros = new Set((local.members[grupo] ?? []).map(m => emailKey(m.email)));

  async function salvar() {
    const dados = readGroups();
    for (const [nome, mudancas] of Object.entries(alteracoes)) {
      if (!dados.groups.includes(nome)) return setErro("Este grupo mudou. Reabra a lista e tente novamente.");
      const lista = dados.members[nome] ?? [];
      const atualizados = lista.filter(m => mudancas[emailKey(m.email)] !== false);
      for (const [email, marcado] of Object.entries(mudancas)) {
        if (marcado && !lista.some(m => emailKey(m.email) === email)) {
          atualizados.push({ email, role: "Membro", addedAt: new Date().toISOString() });
        }
      }
      dados.members[nome] = atualizados;
    }
    try {
      await saveGroups(dados);
      fechar();
    } catch {
      setErro("Não consegui salvar os membros no servidor.");
    }
  }

  if (avancado) return <ModalDoPainel title="Grupos e contatos" onClose={fechar} tamanho="amplo">
    <div className="corpo-modal grid">
      <p className="text-sm text-[#626c7a]">Os grupos e seus membros são compartilhados com a equipe. Contatos sem conta não recebem acesso.</p>
      <GestaoDeGrupos pessoas={pessoas} />
      <GestaoDeUsuarios permitirCadastro />
    </div>
  </ModalDoPainel>;

  return <ModalDoPainel title="Membros por grupo" onClose={fechar}>
    <div className="corpo-modal">
      <label><span className="label">Grupo</span>
        <select className="input" value={grupo} onChange={e => setGrupo(e.target.value)}>
          {local.groups.map(g => <option key={g} value={g}>{g}</option>)}
        </select>
      </label>
      <div className="mt-4 membros-por-grupo">
        {[...usuarios].map(([email, { nome, cor }]) => (
          <label className="linha-painel cursor-pointer" key={email}>
            <span className="avatar-painel" data-cor={cor}>{iniciais(nome)}</span>
            <span title={email}>{nome}</span>
            <input type="checkbox" role="switch" className="chave-membro" aria-label={nome}
              checked={alteracoes[grupo]?.[email] ?? membros.has(email)}
              onChange={event => {
                const valor = event.target.checked;
                setAlteracoes(prev => ({ ...prev, [grupo]: { ...prev[grupo], [email]: valor } }));
              }} />
          </label>
        ))}
        {!usuarios.size && <p className="my-4 text-sm text-[#717885]">Cadastre uma pessoa para vinculá-la a este grupo.</p>}
      </div>
      <button className="mt-2 text-[13px] font-medium text-[#0672ea] disabled:text-gray-500" disabled={!!Object.keys(alteracoes).length}
        onClick={() => setAvancado(true)}>Grupos e contatos</button>
      {erro && <p role="alert" className="text-sm text-red-700">{erro}</p>}
    </div>
    <footer className="rodape-modal">
      <button className={tema.botaoSecundario} onClick={fechar}>Cancelar</button>
      <button className={tema.botaoPrimario} onClick={salvar}>Salvar membros</button>
    </footer>
  </ModalDoPainel>;
}
