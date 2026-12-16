import { CampoBusca } from "./CampoBusca";
import { useState } from "react";
import { ChevronRight, Download, Files, FileText, Folder, Image, Upload } from "lucide-react";
import { api, type Profile, type ProfileFile } from "../lib/api";
import type { DraftAttachment } from "../lib/anexosDoPerfil";
import { formatSize } from "../lib/profileFileSize";
import { tema } from "../lib/temaClocap";
import { useItensPorPerfil } from "../hooks/useItensPorPerfil";
import { ModalDoPainel } from "./ModalDoPainel";
import { ProfileFilesDraft } from "./ProfileFiles";
import { GrupoSemPerfis } from "./GrupoSemPerfis";

type Documento = { perfil: Profile; arquivo: ProfileFile };

async function arquivos(id: string) {
  const lista = await api.listProfileFiles(id);
  return lista.filter(item => !item.default_folder);
}

function titulo(item: ProfileFile) {
  return item.kind === "folder" ? item.name.replace(/\.zip$/i, "") : item.name;
}

function IconeArquivo({ item }: { item: ProfileFile }) {
  const pasta = item.kind === "folder";
  const imagem = item.content_type?.startsWith("image/");
  const Icon = pasta ? Folder : imagem ? Image : FileText;
  return <span className="icone-tile" data-cor={pasta ? 0 : imagem ? 1 : 4}><Icon size={19} /></span>;
}

function tamanho(item: ProfileFile) {
  if (item.state === "ready") return formatSize(item.size).replace(".", ",");
  return item.state === "pending" ? "Em andamento" : "Indisponível";
}

function data(item: ProfileFile, completa = false) {
  const dia = new Date(item.created_at);
  if (Number.isNaN(dia.getTime())) return "Sem data";
  return dia.toLocaleString("pt-BR", { dateStyle: completa ? "long" : "short", timeStyle: "short" });
}

function AdicionarArquivo({ perfis, pasta, nativo, fechar, recarregar }: {
  perfis: Profile[]; pasta: string; nativo: boolean; fechar: () => void; recarregar: () => void;
}) {
  const [id, setId] = useState(pasta || (perfis.length === 1 ? perfis[0]?.id ?? "" : ""));
  const perfil = perfis.find(p => p.id === id);
  const [anexos, setAnexos] = useState<DraftAttachment[]>([]);
  const [preparando, setPreparando] = useState(false);
  const [enviando, setEnviando] = useState(false);
  const [erro, setErro] = useState("");
  const ocupado = preparando || enviando;
  async function salvar() {
    if (!perfil || perfil.trava || ocupado || !anexos.length) return;
    setErro("");
    setEnviando(true);
    const falhas: DraftAttachment[] = [];
    for (const anexo of anexos) {
      try { await api.uploadProfileFile(perfil.id, anexo.file, anexo.kind); }
      catch { falhas.push(anexo); }
    }
    setEnviando(false);
    recarregar();
    if (!falhas.length) return fechar();
    setAnexos(falhas);
    setErro("Não foi possível anexar os itens que ficaram na lista. Tente novamente.");
  }

  return <ModalDoPainel title="Adicionar arquivo" onClose={() => { if (!ocupado) fechar(); }}>
    <div className="corpo-modal campos-modal">
      <label><span className="label">Perfil</span>
        <select className="input" value={id} disabled={ocupado || (!!anexos.length && !!perfil)} onChange={e => setId(e.target.value)}>
          <option value="">Selecione um perfil</option>
          {perfis.map(p => <option key={p.id} value={p.id}>{p.name}</option>)}
        </select>
      </label>
      {perfil?.trava ? <p className="info-painel">Este perfil está em uso em outro Mac.</p> :
        <ProfileFilesDraft profileName={perfil?.name ?? "Arquivos e pastas"} attachments={anexos} onChange={setAnexos}
          preparing={preparando} onPreparing={setPreparando} disabled={enviando} nativePicker={nativo} />}
      {erro && <p role="alert" className="text-sm text-red-700">{erro}</p>}
    </div>
    <footer className="rodape-modal">
      <button type="button" className={tema.botaoSecundario} onClick={fechar} disabled={ocupado}>Cancelar</button>
      <button type="button" className={tema.botaoPrimario} disabled={ocupado || !perfil || !!perfil.trava || !anexos.length} onClick={salvar}>
        {enviando ? "Enviando…" : "Enviar arquivos"}
      </button>
    </footer>
  </ModalDoPainel>;
}

