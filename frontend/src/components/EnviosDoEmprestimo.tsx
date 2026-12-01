import { useCallback, useEffect, useState } from "react";
import { emprestimoApi, type EstadoDoEmprestimo } from "../lib/emprestimoApi";
import type { Profile } from "../lib/api";

const INTERVALO_MS = 5000;

interface EnviosDoEmprestimoProps {
  profiles: Profile[];
}

export function EnviosDoEmprestimo({ profiles }: EnviosDoEmprestimoProps) {
  const [estado, setEstado] = useState<EstadoDoEmprestimo | null>(null);
  const [dispensados, setDispensados] = useState<string[]>([]);
  const [erro, setErro] = useState<string | null>(null);
  const [mandando, setMandando] = useState<string | null>(null);

  const carregar = useCallback(() => {
    emprestimoApi.estado().then(setEstado).catch(() => setEstado(null));
  }, []);

  useEffect(() => {
    carregar();
    const timer = setInterval(carregar, INTERVALO_MS);
    return () => clearInterval(timer);
  }, [carregar]);

  const enviarAgora = async (id: string) => {
    setErro(null);
    setMandando(id);
    try {
      await emprestimoApi.enviarAgora(id);
    } catch (falha) {
      setErro(falha instanceof Error ? falha.message : "Não consegui enviar agora.");
    } finally {
      setMandando(null);
      carregar();
    }
  };

  if (!estado) return null;
  const avisos = estado.avisos.filter((aviso) => !dispensados.includes(aviso));
  if (!avisos.length && !estado.pendentes.length) return null;

  return (
    <>
      {avisos.map((aviso) => (
        <div key={aviso} role="status" className="flex items-center gap-3 border-b border-amber-500/30 bg-amber-500/10 px-4 py-2 text-xs text-amber-200">
          <span>{aviso}</span>
          <button onClick={() => setDispensados([...dispensados, aviso])} className="underline">
            Fechar
          </button>
        </div>
      ))}
      {estado.pendentes.map((id) => {
        const nome = profiles.find((perfil) => perfil.id === id)?.name ?? "Perfil";
        const enviando = mandando === id || estado.enviando.includes(id);
        return (
          <div key={id} role="alert" className="flex items-center gap-3 border-b border-amber-500/30 bg-amber-500/10 px-4 py-2 text-xs text-amber-200">
            <span>
              {nome}: Não enviado — tentando de novo. A trava fica neste Mac e você pode abrir o perfil de novo.
            </span>
            <button onClick={() => enviarAgora(id)} disabled={enviando} className="underline disabled:opacity-50">
              {enviando ? "Enviando…" : "Enviar agora"}
            </button>
          </div>
        );
      })}
      {erro && (
        <div role="alert" className="border-b border-red-500/30 bg-red-500/10 px-4 py-2 text-xs text-red-200">
          {erro}
        </div>
      )}
    </>
  );
}
