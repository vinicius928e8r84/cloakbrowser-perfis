import { NotificacoesDoPainel } from "./NotificacoesDoPainel";
import { useListaDePerfis } from "../hooks/useListaDePerfis";
import type { AbaDoPerfil, EditorDePerfil, Destino } from "../lib/perfilEmEdicao";
import { ArrowDownToLine, ArrowUpDown, Plus } from "lucide-react";
import { useEffect, useRef, useState, type FormEvent, type ReactNode } from "react";
import { api, type Profile, type ProfileCreateData } from "../lib/api";
import { LinhaDaHome } from "./LinhaDaHome";
import type { ItemDoLote } from "../lib/loteApi";
import { SeletorDeGrupos } from "./SeletorDeGrupos";
import { PaginaDoPerfil } from "./PaginaDoPerfil";
import { ConteudoDaSecao } from "./ConteudoDaSecao";
import { BarraSuperior } from "./BarraSuperior";
import { BarraDaLista } from "./BarraDaLista";
import { RodapeDaLista } from "./RodapeDaLista";
import { DialogosDaHome } from "./DialogosDaHome";
import { crmApi } from "../lib/crmApi";
import { tema } from "../lib/temaClocap";
import { MenuDaHome, type SecaoDaHome } from "./MenuDaHome";
import { general, groupsChanged, readGroups, saveGroups, type LocalGroups } from "../lib/localGroups";

type Label = Profile["tags"][number];

interface Props {
  profiles: Profile[];
  lote: { itens: Record<string, ItemDoLote>; ativo: boolean; iniciar: (ids: string[]) => Promise<void> };
  notification: string | null;
  tools: ReactNode;
  onNew: (afterCreate: (id: string) => void, importar?: boolean) => void;
  onSettings: () => void;
  onEdit: (id: string, aba?: AbaDoPerfil) => void;
  onView: (id: string) => void;
  onToggleRun: (profile: Profile) => Promise<void>;
  onWarmup: (id: string) => Promise<void>;
  onArchive: (id: string) => Promise<void>;
  onRestore: (id: string) => Promise<void>;
  onDuplicate: (id: string, includeBrowserState: boolean) => Promise<Profile | undefined>;
  onReset: (id: string) => Promise<void>;
  update: (id: string, data: Partial<ProfileCreateData>) => Promise<Profile | undefined>;
  editor?: EditorDePerfil;
}

