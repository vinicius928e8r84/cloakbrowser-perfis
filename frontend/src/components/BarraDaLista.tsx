import { Segmentado } from "./Segmentado";
import { CampoBusca } from "./CampoBusca";
import { useId, useRef, useState } from "react";
import { AcoesDaSelecao, type AcoesDePerfis } from "./AcoesDaSelecao";
import { BotaoTags, FiltrosDaLista, type Filtros } from "./FiltrosDaLista";
import { TagsEmLote } from "./TagsEmLote";
import { LayoutGrid, List as ListIcon, X } from "lucide-react";
import { ProfileWarmupDialog } from "./ProfileWarmupDialog";
import type { Profile } from "../lib/api";


interface Props extends Filtros {
  acoes: AcoesDePerfis;
  grade: boolean;
  emGrupo: boolean;
  setGrade: (valor: boolean) => void;
  salvarTags: React.ComponentProps<typeof TagsEmLote>["salvar"];
  aba: "todos" | "abertos" | "fechados";
  onAba: (aba: "todos" | "abertos" | "fechados") => void;
  query: string;
  onQuery: (valor: string) => void;
  onPagina: (pagina: number) => void;
  onNovaTag?: () => void;
  trash: boolean;
  mensagem: string;
  selecionados: number;
  batch: boolean;
  setBatch: (valor: boolean) => void;
  selectedProfiles: Profile[];
  podeEditarSelecao?: boolean;
  podeMoverSelecao?: boolean;
  iniciarLote?: import("../lib/loteApi").IniciarLote;
  onLoteIniciado: () => void;
}

export function BarraDaLista({
  acoes, aba, onAba, query, onQuery, onPagina, emGrupo, grade, setGrade, salvarTags, tags, filtrosDeTag, onAlternarTag,
  onNovaTag, trash, mensagem, selecionados, batch, setBatch, selectedProfiles,
  iniciarLote, onLoteIniciado, podeEditarSelecao = true, podeMoverSelecao = true,
}: Props) {
  const [aberto, abrir] = useState(true);
  const [editarTags, setEditarTags] = useState(false);
  const id = useId();
  const botao = useRef<HTMLButtonElement>(null);
  function trocarAba(valor: "todos" | "abertos" | "fechados") {
    onAba(valor);
    onPagina(1);
  }

  return (
    <div className="space-y-3">
      <div onKeyDown={event => {
        if (aberto && event.key === "Escape") {
          abrir(false);
          botao.current?.focus();
        }
      }}>
          <div className="filtros-perfis flex flex-wrap items-center gap-3">
            {!trash && <Segmentado abas rotulo="Situação dos perfis" itens={["todos", "abertos", "fechados"] as const}
              valor={aba} alterar={trocarAba} texto={valor => ({ todos: "Todos", abertos: "Abertos", fechados: "Fechados" })[valor]} />}

            <CampoBusca rotulo="Pesquisar perfis" dica="Buscar perfis" className="busca-perfis ml-auto" atalho
              valor={query} alterar={texto => { onQuery(texto); onPagina(1); }} />

            <BotaoTags id={id} ref={botao} aberto={aberto} alternar={() => abrir(!aberto)}
              filtrando={filtrosDeTag.length > 0} />

            {!emGrupo && !trash && <Segmentado rotulo="Visualização de perfis" className="modo-perfis"
              itens={[false, true]} valor={grade} alterar={setGrade} icone={emGrade => emGrade ? LayoutGrid : ListIcon}
              texto={emGrade => emGrade ? "Visualização em grade" : "Visualização em lista"} />}
          </div>

          <FiltrosDaLista id={id} aberto={aberto} tags={tags} filtrosDeTag={filtrosDeTag}
            onAlternarTag={onAlternarTag} nova={trash ? undefined : onNovaTag} />
      </div>
          {selecionados > 0 && (
            <div className="perfil-lote flex flex-wrap items-center gap-3 rounded-[12px] border border-[#e4e7ed] bg-[#f6f7fa] px-4 py-2 text-[13px] text-[#303643]">
              <button type="button" aria-label="Limpar seleção" className="p-1" onClick={onLoteIniciado}><X size={15} /></button>
              <span>{selecionados} {selecionados === 1 ? "selecionado" : "selecionados"}</span>
              {podeEditarSelecao && <>
                <AcoesDaSelecao perfis={selectedProfiles} acoes={acoes} lixeira={trash} concluir={onLoteIniciado} podeMover={podeMoverSelecao}
                  aquecer={iniciarLote ? () => setBatch(true) : undefined} aplicarTags={() => setEditarTags(true)} />
                {!trash && editarTags && <TagsEmLote perfis={selectedProfiles} tags={tags} salvar={salvarTags}
                  fechar={() => setEditarTags(false)} concluir={onLoteIniciado} />}
                <ProfileWarmupDialog batch={batch} setBatch={setBatch} hidden={trash} selectedProfiles={selectedProfiles} iniciar={iniciarLote}
                  onStarted={onLoteIniciado} />
              </>}
            </div>
          )}

          {mensagem && <p role="status" className="text-[13px] text-[#ad5b04]">{mensagem}</p>}
    </div>
  );
}
