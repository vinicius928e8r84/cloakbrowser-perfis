import { useCallback, useEffect, useState } from "react";
import { CheckCheck, Ellipsis, Plus, Target } from "lucide-react";
import { crmApi, metricas, type MetaDoCrm } from "../lib/crmApi";
import { FormularioDeMeta } from "./FormularioDeMeta";
import { coresDaEtiqueta, tema } from "../lib/temaClocap";

const icones: Record<MetaDoCrm["metrica"], string> = {
  manual: "#e7f1ff",
  perfis_ativos: "#fff0dd",
  lotes_concluidos: "#f1ebff",
  tarefas_concluidas: "#e2f6ec",
};

function ateData(valor: string | null): string {
  if (!valor) return "Sem prazo";
  const data = new Date(`${valor}T12:00:00`);
  if (Number.isNaN(data.getTime())) return valor;
  return `Até ${data.toLocaleDateString("pt-BR", { day: "2-digit", month: "long" })}`;
}

function numero(valor: number): string {
  return Number.isInteger(valor) ? String(valor) : valor.toFixed(1).replace(".", ",");
}

export function PaginaDeMetas() {
  const [metas, setMetas] = useState<MetaDoCrm[]>([]);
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

  const periodo = metas.find((meta) => meta.periodo === "mes")?.inicio ?? null;
  const rotuloDoPeriodo = periodo
    ? new Date(`${periodo}T12:00:00`).toLocaleDateString("pt-BR", { month: "long", year: "numeric" })
    : "Todas as metas";

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center gap-3">
        <h1 className="text-[31px] font-semibold leading-tight tracking-tight text-[#191d26]">Metas</h1>
        <div className="ml-auto flex items-center gap-2">
          <button type="button" className={tema.botaoSecundario} onClick={() => setFormulario({ meta: null })}>
            <Plus size={17} aria-hidden="true" /> Nova meta
          </button>
        </div>
      </div>

      <div className="flex flex-wrap items-center gap-3">
        <h2 className="text-[16px] font-semibold text-[#191d26]">{rotuloDoPeriodo}</h2>
      </div>

      {erro && <p role="alert" className="text-[13px] text-[#bf3854]">{erro}</p>}

      {carregando ? (
        <p className="text-[13px] text-[#717885]">Carregando metas…</p>
      ) : metas.length === 0 ? (
        <section className={`${tema.cartao} max-w-xl p-8 text-center`}>
          <Target size={26} aria-hidden="true" className="mx-auto text-[#0672ea]" />
          <h2 className="mt-3 text-[16px] font-semibold text-[#191d26]">Nenhuma meta cadastrada</h2>
          <p className="mt-1 text-[13px] text-[#717885]">Crie a primeira meta para acompanhar o resultado do mês.</p>
          <button type="button" className={`${tema.botaoPrimario} mx-auto mt-4`} onClick={() => setFormulario({ meta: null })}>
            <Plus size={17} aria-hidden="true" /> Nova meta
          </button>
        </section>
      ) : (
        <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
          {metas.map((meta) => {
            const etiqueta = coresDaEtiqueta(meta.titulo);
            const percentual = Math.max(0, Math.min(100, meta.percentual ?? 0));
            const rotuloDaMetrica = metricas.find((item) => item.valor === meta.metrica)?.rotulo ?? meta.metrica;
            return (
              <section key={meta.id} className={`${tema.cartao} flex flex-col gap-3 p-5`} aria-label={meta.titulo}>
                <div className="flex items-start gap-3">
                  <span className="grid size-10 shrink-0 place-items-center rounded-[11px]" style={{ background: icones[meta.metrica] }}>
                    {meta.metrica === "tarefas_concluidas" ? <CheckCheck size={20} aria-hidden="true" className="text-[#0f7a70]" /> : <Target size={20} aria-hidden="true" className="text-[#1269d6]" />}
                  </span>
                  <div className="min-w-0">
                    <p className="truncate text-sm font-semibold text-[#191d26]">{meta.titulo}</p>
                    <p className="text-[12px] text-[#717885]">{ateData(meta.fim)} · {rotuloDaMetrica}</p>
                  </div>
                  <button type="button" className={`${tema.botaoIcone} ml-auto`} aria-label={`Editar meta ${meta.titulo}`} onClick={() => setFormulario({ meta })}>
                    <Ellipsis size={16} aria-hidden="true" />
                  </button>
                </div>
                <div className="flex items-end gap-2">
                  <span className="text-[27px] font-semibold leading-none text-[#191d26]">{numero(meta.valor_atual)}</span>
                  <span className="text-[12px] text-[#717885]">de {numero(meta.alvo)}</span>
                  <span className="ml-auto rounded-[6px] px-2 py-1 text-[12px] font-medium" style={{ background: etiqueta.fundo, color: etiqueta.texto }}>
                    {meta.percentual === null ? "—" : `${Math.round(meta.percentual)}%`}
                  </span>
                </div>
                <div className="h-[7px] overflow-hidden rounded-full bg-[#edeff4]" role="progressbar" aria-valuenow={Math.round(percentual)} aria-valuemin={0} aria-valuemax={100} aria-label={`Progresso de ${meta.titulo}`}>
                  <div className="h-full rounded-full bg-[#0672ea]" style={{ width: `${percentual}%` }} />
                </div>
                {meta.responsavel && <p className="text-[12px] text-[#717885]">Responsável: {meta.responsavel.nome}</p>}
              </section>
            );
          })}
        </div>
      )}

      {formulario && (
        <FormularioDeMeta
          meta={formulario.meta}
          onFechar={() => setFormulario(null)}
          onSalvo={() => { setFormulario(null); void carregar(); }}
        />
      )}
    </div>
  );
}
