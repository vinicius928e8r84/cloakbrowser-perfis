import { abrirAbaixo } from "../lib/abrirAbaixo";
import { Bell, CheckCheck, ChevronRight, Clock, MessageSquare, X } from "lucide-react";
import { tema } from "../lib/temaClocap";
import { useEffect, useLayoutEffect, useRef, useState, type ReactNode } from "react";
import { crmApi, type PessoaDoCrm } from "../lib/crmApi";
import { ModalDoPainel } from "./ModalDoPainel";
import { PainelDaTarefa } from "./PainelDaTarefa";

const tipos: Record<string, string> = {
  atribuida: "Tarefa atribuída", mencao: "Menção", comentario: "Comentário", prazo: "Prazo vencido",
};

function PainelDeAvisos({ sino, fechar, children }: { sino?: HTMLButtonElement; fechar: () => void; children: ReactNode }) {
  const painel = useRef<HTMLDivElement>(null);
  useLayoutEffect(() => {
    const lista = painel.current;
    if (!lista || !sino) return;
    const soltar = abrirAbaixo(sino, lista, { fim: true, fechar });
    lista.querySelector("button")?.focus({ preventScroll: true });
    const fora = (e: Event) => {
      if (e.target instanceof Node && !lista.contains(e.target) && !sino.contains(e.target)) fechar();
    };
    document.addEventListener("pointerdown", fora, true);
    document.addEventListener("focusin", fora);
    return () => {
      soltar();
      document.removeEventListener("pointerdown", fora, true);
      document.removeEventListener("focusin", fora);
    };
  }, [sino, fechar]);
  function voltar() {
    sino?.focus({ preventScroll: true });
    fechar();
  }
  if (!sino) return <ModalDoPainel title="Notificações" onClose={fechar}>{children}</ModalDoPainel>;
  return <div ref={painel} role="dialog" aria-modal="false" aria-label="Notificações" className="ui-popover ui-avisos"
    onKeyDown={e => {
      if (e.key === "Escape") { e.preventDefault(); e.stopPropagation(); voltar(); }
    }}>
    <header data-cabecalho className="flex items-center justify-between gap-2 border-b border-(--ui-borda) px-4 py-3">
      <h2 className="text-base font-semibold">Notificações</h2>
      <button type="button" className={tema.botaoIcone} aria-label="Fechar" onClick={voltar}><X size={16} /></button>
    </header>
    {children}
  </div>;
}

export function NotificacoesDoPainel({ sino, aviso, onFechar, podeMarcar, onTotal }: { sino?: HTMLButtonElement; onTotal?: (valor: number) => void; podeMarcar?: boolean; aviso: string | null; onFechar: () => void }) {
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

  return <PainelDeAvisos sino={sino} fechar={onFechar}>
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
  </PainelDeAvisos>;
}
