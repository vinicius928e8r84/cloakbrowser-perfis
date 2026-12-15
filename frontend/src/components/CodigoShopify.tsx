import { useEffect, useState } from "react";
import { codigoShopify } from "../lib/codigoShopify";
import { EntradaComAcoes } from "./CampoComAcoes";

export function CodigoShopify({ chave }: { chave: string }) {
  const [agora, setAgora] = useState(Date.now);
  const [resultado, setResultado] = useState<{ chave: string; periodo: number; codigo?: string; erro?: string }>();
  const periodo = Math.floor(agora / 30_000);
  const atual = resultado?.chave === chave && resultado.periodo === periodo ? resultado : undefined;
  useEffect(() => {
    const timer = window.setInterval(() => setAgora(Date.now()), 250);
    return () => window.clearInterval(timer);
  }, []);
  useEffect(() => {
    if (!chave.trim()) return;
    let cancelado = false;
    void codigoShopify(chave, periodo * 30_000).then(codigo => {
      if (!cancelado) setResultado({ chave, periodo, codigo });
    }).catch(() => {
      if (!cancelado) setResultado({ chave, periodo, erro: "Não foi possível gerar. Confira a chave 2FA da Shopify." });
    });
    return () => { cancelado = true; };
  }, [chave, periodo]);
  return <div className="min-w-0">
    <EntradaComAcoes key={periodo + ":" + (atual?.codigo ?? "")} rotulo="Código de 6 dígitos da Shopify" value={atual?.codigo ?? ""}
      className="input font-mono tracking-widest" readOnly autoComplete="off"
      placeholder={atual?.erro ? "Chave inválida" : chave.trim() ? "Gerando…" : "Informe a chave 2FA"} />
    {atual?.erro ? <p role="alert" className="mt-1 text-xs text-red-400">{atual.erro}</p>
      : atual?.codigo && <p className="mt-1 text-xs">Atualiza em {30 - Math.floor(agora / 1000) % 30}s</p>}
  </div>;
}