export function PaginaDeDocumentos({ perfis, nativo, onEdit, onNew }: {
  perfis: Profile[]; nativo: boolean; onEdit: (id: string) => void; onNew: () => void;
}) {
  const [pasta, setPasta] = useState("");
  const [busca, setBusca] = useState("");
  const [adicionando, setAdicionando] = useState(false);
  const [detalhes, setDetalhes] = useState<Documento>();
  const { itens, falhas, carregando, recarregar } = useItensPorPerfil(perfis, arquivos);
  const ativa = perfis.find(p => p.id === pasta);
  const termo = busca.trim().toLocaleLowerCase("pt-BR");
  const documentos = (ativa ? [ativa] : perfis).flatMap(perfil =>
    (itens.get(perfil.id) ?? []).map(arquivo => ({ perfil, arquivo })))
    .filter(d => (d.arquivo.name + " " + d.perfil.name).toLocaleLowerCase("pt-BR").includes(termo))
    .sort((a,b) => Date.parse(b.arquivo.created_at) - Date.parse(a.arquivo.created_at));
  const [limite, setLimite] = useState(30);

  return <div className="pagina-painel ui-documentos">
    <header className="titulo-painel">
      <h1>Documentos</h1>
      <button className={tema.botaoPrimario} disabled={!perfis.length} onClick={() => setAdicionando(true)}><Upload size={17} />Adicionar arquivo</button>
    </header>
    {!perfis.length ? <GrupoSemPerfis titulo="Nenhum perfil neste grupo" icone={Files} descricao="Crie um perfil para anexar arquivos."
      acao={{ rotulo: "Novo perfil", onClick: onNew }} /> : <>
      <div className="grade-comercio pastas-documentos">
        {perfis.map((p, i) => {
          const n = itens.get(p.id)?.length;
          return <button key={p.id} className="linha-painel" aria-pressed={p.id === ativa?.id}
            onClick={() => { setPasta(p.id === pasta ? "" : p.id); setLimite(30); setBusca(""); }}>
            <span className="icone-tile" data-cor={[0,1,3,2,4][i % 5]}><Folder size={19} /></span>
            <span>{p.name}<small>{n === undefined ? carregando ? "Carregando…" : "Indisponível" : n === 1 ? "1 arquivo" : n + " arquivos"}</small></span>
            <ChevronRight size={16} />
          </button>;
        })}
      </div>
      <section className="documentos">
        <div className="barra-painel">
          <h2>{ativa?.name ?? "Arquivos recentes"}</h2>
          {ativa && <button className={tema.botaoSecundario} onClick={() => { setPasta(""); setLimite(30); }}>Todos os arquivos</button>}
          <CampoBusca rotulo="Buscar arquivos" valor={busca} alterar={texto => { setBusca(texto); setLimite(30); }} />
        </div>
        {!!falhas.length && <p role="alert" className="my-3 text-sm text-red-700">Algumas pastas não carregaram. <button onClick={recarregar} className="underline">Tentar novamente</button></p>}
        {carregando && <p role="status" className="texto-vazio">Carregando arquivos…</p>}
        {!carregando && !documentos.length && !falhas.length && <p className="texto-vazio">{termo ? "Nenhum arquivo encontrado." : "Nenhum arquivo anexado."}</p>}
        {!!documentos.length && <div className="ui-lista lista-documentos">
          <div className="colunas-documentos" aria-hidden="true">
            <span>Arquivo</span><span>Perfil</span><span>Adicionado em</span><span>Tamanho</span>
          </div>
          <ul>
            {documentos.slice(0, limite).map(doc => <li key={doc.perfil.id + ":" + doc.arquivo.id}>
              <button type="button" className="linha-documento" aria-haspopup="dialog"
                aria-label={"Detalhes de " + titulo(doc.arquivo) + " em " + doc.perfil.name} onClick={() => setDetalhes(doc)}>
                <span className="nome-documento-lista"><IconeArquivo item={doc.arquivo} /><span>{titulo(doc.arquivo)}</span></span>
                <span className="perfil-documento">{doc.perfil.name}</span>
                <time dateTime={doc.arquivo.created_at}>{data(doc.arquivo)}</time>
                <span className="tamanho-documento">{tamanho(doc.arquivo)}</span>
                <ChevronRight size={16} aria-hidden="true" />
              </button>
            </li>)}
          </ul>
        </div>}
        {documentos.length > limite && <button className={tema.botaoSecundario + " mx-auto my-3"} onClick={() => setLimite(limite + 30)}>Mostrar mais</button>}
      </section>
    </>}
    {adicionando && <AdicionarArquivo perfis={perfis} nativo={nativo} pasta={ativa?.id ?? ""} fechar={() => setAdicionando(false)} recarregar={recarregar} />}
    {detalhes && <ModalDoPainel title="Detalhes do arquivo" onClose={() => setDetalhes(undefined)}>
      <div className="corpo-modal">
        <div className="linha-painel"><IconeArquivo item={detalhes.arquivo} /><span className="flex-1">{titulo(detalhes.arquivo)}<small>{detalhes.arquivo.kind === "folder" ? "Pasta" : "Documento local"}</small></span><span className="etiqueta-painel" data-cor="5">{tamanho(detalhes.arquivo)}</span></div>
        <div className="linha-painel justify-between">Perfil<span>{detalhes.perfil.name}</span></div>
        <div className="linha-painel justify-between">Adicionado em<span>{data(detalhes.arquivo,true)}</span></div>
      </div>
      <footer className="rodape-modal ui-acoes-documento">
        <button type="button" className={detalhes.arquivo.state === "ready" ? tema.botaoSecundario : tema.botaoPrimario} onClick={() => onEdit(detalhes.perfil.id)}><Files size={16} />Ver perfil</button>
        {detalhes.arquivo.state === "ready" && <a className={tema.botaoPrimario} download href={api.profileFileUrl(detalhes.perfil.id, detalhes.arquivo.id)}><Download size={16} />Baixar</a>}
      </footer>
    </ModalDoPainel>}
  </div>;
}
