import { useState } from "react";
import { ModalDoPainel } from "./ModalDoPainel";
import { crmApi, metricas, periodos, type MetaDoCrm } from "../lib/crmApi";
import { tema } from "../lib/temaClocap";

interface Props {
  meta: MetaDoCrm | null;
  onFechar: () => void;
  onSalvo: () => void;
}

export function FormularioDeMeta({ meta, onFechar, onSalvo }: Props) {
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
        await crmApi.criarMeta({ ...base, valor_atual: valorAtual });
      }
      onSalvo();
    } catch (falha) {
      setErro(falha instanceof Error ? falha.message : "Não consegui salvar a meta.");
    } finally {
      setSalvando(false);
    }
  }

  return (
    <ModalDoPainel claro title={meta ? "Editar meta" : "Nova meta"} onClose={onFechar}>
      <form className="space-y-4 p-5" onSubmit={(evento) => void submeter(evento)}>
        <label className={tema.rotulo}>
          Objetivo
          <input className={`${tema.campo} mt-1`} value={titulo} maxLength={200} required placeholder="Ex. Lojas prontas para revisão" onChange={(evento) => setTitulo(evento.target.value)} />
        </label>
        <div className="grid gap-3 sm:grid-cols-2">
          <label className={tema.rotulo}>
            Atual
            <input className={`${tema.campo} mt-1`} inputMode="decimal" value={atual} onChange={(evento) => setAtual(evento.target.value)} />
          </label>
          <label className={tema.rotulo}>
            Meta
            <input className={`${tema.campo} mt-1`} inputMode="decimal" value={alvo} required placeholder="0" onChange={(evento) => setAlvo(evento.target.value)} />
          </label>
        </div>
        <div className="grid gap-3 sm:grid-cols-2">
          <label className={tema.rotulo}>
            Métrica
            <select className={`${tema.campo} mt-1`} value={metrica} onChange={(evento) => setMetrica(evento.target.value as MetaDoCrm["metrica"])}>
              {metricas.map((item) => <option key={item.valor} value={item.valor}>{item.rotulo}</option>)}
            </select>
          </label>
          <label className={tema.rotulo}>
            Período
            <select className={`${tema.campo} mt-1`} value={periodo} onChange={(evento) => setPeriodo(evento.target.value as MetaDoCrm["periodo"])}>
              {periodos.map((item) => <option key={item.valor} value={item.valor}>{item.rotulo}</option>)}
            </select>
          </label>
        </div>
        <label className={tema.rotulo}>
          Prazo
          <input type="date" className={`${tema.campo} mt-1`} value={fim ?? ""} onChange={(evento) => setFim(evento.target.value)} />
        </label>
        {erro && <p role="alert" className="text-[13px] text-[#bf3854]">{erro}</p>}
        <div className="flex justify-end gap-2 border-t border-[#e4e7ed] pt-4">
          <button type="button" className={tema.botaoSecundario} onClick={onFechar}>Cancelar</button>
          <button type="submit" className={tema.botaoPrimario} disabled={salvando}>{salvando ? "Salvando" : "Salvar"}</button>
        </div>
      </form>
    </ModalDoPainel>
  );
}
