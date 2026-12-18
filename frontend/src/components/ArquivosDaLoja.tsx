import { Download, Folder } from "lucide-react";
import { useEffect, useState } from "react";
import { api, urlGeracaoLoja } from "../lib/api";

type Arquivo = { id: string; pastas: string[]; nome: string };

function Pastas({ arquivos, url, nivel = 0 }: { arquivos: Arquivo[]; url: string; nivel?: number }) {
  const pastas = new Map<string, Arquivo[]>();
  for (const arquivo of arquivos) {
    const nome = arquivo.pastas[nivel];
    if (!nome) continue;
    if (!pastas.has(nome)) pastas.set(nome, []);
    pastas.get(nome)!.push(arquivo);
  }
  return <ul className="arvore-anexos">
    {[...pastas].map(([nome, itens]) => <li key={nome}>
      <details className="ui-expansivel">
        <summary><span className="inline-flex items-center gap-2"><Folder size={16} />{nome} ({itens.length})</span></summary>
        <div className="pl-3"><Pastas arquivos={itens} url={url} nivel={nivel + 1} /></div>
      </details>
    </li>)}
    {arquivos.filter(a => a.pastas.length === nivel).map(a => <li key={a.id}>
      <a href={`${url}/${a.id}`} download={a.nome} className="ui-linha flex items-center justify-between gap-2 px-3">
        <span className="break-all">{a.nome}</span><Download size={16} className="shrink-0" />
      </a>
    </li>)}
  </ul>;
}

export function ArquivosDaLoja({ perfil, vazio, gerando }: { perfil: string; vazio: boolean; gerando?: boolean }) {
  const url = urlGeracaoLoja(perfil, "/arquivos");
  const [arquivos, definir] = useState<Arquivo[]>();
  const [erro, falhou] = useState(false);
  useEffect(() => {
    const controlador = new AbortController();
    api.arquivosDaLoja(perfil, controlador.signal).then(itens => {
      if (!controlador.signal.aborted) { definir(itens); falhou(false); }
    }).catch(() => { if (!controlador.signal.aborted) falhou(true); });
    return () => controlador.abort();
  }, [perfil, gerando]);
  if (erro) return <p className="aviso-anexo">Não foi possível consultar os arquivos da loja.</p>;
  if (!arquivos?.length) return vazio && arquivos ? <p className="aviso-anexo">Nenhum arquivo salvo neste perfil.</p> : null;
  return <section aria-label="Arquivos da loja"><Pastas arquivos={arquivos} url={url} /></section>;
}
