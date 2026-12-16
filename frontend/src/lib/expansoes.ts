const corpos = "details.ui-expansivel[open] > summary + :last-child, [data-expansao], .ui-navegacao details[open] > .subsecoes";
const foraDoFluxo = ".ui-popover, .ui-abaixo, [popover], .ui-menu, [role=listbox], [hidden], [inert]";
const altura = "--altura-expansao";

function liberar(corpo: HTMLElement) {
  corpo.style.removeProperty(altura);
  if (corpo.dataset.rolagemExpansao === "teclado") corpo.removeAttribute("tabindex");
  delete corpo.dataset.rolagemExpansao;
}

function calcular(corpo: HTMLElement) {
  const janela = window.visualViewport;
  const topo = janela?.offsetTop ?? 0;
  let base = topo + (janela?.height ?? window.innerHeight);
  const caixa = corpo.getBoundingClientRect();
  if (!caixa.width) return null;

  const dialogo = corpo.closest("dialog");
  const regiao = corpo.closest<HTMLElement>(".corpo-modal.overflow-y-auto, dialog, main, .ui-navegacao");
  if (regiao && (regiao !== dialogo || regiao.scrollHeight > regiao.clientHeight)) {
    base = Math.min(base, regiao.getBoundingClientRect().bottom);
  }
  if (dialogo && regiao === dialogo) {
    const rodape = dialogo.querySelector<HTMLElement>(":scope > .rodape-modal, :scope > form > .rodape-modal, [data-rodape-expansao]");
    if (rodape && !corpo.contains(rodape)) base -= rodape.getBoundingClientRect().height;
  }

  const espaco = base - Math.max(caixa.top, topo) - 12;
  const minimo = Math.min(360, Math.max(64, (base - topo) * .45));
  const limite = Math.floor(Math.max(minimo, espaco));
  const necessario = corpo.scrollHeight + corpo.offsetHeight - corpo.clientHeight;
  return { corpo, regiao, limite, necessario, espaco };
}

export function instalarExpansoes() {
  let ativos = new Set<HTMLElement>();
  let quadro = 0;
  let acionado = false;
  const janela = window.visualViewport;
  const tamanho = typeof ResizeObserver === "undefined" ? null : new ResizeObserver(agendar);

  function atualizar() {
    quadro = 0;
    const proximos = new Set<HTMLElement>();
    const medidas = [];
    for (const corpo of document.querySelectorAll<HTMLElement>(corpos)) {
      if (corpo.closest(foraDoFluxo) || corpo.parentElement?.closest(corpos)) continue;
      proximos.add(corpo);
      if (!ativos.has(corpo)) {
        tamanho?.observe(corpo);
        if (acionado) corpo.scrollTop = 0;
      }
      const medida = calcular(corpo);
      if (medida) medidas.push(medida);
    }
    for (const anterior of ativos) {
      if (proximos.has(anterior)) continue;
      tamanho?.unobserve(anterior);
      liberar(anterior);
    }
    for (const { corpo, regiao, limite, necessario, espaco } of medidas) {
      if (necessario > limite) {
        const valor = limite + "px";
        if (corpo.style.getPropertyValue(altura) !== valor) corpo.style.setProperty(altura, valor);
        if (corpo.dataset.rolagemExpansao === undefined) {
          const teclado = !corpo.hasAttribute("tabindex") && !corpo.querySelector("button:enabled, input:enabled, a[href], select, textarea, summary");
          corpo.dataset.rolagemExpansao = teclado ? "teclado" : "";
          if (teclado) corpo.tabIndex = 0;
        }
      } else if (corpo.dataset.rolagemExpansao !== undefined) {
        liberar(corpo);
      }
      if (acionado && !ativos.has(corpo) && regiao && espaco < Math.min(limite, necessario)) {
        regiao.scrollTop += Math.ceil(Math.min(limite, necessario) - espaco);
      }
    }
    ativos = proximos;
    acionado = false;
  }

  function agendar() {
    if (!quadro) quadro = requestAnimationFrame(atualizar);
  }

  function abrir(evento: MouseEvent) {
    if (!(evento.target instanceof Element) || evento.target.closest(foraDoFluxo)) return;
    if (!evento.target.closest("details.ui-expansivel > summary, .ui-navegacao details > summary, button[aria-expanded=false]")) return;
    acionado = true;
    agendar();
  }

  function rolar(evento: Event) {
    if (!ativos.size || (evento.target instanceof Element && evento.target.closest(corpos))) return;
    agendar();
  }

  const mudancas = new MutationObserver(registros => {
    if (registros.some(r => r.type === "attributes" || (r.target instanceof Element && r.target.closest(corpos)) ||
      [...r.addedNodes, ...r.removedNodes].some(no => no instanceof Element && (no.matches(corpos) || no.querySelector(corpos))))) agendar();
  });
  mudancas.observe(document.body, { subtree: true, childList: true, attributes: true, attributeFilter: ["open", "hidden", "data-expansao"] });
  document.addEventListener("click", abrir, true);
  document.addEventListener("scroll", rolar, true);
  window.addEventListener("resize", agendar);
  janela?.addEventListener("resize", agendar);
  janela?.addEventListener("scroll", agendar);
  atualizar();
  return () => {
    mudancas.disconnect();
    tamanho?.disconnect();
    cancelAnimationFrame(quadro);
    document.removeEventListener("click", abrir, true);
    document.removeEventListener("scroll", rolar, true);
    window.removeEventListener("resize", agendar);
    janela?.removeEventListener("resize", agendar);
    janela?.removeEventListener("scroll", agendar);
    ativos.forEach(liberar);
  };
}
