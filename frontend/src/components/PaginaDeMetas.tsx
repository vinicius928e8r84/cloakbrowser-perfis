import { MenuDeAcoes } from "./MenuDeAcoes";
import { useCallback, useEffect, useState } from "react";
import { SquareCheckBig, Package, Store, Pencil, Plus, Target } from "lucide-react";
import { crmApi, metricas, type MetaDoCrm } from "../lib/crmApi";
import { FormularioDeMeta } from "./FormularioDeMeta";
import { iniciais, tema } from "../lib/temaClocap";

const icones = { manual: Target, perfis_ativos: Store, lotes_concluidos: Package, tarefas_concluidas: SquareCheckBig };

function dataRecente(iso: string) {
  const data = new Date(iso);
  const ontem = new Date();
  ontem.setDate(ontem.getDate() - 1);
  const dia = data.toDateString() === new Date().toDateString() ? "Hoje"
    : data.toDateString() === ontem.toDateString() ? "Ontem" : data.toLocaleDateString("pt-BR");
  return dia + ", " + data.toLocaleTimeString("pt-BR", { hour: "2-digit", minute: "2-digit" });
}

function ateData(valor: string | null): string {
  if (!valor) return "Sem prazo";
  const data = new Date(`${valor}T12:00:00`);
  if (Number.isNaN(data.getTime())) return valor;
  return `Até ${data.toLocaleDateString("pt-BR", { day: "2-digit", month: "long" })}`;
}

function numero(valor: number): string {
  return Number.isInteger(valor) ? String(valor) : valor.toFixed(1).replace(".", ",");
}

export function PaginaDeMetas({ grupo, onTarefas }: { grupo?: string; onTarefas?: () => void } = {}) {
  const [todas, setMetas] = useState<MetaDoCrm[]>([]);
  const [carregando, setCarregando] = useState(true);
  const [erro, setErro] = useState("");
  const [formulario, setFormulario] = useState<{ meta: MetaDoCrm | null } | null>(null);

  const carregar = useCallback(async () => {
    setErro("");
    try {
      const { itens } = await crmApi.listarMetas();
      setMetas(itens);
    } catch (falha) {
      setErro(falha instanceof Error ? falha.message : "Não consegui carregar as metas.");
    } finally {
      setCarregando(false);
    }
  }, []);

  useEffect(() => { void carregar(); }, [carregar]);

  const metas = grupo ? todas.filter(meta => meta.equipe?.nome === grupo) : todas;
  const meses = new Set(metas.map(meta => (meta.fim ?? meta.inicio)?.slice(0, 7)));
  const mes = [...meses][0];
  const periodo = meses.size === 1 && mes
    ? new Date(mes + "-01T12:00:00").toLocaleDateString("pt-BR", { month: "long", year: "numeric" })
    : "Todas as metas";
  const recentes = metas.map(meta => ({ meta, data: meta.atualizado_em || meta.criado_em || "" }))
    .filter(item => Number.isFinite(Date.parse(item.data)))
    .sort((a, b) => Date.parse(b.data) - Date.parse(a.data)).slice(0, 5);

  return (
    <div className="pagina-painel pagina-equipe">
      <header className="titulo-painel">
        <h1>Metas</h1>
        <button type="button" className={tema.botaoPrimario} onClick={() => setFormulario({ meta: null })}>
          <Plus size={17} />Nova meta
        </button>
      </header>
      <div className="barra-painel">
        <h2 className="text-base font-semibold tracking-tight">{periodo.charAt(0).toUpperCase() + periodo.slice(1)}</h2>
        {onTarefas && <button className={tema.botaoSecundario} onClick={onTarefas}><SquareCheckBig size={16} />Ver tarefas</button>}
      </div>

      {erro && <p role="alert" className="text-[13px] text-[#bf3854]">{erro}</p>}

      {carregando ? (
        <p className="text-[13px] auxiliar-equipe">Carregando metas…</p>
      ) : metas.length === 0 ? (
        <section className={`${tema.cartao} meta-vazia text-center`}>
          <Target size={26} aria-hidden="true" className="mx-auto auxiliar-equipe" />
          <h2 className="mt-3 text-base font-semibold">{grupo ? "Nenhuma meta neste grupo" : "Nenhuma meta cadastrada"}</h2>
          <p className="mt-1 text-[13px] auxiliar-equipe">Crie a primeira meta para acompanhar o resultado do mês.</p>
        </section>
      ) : (
        <div className="grade-metas">
          {metas.map(meta => {
            const Icon = icones[meta.metrica] ?? Target;
            const percentual = Math.max(0, Math.min(100, meta.percentual ?? 0));
            const tipo = metricas.find(item => item.valor === meta.metrica)?.rotulo;
            return <section key={meta.id} className="bloco-painel cartao-meta" aria-label={meta.titulo}>
              <div className="flex items-start gap-2">
                <div className="min-w-0 flex-1">
                  <p className="flex items-center gap-2 text-[13px] auxiliar-equipe">
                    <Icon size={16} aria-hidden="true" />{tipo}
                  </p>
                  <h3 className="mt-2 text-base font-semibold">{meta.titulo}</h3>
                  <p className="mt-0.5 text-[13px] auxiliar-equipe">{ateData(meta.fim)}{meta.responsavel && " · " + meta.responsavel.nome}</p>
                </div>
                <MenuDeAcoes rotulo={"Opções de " + meta.titulo} itens={[
                  { title: "Editar meta", icon: Pencil, action: () => setFormulario({ meta }) },
                ]} />
              </div>
              <div className="valores-meta">
                <span className="text-[27px] font-semibold leading-8">{numero(meta.valor_atual)}</span>
                <span className="text-xs auxiliar-equipe">de {numero(meta.alvo)}</span>
                <span className="ml-auto text-sm font-medium auxiliar-equipe">
                  {meta.percentual == null ? "—" : Math.round(meta.percentual) + "%"}
                </span>
              </div>
              <div className="progresso-meta" role="progressbar" aria-valuenow={Math.round(percentual)}
                aria-valuemin={0} aria-valuemax={100} aria-label={"Progresso de " + meta.titulo}>
                <div style={{ width: percentual + "%" }} />
              </div>
            </section>;
          })}
        </div>
      )}
      {!!recentes.length && <section className="atualizacoes-metas">
        <h2 className="titulo-organizacao">Atualizações recentes</h2>
        <ul className="ui-lista">
          {recentes.map(({meta, data}) => <li key={meta.id} className="ui-linha">
            <span className="avatar-equipe" title={meta.responsavel?.nome}>
              {meta.responsavel ? iniciais(meta.responsavel.nome) : <Target size={16} aria-hidden="true" />}
            </span>
            <div className="min-w-0 text-sm font-medium">
              {meta.titulo}
              <div className="text-xs font-normal auxiliar-equipe">
                {numero(meta.valor_atual)} de {numero(meta.alvo)} · {meta.metrica === "manual" ? "Progresso manual" : metricas.find(m => m.valor === meta.metrica)?.rotulo}
              </div>
            </div>
            <time className="ml-auto shrink-0 text-right font-normal" dateTime={data}>{dataRecente(data)}</time>
          </li>)}
        </ul>
      </section>}

      {formulario && (
        <FormularioDeMeta
          meta={formulario.meta}
          grupo={grupo}
          onFechar={() => setFormulario(null)}
          onSalvo={() => { setFormulario(null); void carregar(); }}
        />
      )}
    </div>
  );
}
