import { ArrowUpDown, Plus } from "lucide-react";
import type { useListaDePerfis } from "../hooks/useListaDePerfis";
import { api, type Profile } from "../lib/api";
import type { LocalGroups } from "../lib/localGroups";
import { tema } from "../lib/temaClocap";
import { BarraDaLista } from "./BarraDaLista";
import type { HomePerfisProps } from "./HomePerfis";
import { LinhaDaHome } from "./LinhaDaHome";
import { RodapeDaLista } from "./RodapeDaLista";

type Acoes = Pick<HomePerfisProps, "lote" | "onArchive" | "onEdit" | "onPurged" | "onReset" | "onRestore" | "onToggleRun" | "onView" | "onWarmup" | "update">;

interface Props {
  acoes: Acoes;
  onNew: () => void;
  onCriarGrupo?: () => void;
  onVoltar: () => void;
  onNovaTag?: () => void;
  onTag: (id: string) => void;
  onDescricao: (id: string) => void;
  onDuplicar: (id: string) => void;
  onMover: (id: string) => void;
  onTarefa: (perfil: Profile) => void;
  mensagem: string;
  setMessage: (mensagem: string) => void;
  confirmar: (titulo: string, mensagem: string, acao: string) => Promise<boolean>;
  podeEditarPerfil: (id: string) => boolean;
  podeCriarPerfil: boolean;
  administra: boolean;
  gruposGerenciados?: string[];
  group: string;
  subdivision: string | null;
  gruposAtivos: boolean;
  trash: boolean;
  directIp: string | null;
  apagando: boolean;
  apagarSelecao: () => Promise<void>;
  local: LocalGroups;
  lista: ReturnType<typeof useListaDePerfis>;
}

