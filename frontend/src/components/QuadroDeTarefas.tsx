import {
  DndContext,
  PointerSensor,
  useDraggable,
  useDroppable,
  useSensor,
  useSensors,
  type DragEndEvent,
} from "@dnd-kit/core";
import { estiloDoSelo } from "../lib/temaClocap";
import { CSS } from "@dnd-kit/utilities";
import { CalendarDays, MessageSquare, Plus, Search, SlidersHorizontal, Target } from "lucide-react";
import { useCallback, useEffect, useMemo, useState } from "react";
import { ApiError } from "../lib/api";
import {
  crmApi,
  estados,
  prioridades,
  type EstadoDaTarefa,
  type PessoaDoCrm,
  type Prioridade,
  type Tarefa,
} from "../lib/crmApi";
import {
  agruparPorEstado,
  contagemPorColuna,
  estaAtrasada,
  filtrarTarefas,
  hoje,
  prazoCurto,
  type FiltroDaTela,
} from "../lib/apoioDasTarefas";
import { estiloDaEtiqueta } from "./LinhaDaHome";
import { iniciais, tema } from "../lib/temaClocap";
import { FormularioDeTarefa } from "./FormularioDeTarefa";
import { PainelDaTarefa } from "./PainelDaTarefa";

const corDoEstado: Record<EstadoDaTarefa, string> = {
  a_fazer: "#a2aab8",
  fazendo: "#4587f9",
  revisao: "#f0a63a",
  feito: "#35bf80",
  cancelada: "#b6bdc8",
};

const corDaPrioridade: Record<Prioridade, { fundo: string; texto: string }> = {
  baixa: { fundo: "#f1f3f6", texto: "#687080" },
  media: { fundo: "#e7f1ff", texto: "#1269d6" },
  alta: { fundo: "#fff0dd", texto: "#ad5b04" },
  urgente: { fundo: "#ffe9ee", texto: "#bf3854" },
};

function mensagemDoErro(err: unknown, padrao: string): string {
  if (err instanceof ApiError && err.message) return err.message;
  return padrao;
}

function rotuloPrazo(valor: string | null) {
  if (!valor) return "Sem prazo";
  const dias = (Date.parse(valor.slice(0, 10)) - Date.parse(hoje())) / 86400000;
  if (dias === 0) return "Hoje";
  if (dias === 1) return "Amanhã";
  if (dias === -1) return "Ontem";
  if (!Number.isFinite(dias) || valor.slice(0, 4) !== hoje().slice(0, 4)) return prazoCurto(valor);
  return new Date(valor.slice(0, 10) + "T12:00:00").toLocaleDateString("pt-BR", { day: "numeric", month: "short" }).replace(" de ", " ");
}

function CartaoDaLinha({ tarefa, onAbrir, pessoas }: { tarefa: Tarefa; pessoas: PessoaDoCrm[]; onAbrir: (id: string) => void }) {
  const { attributes, listeners, setNodeRef, transform, isDragging } = useDraggable({
    id: `tarefa:${tarefa.id}`,
    disabled: !tarefa.pode_editar,
  });
  const atrasada = estaAtrasada(tarefa);
  const perfil = tarefa.links.find((link) => link.kind === "perfil");
  const prioridade = corDaPrioridade[tarefa.prioridade];
  return (
    <article
      ref={setNodeRef}
      style={{ transform: CSS.Translate.toString(transform) }}
      aria-label={`Abrir tarefa ${tarefa.titulo}`}
      onClick={() => onAbrir(tarefa.id)}
      onKeyDown={(evento) => { if (evento.key === "Enter") onAbrir(tarefa.id); }}
      className={`cartao-tarefa relative ${tarefa.pode_editar ? "cursor-grab active:cursor-grabbing" : "cursor-pointer"} rounded-[13px] border border-[#eaecf0] bg-white p-4 text-left shadow-[0_1px_2px_rgba(16,24,40,0.04)] ${isDragging ? "opacity-60 z-10" : ""}`}
      {...attributes}
      aria-disabled={undefined}
      {...listeners}
    >
      <div className="mb-2 flex flex-wrap items-center gap-1.5">
        {perfil && (
          <span className="inline-flex items-center rounded-[6px] px-2 py-0.5 text-[12px] font-medium" style={estiloDaEtiqueta(perfil.rotulo)}>
            {perfil.rotulo}
          </span>
        )}
        {tarefa.prioridade !== "baixa" && tarefa.prioridade !== "media" && (
          <span className="inline-flex items-center rounded-[6px] px-2 py-0.5 text-[12px] font-medium" style={estiloDoSelo(prioridade.fundo, prioridade.texto)}>
            {tarefa.prioridade}
          </span>
        )}
      </div>
      <p className="text-sm font-semibold leading-snug text-[#191d26]">{tarefa.titulo}</p>
      <div className="mt-3 flex items-center gap-2 text-[12px] text-[#717885]">
        <CalendarDays size={13} aria-hidden="true" />
        <span className={atrasada ? "font-medium text-[#bf3854]" : undefined}>{rotuloPrazo(tarefa.prazo)}</span>
        {tarefa.comentarios > 0 && (
          <span className="flex items-center gap-1">
            <MessageSquare size={12} aria-hidden="true" /> {tarefa.comentarios}
          </span>
        )}
        {tarefa.responsavel && (
          <span className="avatar-painel ml-auto" data-cor={pessoas.findIndex(p => p.id === tarefa.responsavel?.id) % 5} title={tarefa.responsavel.nome}>
            {iniciais(tarefa.responsavel.nome)}
          </span>
        )}
      </div>
    </article>
  );
}

