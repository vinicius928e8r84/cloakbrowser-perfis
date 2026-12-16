import { useState } from "react";
import type { Profile } from "../lib/api";
import { textoDaTrava } from "../lib/catalogoApi";

interface EscolhaDePerfisDaExtensaoProps {
  titulo: string;
  perfis: Profile[];
  marcadosNoInicio: string[];
  ocupado: boolean;
  rotuloDoBotao: (quantos: number) => string;
  onAplicar: (ids: string[]) => void;
  onCancelar: () => void;
}

export function EscolhaDePerfisDaExtensao({
  titulo,
  perfis,
  marcadosNoInicio,
  ocupado,
  rotuloDoBotao,
  onAplicar,
  onCancelar,
}: EscolhaDePerfisDaExtensaoProps) {
  const [marcados, setMarcados] = useState<string[]>(marcadosNoInicio);
  const alternar = (id: string) =>
    setMarcados((atual) => (atual.includes(id) ? atual.filter((m) => m !== id) : [...atual, id]));
  return (
    <>
      <div className="corpo-modal space-y-3">
        <p className="font-medium">{titulo}</p>
        {perfis.length === 0 && <p className="text-gray-500">Não há outros perfis.</p>}
        {perfis.map((perfil) => (
          <label key={perfil.id} className="linha-de-resultado flex flex-wrap items-center gap-2">
            <input type="checkbox" checked={marcados.includes(perfil.id)} onChange={() => alternar(perfil.id)} />
            {perfil.name}
            {perfil.trava && (
              <span className="text-amber-400">
                🔒 {textoDaTrava(perfil.trava)}
                {marcados.includes(perfil.id) && " · vai ser pulado"}
              </span>
            )}
          </label>
        ))}
      </div>
      <footer className="rodape-modal">
        <button type="button" className="btn-secondary" disabled={ocupado} onClick={onCancelar}>
          Cancelar
        </button>
        <button type="button" className="btn-primary" disabled={ocupado || marcados.length === 0} onClick={() => onAplicar(marcados)}>
          {rotuloDoBotao(marcados.length)}
        </button>
      </footer>
    </>
  );
}
