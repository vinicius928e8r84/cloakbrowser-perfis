import { Check, ChevronRight } from "lucide-react";
import { useState, type ReactNode } from "react";
import { OpcaoSeletorLoja } from "./SeletorLoja";

export type Modelo = { id: string; nome: string; provedor: string };

const apis: Record<string, string> = {
  openai: "OpenAI", deepseek: "DeepSeek", claude: "Anthropic", venice: "Venice AI",
};

const familias: [RegExp, string][] = [
  [/^(openai|gpt|sora)/, "OpenAI"], [/^(anthropic|claude)/, "Anthropic"],
  [/^(google|gemini|gemma|veo|nano-banana|imagen)/, "Google"],
  [/^(qwen|wan|happywan|happyhorse|z-image)/, "Alibaba"], [/^seed/, "ByteDance"],
  [/^(llama|muse|meta)/, "Meta"], [/^(z-ai|zai|glm)/, "Z.ai"],
  [/^flux/, "Black Forest Labs"], [/^grok/, "xAI"], [/^kimi/, "Moonshot AI"],
  [/^deepseek/, "DeepSeek"], [/^mistral/, "Mistral AI"], [/^venice/, "Venice AI"],
  [/^minimax/, "MiniMax"], [/^kling/, "Kling AI"], [/^krea/, "Krea"],
  [/^luma/, "Luma AI"], [/^ltx/, "Lightricks"], [/^ideogram/, "Ideogram"],
  [/^recraft/, "Recraft"], [/^mai-/, "Microsoft"], [/^(hy4|hunyuan)/, "Tencent"],
  [/^aion/, "Aion Labs"], [/^amazon/, "Amazon"], [/^nvidia/, "NVIDIA"],
  [/^xiaomi/, "Xiaomi"], [/^inkling/, "Thinking Machines Lab"], [/^runway/, "Runway"],
  [/^pixverse/, "PixVerse"], [/^vidu/, "Vidu"], [/^topaz/, "Topaz Labs"],
  [/^longcat/, "Meituan"], [/^magi-/, "Sand AI"], [/^ovi-/, "Character.AI"],
  [/^abliteration/, "Abliteration"], [/^obliteratus/, "Obliteratus"], [/^olafangensan/, "Olafangensan"],
];

function origem(modelo: Modelo) {
  const id = modelo.id.toLowerCase().replace(/^venice:(e2ee-)?/, "");
  return familias.find(([padrao]) => padrao.test(id))?.[1] ?? "Outros";
}

function Grupo({ nome, ativo, interno, children }: {
  nome: string; ativo: boolean; interno?: boolean; children: ReactNode;
}) {
  const [aberto, abrir] = useState(false);
  return <>
    <button type="button" aria-expanded={aberto} onClick={() => abrir(!aberto)}>
      <ChevronRight size={15} className={`${interno ? "ml-4" : ""} ${aberto ? "rotate-90" : ""}`} aria-hidden="true" />
      <span className="font-medium">{nome}</span>
      {ativo && <span className="ml-auto text-[var(--ui-link)]" aria-hidden="true">●</span>}
    </button>
    {aberto && children}
  </>;
}

export function OpcoesDeModelo({ modelos, selecionado, permiteLimpar, escolher }: {
  modelos: Modelo[]; selecionado: string | null; permiteLimpar: boolean; escolher: (id: string) => void;
}) {
  const ativo = (m: Modelo) => m.id === selecionado;
  const opcao = (m: Modelo) => <button key={m.id} type="button" aria-pressed={ativo(m)} onClick={() => escolher(m.id)}>
    <span className={m.provedor === "venice" ? "pl-10" : "pl-6"}>{m.nome}</span>
    {ativo(m) && <Check aria-hidden="true" size={16} />}
  </button>;
  const porOrigem = new Map<string, Modelo[]>();
  for (const m of modelos) {
    if (m.provedor !== "venice") continue;
    const nome = origem(m);
    if (!porOrigem.has(nome)) porOrigem.set(nome, []);
    porOrigem.get(nome)!.push(m);
  }
  return <>
    {permiteLimpar && <OpcaoSeletorLoja nome="Escolher modelo" selecionada={!selecionado} escolher={() => escolher("")} />}
    {Object.entries(apis).map(([id, nome]) => {
      const lista = modelos.filter(m => m.provedor === id);
      return lista.length > 0 && <Grupo key={id} nome={nome} ativo={lista.some(ativo)}>
        {id !== "venice" ? lista.map(opcao) : Array.from(porOrigem).sort(([a], [b]) => a.localeCompare(b, "pt-BR"))
          .map(([rotulo, itens]) => <Grupo key={rotulo} interno nome={rotulo} ativo={itens.some(ativo)}>
            {itens.map(opcao)}
          </Grupo>)}
      </Grupo>;
    })}
  </>;
}
