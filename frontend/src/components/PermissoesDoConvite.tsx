import { ChevronRight } from "lucide-react";
import { useState } from "react";
import { ModalDoPainel } from "./ModalDoPainel";
import { tema } from "../lib/temaClocap";

const acoesDePerfil = [
  { id: "geral.perfis.abrir", nome: "Abrir perfil" },
  { id: "geral.perfis.criar", nome: "Criar perfil" },
  { id: "geral.perfis.editar", nome: "Editar perfil" },
  { id: "geral.perfis.excluir", nome: "Excluir perfil" },
  { id: "geral.perfis.usuario", nome: "Usuário" },
  { id: "geral.perfis.criar-loja", nome: "Criar loja" },
  { id: "geral.perfis.contestacao", nome: "Contestação" },
  { id: "geral.perfis.arquivos", nome: "Arquivos" },
  { id: "geral.perfis.push-proxy", nome: "Puxar proxy" },
] as const;
const acoesDeGrupo = [
  { id: "geral.perfis.criar-grupo", nome: "Criar grupo" },
  { id: "geral.perfis.editar-grupo", nome: "Editar grupo" },
  { id: "geral.perfis.excluir-grupo", nome: "Excluir grupo" },
] as const;
const acoesDeTag = [
  { id: "geral.perfis.criar-tag", nome: "Criar tag" },
  { id: "geral.perfis.editar-tag", nome: "Editar tag" },
  { id: "geral.perfis.excluir-tag", nome: "Excluir tag" },
] as const;
const recursosDeEquipe = [
  { id: "geral.tarefas", nome: "Tarefas" },
  { id: "geral.metas", nome: "Metas" },
] as const;
const pessoas = { nome: "Pessoas", acoes: [
  { id: "geral.pessoas.adicionar", nome: "Adicionar pessoas à equipe" },
  { id: "geral.pessoas.editar", nome: "Editar pessoas da equipe" },
  { id: "geral.pessoas.excluir", nome: "Excluir pessoas da equipe" },
] } as const;
const categorias = [
  { nome: "Perfis", acoes: acoesDePerfil },
  { nome: "Grupos", acoes: acoesDeGrupo },
  { nome: "Tags", acoes: acoesDeTag },
] as const;
const opcoes = [...acoesDePerfil, ...acoesDeGrupo, ...acoesDeTag, ...recursosDeEquipe, ...pessoas.acoes];
type Acesso = typeof opcoes[number]["id"];
function acessosIndividuais(permissoes?: PermissoesRegistradas | null) {
  const salvos = permissoes?.acessos ?? [];
  return opcoes.filter(item => salvos.includes(item.id) ||
    (salvos.includes("geral.pessoas") && item.id.startsWith("geral.pessoas.")) ||
    (salvos.includes("geral.perfis") && item.id.startsWith("geral.perfis."))).map(item => item.id);
}
export type PermissoesRegistradas = {
  email: string;
  acessos?: (Acesso | "geral.perfis" | "geral.pessoas")[];
  papel?: "fundador" | "leitor" | "operador" | "admin";
  registradoEm: string;
};
type Categoria = typeof categorias[number] | typeof pessoas;
export function resumoDasPermissoes(permissoes?: PermissoesRegistradas | null) {
  const acessos = acessosIndividuais(permissoes);
  function resumoCategoria({ nome, acoes }: Categoria) {
    const marcadas = acoes.filter(item => acessos.includes(item.id));
    if (!marcadas.length) return [];
    return marcadas.length === acoes.length ? [nome] : [`${nome} (${marcadas.map(item => item.nome).join(", ")})`];
  }
  const geral = categorias.flatMap(resumoCategoria);
  const equipes = [...recursosDeEquipe.filter(item => acessos.includes(item.id)).map(item => item.nome), ...resumoCategoria(pessoas)];
  const secoes = [geral.length && "Geral: " + geral.join(", "), equipes.length && "Equipes: " + equipes.join(", ")].filter(Boolean);
  if (secoes.length) return secoes.join(" · ");
  const anteriores = { fundador: "Fundador", leitor: "Leitor", operador: "Membro", admin: "Administrador" };
  return permissoes?.papel ? anteriores[permissoes.papel] : "Permissões não registradas";
}