export function ListaDaHome({
  acoes: props, lista, local, group, subdivision, gruposAtivos, trash, directIp, apagarSelecao, apagando,
  administra, gruposGerenciados, podeEditarPerfil, podeCriarPerfil, confirmar, mensagem, setMessage,
  onNew, onCriarGrupo, onVoltar, onNovaTag, onTag, onDescricao, onDuplicar, onMover, onTarefa,
}: Props) {
  const {
    fixados, alternarFixado, ordem, setOrdem, aba, setAba, setPagina, grade, setGrade, query, setQuery, filtrosDeTag, alternarTag,
    batch, setBatch, checked, setChecked, tags, search, porAba, porPagina,
    totalDePaginas, paginaAtual, paginaVisivel, visibleIds, selectedProfiles, allChecked,
  } = lista;
  return (
    <div className="pagina-perfis space-y-5 px-9 py-8">
      <div className="flex flex-wrap items-center gap-3">
        <div className="flex items-center gap-3">
          <h1 className="text-[31px] font-semibold leading-tight tracking-tight text-[#191d26]">
            {trash ? "Lixeira" : subdivision || group || (gruposAtivos ? "Todos os grupos" : "Perfis")}
          </h1>
          <span className="contagem">{porAba.length}</span>
        </div>
        <div className="ml-auto flex flex-wrap items-center gap-2">
          {!trash && !local.groups.length && onCriarGrupo && <button type="button" className={podeCriarPerfil ? tema.botaoSecundario : tema.botaoPrimario} onClick={onCriarGrupo}><Plus size={17} aria-hidden="true" />Novo grupo</button>}
          {trash ? (
            <button className={tema.botaoSecundario} onClick={onVoltar}>Ver perfis</button>
          ) : podeCriarPerfil && (
            <button type="button" className={tema.botaoPrimario} onClick={onNew}>
              <Plus size={17} aria-hidden="true" /> Novo perfil
            </button>
          )}
        </div>
      </div>

      {trash && <p className="text-sm text-[#697282]">Perfis na lixeira há mais de 60 dias são apagados permanentemente.</p>}
      <BarraDaLista
        emGrupo={!!group}
        acoes={{ ...props, apagando, apagarSelecao }}
        aba={aba}
        onAba={setAba}
        query={query}
        onQuery={setQuery}
        onPagina={setPagina}
        grade={grade && !group && !trash} setGrade={setGrade}
        salvarTags={props.update}
        tags={tags}
        filtrosDeTag={filtrosDeTag}
        onAlternarTag={alternarTag}
        onNovaTag={onNovaTag}
        trash={trash}
        mensagem={mensagem}
        selecionados={selectedProfiles.length}
        batch={batch}
        setBatch={setBatch}
        selectedProfiles={selectedProfiles}
        podeEditarSelecao={selectedProfiles.every(profile => podeEditarPerfil(profile.id))}
        podeMoverSelecao={administra}
        iniciarLote={props.lote?.iniciar}
        onLoteIniciado={() => setChecked([])}
      />


      <div className={grade && !trash && !group ? "grade-perfis" : `lista-perfis overflow-hidden ${tema.cartao}`}>
        <table className="w-full table-fixed text-left">
          <thead className="h-11 text-xs font-medium">
            <tr>
              <th className="w-12 pl-5 pr-2">
                <input type="checkbox" aria-label="Selecionar todos os perfis visíveis" checked={allChecked} disabled={!porAba.length}
                  ref={campo => { if (campo) campo.indeterminate = !allChecked && selectedProfiles.length > 0; }}
                  className="size-4 rounded-[5px] border-[#d3d8e0]"
                  onChange={() => setChecked(allChecked ? [] : visibleIds)} />
              </th>
              <th className="w-[28%]" aria-sort={!ordem ? "none" : ordem === 1 ? "ascending" : "descending"}>
                <button type="button" className="flex items-center gap-1" onClick={() => setOrdem(ordem === 1 ? -1 : 1)}>
                  Perfil <ArrowUpDown size={13} />
                </button>
              </th>
              <th className="w-[24%]">Conexão</th>
              <th className="w-[18%]">Tags</th>
              <th className="w-[22%]">{trash ? "Arquivado em" : "Descrição"}</th>
              <th className="w-20"><span className="sr-only">Opções</span></th>
            </tr>
          </thead>
          <tbody>
            {paginaVisivel.map((profile) => <LinhaDaHome key={profile.id} profile={profile} directIp={directIp} itemDoLote={props.lote?.itens[profile.id]}
              podeEditar={podeEditarPerfil(profile.id)} podeMover={administra || !!gruposGerenciados?.includes(local.membership[profile.id] ?? "")}
              podeCriarTarefa={administra || !!gruposGerenciados?.includes(local.membership[profile.id] ?? "")}
              fixado={fixados.includes(profile.id)} onFixar={() => {
                try { alternarFixado(profile.id); }
                catch { setMessage("Não foi possível salvar os perfis fixados neste navegador."); }
              }} checked={checked.includes(profile.id)} onCheck={() => setChecked(checked.includes(profile.id) ? checked.filter((id) => id !== profile.id) : [...checked, profile.id])}
              onEdit={() => props.onEdit(profile.id)} onDescription={() => onDescricao(profile.id)} onRename={async name => Boolean(await props.update(profile.id, { name }))} onView={() => props.onView(profile.id)} onToggleRun={() => props.onToggleRun(profile)} onTags={() => onTag(profile.id)}
              onWarmup={() => props.onWarmup(profile.id)} onRestore={() => props.onRestore(profile.id)}
              onMove={() => onMover(profile.id)}
              onNewTask={() => onTarefa(profile)}
              pessoal={local.ownedPersonalProfiles?.includes(profile.id)}
              onDuplicate={() => onDuplicar(profile.id)}
              onReset={async () => {
                if (await confirmar("Redefinir sessão?", `Resetar “${profile.name}”? Cookies, histórico e dados dos sites serão apagados. Favoritos e configurações serão mantidos.`, "Resetar")) {
                  await props.onReset(profile.id);
                }
              }}
              onPurge={async () => {
                if (!await confirmar("Apagar perfil permanentemente?", `“${profile.name}” e seus arquivos serão apagados. Essa ação é irreversível.`, "Apagar permanentemente")) return;
                try {
                  await api.purgeProfile(profile.id);
                  await props.onPurged?.();
                  setMessage("Perfil apagado permanentemente.");
                } catch (error) {
                  setMessage(error instanceof Error ? error.message : "Falha ao apagar perfil.");
                }
              }}
              onArchive={async () => { if (await confirmar("Mover para a lixeira?", `Mover “${profile.name}” para a lixeira? Você poderá restaurar o perfil.`, "Arquivar")) await props.onArchive(profile.id); }}
            />)}
            {!porAba.length && (
              <tr>
                <td colSpan={6} className="px-6 py-16 text-center text-sm text-[#717885]">
                  {search || filtrosDeTag.length || aba !== "todos" ? "Nenhum perfil corresponde aos filtros." : trash ? "Nenhum perfil na lixeira." : "Nenhum perfil neste grupo."}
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
  );
}