function ColunaDoQuadro({
  estado,
  rotulo,
  tarefas,
  pessoas,
  onAbrir,
  onCriar,
}: {
  estado: EstadoDaTarefa;
  rotulo: string;
  tarefas: Tarefa[];
  pessoas: PessoaDoCrm[];
  onAbrir: (id: string) => void;
  onCriar?: () => void;
}) {
  const { setNodeRef, isOver } = useDroppable({ id: `coluna:${estado}` });
  return (
    <section
      ref={setNodeRef}
      aria-label={`Coluna ${rotulo}`}
      className={`coluna-tarefas flex min-h-[180px] flex-col gap-2.5 rounded-[16px] border p-3 transition-colors ${isOver ? "border-[#0672ea] bg-[#eaf3ff]" : "border-transparent bg-[#f6f7fa]"}`}
    >
      <header className="flex items-center gap-2 px-1 pb-1">
        <span className="size-[7px] rounded-full" style={{ backgroundColor: corDoEstado[estado] }} aria-hidden="true" />
        <h3 className="text-sm font-semibold text-[#191d26]">{rotulo}</h3>
        <span className="rounded-[7px] bg-[#e9ebf0] px-1.5 py-0.5 text-[11px] font-medium text-[#687080]">{tarefas.length}</span>
        {onCriar && <button type="button" className={`${tema.botaoIcone} ml-auto size-8`} aria-label={`Adicionar tarefa em ${rotulo}`} title="Adicionar tarefa" onClick={onCriar}>
          <Plus size={16} aria-hidden="true" />
        </button>}
      </header>
      {tarefas.map((tarefa) => <CartaoDaLinha pessoas={pessoas} key={tarefa.id} tarefa={tarefa} onAbrir={onAbrir} />)}
      {tarefas.length === 0 && <p className="px-1 text-[12px] text-[#818895]">Nada aqui.</p>}
    </section>
  );
}

