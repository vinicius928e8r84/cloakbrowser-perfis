import { useLayoutEffect, useState } from "react";

// A entrada do histórico pertence a esta aba. Guardar só navegação, nunca campos do formulário.
export function usePaginaAtual<T>(chave: string, inicial: T, validar: (valor: unknown) => valor is T) {
  const [valor, definir] = useState<T>(() => {
    const salvo = history.state?.paginaClocap?.[chave];
    return validar(salvo) ? salvo : inicial;
  });
  useLayoutEffect(() => {
    const estado = history.state;
    if (estado?.paginaClocap?.[chave] === valor) return;
    history.replaceState({ ...estado, paginaClocap: { ...estado?.paginaClocap, [chave]: valor } }, "");
  }, [chave, valor]);
  useLayoutEffect(() => () => {
    const estado = history.state;
    const restante = { ...estado?.paginaClocap };
    delete restante[chave];
    history.replaceState({ ...estado, paginaClocap: restante }, "");
  }, [chave]);
  return [valor, definir] as const;
}
