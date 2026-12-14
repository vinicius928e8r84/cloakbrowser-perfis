const seletor = "select:not([multiple]):enabled";

function abrirLista(campo: HTMLSelectElement, fechar: () => void) {
  const lista = document.createElement("div");
  lista.className = "lista-suspensa";
  lista.id = "opcoes-do-painel";
  lista.setAttribute("role", "listbox");
  lista.setAttribute("aria-label", campo.getAttribute("aria-label") || campo.labels?.[0]?.firstChild?.textContent || "Opções");
  const opcoes = Array.from(campo.options);
  const itens = opcoes.map((opcao, indice) => {
    const grupo = opcao.parentElement;
    if (grupo instanceof HTMLOptGroupElement && grupo.firstElementChild === opcao) {
      const titulo = document.createElement("div");
      titulo.textContent = grupo.label;
      titulo.setAttribute("role", "presentation");
      lista.append(titulo);
    }
    const item = document.createElement("div");
    item.id = lista.id + "-" + indice;
    item.textContent = opcao.label;
    item.setAttribute("role", "option");
    item.setAttribute("aria-selected", String(opcao.selected));
    item.setAttribute("aria-disabled", String(opcao.matches(":disabled") || (grupo instanceof HTMLOptGroupElement && grupo.disabled)));
    item.hidden = opcao.hidden;
    item.onpointermove = () => destacar(indice);
    item.onclick = () => escolher(indice);
    lista.append(item);
    return item;
  });

  let atual = campo.selectedIndex;
  const disponivel = (i: number) => itens[i]?.getAttribute("aria-disabled") === "false" && !itens[i]?.hidden;
  function destacar(i: number, rolar = false) {
    if (!disponivel(i)) return;
    itens[atual]?.classList.remove("destaque");
    atual = i;
    const item = itens[i];
    if (!item) return;
    item.classList.add("destaque");
    campo.setAttribute("aria-activedescendant", item.id);
    if (rolar) {
      if (item.offsetTop < lista.scrollTop) lista.scrollTop = item.offsetTop;
      if (item.offsetTop + item.offsetHeight > lista.scrollTop + lista.clientHeight) {
        lista.scrollTop = item.offsetTop + item.offsetHeight - lista.clientHeight;
      }
    }
  }
  function escolher(i: number) {
    if (!disponivel(i)) return;
    fechar();
    if (campo.options[i] !== opcoes[i] || !campo.matches(seletor) || campo.selectedIndex === i) return;
    campo.selectedIndex = i;
    campo.dispatchEvent(new Event("change", { bubbles: true }));
  }

  campo.focus({ preventScroll: true });
  campo.setAttribute("aria-expanded", "true");
  campo.setAttribute("aria-controls", lista.id);
  lista.onmousedown = (event) => event.preventDefault();
  const modal = campo.closest("dialog, [role=dialog]");
  (modal ?? document.body).append(lista);
  if (lista.showPopover) {
    lista.popover = "manual";
    lista.showPopover();
  }
  const toque = window.matchMedia?.("(max-width:735px), (pointer:coarse)").matches;
  const limiteDaLista = campo.closest(".editor-perfil") ? 156 : campo.name === "tag" ? 318 : 340;
  const altura = Math.min(limiteDaLista, 12 + opcoes.length * (toque ? 44 : 34));
  const espaco = () => window.innerHeight - campo.getBoundingClientRect().bottom - 14;
  const restaurar: Array<() => void> = [];
  for (let pai = campo.parentElement; pai && espaco() < altura; pai = pai.parentElement) {
    if (!/auto|scroll/.test(getComputedStyle(pai).overflowY)) continue;
    const falta = altura - espaco();
    const antes = pai.scrollTop;
    const margem = pai.style.paddingBottom;
    const limite = Math.max(0, campo.getBoundingClientRect().top - Math.max(0, pai.getBoundingClientRect().top) - 10);
    const delta = Math.min(falta, limite);
    if (!delta) continue;
    if (pai.scrollHeight - pai.clientHeight - antes < delta) {
      pai.style.paddingBottom = parseFloat(getComputedStyle(pai).paddingBottom) + delta + "px";
      const alvo = pai;
      restaurar.push(() => { alvo.style.paddingBottom = margem; });
    }
    pai.scrollTop += delta;
  }
  function posicionar() {
    const rect = campo.getBoundingClientRect();
    const largura = Math.min(window.innerWidth - 16, Math.max(160, rect.width));
    Object.assign(lista.style, {
      left: Math.max(8, Math.min(rect.left, window.innerWidth - largura - 8)) + "px",
      top: rect.bottom + 6 + "px",
      width: largura + "px",
      maxHeight: Math.max(0, Math.min(altura, espaco())) + "px",
    });
  }
  posicionar();
  destacar(atual, true);
  const observar = new MutationObserver(() => {
    if (!campo.isConnected || campo.disabled || !lista.isConnected || campo.options.length !== opcoes.length || opcoes.some((opcao, i) => campo.options[i] !== opcao || opcao.label !== itens[i]?.textContent)) fechar();
  });
  observar.observe(document.body, { childList: true, subtree: true, attributes: true, attributeFilter: ["disabled"] });
  window.addEventListener("resize", posicionar);
  window.addEventListener("scroll", posicionar, true);
  let prefixo = "";
  let ultimaTecla = 0;
  return {
    lista, campo,
    tecla(tecla: string) {
      if (tecla === "Escape") return fechar();
      if (tecla === "Enter" || tecla === " ") return escolher(atual);
      const direcao = tecla === "ArrowUp" || tecla === "End" ? -1 : 1;
      const inicio = tecla === "Home" ? -1 : tecla === "End" ? itens.length : atual;
      const busca = tecla.length === 1;
      if (busca) {
        prefixo = (Date.now() - ultimaTecla < 650 ? prefixo : "") + tecla.toLocaleLowerCase();
        ultimaTecla = Date.now();
      }
      for (let passo = 1; passo <= itens.length; passo++) {
        const i = (inicio + passo * direcao + itens.length) % itens.length;
        if (disponivel(i) && (!busca || opcoes[i]?.label.toLocaleLowerCase().startsWith(prefixo))) {
          destacar(i, true);
          break;
        }
      }
    },
    limpar() {
      observar.disconnect();
      window.removeEventListener("resize", posicionar);
      window.removeEventListener("scroll", posicionar, true);
      campo.removeAttribute("aria-expanded");
      campo.removeAttribute("aria-controls");
      campo.removeAttribute("aria-activedescendant");
      lista.remove();
      restaurar.forEach((fn) => fn());
    },
  };
}

