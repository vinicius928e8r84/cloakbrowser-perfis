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
    <div className="mt-2 space-y-1 rounded-md bg-surface-3 px-3 py-2 text-xs">
      <p className="font-medium text-gray-200">{titulo}</p>
      {perfis.length === 0 && <p className="text-gray-500">Não há outros perfis.</p>}
      {perfis.map((perfil) => (
        <label key={perfil.id} className="flex flex-wrap items-center gap-2 text-gray-300">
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
      <div className="flex gap-2 pt-1">
        <button type="button" className="btn-secondary text-xs" disabled={ocupado || marcados.length === 0} onClick={() => onAplicar(marcados)}>
          {rotuloDoBotao(marcados.length)}
        </button>
        <button type="button" className="btn-secondary text-xs" disabled={ocupado} onClick={onCancelar}>
          Cancelar
        </button>
      </div>
    </div>
  );
}
