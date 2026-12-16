const seletor = "select:not([multiple]):enabled";

export function ancorarLista(campo: HTMLElement, lista: HTMLElement, minimo = 160) {
  const altura = campo.getAttribute("name") === "tag" ? 318 : 340;
  const viewport = window.visualViewport;
  function posicionar() {
    const rect = campo.getBoundingClientRect();
    const esquerda = (viewport?.offsetLeft ?? 0) + 8;
    const topo = (viewport?.offsetTop ?? 0) + 8;
    const direita = esquerda + (viewport?.width ?? window.innerWidth) - 16;
    const base = topo + (viewport?.height ?? window.innerHeight) - 16;
    const largura = Math.min(direita - esquerda, Math.max(minimo, rect.width));
    lista.style.width = largura + "px";
    const abaixo = Math.max(topo, rect.bottom + 6);
    const acima = Math.min(base, rect.top - 6);
    const conteudo = lista.scrollHeight ? lista.scrollHeight + 2 : 12 + lista.childElementCount * 34;
    const subir = base - abaixo < Math.min(altura, conteudo) && acima - topo > base - abaixo;
    const espaco = subir ? acima - topo : base - abaixo;
    const reserva = Math.min(132, conteudo);
    const maximo = Math.min(altura, base - topo, Math.max(reserva, espaco));
    Object.assign(lista.style, {
      left: Math.max(esquerda, Math.min(rect.left, direita - largura)) + "px",
      top: subir ? "auto" : Math.min(abaixo, base - maximo) + "px",
      bottom: subir ? window.innerHeight - Math.max(acima, topo + maximo) + "px" : "auto",
      maxHeight: maximo + "px",
    });
  }
  posicionar();
  const mudancas = new AbortController();
  const opcoes = { signal: mudancas.signal };
  window.addEventListener("resize", posicionar, opcoes);
  viewport?.addEventListener("resize", posicionar, opcoes);
  viewport?.addEventListener("scroll", posicionar, opcoes);
  window.addEventListener("scroll", e => {
    if (!(e.target instanceof Node) || !lista.contains(e.target)) posicionar();
  }, { ...opcoes, capture: true });
  return () => mudancas.abort();
}

function bloqueada(opcao: HTMLOptionElement) {
  return opcao.disabled || !!opcao.closest("optgroup[disabled]");
}

function oculta(opcao: HTMLOptionElement) {
  return opcao.hidden || !!opcao.closest("optgroup[hidden]");
}

function abrirLista(campo: HTMLSelectElement, fechar: () => void) {
  const lista = document.createElement("div");
  lista.className = "lista-suspensa ui-popover ui-opcoes";
  lista.id = "opcoes-do-painel";
  lista.setAttribute("role", "listbox");
  lista.setAttribute("aria-label", campo.getAttribute("aria-label") || campo.labels?.[0]?.firstChild?.textContent || "Opções");
  const opcoes = Array.from(campo.options);
  const itens = opcoes.map((opcao, indice) => {
    const grupo = opcao.parentElement;
    if (grupo instanceof HTMLOptGroupElement && grupo.firstElementChild === opcao && !grupo.hidden) {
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
    item.setAttribute("aria-disabled", String(bloqueada(opcao)));
    item.hidden = oculta(opcao);
    item.onpointermove = () => destacar(indice);
    item.onclick = () => escolher(indice);
    lista.append(item);
    return item;
  });

  let atual = campo.selectedIndex;
  function disponivel(i: number) {
    const opcao = opcoes[i];
    return opcao && campo.options[i] === opcao && !oculta(opcao) && !bloqueada(opcao);
  }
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
    if (!lista.isConnected || !campo.isConnected || !disponivel(i)) return;
    fechar();
    if (campo.options[i] !== opcoes[i] || !campo.matches(seletor) || campo.selectedIndex === i) return;
    campo.selectedIndex = i;
    campo.dispatchEvent(new Event("change", { bubbles: true }));
  }

  campo.focus({ preventScroll: true });
  campo.setAttribute("aria-expanded", "true");
  campo.setAttribute("aria-controls", lista.id);
  lista.onmousedown = (event) => event.preventDefault();
  const modal = campo.closest("dialog, [role=dialog], [popover]");
  (modal ?? document.body).append(lista);
  if (typeof lista.showPopover === "function") {
    lista.popover = "manual";
    lista.showPopover();
  }
  const soltar = ancorarLista(campo, lista);
  destacar(atual, true);
  const observar = new MutationObserver(mudancas => {
    if (!campo.isConnected || !campo.matches(seletor) || campo.size > 1 || !lista.isConnected) return fechar();
    if (!mudancas.some(m => campo.contains(m.target))) return;
    if (campo.options.length !== opcoes.length || opcoes.some((opcao, i) =>
      campo.options[i] !== opcao || opcao.label !== itens[i]?.textContent || oculta(opcao) !== itens[i]?.hidden)) return fechar();
    itens.forEach((item, i) => item.setAttribute("aria-disabled", String(bloqueada(opcoes[i]!))));
    if (!disponivel(atual)) {
      itens[atual]?.classList.remove("destaque");
      campo.removeAttribute("aria-activedescendant");
      atual = -1;
    }
  });
  observar.observe(document.body, { childList: true, subtree: true, attributes: true, attributeFilter: ["disabled"] });
  observar.observe(campo, { childList: true, subtree: true, characterData: true, attributes: true,
    attributeFilter: ["disabled", "hidden", "multiple", "size", "label", "value"] });
  let prefixo = "";
  let ultimaTecla = 0;
  return {
    lista, campo,
    tecla(tecla: string) {
      if (tecla === "Escape") return fechar();
      if (tecla === "Enter" || tecla === " ") return escolher(atual);
      const direcao = tecla === "ArrowUp" || tecla === "End" ? -1 : 1;
      const inicio = tecla === "Home" ? -1 : tecla === "End" || (atual === -1 && direcao < 0) ? itens.length : atual;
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
      soltar();
      campo.removeAttribute("aria-expanded");
      campo.removeAttribute("aria-controls");
      campo.removeAttribute("aria-activedescendant");
      lista.remove();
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
