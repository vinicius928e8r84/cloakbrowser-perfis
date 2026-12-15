import { useEffect, useState } from "react";

export function TagValidade({ expiracao }: { expiracao?: string }) {
  const [agora, atualizar] = useState(() => new Date());
  useEffect(() => {
    const amanha = new Date(agora);
    amanha.setHours(24, 0, 0, 0);
    const timer = setTimeout(() => atualizar(new Date()), Math.max(1, amanha.getTime() - Date.now()));
    return () => clearTimeout(timer);
  }, [agora]);
  if (!expiracao) return null;
  const hoje = `${agora.getFullYear()}-${String(agora.getMonth() + 1).padStart(2, "0")}-${String(agora.getDate()).padStart(2, "0")}`;
  const expirado = expiracao < hoje;
  return <span role="status" aria-label="Validade dos dados pessoais"
    className={`inline-flex rounded-full px-2 py-0.5 text-xs font-medium ring-1 ring-inset ${expirado
      ? "bg-red-500/15 text-red-500 ring-red-500/30"
      : "bg-emerald-500/15 text-emerald-500 ring-emerald-500/30"}`}>
    {expirado ? "Expirado" : "Válida"}
  </span>;
}
