import { Bell, CheckCheck, ChevronRight, Clock, MessageSquare } from "lucide-react";
import { tema } from "../lib/temaClocap";
import { useEffect, useState } from "react";
import { crmApi, type PessoaDoCrm } from "../lib/crmApi";
import { ModalDoPainel } from "./ModalDoPainel";
import { PainelDaTarefa } from "./PainelDaTarefa";

const tipos: Record<string, string> = {
  atribuida: "Tarefa atribuída", mencao: "Menção", comentario: "Comentário", prazo: "Prazo vencido",
};

export function NotificacoesDoPainel({ aviso, onFechar, podeMarcar, onTotal }: { onTotal?: (valor: number) => void; podeMarcar?: boolean; aviso: string | null; onFechar: () => void }) {
  const [dados, setDados] = useState<Awaited<ReturnType<typeof crmApi.notificacoes>>>();
  const [marcando, setMarcando] = useState(false);
  const [erro, setErro] = useState("");
  const [tarefa, setTarefa] = useState("");
  const [pessoas, setPessoas] = useState<PessoaDoCrm[]>([]);

  useEffect(() => {
    let ativo = true;
    crmApi.notificacoes()
      .then(resultado => { if (ativo) { setDados(resultado); if (podeMarcar) onTotal?.(resultado.itens.length); } })
      .catch(() => { if (ativo) setErro("Não foi possível carregar as notificações."); });
    return () => { ativo = false; };
  }, [onTotal, podeMarcar]);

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

  async function marcar() {
    if (!dados?.proximo || marcando || !podeMarcar) return;
    setMarcando(true);
    setErro("");
    try {
      await crmApi.marcarLidas(dados.proximo);
      const itens = dados.itens.filter(item => item.tipo === "prazo");
      setDados({ ...dados, itens });
      onTotal?.(itens.length);
    } catch {
      setErro("Não foi possível marcar as notificações como lidas.");
    } finally { setMarcando(false); }
  }

  return <ModalDoPainel title="Notificações" onClose={onFechar}>
    <div className="corpo-modal">
      {aviso && <p className="info-painel">{aviso}</p>}
      {erro && <p role="alert" className="text-red-700">{erro}</p>}
      {!dados && !erro && <p>Carregando notificações…</p>}
      {!aviso && dados?.itens.length === 0 && <p className="texto-vazio"><Bell className="mx-auto mb-3" />Nenhuma notificação disponível.</p>}
      {dados?.itens.map(item => {
        const vencida = item.tipo === "prazo";
        const Icon = vencida ? Clock : item.tipo === "comentario" ? MessageSquare : Bell;
        return <button key={item.id} className="linha-painel py-3" onClick={() => void abrir(item.task_id)}>
          <span className="icone-tile" data-cor={vencida ? 3 : 0}><Icon size={18} /></span>
          <span>{item.titulo_da_tarefa}
            <small>{tipos[item.tipo] ?? "Tarefa"} · {new Date(item.criado_em).toLocaleDateString("pt-BR")}</small>
            {item.texto && <small>{item.texto}</small>}
          </span>
          <ChevronRight size={16} />
        </button>;
      })}
    </div>
    {podeMarcar && dados?.proximo && dados.itens.some(item => item.tipo !== "prazo") &&
      <footer className="rodape-modal"><button className={tema.botaoSecundario} disabled={marcando} onClick={marcar}>
        <CheckCheck size={16} />Marcar como lidas
      </button></footer>}
  </ModalDoPainel>;
}
