import { Menu, Square, SquareCheck } from "lucide-react";
import { useId, useLayoutEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { abrirAbaixo } from "../lib/abrirAbaixo";

const titulos = { perfil: "Perfil", conexao: "Conexão", tag: "Tag", descricao: "Descrição", processo: "Processo", fixar: "Fixar" };
type Campo = keyof typeof titulos;
export const campos = Object.keys(titulos) as Campo[];
const medidas = { perfil: "minmax(160px,1.55fr)", conexao: "minmax(150px,1.2fr)", tag: "minmax(110px,1fr)",
  descricao: "minmax(120px,1.35fr)", processo: "minmax(110px,1fr)", fixar: "32px" };
const chave = "clocap:perfis:colunas";
type Preferencias = { ordem: Campo[]; ocultos: Campo[] };

function ler(): Preferencias {
  try {
    const dados = JSON.parse(localStorage.getItem(chave) ?? "null");
    const ocultos = dados?.ocultos ?? JSON.parse(localStorage.getItem("clocap:perfis:ocultos") ?? "[]");
    const ordem = campos.filter(c => Array.isArray(dados?.ordem) && dados.ordem.includes(c));
    ordem.sort((a, b) => dados.ordem.indexOf(a) - dados.ordem.indexOf(b));
    return { ordem: [...ordem, ...campos.filter(c => !ordem.includes(c))],
      ocultos: campos.filter(c => Array.isArray(ocultos) && ocultos.includes(c)) };
  } catch {
    return { ordem: campos, ocultos: [] };
  }
}

function MenuColunas({ ordem, ocultos, alternar, mover }: Preferencias & {
  alternar: (campo: Campo) => void; mover: (campo: Campo, destino: Campo) => void;
}) {
  const [aberto, abrir] = useState(false);
  const [arrastando, arrastar] = useState<Campo>();
  const botao = useRef<HTMLButtonElement>(null);
  const lista = useRef<HTMLDivElement>(null);
  const id = useId();
  useLayoutEffect(() => {
    const painel = lista.current;
    const gatilho = botao.current;
    if (!aberto || !painel || !gatilho) return;
    const soltar = abrirAbaixo(gatilho, painel, { fim: true, fechar: () => abrir(false) });
    function fora(e: Event) {
      if (e.target instanceof Node && !painel?.contains(e.target) && !gatilho?.contains(e.target)) abrir(false);
    }
    painel.querySelector<HTMLButtonElement>("[role=checkbox]")?.focus({ preventScroll: true });
    document.addEventListener("pointerdown", fora, true);
    document.addEventListener("focusin", fora);
    return () => {
      document.removeEventListener("pointerdown", fora, true);
      document.removeEventListener("focusin", fora);
      soltar();
    };
  }, [aberto]);
  return <>
    <button type="button" ref={botao} className="ui-icone menu-colunas" aria-label="Personalizar colunas"
      aria-expanded={aberto} aria-controls={aberto ? id : undefined} onClick={() => abrir(!aberto)}><Menu size={18} /></button>
    {aberto && createPortal(<div ref={lista} className="ui-menu" role="group" id={id} aria-label="Personalizar colunas"
      onLostPointerCapture={() => arrastar(undefined)}
      onPointerMove={e => {
        if (!arrastando || !e.currentTarget.hasPointerCapture(e.pointerId)) return;
        const painel = e.currentTarget;
        const alvo = ordem.find((_, n) => e.clientY < painel.children[n]!.getBoundingClientRect().bottom) ?? ordem.at(-1);
        if (alvo && alvo !== arrastando) mover(arrastando, alvo);
      }}
      onKeyDown={e => { if (e.key === "Escape") { e.stopPropagation(); abrir(false); botao.current?.focus(); } }}>
      {ordem.map((c, i) => {
        const marcado = !ocultos.includes(c);
        const Caixa = marcado ? SquareCheck : Square;
        return <div className="opcao-coluna" key={c} data-movendo={arrastando === c || undefined}>
          <button type="button" aria-label={`Mover ${titulos[c]}`} title="Arraste ou use as setas ↑ e ↓"
            onKeyDown={e => {
              if (!["ArrowUp", "ArrowDown"].includes(e.key)) return;
              e.preventDefault();
              const destino = ordem[i + (e.key === "ArrowUp" ? -1 : 1)];
              if (destino) mover(c, destino);
            }}
            onPointerDown={e => {
              if (e.button !== 0) return;
              lista.current?.setPointerCapture(e.pointerId);
              arrastar(c);
            }}><Menu size={15} /></button>
          <button type="button" role="checkbox" aria-checked={marcado} onClick={() => alternar(c)}>
            <Caixa size={16} />{titulos[c]}
          </button>
        </div>;
      })}
    </div>, document.body)}
  </>;
}

export function useColunasDosPerfis(lixeira: boolean, avisar: (texto: string) => void) {
  const [estado, definir] = useState(ler);
  const { ordem, ocultos } = estado;
  function salvar(novo: Preferencias) {
    definir(novo);
    try { localStorage.setItem(chave, JSON.stringify(novo)); }
    catch { avisar("Não foi possível guardar a visualização dos perfis neste dispositivo."); }
  }
  const opcoes = ordem.filter(c => !lixeira || ["perfil", "conexao", "tag"].includes(c));
  const colunas = opcoes.filter(c => !ocultos.includes(c));
  if (lixeira) colunas.push("descricao");
  const larguras = ["16px", ...lixeira ? [] : ["34px"], ...colunas.map(c => medidas[c]), lixeira ? "var(--largura-acoes,68px)" : "32px"];
  const menu = <MenuColunas ordem={opcoes} ocultos={ocultos}
    alternar={c => salvar({ ordem, ocultos: ocultos.includes(c) ? ocultos.filter(v => v !== c) : [...ocultos, c] })}
    mover={(campo, destino) => {
      const nova = ordem.filter(c => c !== campo);
      nova.splice(ordem.indexOf(destino), 0, campo);
      salvar({ ordem: nova, ocultos });
    }} />;
  return { colunas, menu, larguras };
}
