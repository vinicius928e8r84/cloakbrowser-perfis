import type { Profile, ResultadoNoPerfil } from "../lib/api";

export const faltou = (resultado: ResultadoNoPerfil) => resultado.result === "pulado" || resultado.result === "falhou";

interface ResultadoDaExtensaoPorPerfilProps {
  rotulo: string;
  resultados: ResultadoNoPerfil[];
  perfis: Profile[];
  ocupado: boolean;
  onTentarDeNovo: () => void;
  onFechar: () => void;
}

export function ResultadoDaExtensaoPorPerfil({
  rotulo,
  resultados,
  perfis,
  ocupado,
  onTentarDeNovo,
  onFechar,
}: ResultadoDaExtensaoPorPerfilProps) {
  const nome = (id: string) => perfis.find((p) => p.id === id)?.name ?? id;
  const faltaram = resultados.filter(faltou).length;
  return (
    <div className="mt-2 space-y-1 rounded-md bg-surface-3 px-3 py-2 text-xs">
      <p className="font-medium text-gray-200">
        {rotulo}: {resultados.length - faltaram} feito(s){faltaram > 0 && `, ${faltaram} sem a mudança`}
      </p>
      {resultados.map((resultado) => (
        <p key={resultado.profile_id} className={resultado.result === "falhou" ? "text-red-400" : resultado.result === "pulado" ? "text-amber-400" : "text-gray-300"}>
          {resultado.result === "pulado" ? "🔒" : resultado.result === "falhou" ? "⚠️" : "✅"} {nome(resultado.profile_id)} · {resultado.mensagem}
        </p>
      ))}
      <div className="flex gap-2 pt-1">
        {faltaram > 0 && (
          <button type="button" className="btn-secondary text-xs" disabled={ocupado} onClick={onTentarDeNovo}>
            Tentar de novo nos que faltaram
          </button>
        )}
        <button type="button" className="btn-secondary text-xs" disabled={ocupado} onClick={onFechar}>
          Fechar
        </button>
      </div>
    </div>
  );
}