export function QuadroDeTarefas({ grupo, gruposDosPerfis, perfis, usuarioId, onMetas, onCount, podeCriar = true, gruposPermitidos }: {
  grupo?: string;
  gruposDosPerfis?: Record<string, string>;
  perfis?: { id: string; name: string }[];
  usuarioId?: string;
  onMetas?: () => void;
  onCount?: (total: number) => void;
  podeCriar?: boolean;
  gruposPermitidos?: string[];
} = {}) {
  const [minhas, setMinhas] = useState(true);
  const [filtros, setFiltros] = useState(false);
  const [revisao, setRevisao] = useState(false);
  const [tarefas, setTarefas] = useState<Tarefa[] | null>(null);
  const [pessoas, setPessoas] = useState<PessoaDoCrm[]>([]);
  const [erro, setErro] = useState("");
  const [filtro, setFiltro] = useState<FiltroDaTela>({
    busca: "", responsavel: "", prioridade: "", soAtrasadas: false,
  });
  const [mostrarCanceladas, setMostrarCanceladas] = useState(false);
  const [aberta, setAberta] = useState<string | null>(null);
  const [criando, setCriando] = useState<{ estado: EstadoDaTarefa } | null>(null);

  const carregar = useCallback(async () => {
    try {
      const resposta = await crmApi.listarTarefas({ limite: 0 });
      setTarefas(resposta.itens);
      setErro("");
    } catch (err) {
      setTarefas([]);
      setErro(mensagemDoErro(err, "Não consegui carregar as tarefas."));
    }
  }, []);

  useEffect(() => {
    void carregar();
    crmApi.listarPessoas()
      .then((resposta) => setPessoas(resposta.itens.filter((pessoa) => pessoa.ativo)))
      .catch(() => setPessoas([]));
  }, [carregar]);

  useEffect(() => {
    if (tarefas) onCount?.(tarefas.filter(t => t.estado !== "feito" && t.estado !== "cancelada").length);
  }, [tarefas, onCount]);

  const tarefasDoGrupo = useMemo(() => {
    if (!grupo) return tarefas ?? [];
    return (tarefas ?? []).filter(tarefa => {
      const destino = tarefa.links.find(link => link.kind === "grupo");
      if (destino) {
        try { return JSON.parse(destino.ref_id)[0] === grupo; }
        catch { return destino.rotulo === grupo; }
      }
      return tarefa.equipe?.nome === grupo || tarefa.links.some(link =>
        link.kind === "perfil" && gruposDosPerfis?.[link.ref_id] === grupo);
    });
  }, [tarefas, grupo, gruposDosPerfis]);
  const temRevisao = tarefasDoGrupo.some(t => t.estado === "revisao");
  const colunas = useMemo(
    () => estados.filter(({ valor }) =>
      (mostrarCanceladas || valor !== "cancelada") && (revisao || temRevisao || valor !== "revisao")
    ).map(item => ({ ...item, rotulo: item.valor === "fazendo" ? "Em andamento" : item.valor === "feito" ? "Concluídas" : item.rotulo })),
    [mostrarCanceladas, revisao, temRevisao],
  );

  const porEstado = useMemo(() => {
    const origem = minhas && !usuarioId ? [] : tarefasDoGrupo;
    const visiveis = filtrarTarefas(origem, minhas ? { ...filtro, responsavel: usuarioId ?? "" } : filtro);
    return agruparPorEstado(visiveis, colunas.map(item => item.valor));
  }, [tarefasDoGrupo, minhas, usuarioId, filtro, colunas]);
  const totais = contagemPorColuna(porEstado);
  const semFiltro = (tarefas ?? []).length;
  const filtradas = Object.values(totais).reduce((soma, valor) => soma + valor, 0);

  async function mover(id: string, destino: EstadoDaTarefa) {
    const antes = tarefas ?? [];
    setTarefas(antes.map((tarefa) => (tarefa.id === id ? { ...tarefa, estado: destino } : tarefa)));
    try {
      await crmApi.atualizarTarefa(id, { estado: destino });
      setErro("");
    } catch (err) {
      setTarefas(antes);
      setErro(mensagemDoErro(err, "Não consegui mover a tarefa."));
    }
  }

  function aoSoltar(evento: DragEndEvent) {
    const alvo = evento.over?.id;
    const origem = evento.active.id;
    if (typeof alvo !== "string" || typeof origem !== "string") return;
    if (!alvo.startsWith("coluna:") || !origem.startsWith("tarefa:")) return;
    const id = origem.slice("tarefa:".length);
    const destino = alvo.slice("coluna:".length) as EstadoDaTarefa;
    const tarefa = (tarefas ?? []).find((item) => item.id === id);
    if (!tarefa?.pode_editar || tarefa.estado === destino || (destino === "cancelada" && tarefa.pode_gerenciar === false)) return;
    void mover(id, destino);
  }

  const sensors = useSensors(useSensor(PointerSensor, { activationConstraint: { distance: 6 } }));

  return (
    <div className="pagina-painel">
      <header className="titulo-painel">
        <h1>Tarefas</h1>
        {podeCriar && <button type="button" className={tema.botaoPrimario} onClick={() => setCriando({ estado: "a_fazer" })}>
          <Plus size={17} />Nova tarefa
        </button>}
      </header>
      <div className="barra-painel">
        <div className="segmentos">
          <button aria-pressed={minhas} onClick={() => setMinhas(true)}>Minhas tarefas</button>
          <button aria-pressed={!minhas} onClick={() => setMinhas(false)}>Todas as tarefas</button>
        </div>
        <div className="acoes-painel">
          <button className={tema.botaoIcone} aria-label="Filtrar tarefas" title="Filtrar tarefas" aria-expanded={filtros} onClick={() => setFiltros(!filtros)}>
            <SlidersHorizontal size={16} className={filtros || Object.values(filtro).some(Boolean) ? "text-[#0672ea]" : ""} />
          </button>
          {onMetas && <button className={tema.botaoSecundario} onClick={onMetas}><Target size={16} />Ver metas</button>}
        </div>
      </div>
      {filtros && <div className="acoes-painel mb-4">
        <label className="flex h-[38px] w-[240px] items-center gap-2 rounded-[10px] border border-[#e4e7ed] bg-white px-3 text-[#818895] focus-within:border-[#0672ea]">
          <Search size={16} aria-hidden="true" />
          <input
            type="search"
            aria-label="Pesquisar tarefas"
            placeholder="Buscar tarefas"
            className="h-full w-full bg-transparent text-[13px] text-[#191d26] outline-none placeholder:text-[#818895]"
            value={filtro.busca}
            onChange={(evento) => setFiltro({ ...filtro, busca: evento.target.value })}
          />
        </label>
        {!minhas && <select
          aria-label="Filtrar por responsável"
          className="h-[38px] rounded-[10px] border border-[#e4e7ed] bg-white px-3 text-[13px] text-[#303643] outline-none"
          value={filtro.responsavel}
          onChange={(evento) => setFiltro({ ...filtro, responsavel: evento.target.value })}
        >
          <option value="">Todos os responsáveis</option>
          {pessoas.map((pessoa) => <option key={pessoa.id} value={pessoa.id}>{pessoa.nome}</option>)}
        </select>}
        <select
          aria-label="Filtrar por prioridade"
          className="h-[38px] rounded-[10px] border border-[#e4e7ed] bg-white px-3 text-[13px] text-[#303643] outline-none"
          value={filtro.prioridade}
          onChange={(evento) => setFiltro({ ...filtro, prioridade: evento.target.value as Prioridade | "" })}
        >
          <option value="">Qualquer prioridade</option>
          {prioridades.map((item) => <option key={item.valor} value={item.valor}>{item.rotulo}</option>)}
        </select>
        <label className="flex items-center gap-2 text-[12px] text-[#414856]">
          <input type="checkbox" checked={filtro.soAtrasadas} className="size-4 rounded-[4px] border-[#d3d8e0]"
            onChange={(evento) => setFiltro({ ...filtro, soAtrasadas: evento.target.checked })} />
          Só atrasadas
        </label>
        <label className="flex items-center gap-2 text-[12px] text-[#414856]">
          <input type="checkbox" checked={mostrarCanceladas} className="size-4 rounded-[4px] border-[#d3d8e0]"
            onChange={(evento) => setMostrarCanceladas(evento.target.checked)} />
          Mostrar canceladas
        </label>
        <label className="flex items-center gap-2 text-xs">
          <input type="checkbox" checked={!!temRevisao || revisao} disabled={temRevisao} onChange={e => setRevisao(e.target.checked)} />
          Mostrar revisão
        </label>
      </div>}

      {erro && <p role="alert" className="text-[13px] text-[#ad5b04]">{erro}</p>}
      {tarefas === null && <p className="text-[13px] text-[#717885]">Carregando tarefas…</p>}
      {tarefas !== null && semFiltro === 0 && (
        <p className="text-[13px] text-[#717885]">Nenhuma tarefa ainda.{podeCriar && " Comece com “Nova tarefa”."}</p>
      )}
      {tarefas !== null && semFiltro > 0 && filtradas === 0 && (!minhas || usuarioId) && (
        <p className="text-[13px] text-[#717885]">Nenhuma tarefa corresponde aos filtros.</p>
      )}

      <DndContext sensors={sensors} onDragEnd={aoSoltar}>
        <div className="quadro-tarefas">
          {colunas.map((item) => (
            <ColunaDoQuadro
              key={item.valor}
              estado={item.valor}
              rotulo={item.rotulo}
              pessoas={pessoas}
              tarefas={porEstado[item.valor] ?? []}
              onAbrir={setAberta}
              onCriar={podeCriar ? () => setCriando({ estado: item.valor }) : undefined}
            />
          ))}
        </div>
      </DndContext>

      {criando && (
        <FormularioDeTarefa
          pessoas={pessoas}
          perfis={perfis}
          gruposPermitidos={gruposPermitidos}
          responsavelInicial={minhas ? usuarioId : undefined}
          estadoInicial={criando.estado}
          onFechar={() => setCriando(null)}
          onCriada={(tarefa) => {
            setCriando(null);
            setTarefas(prev => [...(prev ?? []), tarefa]);
            if (tarefa.estado === "cancelada") setMostrarCanceladas(true);
          }}
        />
      )}
      {aberta && (
        <PainelDaTarefa
          id={aberta}
          pessoas={pessoas}
          onFechar={() => setAberta(null)}
          onMudou={(tarefa) => setTarefas((anteriores) =>
            (anteriores ?? []).filter(item => !tarefa.acesso_removido || item.id !== tarefa.id).map((item) => (item.id === tarefa.id ? { ...item, ...tarefa, comentarios: Math.max(item.comentarios, tarefa.comentarios) } : item)))}
        />
      )}
    </div>
  );
}
