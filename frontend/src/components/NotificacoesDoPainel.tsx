import { useEffect, useState } from "react";
import { crmApi, type PessoaDoCrm } from "../lib/crmApi";
import { ModalDoPainel } from "./ModalDoPainel";
import { PainelDaTarefa } from "./PainelDaTarefa";

const tipos: Record<string, string> = {
  atribuida: "Tarefa atribuída", mencao: "Menção", comentario: "Comentário", prazo: "Prazo vencido",
};

export function NotificacoesDoPainel({ aviso, onFechar }: { aviso: string | null; onFechar: () => void }) {
  const [dados, setDados] = useState<Awaited<ReturnType<typeof crmApi.notificacoes>>>();
  const [erro, setErro] = useState("");
  const [tarefa, setTarefa] = useState("");
  const [pessoas, setPessoas] = useState<PessoaDoCrm[]>([]);

  useEffect(() => {
    let ativo = true;
    crmApi.notificacoes()
      .then(resultado => { if (ativo) setDados(resultado); })
      .catch(() => { if (ativo) setErro("Não foi possível carregar as notificações."); });
    return () => { ativo = false; };
  }, []);

  async function abrir(id: string) {
    try {
      const lista = await crmApi.listarPessoas();
      setPessoas(lista.itens);
      setTarefa(id);
    } catch {
      setErro("Não foi possível abrir a tarefa.");
    }
  }

  if (tarefa) return <PainelDaTarefa id={tarefa} pessoas={pessoas} onFechar={() => setTarefa("")}
    onMudou={atual => setDados(anterior => anterior && ({ ...anterior, itens: anterior.itens.map(item =>
      item.task_id === atual.id ? { ...item, titulo_da_tarefa: atual.titulo } : item) }))} />;

  return <ModalDoPainel title="Notificações" onClose={onFechar}>
    <div className="space-y-3 p-5 text-sm">
      {aviso && <p>{aviso}</p>}
      {erro && <p role="alert" className="text-red-400">{erro}</p>}
      {!dados && !erro && <p>Carregando notificações…</p>}
      {!aviso && dados?.itens.length === 0 && <p>Nenhuma notificação disponível.</p>}
      <ul className="divide-y divide-border">
        {dados?.itens.map(item => <li key={item.id}>
          <button className="grid w-full gap-1 rounded-lg p-3 text-left hover:bg-[#f6f7fa]" onClick={() => void abrir(item.task_id)}>
            <span className="text-xs text-[#0665cd]">{tipos[item.tipo] ?? "Tarefa"} · {new Date(item.criado_em).toLocaleDateString("pt-BR")}</span>
            <strong>{item.titulo_da_tarefa}</strong>
            {item.texto && <span className="line-clamp-3 text-[#626c7a]">{item.texto}</span>}
          </button>
        </li>)}
      </ul>
    </div>
  </ModalDoPainel>;
}
