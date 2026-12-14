import { SeletorDoTopo } from "./SeletorDoTopo";
import { AcoesDaPasta } from "./AcoesDaPasta";
import { ContagemDePerfis, contarPerfis } from "./ContagemDePerfis";
import { Folder, FolderOpen, FolderPlus, Layers, Plus, Search } from "lucide-react";
import { useState } from "react";
import type { Profile } from "../lib/api";
import { tema } from "../lib/temaClocap";

import type { LocalGroups } from "../lib/localGroups";

interface Props {
  descricaoTodos?: string;
  apenasGrupos?: boolean;
  lixeira?: boolean;
  groups: string[];
  somenteSubgrupos?: string[];
  subdivisions: Record<string, string[]>;
  membership: Record<string, string>;
  subdivisionMembership: Record<string, string | null>;
  profiles?: Profile[];
  members?: LocalGroups["members"];
  group: string;
  subdivision: string | null;
  onSelect: (group: string, subdivision: string | null) => void;
  onCreate?: (mode: "group" | "subdivision") => void;
}

export function SeletorDeGrupos({ ativo = true, onAbrir, ...props }: Props & { ativo?: boolean; onAbrir?: () => void }) {
  const { group, subdivision } = props;
  return <SeletorDoTopo rotulo={subdivision ? group + " / " + subdivision : group || "Todos os grupos"} ativo={ativo} onAbrir={onAbrir}>
    {fechar => <ListaDeGrupos {...props}
      onSelect={(name, child) => { fechar(); props.onSelect(name, child); }}
      onCreate={props.onCreate && (mode => { fechar(); props.onCreate?.(mode); })} />}
  </SeletorDoTopo>;
}

export function ListaDeGrupos({ descricaoTodos, apenasGrupos = false, ajustes, administrar, somenteSubgrupos, lixeira = false, groups, subdivisions, membership, subdivisionMembership, profiles = [], members, group, subdivision, onSelect, onCreate }: Props & { ajustes?: boolean; administrar?: boolean }) {
  const [search, setSearch] = useState("");
  const [expanded, setExpanded] = useState<string[]>(subdivision ? [group] : []);
  const contagem = contarPerfis(profiles, {membership, subdivisionMembership}, lixeira);
  const alternar = (nome: string) => setExpanded(atuais => atuais.includes(nome) ? atuais.filter(g => g !== nome) : [...atuais, nome]);
  const query = search.trim().toLocaleLowerCase("pt-BR");
  const permiteBusca = groups.length > 6 || !apenasGrupos && groups.some(name => (subdivisions[name]?.length ?? 0) > 6);
  const buscaRotulo = apenasGrupos ? "Pesquisar grupos" : "Pesquisar grupos e subdivisões";
  const acoes = onCreate && <footer className="rodape-modal">
      {groups.length > 0 && <button type="button" className={tema.botaoSecundario} onClick={() => onCreate("subdivision")}><FolderPlus size={16} /> Nova subdivisão</button>}
      <button type="button" className={tema.botaoPrimario} onClick={() => onCreate("group")}><Plus size={16} /> Novo grupo</button>
    </footer>;
  return <section aria-label={apenasGrupos ? "Grupos" : "Grupos e subdivisões"}>
    {ajustes && <div className="barra-painel"><h2>Grupos</h2>{acoes}</div>}
    <div className="corpo-modal lista-grupos">
      {permiteBusca && <label className="busca-painel">
        <Search size={16} />
        <input aria-label={buscaRotulo} type="search" placeholder={buscaRotulo} value={search} onChange={event => setSearch(event.target.value)} />
      </label>}
      {!ajustes && !query && <button type="button" className="linha-painel todos-grupos" aria-label="Todos os grupos" aria-current={!group || undefined} onClick={() => onSelect("", null)}>
        <span className="icone-tile"><Layers size={20} /></span>
        <span>Todos os grupos<small>{descricaoTodos ?? (members ? "Ver todos os membros" : lixeira ? "Ver todos os perfis na lixeira" : "Ver todos os perfis")}</small></span>
      </button>}
      {groups.map((name, index) => {
        const matches = name.toLocaleLowerCase("pt-BR").includes(query);
        const children = apenasGrupos ? [] : (subdivisions[name] ?? []).filter(child => matches || child.toLocaleLowerCase("pt-BR").includes(query));
        if (!matches && !children.length) return null;
        const podeAbrirRaiz = !ajustes && !apenasGrupos && !somenteSubgrupos?.includes(name);
        const open = (children.length > 0 || podeAbrirRaiz) && (!!query || expanded.includes(name));
        const Icon = open ? FolderOpen : Folder;
        return <article key={name} className="mb-2 rounded-xl border border-[#e4e7ed] px-3">
          <div className="flex items-center gap-2">
            <button type="button" className="linha-painel min-w-0 flex-1" aria-label={name} onClick={() => apenasGrupos ? onSelect(name, null) : alternar(name)}
              aria-current={apenasGrupos && group === name || undefined} aria-expanded={apenasGrupos ? undefined : open}>
              <span className="icone-tile" data-cor={[0,1,3,2,4][index % 5]}><Icon size={19} /></span>
              <span className="truncate">{name}</span>
            </button>
            {ajustes && administrar && <AcoesDaPasta grupo={name} sub={null} />}
          </div>
          {open && <div className="subdivisoes border-t border-[#e4e7ed] pt-2">
            {podeAbrirRaiz && <button type="button" aria-label={"Abrir grupo " + name} onClick={() => onSelect(name, null)}
              aria-current={group === name && !subdivision || undefined}><FolderOpen size={15} /> Abrir grupo</button>}
            {children.map(child => <div key={child} className="flex items-center gap-2"><button className="min-w-0 flex-1" type="button" aria-label={name + " / " + child}
              onClick={() => onSelect(name, child)} aria-current={group === name && subdivision === child || undefined}>
              <Folder size={15} className="shrink-0" />{child}
              <ContagemDePerfis valor={contagem.pasta(name, child)} />
            </button>{ajustes && administrar && <AcoesDaPasta grupo={name} sub={child} />}</div>)}
          </div>}
        </article>;
      })}
      {query && !groups.some(g => [g, ...(apenasGrupos ? [] : subdivisions[g] ?? [])].some(n => n.toLocaleLowerCase("pt-BR").includes(query))) && <p className="sem-grupos">{apenasGrupos ? "Nenhum grupo encontrado." : "Nenhum grupo ou subdivisão encontrado."}</p>}
    </div>
    {!ajustes && !lixeira && acoes}
  </section>;
}
