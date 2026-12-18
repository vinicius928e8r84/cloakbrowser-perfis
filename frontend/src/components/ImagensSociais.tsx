import { useEffect, useId, useRef, useState, type ReactNode } from "react";
import { ChevronDown, Download, Images } from "lucide-react";
import { request, urlGeracaoLoja } from "../lib/api";
import type { ImagemSocial, Post } from "../lib/useLojaGerada";
import { useConfirmacao } from "./useConfirmacao";

export function ImagensSociais({ perfilId, versao, plano, imagens, children }: {
  perfilId?: string; versao?: string; plano: Post[]; imagens?: ImagemSocial[]; children: ReactNode;
}) {
  const id = useId();
  const [aberto, abrir] = useState(false);
  const [arquivos, guardar] = useState(imagens ?? []);
  const [progresso, atualizar] = useState(0);
  const [erro, falhar] = useState("");
  const controle = useRef<AbortController | null>(null);
  const { confirmar, dialogo } = useConfirmacao();
  useEffect(() => () => controle.current?.abort(), []);

  async function gerar() {
    if (!perfilId || !versao || controle.current) return;
    falhar("");
    const vazio = plano.findIndex(p => !p.imagem?.trim());
    if (vazio >= 0) {
      abrir(true);
      falhar(`Preencha a descrição da imagem ${vazio + 1}.`);
      return;
    }
    if (!await confirmar("Gerar imagens do plano?", `Serão processadas ${plano.length} publicações. Cada imagem nova usa créditos do provedor configurado. Imagens já geradas com a mesma descrição serão reutilizadas.`, "Gerar imagens")) return;
    abrir(true);
    const tarefa = new AbortController();
    controle.current = tarefa;
    try {
      for (const [i, post] of plano.entries()) {
        atualizar(i + 1);
        const arquivo = await request<ImagemSocial>(urlGeracaoLoja(perfilId, "/redes/imagem"), {
          method: "POST", signal: tarefa.signal,
          body: JSON.stringify({ versao, numero: i + 1, imagem: post.imagem }),
        });
        guardar(anteriores => [...anteriores.filter(a => a.id !== arquivo.id), arquivo]);
      }
    } catch (e) {
      if (!tarefa.signal.aborted) falhar(e instanceof Error ? e.message : "Não foi possível gerar as imagens.");
    } finally {
      controle.current = null;
      atualizar(0);
    }
  }

  return <section className="bloco-painel space-y-3">
    <div className="flex flex-wrap items-center justify-between gap-3">
      <button type="button" aria-expanded={aberto} aria-controls={id} onClick={() => abrir(!aberto)}
        className="inline-flex items-center gap-2 font-semibold">
        <ChevronDown aria-hidden size={18} className={aberto ? "" : "-rotate-90"} />Plano de redes sociais
      </button>
      <button type="button" className="btn-secondary inline-flex items-center gap-2" onClick={gerar} disabled={!perfilId || !versao || !!progresso}>
        <Images size={16} aria-hidden />{progresso ? `Gerando ${progresso} de ${plano.length}…` : "Gerar imagens"}
      </button>
    </div>
    {dialogo}
    {erro && <p role="alert" className="text-red-400">{erro}</p>}
    <div id={id} hidden={!aberto}>
      {perfilId && !!arquivos.length && <div className="mb-4 grid gap-3 sm:grid-cols-3">
        {arquivos.map(a => {
          const url = urlGeracaoLoja(perfilId, `/arquivos/${a.id}`);
          const numero = Number(a.nome.match(/^publicacao-(\d+)/)?.[1]);
          return <a key={a.id} href={url} download={a.nome} className="space-y-2 text-sm">
            <img src={url} loading="lazy" alt={`Publicação ${numero}`} className="aspect-square w-full rounded-lg object-contain" />
            <span className="inline-flex items-center gap-2"><Download size={16} />Baixar imagem {numero}</span>
          </a>;
        })}
      </div>}
      <fieldset disabled={!!progresso} className="min-w-0 space-y-3">{children}</fieldset>
    </div>
  </section>;
}
