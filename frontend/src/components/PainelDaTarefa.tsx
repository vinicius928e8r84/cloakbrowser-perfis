import { FormularioDeTarefa } from "./FormularioDeTarefa";
import { useCallback, useEffect, useState } from "react";
import { ApiError } from "../lib/api";
import {
  crmApi,
  estados,
  prioridades,
  rotuloDoEstado,
  type EstadoDaTarefa,
  type PessoaDoCrm,
  type Prioridade,
  type Tarefa,
  type TarefaCompleta,
} from "../lib/crmApi";
import { prazoCurto } from "../lib/apoioDasTarefas";
import { ModalDoPainel } from "./ModalDoPainel";

const rotuloDoTipo: Record<string, string> = {
  criada: "Criou a tarefa",
  mudanca: "Mudou",
  comentario: "Comentou",
  automatico: "Automático",
};

function mensagemDoErro(err: unknown, padrao: string): string {
  if (err instanceof ApiError && err.message) return err.message;
  return padrao;
}

export function PainelDaTarefa({
  id,
  pessoas,
  onFechar,
  onMudou,
}: {
  id: string;
  pessoas: PessoaDoCrm[];
  onFechar: () => void;
  onMudou: (tarefa: Tarefa) => void;
}) {
  const [editando, editar] = useState(false);
  const [tarefa, setTarefa] = useState<TarefaCompleta | null>(null);
  const [erro, setErro] = useState("");
  const [comentario, setComentario] = useState("");
  const [rascunho, setRascunho] = useState("");
  const [enviando, setEnviando] = useState(false);

  const carregar = useCallback(async () => {
    try {
      const completa = await crmApi.obterTarefa(id);
      setTarefa(completa);
      setRascunho(completa.descricao ?? "");
      setErro("");
      return completa;
    } catch (err) {
      setErro(mensagemDoErro(err, "Não consegui abrir a tarefa."));
    }
  }, [id]);

  useEffect(() => { void carregar(); }, [carregar]);

  async function salvar(mudanca: Parameters<typeof crmApi.atualizarTarefa>[1]) {
    if (!tarefa?.pode_editar) return;
    try {
      const atualizada = await crmApi.atualizarTarefa(tarefa.id, mudanca);
      if (atualizada.acesso_removido) { onMudou(atualizada); onFechar(); return; }
      setTarefa({ ...tarefa, ...atualizada });
      onMudou(atualizada);
      setErro("");
    } catch (err) {
      setErro(mensagemDoErro(err, "Não consegui salvar a mudança."));
    }
  }

  async function comentar() {
    const texto = comentario.trim();
    if (!texto || !tarefa?.pode_editar) return;
    setEnviando(true);
    try {
      await crmApi.comentar(tarefa.id, texto);
      setComentario("");
      const atualizada = await carregar();
      if (atualizada) onMudou({ ...atualizada, comentarios: tarefa.comentarios + 1 });
    } catch (err) {
      setErro(mensagemDoErro(err, "Não consegui enviar o comentário."));
    } finally {
      setEnviando(false);
    }
  }

  const podeGerenciar = tarefa?.pode_gerenciar ?? tarefa?.pode_editar;
  if (editando && tarefa && podeGerenciar) {
    const vinculo = tarefa.links.find(link => link.kind === "perfil");
    return <FormularioDeTarefa edicao={{ ...tarefa, descricao: rascunho }} pessoas={pessoas}
      perfil={vinculo ? { id: vinculo.ref_id, nome: vinculo.rotulo } : undefined}
      onFechar={() => editar(false)} onCriada={atualizada => { onMudou(atualizada); onFechar(); }} />;
  }

  return (
    <ModalDoPainel title={tarefa?.titulo || "Tarefa"} onClose={onFechar} className="modal-painel modal-tarefa">
      {!tarefa && !erro && <p className="p-5 text-[13px] text-[#717885]">Carregando tarefa…</p>}
      {erro && <p role="alert" className="p-5 text-[13px] text-[#ad5b04]">{erro}</p>}
      {tarefa && (
        <div className="corpo-modal space-y-4">
          {podeGerenciar ? <button type="button" className="btn-secondary" disabled={enviando} onClick={() => editar(true)}>Editar tarefa</button> : !tarefa.pode_editar && <p className="text-sm text-[#687080]">Somente leitura</p>}
          <div className="grid gap-3 sm:grid-cols-2">
            <label className="block text-[13px] font-medium text-[#303643]">Estado
              <select disabled={!tarefa.pode_editar} className="mt-1 h-10 w-full rounded-[10px] border border-[#e4e7ed] bg-white px-3 text-sm text-[#191d26] outline-none focus:border-[#0672ea]" aria-label="Estado da tarefa" value={tarefa.estado}
                onChange={(evento) => void salvar({ estado: evento.target.value as EstadoDaTarefa })}>
                {estados.filter(item => podeGerenciar || item.valor !== "cancelada" || tarefa.estado === item.valor).map(
                  (item) => <option key={item.valor} value={item.valor}>{item.rotulo}</option>)}
              </select>
            </label>
            <label className="block text-[13px] font-medium text-[#303643]">Prioridade
              <select disabled={!podeGerenciar} className="mt-1 h-10 w-full rounded-[10px] border border-[#e4e7ed] bg-white px-3 text-sm text-[#191d26] outline-none focus:border-[#0672ea]" aria-label="Prioridade da tarefa" value={tarefa.prioridade}
                onChange={(evento) => void salvar({ prioridade: evento.target.value as Prioridade })}>
                {prioridades.map((item) => <option key={item.valor} value={item.valor}>{item.rotulo}</option>)}
              </select>
            </label>
            <label className="block text-[13px] font-medium text-[#303643]">Responsável
              <select disabled={!podeGerenciar} className="mt-1 h-10 w-full rounded-[10px] border border-[#e4e7ed] bg-white px-3 text-sm text-[#191d26] outline-none focus:border-[#0672ea]" aria-label="Responsável da tarefa" value={tarefa.responsavel?.id ?? ""}
                onChange={(evento) => void salvar({ responsavel_id: evento.target.value || null })}>
                <option value="">Sem responsável</option>
                {pessoas.map((pessoa) => <option key={pessoa.id} value={pessoa.id}>{pessoa.nome}</option>)}
              </select>
            </label>
            <label className="block text-[13px] font-medium text-[#303643]">Prazo
              <input disabled={!podeGerenciar} className="mt-1 h-10 w-full rounded-[10px] border border-[#e4e7ed] bg-white px-3 text-sm text-[#191d26] outline-none focus:border-[#0672ea]" type="date" aria-label="Prazo da tarefa"
                value={tarefa.prazo ? tarefa.prazo.slice(0, 10) : ""}
                onChange={(evento) => void salvar({ prazo: evento.target.value || null })} />
              <span className="mt-1 block text-[12px] text-[#717885]">{prazoCurto(tarefa.prazo)}</span>
            </label>
          </div>

          {tarefa.links.length > 0 && (
            <div className="flex flex-wrap gap-1.5 text-[12px]" aria-label="Vínculos da tarefa">
              {tarefa.links.map((link) => (
                <span key={link.id} className="rounded-[6px] bg-[#e7f1ff] px-2 py-0.5 text-[#1269d6]">
                  {link.rotulo}
                </span>
              ))}
            </div>
          )}

          <label className="block text-[13px] font-medium text-[#303643]">Descrição
            <textarea readOnly={!podeGerenciar} className="mt-1 min-h-24 w-full rounded-[10px] border border-[#e4e7ed] bg-white px-3 py-2 text-sm text-[#191d26] outline-none focus:border-[#0672ea]" aria-label="Descrição da tarefa" value={rascunho}
              onChange={(evento) => setRascunho(evento.target.value)} />
          </label>
          {podeGerenciar && <button type="button" className="flex h-10 items-center rounded-[10px] border border-[#e4e7ed] bg-white px-4 text-sm font-medium text-[#303643] hover:bg-[#f6f7fa]" onClick={() => void salvar({ descricao: rascunho })}>
            Salvar descrição
          </button>}

          <section aria-label="Histórico da tarefa" className="space-y-2 rounded-[12px] border border-[#eaecf0] bg-[#fafbfc] p-4">
            <h3 className="text-[12px] font-semibold uppercase tracking-wide text-[#717885]">Histórico</h3>
            {tarefa.eventos.length === 0 && <p className="text-[13px] text-[#717885]">Nada registrado ainda.</p>}
            <ul className="space-y-2 text-sm">
              {tarefa.eventos.map((evento) => (
                <li key={evento.id} className="border-b border-[#eaecf0] pb-2 last:border-0">
                  <p className="text-[12px] text-[#717885]">
                    {rotuloDoTipo[evento.tipo] ?? evento.tipo}
                    {evento.pessoa ? ` · ${evento.pessoa.nome}` : ""}
                    {" · "}
                    {new Date(evento.criado_em).toLocaleString("pt-BR")}
                  </p>
                  {evento.texto && <p className="break-words text-[#191d26]">{evento.texto}</p>}
                  {!evento.texto && evento.dado?.estado && (
                    <p className="text-[#191d26]">
                      De {rotuloDoEstado(evento.dado.estado.de)} para {rotuloDoEstado(evento.dado.estado.para)}
                    </p>
                  )}
                </li>
              ))}
            </ul>
            {tarefa.pode_editar && <>
            <label className="block text-[13px] font-medium text-[#303643]">Comentar
              <textarea className="mt-1 min-h-16 w-full rounded-[10px] border border-[#e4e7ed] bg-white px-3 py-2 text-sm text-[#191d26] outline-none focus:border-[#0672ea]" aria-label="Novo comentário" value={comentario}
                onChange={(evento) => setComentario(evento.target.value)} />
            </label>
            <button type="button" className="flex h-10 items-center rounded-[10px] bg-[#0672ea] px-4 text-sm font-semibold text-white hover:bg-[#0561c9] disabled:opacity-50" disabled={enviando || !comentario.trim()} onClick={() => void comentar()}>
              Comentar
            </button>
            </>}
          </section>
        </div>
      )}
    </ModalDoPainel>
  );
}
