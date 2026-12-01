import { useCallback, useEffect, useState } from "react";
import { MoreVertical } from "lucide-react";
import { usoApi, type TravaVista, type UsoDoPerfil as Uso } from "../lib/usoApi";

const CONFERIR_A_CADA_MS = 15000;

interface UsoDoPerfilProps {
  profileId: string;
  status: "running" | "stopped";
}

function erroEmTexto(erro: unknown): string {
  return erro instanceof Error ? erro.message : "Não consegui falar com o servidor.";
}

function ConfirmarForcar({ trava, ocupado, onForcar, onVoltar }: {
  trava: TravaVista;
  ocupado: boolean;
  onForcar: () => void;
  onVoltar: () => void;
}) {
  return (
    <div role="alertdialog" aria-label="Forçar liberação" className="space-y-2 rounded border border-red-500/30 bg-red-500/10 px-3 py-2 text-xs text-red-300">
      <p>
        <strong>{trava.mensagem}.</strong> Se esse Mac ainda estiver com o perfil aberto, o que ele fizer ao fechar
        vira uma versão separada. Nada é apagado: a trava antiga e as versões ficam guardadas.
      </p>
      <div className="flex gap-2">
        <button className="btn-secondary" disabled={ocupado} onClick={onForcar}>
          Forçar liberação
        </button>
        <button className="btn-secondary" disabled={ocupado} onClick={onVoltar}>
          Voltar
        </button>
      </div>
    </div>
  );
}

export function UsoDoPerfil({ profileId, status }: UsoDoPerfilProps) {
  const [uso, setUso] = useState<Uso | null>(null);
  const [menuAberto, setMenuAberto] = useState(false);
  const [confirmando, setConfirmando] = useState<TravaVista | null>(null);
  const [ocupado, setOcupado] = useState(false);
  const [erro, setErro] = useState<string | null>(null);

  const conferir = useCallback(async () => {
    try {
      setUso(await usoApi.ler(profileId));
    } catch {
      setUso(null);
    }
  }, [profileId]);

  useEffect(() => {
    void conferir();
    const timer = setInterval(() => void conferir(), CONFERIR_A_CADA_MS);
    return () => clearInterval(timer);
  }, [conferir, status]);

  const agir = async (acao: () => Promise<unknown>) => {
    setOcupado(true);
    setErro(null);
    try {
      await acao();
      setConfirmando(null);
      setMenuAberto(false);
    } catch (e) {
      setErro(erroEmTexto(e));
    } finally {
      setOcupado(false);
      await conferir();
    }
  };

  if (!uso || !uso.ligado) return null;
  const { trava, perdida, separadas } = uso;
  const deOutroMac = trava !== null && !trava.deste_mac;
  if (!deOutroMac && !perdida && separadas.length === 0 && !erro) return null;

  return (
    <div className="space-y-2 border-b border-border px-4 py-2 text-xs">
      {perdida && (
        <p role="alert" className="rounded border border-amber-500/30 bg-amber-500/10 px-3 py-2 text-amber-400">
          {perdida.mensagem}
        </p>
      )}
      {deOutroMac && trava && !confirmando && (
        <div className="relative flex items-center gap-2 text-gray-300">
          <span className="rounded bg-amber-500/15 px-1.5 py-0.5 text-amber-400">Em uso</span>
          <span>{trava.mensagem}</span>
          <button
            aria-label="Mais opções do perfil em uso"
            aria-expanded={menuAberto}
            onClick={() => setMenuAberto(!menuAberto)}
            className="text-gray-500 hover:text-gray-300"
          >
            <MoreVertical className="h-3.5 w-3.5" />
          </button>
          {menuAberto && (
            <div role="menu" className="absolute left-0 top-6 z-10 rounded border border-border bg-surface-1 py-1 shadow-xl">
              <button
                role="menuitem"
                className="block w-full px-3 py-1 text-left hover:bg-surface-2"
                onClick={() => {
                  setConfirmando(trava);
                  setMenuAberto(false);
                }}
              >
                Forçar liberação
              </button>
            </div>
          )}
        </div>
      )}
      {confirmando && (
        <ConfirmarForcar
          trava={confirmando}
          ocupado={ocupado}
          onForcar={() => agir(() => usoApi.forcar(profileId, confirmando))}
          onVoltar={() => setConfirmando(null)}
        />
      )}
      {separadas.map((separada) => (
        <div key={separada.versao} className="flex flex-wrap items-center gap-2 text-gray-300">
          <span>{separada.mensagem}</span>
          <button className="btn-secondary" disabled={ocupado} onClick={() => agir(() => usoApi.usar(profileId, separada.versao))}>
            Usar esta versão
          </button>
          <button className="btn-secondary" disabled={ocupado} onClick={() => agir(() => usoApi.deixar(profileId, separada.versao))}>
            Deixar como está
          </button>
        </div>
      ))}
      {erro && (
        <p role="alert" className="text-red-400">
          {erro}
        </p>
      )}
    </div>
  );
}
