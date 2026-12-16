const interativos = 'button:enabled, input:enabled:not([type=hidden]), a[href], select:enabled, textarea:enabled, summary, [tabindex="0"]';

function controles(dialogo: Element) {
  return [...dialogo.querySelectorAll<HTMLElement>(interativos)]
    .filter(item => item.tabIndex >= 0 && item.getClientRects().length && getComputedStyle(item).visibility !== "hidden");
}

export function instalarFoco() {
  const anteriores = new Map<Element, Element | null>();
  function atualizar() {
    for (const [dialogo, anterior] of anteriores) {
      if (dialogo.isConnected) continue;
      anteriores.delete(dialogo);
      if (anterior instanceof HTMLElement && anterior.isConnected) anterior.focus({ preventScroll: true });
    }
    for (const dialogo of document.querySelectorAll('[role="dialog"]:not([aria-modal="false"])')) {
      if (anteriores.has(dialogo)) continue;
      anteriores.set(dialogo, document.activeElement);
      if (!dialogo.contains(document.activeElement)) controles(dialogo)[0]?.focus({ preventScroll: true });
    }
  }
  function teclado(evento: KeyboardEvent) {
    if (evento.defaultPrevented || (evento.key !== "Tab" && evento.key !== "Escape")) return;
    const dialogo = document.activeElement?.closest('dialog[open], [role="dialog"]:not([aria-modal="false"])') ??
      document.querySelector("dialog[open]") ?? [...anteriores.keys()].at(-1);
    if (!dialogo) return;
    if (evento.key === "Escape") {
      if (dialogo.tagName === "DIALOG") return;
      dialogo.querySelector<HTMLElement>('button[aria-label="Fechar"], button[title="Fechar"]')?.click();
      return;
    }
    const itens = controles(dialogo);
    const inicio = itens[0];
    const fim = itens.at(-1);
    const fora = !dialogo.contains(document.activeElement);
    if (fora || document.activeElement === (evento.shiftKey ? inicio : fim)) {
      evento.preventDefault();
      (evento.shiftKey ? fim : inicio)?.focus();
    }
  }
  const observador = new MutationObserver(atualizar);
  observador.observe(document.body, { childList: true, subtree: true });
  document.addEventListener("keydown", teclado);
  return () => { observador.disconnect(); document.removeEventListener("keydown", teclado); };
}