export function PermissoesDoConvite({ email, atual, registrar, fechar, ator, editando = false }: {
  email: string;
  atual: PermissoesRegistradas | null;
  editando?: boolean;
  ator?: string;
  registrar: (permissoes: PermissoesRegistradas) => void;
  fechar: () => void;
}) {
  const escolherTipo = !editando && (ator === "admin" || ator === "fundador");
  const [tipo, setTipo] = useState<"fundador" | "admin" | "operador">(() => {
    if (atual?.papel === "operador" || atual?.papel === "admin") return atual.papel;
    if (atual?.papel === "fundador" && ator === "fundador") return "fundador";
    return ator === "fundador" ? "admin" : "operador";
  });
  const privilegiado = escolherTipo && tipo !== "operador";
  const [escolhidos, setAcessos] = useState<Acesso[]>(() => atual && !privilegiado ? acessosIndividuais(atual) : opcoes.map(item => item.id));

  const acessos = privilegiado ? opcoes.map(item => item.id) : escolhidos;
  const [aberta, setAberta] = useState<string | null>(null);
  const todos = acessos.length === opcoes.length;

  function alternar(ids: Acesso[], marcado: boolean) {
    setAcessos(atuais => [...atuais.filter(id => !ids.includes(id)), ...(marcado ? ids : [])]);
  }
  function opcao(item: typeof opcoes[number]) {
    return <label key={item.id} className="flex cursor-pointer items-center gap-3 text-sm">
      <input disabled={privilegiado} type="checkbox" checked={acessos.includes(item.id)} onChange={e => alternar([item.id], e.target.checked)} />
      {item.nome}
    </label>;
  }
  function categoria({ nome, acoes }: Categoria) {
    const quantidade = acoes.filter(item => acessos.includes(item.id)).length;
    return <div key={nome} role="group" aria-label={nome} className="space-y-3">
      <div className="flex items-center justify-between gap-3">
        <button type="button" aria-label={`${nome} ${quantidade} de ${acoes.length}`} aria-expanded={aberta === nome} aria-controls={`permissoes-${nome}`}
          className="flex min-h-8 flex-1 items-center gap-2 text-left text-sm font-medium"
          onClick={() => setAberta(aberta === nome ? null : nome)}>
          <ChevronRight size={16} aria-hidden="true" className={aberta === nome ? "rotate-90" : ""} />
          {nome}
          <span className="text-xs font-normal text-gray-500">{quantidade} de {acoes.length}</span>
        </button>
        <input disabled={privilegiado} type="checkbox" aria-label={nome} checked={quantidade === acoes.length}
          onChange={e => alternar(acoes.map(item => item.id), e.target.checked)} />
      </div>
      <div hidden={aberta !== nome} id={`permissoes-${nome}`} className="ml-2 space-y-3 border-l border-[#e4e7ed] pl-4">
        {acoes.map(opcao)}
      </div>
    </div>;
  }
  return <ModalDoPainel className="open:flex flex-col overflow-hidden" title="Permissões do convidado" onClose={fechar}>
    <form className="flex min-h-0 flex-col" onSubmit={e => {
      e.preventDefault();
      if (editando || acessos.length) registrar({ email, acessos, ...(escolherTipo && { papel: tipo }), registradoEm: new Date().toISOString() });
    }}>
      <div className="corpo-modal campos-modal min-h-0 overflow-y-auto">
        <p className="break-all text-sm">Defina as permissões de <strong>{email}</strong>.</p>
        {escolherTipo && <details className="rounded-xl border border-[#e4e7ed] px-4 py-3">
          <summary className="cursor-pointer text-sm font-medium">Tipo de conta · {tipo === "fundador" ? "Fundador" : tipo === "admin" ? "Admin" : "Usuário"}</summary>
          <fieldset className="mt-3 grid gap-2">
            <legend className="sr-only">Tipo de conta</legend>
            <label className="flex items-center gap-2 text-sm"><input type="radio" name="tipo-convite" checked={tipo === "operador"} onChange={() => setTipo("operador")} />Usuário</label>
            <label className="flex items-center gap-2 text-sm"><input type="radio" name="tipo-convite" checked={tipo === "admin"} onChange={() => setTipo("admin")} />Admin</label>
            {ator === "fundador" && <label className="flex items-center gap-2 text-sm"><input type="radio" name="tipo-convite" checked={tipo === "fundador"} onChange={() => setTipo("fundador")} />Fundador</label>}
          </fieldset>
        </details>}
          <label className="flex cursor-pointer items-center gap-3 border-b border-[#e4e7ed] pb-3 text-sm font-medium">
            <input disabled={privilegiado} type="checkbox" checked={todos} onChange={e => setAcessos(e.target.checked ? opcoes.map(item => item.id) : [])} />
            Selecionar tudo
          </label>
        <fieldset className="space-y-3 rounded-xl border border-[#e4e7ed] p-4">
          <legend className="px-1 font-medium">Geral</legend>
          {categorias.map(categoria)}
        </fieldset>
        <fieldset className="space-y-3 rounded-xl border border-[#e4e7ed] p-4">
          <legend className="px-1 font-medium">Equipes</legend>
          {recursosDeEquipe.map(opcao)}
          {categoria(pessoas)}
        </fieldset>
      </div>
      <footer className="rodape-modal shrink-0 bg-white">
        <button type="button" className={tema.botaoSecundario} onClick={fechar}>Cancelar</button>
        <button className={tema.botaoPrimario} disabled={!editando && !acessos.length}>{editando ? "Salvar permissões" : "Registrar permissões"}</button>
      </footer>
    </form>
  </ModalDoPainel>;
}