export function instalarListas() {
  let aberta: ReturnType<typeof abrirLista> | undefined;
  function fechar() {
    aberta?.limpar();
    aberta = undefined;
  }
  function fora(evento: Event) {
    const alvo = evento.target as Node;
    if (aberta && alvo !== aberta.campo && !aberta.lista.contains(alvo)) fechar();
  }
  function acionar(evento: Event) {
    const campo = evento.target;
    if (!(campo instanceof HTMLSelectElement) || !campo.matches(seletor) || campo.size > 1) return;
    evento.preventDefault();
    if (evento.type === "mousedown") return;
    const repetir = aberta?.campo === campo;
    fechar();
    if (!repetir) aberta = abrirLista(campo, fechar);
  }
  function teclado(evento: KeyboardEvent) {
    const campo = evento.target;
    if (evento.key === "Tab") return fechar();
    if (!(campo instanceof HTMLSelectElement) || !campo.matches(seletor) || campo.size > 1) return;
    if (evento.metaKey || evento.ctrlKey || evento.isComposing) return;
    const tecla = evento.key;
    if (!aberta && tecla === "Escape") return;
    if (tecla.length !== 1 && !["Enter", "Home", "End", "ArrowDown", "ArrowUp", "Escape"].includes(tecla)) return;
    evento.preventDefault();
    evento.stopPropagation();
    if (!aberta) {
      aberta = abrirLista(campo, fechar);
      if (["Enter", " ", "ArrowDown", "ArrowUp"].includes(tecla)) return;
    }
    aberta.tecla(tecla);
  }
  const abort = new AbortController();
  const opcoes = { capture: true, signal: abort.signal };
  document.addEventListener("pointerdown", fora, opcoes);
  document.addEventListener("focusin", fora, opcoes);
  document.addEventListener("mousedown", acionar, opcoes);
  document.addEventListener("click", acionar, opcoes);
  document.addEventListener("keydown", teclado, opcoes);
  return () => { abort.abort(); fechar(); };
}
