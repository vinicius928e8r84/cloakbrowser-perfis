import { ChevronDown, Save } from "lucide-react";
import { useState } from "react";
import { ModalDoPainel } from "./ModalDoPainel";
import { crmApi, metricas, periodos, type MetaDoCrm } from "../lib/crmApi";
import { tema } from "../lib/temaClocap";

interface Props {
  grupo?: string;
  meta: MetaDoCrm | null;
  onFechar: () => void;
  onSalvo: () => void;
}

export function FormularioDeMeta({ meta, grupo, onFechar, onSalvo }: Props) {
  const [titulo, setTitulo] = useState(meta?.titulo ?? "");
  const [atual, setAtual] = useState(String(meta?.valor_atual ?? 0));
  const [alvo, setAlvo] = useState(String(meta?.alvo ?? ""));
  const [metrica, setMetrica] = useState<MetaDoCrm["metrica"]>(meta?.metrica ?? "manual");
  const [periodo, setPeriodo] = useState<MetaDoCrm["periodo"]>(meta?.periodo ?? "mes");
  const [fim, setFim] = useState(meta?.fim ?? "");
  const [erro, setErro] = useState("");
  const [salvando, setSalvando] = useState(false);

  async function submeter(evento: React.FormEvent<HTMLFormElement>) {
    evento.preventDefault();
    const numeroDoAlvo = Number(alvo.replace(",", "."));
    const valorAtual = Number(atual.replace(",", "."));
    if (!titulo.trim()) {
      setErro("Dê um objetivo para a meta.");
      return;
    }
    if (!Number.isFinite(numeroDoAlvo) || numeroDoAlvo <= 0) {
      setErro("A meta precisa ser um número maior que zero.");
      return;
    }
    if (!Number.isFinite(valorAtual)) {
      setErro("Informe um número válido no campo Atual.");
      return;
    }
    setErro("");
    setSalvando(true);
    try {
      const base = {
        titulo: titulo.trim(),
        alvo: numeroDoAlvo,
        metrica,
        periodo,
        fim: fim || null,
      };
      if (meta) {
        await crmApi.atualizarMeta(meta.id, base);
        if (valorAtual !== meta.valor_atual) await crmApi.lancarProgresso(meta.id, valorAtual);
      } else {
        const equipe = grupo ? (await crmApi.listarEquipes()).itens.find(item => item.nome === grupo) : undefined;
        if (grupo && !equipe) throw new Error("O grupo selecionado não está disponível.");
        await crmApi.criarMeta({ ...base, equipe_id: equipe?.id, valor_atual: valorAtual });
      }
      onSalvo();
    } catch (falha) {
      setErro(falha instanceof Error ? falha.message : "Não consegui salvar a meta.");
    } finally {
      setSalvando(false);
    }
  }

  return (
    <ModalDoPainel className="modal-equipe" title={meta ? "Editar meta" : "Nova meta"} onClose={onFechar}>
      <form onSubmit={(evento) => void submeter(evento)}>
        <div className="corpo-modal campos-modal">
          <label className={tema.rotulo}>
            Objetivo
            <input className="input mt-1" value={titulo} maxLength={200} required placeholder="Descreva a meta" onChange={(evento) => setTitulo(evento.target.value)} />
          </label>
          <div className="dupla-campos">
            <label className={tema.rotulo}>
              Atual
              <input className="input mt-1" inputMode="decimal" value={atual} onChange={(evento) => setAtual(evento.target.value)} />
            </label>
            <label className={tema.rotulo}>
              Meta
              <input className="input mt-1" inputMode="decimal" value={alvo} required placeholder="10" onChange={(evento) => setAlvo(evento.target.value)} />
            </label>
          </div>
          <label className={tema.rotulo}>
            Prazo
            <input type="date" className="input mt-1" value={fim ?? ""} onChange={(evento) => setFim(evento.target.value)} />
          </label>
          <details><summary>Métrica e período<ChevronDown size={16} aria-hidden="true" /></summary>
            <div className="dupla-campos">
              <label className={tema.rotulo}>
                Métrica
                <select className="input mt-1" value={metrica} onChange={(evento) => setMetrica(evento.target.value as MetaDoCrm["metrica"])}>
                  {metricas.map((item) => <option key={item.valor} value={item.valor}>{item.rotulo}</option>)}
                </select>
              </label>
              <label className={tema.rotulo}>
                Período
                <select className="input mt-1" value={periodo} onChange={(evento) => setPeriodo(evento.target.value as MetaDoCrm["periodo"])}>
                  {periodos.map((item) => <option key={item.valor} value={item.valor}>{item.rotulo}</option>)}
                </select>
              </label>
            </div>
          </details>
          {erro && <p role="alert" className="text-[13px] text-[#bf3854]">{erro}</p>}
        </div>
        <footer className="rodape-modal">
          <button type="button" className={tema.botaoSecundario} onClick={onFechar}>Cancelar</button>
          <button type="submit" className={tema.botaoPrimario} disabled={salvando}><Save size={16} aria-hidden="true" />{salvando ? "Salvando" : "Salvar"}</button>
        </footer>
      </form>
    </ModalDoPainel>
  );
}