export function HomePerfis(props: Props) {
  const [section, setSection] = useState<SecaoDaHome>("Overview");
  const [local, setLocal] = useState(readGroups);
  useEffect(() => {
    const refresh = () => setLocal(readGroups());
    window.addEventListener(groupsChanged, refresh);
    return () => window.removeEventListener(groupsChanged, refresh);
  }, []);
  const [group, setGroup] = useState("");
  const [subdivision, setSubdivision] = useState<string | null>(null);
  const [directIp, setDirectIp] = useState<string | null>(null);
  const [notifications, setNotifications] = useState(false);
  const [tagEditor, setTagEditor] = useState<{ profileId?: string } | null>(null);
  const [duplicateId, setDuplicateId] = useState<string | null>(null);
  const [descriptionId, setDescriptionId] = useState<string | null>(null);
  const [moving, setMoving] = useState<string | null>(null);
  const [tarefaDe, setTarefaDe] = useState<Profile | null>(null);
  const destinoNovo = useRef<Destino>({ grupo: general, subdivisao: null });
  const [menuAberto, setMenuAberto] = useState(false);
  const [recolhida, setRecolhida] = useState(false);
  const [conta, setConta] = useState({ nome: "Acesso local", papel: "Administrador" });
  useEffect(() => {
    let ativo = true;
    crmApi.sessao()
      .then((resposta) => {
        if (!ativo || !resposta.pessoa?.nome) return;
        setConta({ nome: resposta.pessoa.nome, papel: resposta.pessoa.papel === "admin" ? "Administrador" : "Membro" });
      })
      .catch(() => {});
    return () => { ativo = false; };
  }, []);
  const [groupEditor, setGroupEditor] = useState<"group" | "subdivision" | null>(null);
  const [name, setName] = useState("");
  const [color, setColor] = useState("#36b9a7");
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");
  const {
    ordem, setOrdem, aba, setAba, setPagina, grade, setGrade, query, setQuery, tagFilter, setTagFilter, pais, setPais, trash, setTrash,
    batch, setBatch, checked, setChecked, active, archived, tags, search, paises, visible, porAba, porPagina,
    totalDePaginas, paginaAtual, paginaVisivel, visibleIds, selectedProfiles, allChecked, limpar,
  } = useListaDePerfis(props.profiles, local, group, subdivision);
  const perfil = props.editor?.profile;
  const destino = perfil ? {
    grupo: local.membership[perfil.id] ?? general,
    subdivisao: local.subdivisionMembership[perfil.id] ?? null,
  } : { grupo: group || general, subdivisao: subdivision };
  const duplicateProfile = props.profiles.find(({ id }) => id === duplicateId);
  const descriptionProfile = props.profiles.find(({ id }) => id === descriptionId);
  const tagProfile = props.profiles.find(({ id }) => id === tagEditor?.profileId);
  const needsDirectIp = section === "Overview" && !props.editor && visible.some((profile) => !profile.proxy && !profile.creator_ip);
  useEffect(() => {
    if (!needsDirectIp) return;
    let active = true;
    api.directIp().then(({ ip }) => { if (active) setDirectIp(ip); }).catch(() => {});
    return () => { active = false; };
  }, [needsDirectIp]);

  function changeLocal(change: (previous: LocalGroups) => LocalGroups) {
    const next = change(readGroups());
    try { saveGroups(next); }
    catch { setMessage("Não consegui salvar os grupos neste navegador."); }
  }

  function move(id: string, target: string, section: string | null = null) {
    changeLocal((previous) => ({
      ...previous,
      membership: { ...previous.membership, [id]: target },
      subdivisionMembership: { ...previous.subdivisionMembership, [id]: section },
    }));
    setMoving(null);
  }

  function navegar(secao: SecaoDaHome, lixeira = false) {
    if (props.editor?.salvando) return;
    props.editor?.onFechar();
    setSection(secao);
    setMenuAberto(false);
    setTrash(lixeira);
    setMessage("");
    limpar();
  }

  function selectGroup(target: string, section: string | null = null) {
    navegar("Overview");
    setGroup(target);
    setSubdivision(section);
  }

  function novoPerfil(importar = false) {
    destinoNovo.current = destino;
    props.onNew(id => move(id, destinoNovo.current.grupo, destinoNovo.current.subdivisao), importar);
  }

  function openEditor(profileId?: string) {
    setName("");
    setMessage("");
    setTagEditor({ profileId });
  }

  async function toggleTag(label: Label) {
    if (!tagProfile || tagProfile.trava) return !tagEditor?.profileId;
    const current = tagProfile.tags;
    const next = current.some(({ tag }) => tag === label.tag) ? current.filter(({ tag }) => tag !== label.tag) : [...current, label];
    return Boolean(await props.update(tagProfile.id, { tags: next }));
  }

  async function createTag(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const tag = name.trim();
    if (!tag || busy) return;
    if (tags.some((item) => item.tag.toLocaleLowerCase("pt-BR") === tag.toLocaleLowerCase("pt-BR"))) {
      setMessage("Já existe uma tag com esse nome neste grupo.");
      return;
    }
    setBusy(true);
    try {
      const label = { tag, color };
      if (!(await toggleTag(label))) {
        setMessage("O perfil não aceitou a nova tag.");
        return;
      }
      const origem = tagProfile ? local.membership[tagProfile.id] ?? general : group || general;
      changeLocal(previous => ({ ...previous, tags: { ...previous.tags, [origem]: [...(previous.tags[origem] ?? []), label] } }));
      setTagEditor(null);
      setMessage("");
    } finally { setBusy(false); }
  }

  async function deleteTag(tag: string) {
    const tagged = active.filter((profile) => profile.tags.some((label) => label.tag === tag));
    if (tagged.some((profile) => profile.trava)) {
      setMessage("Feche os perfis em uso antes de remover esta tag.");
      return;
    }
    if (!window.confirm(`Apagar a tag “${tag}” dos perfis ativos deste grupo?`)) return;
    setBusy(true);
    try {
      for (const profile of tagged) {
        if (!(await props.update(profile.id, { tags: profile.tags.filter((item) => item.tag !== tag) }))) {
          setMessage("A remoção ficou incompleta. Você pode tentar novamente.");
          return;
        }
      }
      changeLocal((previous) => ({ ...previous, tags: { ...previous.tags, [group]: (previous.tags[group] ?? []).filter((item) => item.tag !== tag) } }));
      if (tagFilter === tag) setTagFilter(null);
      setMessage("");
    } finally { setBusy(false); }
  }

  function createGroup(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const target = name.trim();
    if (!target) return;
    if (Object.hasOwn(Object.prototype, target)) {
      setMessage("Escolha outro nome.");
      return;
    }
    if (groupEditor === "subdivision") {
      const parent = String(new FormData(event.currentTarget).get("parent") || general);
      const existing = local.subdivisions[parent] ?? [];
      if (existing.some((value) => value.toLowerCase() === target.toLowerCase())) {
        setMessage("Já existe uma subdivisão com esse nome neste grupo.");
        return;
      }
      changeLocal((previous) => ({
        ...previous,
        subdivisions: { ...previous.subdivisions, [parent]: [...(previous.subdivisions[parent] ?? []), target] },
      }));
      selectGroup(parent, target);
      setGroupEditor(null);
      return;
    }
    if (local.groups.some((value) => value.toLowerCase() === target.toLowerCase())) {
      setMessage("Já existe um grupo com esse nome.");
      return;
    }
    changeLocal((previous) => ({ ...previous, groups: [...previous.groups, target] }));
    selectGroup(target);
    setGroupEditor(null);
  }

  return (
    <div className="clocap flex min-h-0 flex-1 bg-white text-[#191d26]" data-menu={menuAberto} onKeyDown={e => {
      if (e.key === "Escape") setMenuAberto(false);
    }}>
      {menuAberto && <button type="button" aria-label="Fechar menu" className="fixed inset-0 z-30 bg-black/25 md:hidden" onClick={() => setMenuAberto(false)} />}
      <MenuDaHome
        section={section}
        onSelect={secao => navegar(secao)}
        onSettings={() => { setMenuAberto(false); props.onSettings(); }}
        recolhida={recolhida && !menuAberto}
        conta={conta}
        lixeira={{ quantidade: archived.length, aberta: trash, onOpen: () => navegar("Overview", !trash) }}
      />
      <div className="flex min-h-0 min-w-0 flex-1 flex-col">
        <BarraSuperior
          grupo={
            <SeletorDeGrupos
              groups={local.groups}
              subdivisions={local.subdivisions}
              membership={local.membership}
              subdivisionMembership={local.subdivisionMembership}
              profiles={props.profiles}
              group={group}
              subdivision={subdivision}
              onSelect={selectGroup}
              onCreate={(mode) => { setName(""); setMessage(""); setGroupEditor(mode); }}
            />
          }
          direita={props.tools}
          onRecolher={() => window.innerWidth < 768 ? setMenuAberto(!menuAberto) : setRecolhida(!recolhida)}
          onNotificacoes={() => setNotifications(!notifications)}
          notificacoesAbertas={notifications}
        />
        {notifications && <NotificacoesDoPainel aviso={props.notification} onFechar={() => setNotifications(false)} />}

        <main key={props.editor ? "editor" : section} className="min-h-0 flex-1 overflow-y-auto bg-white">
          {props.editor ? (
            <PaginaDoPerfil key={perfil?.id ?? "novo"} {...props.editor} local={local} destino={destino}
              cronograma={perfil ? () => void props.onWarmup(perfil.id) : undefined}
              onDestino={alvo => {
                if (perfil) move(perfil.id, alvo.grupo, alvo.subdivisao);
                else destinoNovo.current = alvo;
              }} />
          ) : section !== "Overview" ? (
            <ConteudoDaSecao key={section} section={section} perfis={active} onEdit={props.onEdit} onNew={() => novoPerfil()} />
          ) : null}

          {!props.editor && section === "Overview" && (
            <div className="space-y-5 px-9 py-8">
              <div className="flex flex-wrap items-center gap-3">
                <div className="flex items-center gap-3">
                  <h1 className="text-[31px] font-semibold leading-tight tracking-tight text-[#191d26]">
                    {trash ? "Lixeira" : subdivision || group || "Perfis"}
                  </h1>
                  <span className="rounded-[8px] bg-[#f1f3f6] px-2.5 py-1 text-sm font-medium text-[#697282]">{porAba.length}</span>
                </div>
                <div className="ml-auto flex flex-wrap items-center gap-2">
                  {trash ? <button className={tema.botaoSecundario} onClick={() => navegar("Overview")}>Ver perfis</button> : <>
                  {!group && <button type="button" className={tema.botaoSecundario} onClick={() => novoPerfil(true)}>
                    <ArrowDownToLine size={16} /> Importar
                  </button>}
                  <button type="button" className={tema.botaoPrimario} onClick={() => novoPerfil()}>
                    <Plus size={17} aria-hidden="true" /> Novo perfil
                  </button></>}
                </div>
              </div>

              <BarraDaLista
                acoes={props}
                aba={aba}
                onAba={setAba}
                query={query}
                onQuery={setQuery}
                onPagina={setPagina}
                grade={grade} setGrade={setGrade}
                pais={pais} setPais={setPais} paises={paises}
                salvarTags={props.update} todosGrupos={!group}
                tags={tags}
                tagFilter={tagFilter}
                onTagFilter={setTagFilter}
                onNovaTag={() => openEditor()}
                onApagarTag={(tag) => void deleteTag(tag)}
                busy={busy}
                trash={trash}
                mensagem={tagEditor || groupEditor ? "" : message}
                selecionados={selectedProfiles.length}
                batch={batch}
                setBatch={setBatch}
                selectedProfiles={selectedProfiles}
                iniciarLote={props.lote?.iniciar}
                onLoteIniciado={() => setChecked([])}
              />


              <div className={grade ? "grade-perfis" : `lista-perfis overflow-hidden ${tema.cartao}`}>
                <table className="w-full table-fixed text-left">
                  <thead className="h-11 bg-[#f8f9fb] text-[12px] font-medium text-[#666f7d]">
                    <tr>
                      <th className="w-12 pl-5 pr-2">
                        <input type="checkbox" aria-label="Selecionar todos os perfis visíveis" checked={allChecked} disabled={!porAba.length}
                          className="size-4 rounded-[5px] border-[#d3d8e0]"
                          onChange={() => setChecked(allChecked ? [] : visibleIds)} />
                      </th>
                      <th className="w-[26%]" aria-sort={!ordem ? "none" : ordem === 1 ? "ascending" : "descending"}>
                        <button type="button" className="flex items-center gap-1" onClick={() => setOrdem(ordem === 1 ? -1 : 1)}>
                          Perfil <ArrowUpDown size={13} />
                        </button>
                      </th>
                      <th className="w-[20%]">Conexão</th>
                      <th className="w-[18%]">Tags {!trash && <button aria-label="Nova tag" type="button" className="align-middle" onClick={() => openEditor()}><Plus size={14} /></button>}</th>
                      <th className="w-[13%]">Status</th>
                      <th className="w-[13%]">Último uso</th>
                      <th className="w-14"><span className="sr-only">Opções</span></th>
                    </tr>
                  </thead>
                  <tbody>
                    {paginaVisivel.map((profile) => <LinhaDaHome key={profile.id} profile={profile} directIp={directIp} itemDoLote={props.lote?.itens[profile.id]}
                      checked={checked.includes(profile.id)} onCheck={() => setChecked(checked.includes(profile.id) ? checked.filter((id) => id !== profile.id) : [...checked, profile.id])}
                      onEdit={() => props.onEdit(profile.id)} onDescription={() => setDescriptionId(profile.id)} onRename={async (name) => { await props.update(profile.id, { name }); }} onView={() => props.onView(profile.id)} onToggleRun={() => props.onToggleRun(profile)} onTags={() => openEditor(profile.id)}
                      onWarmup={() => props.onWarmup(profile.id)} onRestore={() => props.onRestore(profile.id)}
                      onMove={() => setMoving(profile.id)}
                      onNewTask={() => { setMessage(""); setTarefaDe(profile); }}
                      onDuplicate={() => setDuplicateId(profile.id)}
                      onReset={async () => {
                        if (window.confirm(`Resetar “${profile.name}”? Cookies, histórico e dados dos sites serão apagados. Favoritos e configurações serão mantidos.`)) {
                          await props.onReset(profile.id);
                        }
                      }}
                      onArchive={async () => { if (window.confirm(`Mover “${profile.name}” para a lixeira? Você poderá restaurar o perfil.`)) await props.onArchive(profile.id); }}
                    />)}
                    {!porAba.length && (
                      <tr>
                        <td colSpan={7} className="px-6 py-16 text-center text-sm text-[#717885]">
                          {trash ? "Nenhum perfil na lixeira." : search || tagFilter || pais || aba !== "todos" ? "Nenhum perfil corresponde aos filtros." : "Nenhum perfil neste grupo."}
                        </td>
                      </tr>
                    )}
                  </tbody>
                </table>
              </div>

              <RodapeDaLista
                total={porAba.length}
                paginaAtual={paginaAtual}
                totalDePaginas={totalDePaginas}
                porPagina={porPagina}
                onPagina={setPagina}
                grupo={group}
                subdivisao={subdivision}
              />
            </div>
          )}
        </main>
      </div>

      <DialogosDaHome
        duplicateProfile={duplicateProfile}
        onDuplicate={props.onDuplicate}
        onFecharDuplicate={() => setDuplicateId(null)}
        descriptionProfile={descriptionProfile}
        onUpdate={props.update}
        onFecharDescricao={() => setDescriptionId(null)}
        tagEditor={tagEditor}
        tagProfile={tagProfile}
        tags={tags}
        name={name}
        color={color}
        busy={busy}
        message={message}
        setName={setName}
        setColor={setColor}
        setBusy={setBusy}
        setMessage={setMessage}
        createTag={createTag}
        toggleTag={toggleTag}
        onFecharTag={() => { setTagEditor(null); setMessage(""); }}
        local={local}
        groupEditor={groupEditor}
        group={group || general}
        onFecharGrupo={() => { setGroupEditor(null); setMessage(""); }}
        createGroup={createGroup}
        tarefaDe={tarefaDe}
        onFecharTarefa={() => setTarefaDe(null)}
        onTarefaCriada={(titulo, perfil) => setMessage(`Tarefa “${titulo}” criada para o perfil “${perfil}”. Veja em Tarefas.`)}
        moving={moving}
        onMover={move}
        onFecharMover={() => setMoving(null)}
      />
    </div>
  );
}
