import { SeletorDoTopo } from "./SeletorDoTopo";
import { AcoesDaPasta } from "./AcoesDaPasta";
import { ContagemDePerfis, contarPerfis } from "./ContagemDePerfis";
import { Folder, Layers, Search } from "lucide-react";
import { useId, useState } from "react";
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

export function ListaDeGrupos({ descricaoTodos, apenasGrupos = false, ajustes, administrar, somenteSubgrupos, lixeira = false, groups, subdivisions, membership, subdivisionMembership, profiles = [], group, subdivision, onSelect, onCreate }: Props & { ajustes?: boolean; administrar?: boolean }) {
  const [search, setSearch] = useState("");
  const [expanded, setExpanded] = useState<string[]>(subdivision ? [group] : []);
  const contagem = contarPerfis(profiles, {membership, subdivisionMembership}, lixeira);
  const [recolhidos, recolher] = useState<string[]>([]);
  const id = useId();
  const query = search.trim().toLocaleLowerCase("pt-BR");
  const permiteBusca = groups.length > 6 || !apenasGrupos && groups.some(name => (subdivisions[name]?.length ?? 0) > 6);
  const buscaRotulo = apenasGrupos ? "Pesquisar grupos" : "Pesquisar grupos e subdivisões";
  const acoes = onCreate && <>
    {groups.length > 0 && <button type="button" className={tema.botaoSecundario} onClick={() => onCreate("subdivision")}>Nova subdivisão</button>}
    <button type="button" className={tema.botaoPrimario} onClick={() => onCreate("group")}>Novo grupo</button>
  </>;
  const coincide = (nome: string) => nome.toLocaleLowerCase("pt-BR").includes(query);
  const pastas = groups.flatMap(name => {
    const matches = coincide(name);
    const children = apenasGrupos ? [] : (subdivisions[name] ?? []).filter(child => matches || coincide(child));
    return matches || children.length ? [{ name, children }] : [];
  });
  const mostrarTodos = !ajustes && !query;
  const gerenciar = ajustes && administrar;
  return <section aria-label={apenasGrupos ? "Grupos" : "Grupos e subdivisões"} className="ui-grupos">
    {ajustes && <div className="barra-painel"><h2 className="ui-titulo-ajuste">Grupos</h2><div className="acoes-painel">{acoes}</div></div>}
    <div className="corpo-modal lista-grupos">
      {permiteBusca && <label className="busca-painel">
        <Search size={16} />
        <input aria-label={buscaRotulo} type="search" placeholder={buscaRotulo} value={search}
          onChange={event => { setSearch(event.target.value); recolher([]); }} />
      </label>}
      {(mostrarTodos || pastas.length > 0) && <div className="ui-lista ui-pastas">
        {mostrarTodos && <button type="button" className="ui-linha" aria-label="Todos os grupos" aria-current={!group || undefined} onClick={() => onSelect("", null)}>
          <Layers size={17} aria-hidden="true" />
          <span>Todos os grupos{descricaoTodos && <small>{descricaoTodos}</small>}</span>
        </button>}
        {pastas.map(({ name, children }, index) => {
          const podeAbrirRaiz = !ajustes && !apenasGrupos && !somenteSubgrupos?.includes(name);
          const open = query ? !recolhidos.includes(name) : expanded.includes(name);
          const titulo = <><Folder size={17} aria-hidden="true" /><span>{name}</span></>;
          const listaId = id + "-" + index;
          return <article key={name} className={gerenciar ? "ui-pasta-gerenciavel" : undefined}>
            {apenasGrupos ? <button type="button" className="ui-linha" aria-current={group === name || undefined}
              onClick={() => onSelect(name, null)}>{titulo}</button>
            : !podeAbrirRaiz && !children.length ? <div className="ui-linha">{titulo}</div>
            : <details className="ui-expansivel" open={open}>
              <summary role="button" aria-label={name} aria-expanded={open} aria-controls={open ? listaId : undefined}
                onClick={event => {
                  event.preventDefault();
                  const definir = query ? recolher : setExpanded;
                  definir(lista => lista.includes(name) ? lista.filter(g => g !== name) : [...lista, name]);
                }}>{titulo}</summary>
              {open && <div id={listaId} className="ui-subpastas">
                {podeAbrirRaiz && <button type="button" className="ui-linha" aria-label={"Abrir grupo " + name}
                  onClick={() => onSelect(name, null)} aria-current={group === name && !subdivision || undefined}>Abrir grupo</button>}
                {children.map(child => <div key={child} className="ui-subpasta">
                  <button className="ui-linha" type="button" aria-label={name + " / " + child}
                    onClick={() => onSelect(name, child)} aria-current={group === name && subdivision === child || undefined}>
                    <span>{child}</span>
                    <ContagemDePerfis valor={contagem.pasta(name, child)} />
                  </button>
                  {gerenciar && <AcoesDaPasta grupo={name} sub={child} />}
                </div>)}
              </div>}
            </details>}
            {gerenciar && <AcoesDaPasta grupo={name} sub={null} />}
          </article>;
        })}
      </div>}
      {!mostrarTodos && !pastas.length && <p className="texto-vazio">{!query ? "Nenhum grupo criado." : apenasGrupos ? "Nenhum grupo encontrado." : "Nenhum grupo ou subdivisão encontrado."}</p>}
    </div>
    {!ajustes && !lixeira && acoes && <footer className="rodape-modal">{acoes}</footer>}
  </section>;
}
