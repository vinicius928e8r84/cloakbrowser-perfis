type Ajustes = {
  larguraMinima?: number;
  alturaMaxima?: number;
  fim?: boolean;
  quadro?: HTMLElement | null;
  fechar?: () => void;
};

function limites() {
  const v = window.visualViewport;
  const x = v?.offsetLeft ?? 0, y = v?.offsetTop ?? 0;
  return {
    inicio: x + 8, topo: y + 8,
    largura: Math.max(0, (v?.width ?? innerWidth) - 16),
    base: y + (v?.height ?? innerHeight) - 8,
  };
}

function reservarEspaco(campo: HTMLElement, altura: number, minimo: number) {
  const { topo, base } = limites();
  const campoInicial = campo.getBoundingClientRect();
  const desejado = Math.min(altura, minimo, base - topo - campoInicial.height - 16);
  const falta = () => Math.ceil(campo.getBoundingClientRect().bottom + 6 + desejado - base);
  if (falta() <= 0) return;
  for (let pai = campo.parentElement; pai; pai = pai.parentElement) {
    if (!/auto|scroll/.test(getComputedStyle(pai).overflowY)) continue;
    const rolagem = Math.min(falta(), pai.scrollHeight - pai.clientHeight - pai.scrollTop,
      campo.getBoundingClientRect().top - Math.max(topo, pai.getBoundingClientRect().top) - 8);
    if (rolagem > 0) pai.scrollTop += rolagem;
    if (falta() <= 0) return;
    if (pai.matches("dialog,main,[role=dialog]") && pai.clientHeight) {
      const anterior = pai.style.paddingBottom;
      const adicional = falta() + Math.max(0, pai.clientHeight - pai.scrollHeight) + 2;
      const padding = parseFloat(getComputedStyle(pai).paddingBottom) || 0;
      pai.style.paddingBottom = padding + adicional + "px";
      if (falta() > 0) pai.scrollTop += falta();
      const salvo = pai;
      return () => { salvo.style.paddingBottom = anterior; };
    }
  }
}

export function revelarNoPainel(painel: HTMLElement, alvo: HTMLElement) {
  const r = alvo.getBoundingClientRect();
  const limites = painel.getBoundingClientRect();
  const topo = painel.querySelector(":scope > [data-cabecalho]")?.getBoundingClientRect().bottom ?? limites.top;
  if (r.top < topo) painel.scrollTop -= topo - r.top + 4;
  else if (r.bottom > limites.bottom) painel.scrollTop += r.bottom - limites.bottom + 4;
}

export function abrirAbaixo(campo: HTMLElement, painel: HTMLElement, ajustes: Ajustes = {}) {
  painel.classList.add("ui-abaixo");
  if (typeof painel.showPopover === "function") {
    painel.popover = "manual";
    painel.showPopover();
  }
  const maximo = ajustes.alturaMaxima ?? Infinity;
  const alinhar = () => {
    const r = campo.getBoundingClientRect();
    const { inicio, largura, base } = limites();
    if (ajustes.larguraMinima) painel.style.width = Math.min(largura, Math.max(ajustes.larguraMinima, r.width)) + "px";
    painel.style.maxWidth = largura + "px";
    let inicioCampo = r.left;
    if (ajustes.quadro) {
      const quadro = ajustes.quadro.getBoundingClientRect();
      const css = getComputedStyle(ajustes.quadro);
      const margem = parseFloat(css.paddingLeft) || 0;
      const util = quadro.width - margem - (parseFloat(css.paddingRight) || 0);
      const tamanho = Math.min(largura, util, util < 460 ? util : 320);
      painel.style.width = tamanho + "px";
      inicioCampo = Math.min(r.left, quadro.left + margem + util - tamanho);
    }
    const tamanho = painel.offsetWidth || parseFloat(painel.style.width) || 0;
    const x = ajustes.fim ? r.right - tamanho : Math.max(inicioCampo, r.right - tamanho);
    const y = r.bottom + 6;
    Object.assign(painel.style, {
      top: y + "px", bottom: "auto", left: Math.max(inicio, Math.min(x, inicio + largura - tamanho)) + "px",
      maxHeight: Math.max(0, Math.min(maximo, base - y)) + "px",
    });
  };
  alinhar();
  const restaurar = reservarEspaco(campo, Math.min(maximo, painel.scrollHeight + 2), painel.matches(".calendario") ? 218 : 160);
  alinhar();
  const abortar = new AbortController();
  const opcoes = { signal: abortar.signal };
  const reposicionar = (evento: Event) => {
    if (evento.target instanceof Node && painel.contains(evento.target)) return;
    const r = campo.getBoundingClientRect();
    const { topo, base } = limites();
    if (ajustes.fechar && (r.bottom <= topo || r.bottom + 46 > base)) return ajustes.fechar();
    alinhar();
  };
  const viewport = window.visualViewport;
  window.addEventListener("resize", reposicionar, opcoes);
  viewport?.addEventListener("resize", reposicionar, opcoes);
  viewport?.addEventListener("scroll", reposicionar, opcoes);
  document.addEventListener("scroll", reposicionar, { capture: true, ...opcoes });
  const observador = typeof ResizeObserver === "function" ? new ResizeObserver(alinhar) : null;
  observador?.observe(campo);
  const dialogo = campo.closest("dialog");
  if (dialogo) observador?.observe(dialogo);
  return () => {
    abortar.abort();
    observador?.disconnect();
    restaurar?.();
    if (painel.isConnected && typeof painel.hidePopover === "function") painel.hidePopover();
  };
}
