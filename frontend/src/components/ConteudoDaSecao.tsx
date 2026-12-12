import type { Profile } from "../lib/api";
import type { AbaDoPerfil } from "../lib/perfilEmEdicao";
import { useState } from "react";
import { tema } from "../lib/temaClocap";
import type { SecaoDaHome } from "./MenuDaHome";
import { QuadroDeTarefas } from "./QuadroDeTarefas";
import { PaginaDeMetas } from "./PaginaDeMetas";
import { PaginaDePessoas } from "./PaginaDePessoas";
import { GrupoSemPerfis } from "./GrupoSemPerfis";
import { Factory, Files, Store } from "lucide-react";

export function ConteudoDaSecao({ section, perfis, onEdit, onNew }: {
  section: Exclude<SecaoDaHome, "Overview">;
  perfis: Profile[];
  onEdit: (id: string, aba: AbaDoPerfil) => void;
  onNew: () => void;
}) {
  const [busca, setBusca] = useState("");
  if (section === "Metas") return <div className="px-9 py-8"><PaginaDeMetas /></div>;
  if (section === "Pessoas") return <div className="px-9 py-8"><PaginaDePessoas /></div>;
  if (section === "Tarefas") {
    return (
      <section aria-labelledby="home-section-title" className="w-full space-y-4 px-9 py-8">
        <h1 id="home-section-title" className="text-[31px] font-semibold leading-tight tracking-tight text-[#191d26]">Tarefas</h1>
        <QuadroDeTarefas />
      </section>
    );
  }
  const Icone = section === "Lojas" ? Store : section === "Store Factory" ? Factory : Files;
  const documentos = section === "Documentos";
  const acao = documentos ? "Ver arquivos" : section === "Lojas" ? "Abrir loja" : "Configurar geração";
  const encontrados = perfis.filter(p => p.name.toLocaleLowerCase().includes(busca.trim().toLocaleLowerCase()));
  return (
    <div className="space-y-5 px-9 py-8">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h1 className="text-[31px] font-semibold tracking-tight">{section}</h1>
        <input className="input max-w-xs" type="search" placeholder="Buscar perfil" aria-label="Buscar perfil"
          value={busca} onChange={event => setBusca(event.target.value)} />
      </div>
      {!perfis.length ? <GrupoSemPerfis titulo="Nenhum perfil neste grupo" icone={Icone}
        descricao="Crie um perfil ou escolha outro grupo." acao={{ rotulo: "Novo perfil", onClick: onNew }} /> : <>
        <p className="text-sm text-[#626c7a]">{documentos ? "Escolha um perfil para consultar e anexar arquivos." :
          section === "Lojas" ? "Escolha um perfil para acessar os dados da loja e o catálogo." :
          "Escolha um perfil para definir a marca, os produtos e o formato da loja."}</p>
        <ul className="grid gap-4 lg:grid-cols-2 xl:grid-cols-3">
          {encontrados.map(perfil => <li key={perfil.id} className={tema.cartao}>
            <button type="button" className="grid w-full gap-4 rounded-[15px] p-5 text-left hover:bg-[#f8faff]"
              onClick={() => onEdit(perfil.id, documentos ? "Arquivos" : "Loja")}>
              <Icone className="text-[#0672ea]" size={20} />
              <span className="font-semibold [overflow-wrap:anywhere]">{perfil.name}</span>
              <span className="text-sm font-medium text-[#0665cd]">{acao}</span>
            </button>
          </li>)}
        </ul>
        {!encontrados.length && <p className="text-sm">Nenhum perfil encontrado.</p>}
      </>}
    </div>
  );
}
