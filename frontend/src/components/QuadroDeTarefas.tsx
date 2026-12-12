import {
  DndContext,
  PointerSensor,
  useDraggable,
  useDroppable,
  useSensor,
  useSensors,
  type DragEndEvent,
} from "@dnd-kit/core";
import { CSS } from "@dnd-kit/utilities";
import { CalendarDays, MessageSquare, Plus, Search } from "lucide-react";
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

function CartaoDaLinha({ tarefa, onAbrir }: { tarefa: Tarefa; onAbrir: (id: string) => void }) {
  const { attributes, listeners, setNodeRef, transform, isDragging } = useDraggable({
    id: `tarefa:${tarefa.id}`,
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
      className={`cursor-grab rounded-[13px] border border-[#eaecf0] bg-white p-4 text-left shadow-[0_1px_2px_rgba(16,24,40,0.04)] active:cursor-grabbing ${isDragging ? "opacity-60" : ""}`}
      {...attributes}
      {...listeners}
    >
      <div className="mb-2 flex flex-wrap items-center gap-1.5">
        {perfil && (
          <span className="inline-flex items-center rounded-[6px] px-2 py-0.5 text-[12px] font-medium" style={estiloDaEtiqueta(perfil.rotulo)}>
            {perfil.rotulo}
          </span>
        )}
        {tarefa.prioridade !== "baixa" && tarefa.prioridade !== "media" && (
          <span className="inline-flex items-center rounded-[6px] px-2 py-0.5 text-[12px] font-medium" style={{ backgroundColor: prioridade.fundo, color: prioridade.texto }}>
            {tarefa.prioridade}
          </span>
        )}
      </div>
      <p className="text-sm font-semibold leading-snug text-[#191d26]">{tarefa.titulo}</p>
      <div className="mt-3 flex items-center gap-2 text-[12px] text-[#717885]">
        <CalendarDays size={13} aria-hidden="true" />
        <span className={atrasada ? "font-medium text-[#bf3854]" : undefined}>{prazoCurto(tarefa.prazo)}</span>
        {tarefa.comentarios > 0 && (
          <span className="flex items-center gap-1">
            <MessageSquare size={12} aria-hidden="true" /> {tarefa.comentarios}
          </span>
        )}
        {tarefa.responsavel && (
          <span className="ml-auto grid size-6 place-items-center rounded-full bg-[#e7f1ff] text-[10px] font-semibold text-[#1269d6]" title={tarefa.responsavel.nome}>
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
  onAbrir,
  onCriar,
}: {
  estado: EstadoDaTarefa;
  rotulo: string;
  tarefas: Tarefa[];
  onAbrir: (id: string) => void;
  onCriar: () => void;
}) {
  const { setNodeRef, isOver } = useDroppable({ id: `coluna:${estado}` });
  return (
    <section
      ref={setNodeRef}
      aria-label={`Coluna ${rotulo}`}
      className={`flex min-h-[180px] flex-col gap-2.5 rounded-[16px] border p-3 transition-colors ${isOver ? "border-[#0672ea] bg-[#eaf3ff]" : "border-transparent bg-[#f6f7fa]"}`}
    >
      <header className="flex items-center gap-2 px-1 pb-1">
        <span className="size-[7px] rounded-full" style={{ backgroundColor: corDoEstado[estado] }} aria-hidden="true" />
        <h3 className="text-sm font-semibold text-[#191d26]">{rotulo}</h3>
        <span className="rounded-[7px] bg-[#e9ebf0] px-1.5 py-0.5 text-[11px] font-medium text-[#687080]">{tarefas.length}</span>
        <button type="button" className={`${tema.botaoIcone} ml-auto size-8`} aria-label={`Adicionar tarefa em ${rotulo}`} title="Adicionar tarefa" onClick={onCriar}>
          <Plus size={16} aria-hidden="true" />
        </button>
      </header>
      {tarefas.map((tarefa) => <CartaoDaLinha key={tarefa.id} tarefa={tarefa} onAbrir={onAbrir} />)}
      {tarefas.length === 0 && <p className="px-1 text-[12px] text-[#818895]">Nada aqui.</p>}
    </section>
  );
}

export function QuadroDeTarefas() {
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
      const resposta = await crmApi.listarTarefas();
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

  const colunas = useMemo(
    () => estados.filter((item) => mostrarCanceladas || item.valor !== "cancelada"),
    [mostrarCanceladas],
  );

  const porEstado = useMemo(
    () => agruparPorEstado(filtrarTarefas(tarefas ?? [], filtro), colunas.map((item) => item.valor)),
    [tarefas, filtro, colunas],
  );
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
    if (!tarefa || tarefa.estado === destino) return;
    void mover(id, destino);
  }

  const sensors = useSensors(useSensor(PointerSensor, { activationConstraint: { distance: 6 } }));

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center gap-3">
        <div className="flex items-center gap-1 rounded-[10px] bg-[#eff1f5] p-[3px]">
          <span className="flex h-8 items-center rounded-[8px] bg-white px-4 text-[13px] font-medium text-[#1b202a] shadow-[0_1px_2px_rgba(16,24,40,0.06)]">Todas</span>
          <span className="flex h-8 items-center px-4 text-[13px] font-medium text-[#68707e]">Minhas tarefas</span>
        </div>
        <label className="ml-auto flex h-[38px] w-[240px] items-center gap-2 rounded-[10px] border border-[#e4e7ed] bg-white px-3 text-[#818895] focus-within:border-[#0672ea]">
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
        <select
          aria-label="Filtrar por responsável"
          className="h-[38px] rounded-[10px] border border-[#e4e7ed] bg-white px-3 text-[13px] text-[#303643] outline-none"
          value={filtro.responsavel}
          onChange={(evento) => setFiltro({ ...filtro, responsavel: evento.target.value })}
        >
          <option value="">Todos os responsáveis</option>
          {pessoas.map((pessoa) => <option key={pessoa.id} value={pessoa.id}>{pessoa.nome}</option>)}
        </select>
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
        <button type="button" className={tema.botaoPrimario} onClick={() => setCriando({ estado: "a_fazer" })}>
          <Plus size={17} aria-hidden="true" /> Nova tarefa
        </button>
      </div>

      {erro && <p role="alert" className="text-[13px] text-[#ad5b04]">{erro}</p>}
      {tarefas === null && <p className="text-[13px] text-[#717885]">Carregando tarefas…</p>}
      {tarefas !== null && semFiltro === 0 && (
        <p className="text-[13px] text-[#717885]">Nenhuma tarefa ainda. Comece com “Nova tarefa”.</p>
      )}
      {tarefas !== null && semFiltro > 0 && filtradas === 0 && (
        <p className="text-[13px] text-[#717885]">Nenhuma tarefa corresponde aos filtros.</p>
      )}

      <DndContext sensors={sensors} onDragEnd={aoSoltar}>
        <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-4">
          {colunas.map((item) => (
            <ColunaDoQuadro
              key={item.valor}
              estado={item.valor}
              rotulo={item.rotulo}
              tarefas={porEstado[item.valor] ?? []}
              onAbrir={setAberta}
              onCriar={() => setCriando({ estado: item.valor })}
            />
          ))}
        </div>
      </DndContext>

      {criando && (
        <FormularioDeTarefa
          pessoas={pessoas}
          estadoInicial={criando.estado}
          onFechar={() => setCriando(null)}
          onCriada={(tarefa) => {
            setCriando(null);
            setTarefas([...(tarefas ?? []), tarefa]);
          }}
        />
      )}
      {aberta && (
        <PainelDaTarefa
          id={aberta}
          pessoas={pessoas}
          onFechar={() => setAberta(null)}
          onMudou={(tarefa) => setTarefas((anteriores) =>
            (anteriores ?? []).map((item) => (item.id === tarefa.id ? { ...item, ...tarefa } : item)))}
        />
      )}
    </div>
  );
}
