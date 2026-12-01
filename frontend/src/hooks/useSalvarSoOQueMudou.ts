import { useCallback, useEffect, useRef } from "react";
import type { Profile, ProfileCreateData } from "../lib/api";

export function camposMudados(base: Record<string, unknown>, form: ProfileCreateData): Partial<ProfileCreateData> {
  const mudados: Record<string, unknown> = {};
  for (const [campo, valor] of Object.entries(form)) {
    if (JSON.stringify(valor) !== JSON.stringify(base[campo])) mudados[campo] = valor;
  }
  return mudados as Partial<ProfileCreateData>;
}

export function useSalvarSoOQueMudou(
  selectedId: string | null,
  selected: Profile | null | undefined,
  update: (id: string, data: Partial<ProfileCreateData>) => Promise<Profile | undefined>,
) {
  const base = useRef<Record<string, unknown>>({});
  const atual = useRef(selected);
  atual.current = selected;

  useEffect(() => {
    base.current = { ...atual.current };
  }, [selectedId]);

  return useCallback(
    async (data: ProfileCreateData) => {
      if (!selectedId) return false;
      const mudados = camposMudados(base.current, data);
      if (Object.keys(mudados).length === 0) return true;
      const salvo = Boolean(await update(selectedId, mudados));
      if (salvo) base.current = { ...base.current, ...mudados };
      return salvo;
    },
    [selectedId, update],
  );
}
