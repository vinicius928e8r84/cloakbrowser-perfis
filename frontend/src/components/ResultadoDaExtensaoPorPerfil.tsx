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
    <>
      <div className="corpo-modal space-y-3">
        <p className="font-medium">
          {rotulo}: {resultados.length - faltaram} feito(s){faltaram > 0 && `, ${faltaram} sem a mudança`}
        </p>
        {resultados.map((resultado) => (
          <p key={resultado.profile_id} className={resultado.result === "falhou" ? "text-red-400" : resultado.result === "pulado" ? "text-amber-400" : undefined}>
            {resultado.result === "pulado" ? "🔒" : resultado.result === "falhou" ? "⚠️" : "✅"} {nome(resultado.profile_id)} · {resultado.mensagem}
          </p>
        ))}
      </div>
      {faltaram > 0 && <footer className="rodape-modal">
        <button type="button" className="btn-secondary" disabled={ocupado} onClick={onFechar}>
          Fechar
        </button>
        <button type="button" className="btn-primary" disabled={ocupado} onClick={onTentarDeNovo}>
          Tentar de novo nos que faltaram
        </button>
      </footer>}
    </>
  );
}
