import { Loader2, Power } from "lucide-react";
import { useEffect, useRef } from "react";
import { emprestimoApi, rotuloDoEnvioAoSair } from "../lib/emprestimoApi";

const INTERVALO_MS = 1000;

interface EnviandoPerfisProps {
  quantos: number;
  onTerminou: () => void;
}

export function EnviandoPerfis({ quantos, onTerminou }: EnviandoPerfisProps) {
  const terminou = useRef(onTerminou);
  terminou.current = onTerminou;

  useEffect(() => {
    const timer = setInterval(() => {
      emprestimoApi.estado().catch(() => terminou.current());
    }, INTERVALO_MS);
    return () => clearInterval(timer);
  }, []);

  return (
    <div className="h-screen flex flex-col items-center justify-center bg-surface-0 text-center px-6">
      <Loader2 className="h-10 w-10 text-gray-500 mb-4 animate-spin" />
      <h1 className="text-lg font-medium mb-1">{rotuloDoEnvioAoSair(quantos)}</h1>
      <p className="text-sm text-gray-500">
        Os perfis foram fechados. O Manager sai sozinho quando terminar de enviar.
      </p>
    </div>
  );
}

export function ManagerParado() {
  return (
    <div className="h-screen flex flex-col items-center justify-center bg-surface-0 text-center px-6">
      <Power className="h-10 w-10 text-gray-600 mb-4" />
      <h1 className="text-lg font-medium mb-1">O CloakBrowser Manager parou</h1>
      <p className="text-sm text-gray-500">O servidor não está mais rodando. Você pode fechar esta aba.</p>
      <p className="text-xs text-gray-600 mt-4">Abra o aplicativo de novo para ligá-lo.</p>
    </div>
  );
}
