import { useEffect, useState, type FormEvent } from "react";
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
import { ModalDoPainel } from "./ModalDoPainel";

function mensagemDoErro(err: unknown, padrao: string): string {
  if (err instanceof ApiError && err.message) return err.message;
  return padrao;
}

export function FormularioDeTarefa({
  pessoas,
  perfil,
  estadoInicial = "a_fazer",
  onFechar,
  onCriada,
}: {
  pessoas?: PessoaDoCrm[];
  perfil?: { id: string; nome: string };
  estadoInicial?: EstadoDaTarefa;
  onFechar: () => void;
  onCriada: (tarefa: Tarefa) => void;
}) {
  const [titulo, setTitulo] = useState("");
  const [descricao, setDescricao] = useState("");
  const [estado, setEstado] = useState<EstadoDaTarefa>(estadoInicial);
  const [prioridade, setPrioridade] = useState<Prioridade>("media");
  const [prazo, setPrazo] = useState("");
  const [responsavel, setResponsavel] = useState("");
  const [lista, setLista] = useState<PessoaDoCrm[]>(pessoas ?? []);
  const [erro, setErro] = useState("");
  const [salvando, setSalvando] = useState(false);

  useEffect(() => {
    if (pessoas) return;
    crmApi.listarPessoas()
      .then((resposta) => setLista(resposta.itens.filter((pessoa) => pessoa.ativo)))
      .catch(() => setLista([]));
  }, [pessoas]);

  async function enviar(evento: FormEvent<HTMLFormElement>) {
    evento.preventDefault();
    const alvo = titulo.trim();
    if (!alvo) return;
    setSalvando(true);
    try {
      const tarefa = await crmApi.criarTarefa({
        titulo: alvo,
        descricao: descricao.trim() || undefined,
        estado,
        prioridade,
        prazo: prazo || null,
        responsavel_id: responsavel || null,
        links: perfil ? [{ kind: "perfil", ref_id: perfil.id }] : undefined,
      });
      onCriada(tarefa);
    } catch (err) {
      setErro(mensagemDoErro(err, "Não consegui criar a tarefa."));
    } finally {
      setSalvando(false);
    }
  }

  return (
    <ModalDoPainel title={perfil ? `Nova tarefa para ${perfil.nome}` : "Nova tarefa"} onClose={onFechar} wide claro>
      <form className="space-y-3 p-5" onSubmit={enviar}>
        {perfil && (
          <p className="rounded-[10px] bg-[#eaf3ff] px-3 py-2 text-[13px] text-[#1269d6]">
            Esta tarefa fica ligada ao perfil <strong>{perfil.nome}</strong>.
          </p>
        )}
        <label className="block text-[13px] font-medium text-[#303643]">Título
          <input className="mt-1 h-10 w-full rounded-[10px] border border-[#e4e7ed] bg-white px-3 text-sm text-[#191d26] outline-none focus:border-[#0672ea]" value={titulo} required maxLength={200}
            onChange={(evento) => setTitulo(evento.target.value)} />
        </label>
        <label className="block text-[13px] font-medium text-[#303643]">Descrição
          <textarea className="mt-1 min-h-24 w-full rounded-[10px] border border-[#e4e7ed] bg-white px-3 py-2 text-sm text-[#191d26] outline-none focus:border-[#0672ea]" value={descricao} maxLength={5000}
            onChange={(evento) => setDescricao(evento.target.value)} />
        </label>
        <div className="grid gap-3 sm:grid-cols-2">
          <label className="block text-[13px] font-medium text-[#303643]">Estado
            <select className="mt-1 h-10 w-full rounded-[10px] border border-[#e4e7ed] bg-white px-3 text-sm text-[#191d26] outline-none focus:border-[#0672ea]" value={estado} onChange={(evento) => setEstado(evento.target.value as EstadoDaTarefa)}>
              {estados.map((item) => <option key={item.valor} value={item.valor}>{item.rotulo}</option>)}
            </select>
          </label>
          <label className="block text-[13px] font-medium text-[#303643]">Prioridade
            <select className="mt-1 h-10 w-full rounded-[10px] border border-[#e4e7ed] bg-white px-3 text-sm text-[#191d26] outline-none focus:border-[#0672ea]" value={prioridade} onChange={(evento) => setPrioridade(evento.target.value as Prioridade)}>
              {prioridades.map((item) => <option key={item.valor} value={item.valor}>{item.rotulo}</option>)}
            </select>
          </label>
          <label className="block text-[13px] font-medium text-[#303643]">Prazo
            <input className="mt-1 h-10 w-full rounded-[10px] border border-[#e4e7ed] bg-white px-3 text-sm text-[#191d26] outline-none focus:border-[#0672ea]" type="date" value={prazo} onChange={(evento) => setPrazo(evento.target.value)} />
          </label>
          <label className="block text-[13px] font-medium text-[#303643]">Responsável
            <select className="mt-1 h-10 w-full rounded-[10px] border border-[#e4e7ed] bg-white px-3 text-sm text-[#191d26] outline-none focus:border-[#0672ea]" value={responsavel} onChange={(evento) => setResponsavel(evento.target.value)}>
              <option value="">Sem responsável</option>
              {lista.map((pessoa) => <option key={pessoa.id} value={pessoa.id}>{pessoa.nome}</option>)}
            </select>
          </label>
        </div>
        {erro && <p role="alert" className="text-[13px] text-[#bf3854]">{erro}</p>}
        <div className="flex gap-2">
          <button type="submit" className="flex h-10 items-center rounded-[10px] bg-[#0672ea] px-4 text-sm font-semibold text-white hover:bg-[#0561c9] disabled:opacity-50" disabled={salvando}>Criar tarefa</button>
          <button type="button" className="flex h-10 items-center rounded-[10px] border border-[#e4e7ed] bg-white px-4 text-sm font-medium text-[#303643] hover:bg-[#f6f7fa]" onClick={onFechar}>Cancelar</button>
        </div>
      </form>
    </ModalDoPainel>
  );
}
