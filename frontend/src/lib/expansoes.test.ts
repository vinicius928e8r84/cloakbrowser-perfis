import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { instalarExpansoes } from "./expansoes";

let limpar: () => void;
let renderizar: FrameRequestCallback | null;

function medir(elemento: Element, topo: number, altura: number, conteudo = altura) {
  vi.spyOn(elemento, "getBoundingClientRect").mockReturnValue(new DOMRect(10, topo, 300, altura));
  Object.defineProperties(elemento, {
    clientHeight: { configurable: true, value: altura },
    offsetHeight: { configurable: true, value: altura },
    scrollHeight: { configurable: true, value: conteudo },
  });
}

function montar(html: string) {
  document.body.innerHTML = html;
  return Array.from(document.querySelectorAll<HTMLElement>("main, dialog, footer, .corpo-modal, .corpo"));
}

function quadro() {
  if (!renderizar) throw new Error("Não há atualização pendente");
  const atualizar = renderizar;
  renderizar = null;
  atualizar(0);
}

beforeEach(() => {
  vi.stubGlobal("innerHeight", 800);
  vi.stubGlobal("requestAnimationFrame", (fn: FrameRequestCallback) => { renderizar = fn; return 1; });
  vi.stubGlobal("cancelAnimationFrame", () => { renderizar = null; });
});

afterEach(() => {
  limpar?.();
  document.body.replaceChildren();
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
});

it("limita só o conteúdo da pasta maior, com uma única rolagem até a ação do rodapé", () => {
  const [main, corpo, subpasta, curto] = montar(`<main>
    <details class="ui-expansivel" open>
      <summary>Arquivos</summary>
      <div class="corpo">
        <details class="ui-expansivel" open><summary>Lista</summary><ul class="corpo"></ul></details>
        <button>Anexar aqui</button>
      </div>
    </details>
    <details class="ui-expansivel" open><summary>Resumo</summary><p class="corpo"></p></details>
  </main>`);
  medir(main!, 60, 700, 1400);
  medir(corpo!, 220, 900);
  medir(subpasta!, 280, 800);
  medir(curto!, 600, 76);
  limpar = instalarExpansoes();
  expect(corpo!.style.getPropertyValue("--altura-expansao")).toBe("528px");
  expect(corpo!.hasAttribute("tabindex")).toBe(false);
  expect(document.querySelectorAll("[data-rolagem-expansao]")).toHaveLength(1);
  expect(corpo!.lastElementChild?.textContent).toBe("Anexar aqui");
});

it("desconta a área de ações do diálogo e remove a limitação quando há espaço de novo", () => {
  const [dialogo, corpo, rodape] = montar(`<dialog open>
    <details class="ui-expansivel" open><summary>Detalhes</summary><ul class="corpo"></ul></details>
    <footer class="rodape-modal"></footer>
  </dialog>`);
  medir(dialogo!, 80, 620, 1000);
  medir(corpo!, 300, 550);
  medir(rodape!, 632, 68);
  limpar = instalarExpansoes();
  expect(corpo!.style.getPropertyValue("--altura-expansao")).toBe("320px");
  expect(corpo!.tabIndex).toBe(0);
  medir(dialogo!, 80, 620);
  medir(corpo!, 150, 360);
  window.dispatchEvent(new Event("resize"));
  quadro();
  expect(corpo!.hasAttribute("data-rolagem-expansao")).toBe(false);
  expect(corpo!.hasAttribute("tabindex")).toBe(false);
});

it("respeita o teclado virtual e preserva foco e controles fora das expansões da página", () => {
  vi.stubGlobal("visualViewport", Object.assign(new EventTarget(), { offsetTop: 40, height: 390 }));
  const [grupo, seletor, lateral] = montar(`<section class="faixa-tags">
    <div class="corpo" data-expansao tabindex="-1"></div>
  </section>
  <div class="ui-popover"><details class="ui-expansivel" open><summary>Grupo</summary><div class="corpo"></div></details></div>
  <nav class="ui-navegacao"><details open><summary>Seção</summary><div class="corpo"></div></details></nav>`);
  medir(grupo!, 180, 600);
  medir(seletor!, 140, 700);
  medir(lateral!, 160, 800);
  limpar = instalarExpansoes();
  expect(grupo!.style.getPropertyValue("--altura-expansao")).toBe("238px");
  expect(document.querySelectorAll("[data-rolagem-expansao]")).toHaveLength(1);
  limpar();
  expect(grupo!.style.getPropertyValue("--altura-expansao")).toBe("");
  expect(grupo!.getAttribute("tabindex")).toBe("-1");
  expect(document.querySelectorAll("[data-rolagem-expansao]")).toHaveLength(0);
});

it("ao expandir junto à borda, mostra o início da lista sem inverter a direção", async () => {
  const [main, corpo] = montar(`<main>
    <details class="ui-expansivel"><summary>Grupo</summary><div class="corpo"></div></details>
  </main>`);
  medir(main!, 20, 720, 2000);
  medir(corpo!, 719, 600);
  limpar = instalarExpansoes();
  document.querySelector("summary")!.click();
  await Promise.resolve();
  quadro();
  expect(main!.scrollTop).toBe(324);
  expect(corpo!.style.getPropertyValue("--altura-expansao")).toBe("333px");
  document.querySelector("summary")!.click();
  await Promise.resolve();
  quadro();
  expect(corpo!.hasAttribute("data-rolagem-expansao")).toBe(false);
});

it("acompanha a lista que chega depois da abertura sem descontar o rodapé do diálogo duas vezes", async () => {
  const [dialogo, area, rodape] = montar(`<dialog open>
    <form>
      <div class="corpo-modal overflow-y-auto">
        <details class="ui-expansivel" open><summary>Permissões</summary></details>
      </div>
      <footer class="rodape-modal"></footer>
    </form>
  </dialog>`);
  medir(dialogo!, 20, 740);
  medir(area!, 90, 600);
  medir(rodape!, 690, 70);
  limpar = instalarExpansoes();
  const lista = document.createElement("div");
  medir(lista, 230, 900);
  document.querySelector("details")!.append(lista);
  await Promise.resolve();
  quadro();
  expect(lista.style.getPropertyValue("--altura-expansao")).toBe("448px");
});
