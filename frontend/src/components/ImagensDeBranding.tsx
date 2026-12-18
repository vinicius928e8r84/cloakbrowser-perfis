import { Download } from "lucide-react";
import { BotaoDeCopia } from "./AcoesDoCampo";
import { useAvisoDeCopia } from "../hooks/useAvisoDeCopia";
import { useEffect, useRef, useState } from "react";
import {
  api, imagensDeBranding, urlImagemBranding,
  type IdentidadeVisual, type ImagemBranding, type ModoImagem,
  type ModosImagemBranding, type VersoesImagemBranding,
} from "../lib/api";

export type ImagemPendente = { rotulo: string } & (
  { modo: "manual"; arquivo: File } | { modo: "auto"; identidade: IdentidadeVisual }
);

interface Props {
  pronta?: boolean;
  profileId?: string;
  geradas?: Partial<Record<ImagemBranding, string>>;
  pendentes: Partial<Record<ImagemBranding, ImagemPendente>>;
  onPendente: (imagem: ImagemBranding, tarefa?: ImagemPendente) => void;
  modos?: ModosImagemBranding;
  identidade: IdentidadeVisual;
  logoAnterior?: string;
  onModo: (imagem: ImagemBranding, modo: ModoImagem) => void;
}

const limite = 12 * 1024 * 1024;
const aceitos = "image/png,image/jpeg,image/webp";

export function ImagensDeBranding({ pronta, geradas, profileId, modos, identidade, logoAnterior, onModo, pendentes, onPendente }: Props) {
  const [versoes, setVersoes] = useState<VersoesImagemBranding>({});
  const [ocupado, setOcupado] = useState<ImagemBranding | null>(null);
  const [copiada, marcar] = useAvisoDeCopia<ImagemBranding | null>(null);
  async function copiar(imagem: ImagemBranding, url: string) {
    setErro("");
    try {
      const png = (async () => {
        const resposta = await fetch(url);
        if (!resposta.ok) throw new Error();
        const bitmap = await createImageBitmap(await resposta.blob());
        const tela = document.createElement("canvas");
        tela.width = bitmap.width;
        tela.height = bitmap.height;
        tela.getContext("2d")!.drawImage(bitmap, 0, 0);
        bitmap.close();
        return new Promise<Blob>((ok, falha) => tela.toBlob(b => b ? ok(b) : falha(), "image/png"));
      })();
      await navigator.clipboard.write([new ClipboardItem({ "image/png": png })]);
      marcar(imagem, true);
    } catch { setErro("Não foi possível copiar a imagem."); }
  }
  const operacao = useRef(false);
  const [erro, setErro] = useState("");
  const [status, setStatus] = useState("");
  const podeGerar = Boolean(identidade.brand.trim() && identidade.niche.trim());

  useEffect(() => {
    if (!profileId) return;
    const controlador = new AbortController();
    api.listarImagensBranding(profileId, controlador.signal)
      .then((dados) => setVersoes((anteriores) => ({ ...dados, ...anteriores })))
      .catch(() => {
        if (!controlador.signal.aborted) setErro("Não consegui carregar as imagens salvas.");
      });
    return () => controlador.abort();
  }, [profileId]);

  async function atualizar(imagem: ImagemBranding, modo: ModoImagem, rotulo: string, arquivo?: File) {
    if (operacao.current) return;
    setErro("");
    setStatus("");
    if (arquivo && arquivo.size > limite) {
      setErro("Escolha uma imagem com até 12 MB.");
      return;
    }
    if (!profileId) {
      onPendente(imagem, arquivo ? { rotulo, modo: "manual", arquivo } : { rotulo, modo: "auto", identidade });
      return;
    }
    operacao.current = true;
    setOcupado(imagem);
    try {
      const { versao } = arquivo
        ? await api.enviarImagemBranding(profileId, imagem, arquivo)
        : await api.gerarImagemBranding(profileId, imagem, identidade);
      setVersoes((anteriores) => ({ ...anteriores, [imagem]: { ...anteriores[imagem], [modo]: versao } }));
      if (pronta && modo !== modos?.[imagem]) onModo(imagem, modo);
      setStatus(`${rotulo}: imagem salva.`);
    } catch (falha) {
      setErro(falha instanceof Error ? falha.message : "Não consegui preparar a imagem.");
    } finally {
      operacao.current = false;
      setOcupado(null);
    }
  }

  return (
    <fieldset className="rounded-lg border border-slate-700/70 p-3">
      <legend className="px-1 text-sm font-semibold">Imagens</legend>
      {!podeGerar && <p className="mb-3 text-sm text-gray-400">Defina o nome da marca e o nicho para gerar imagens.</p>}
      {erro && <p role="alert" className="mb-3 text-sm text-red-400">{erro}</p>}
      <p role="status" className="sr-only">{status}</p>
      <div className="imagens-editor-loja grid sm:grid-cols-2 xl:grid-cols-3">
        {imagensDeBranding.map(([imagem, rotulo]) => {
          const anterior = imagem === "logo" && /^https?:\/\//i.test(logoAnterior ?? "") ? logoAnterior : undefined;
          const modo = modos?.[imagem] ?? (anterior ? "manual" : "auto");
          const versao = versoes[imagem]?.[modo];
          const pendente = pendentes[imagem];
          const previa = versao && profileId ? `${urlImagemBranding(profileId, imagem, modo)}?v=${versao}` : geradas?.[imagem] ?? (modo === "manual" ? anterior : undefined);
          return (
            <div key={imagem} className="min-w-0 space-y-3 rounded-[15px] border border-border bg-white p-5">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="text-sm font-medium text-slate-200">{rotulo}</span>
                {pronta ? <BotaoDeCopia rotulo={`Copiar ${rotulo}`} disabled={!previa} copiado={copiada === imagem}
                  onClick={() => previa && void copiar(imagem, previa)} /> : <select className="input h-8 w-auto py-1 text-xs" aria-label={`Modo de ${rotulo}`}
                  disabled={ocupado !== null} value={modo}
                  onChange={(evento) => onModo(imagem, evento.target.value === "manual" ? "manual" : "auto")}>
                  <option value="auto">Automático</option>
                  <option value="manual">Manual</option>
                </select>}
              </div>
              {previa && <img className="max-h-44 w-full rounded-md bg-surface-2 object-contain" src={previa}
                referrerPolicy="no-referrer" alt={rotulo} />}
              {pendente && (
                <div className="flex flex-wrap items-center gap-2 text-xs text-slate-300">
                  <span>{pendente.modo === "manual" ? pendente.arquivo.name : "Gerar"} ao criar o perfil</span>
                  <button type="button" className="btn-secondary" onClick={() => onPendente(imagem)}>
                    Remover da fila
                  </button>
                </div>
              )}
              {(pronta || modo === "manual") && (
                <input type="file" aria-label={`Enviar imagem: ${rotulo}`} accept={aceitos} disabled={ocupado !== null}
                  className="block w-full text-xs text-slate-300 file:mr-2 file:rounded file:border-0 file:bg-slate-800 file:px-2 file:py-1.5 file:text-slate-200"
                  onChange={(evento) => {
                    const arquivo = evento.currentTarget.files?.[0];
                    evento.currentTarget.value = "";
                    if (arquivo) void atualizar(imagem, "manual", rotulo, arquivo);
                  }} />
              )}
              {previa && <a href={previa} download aria-label={`Baixar imagem: ${rotulo}`}
                className="btn-secondary mt-auto inline-flex items-center gap-2 self-end" referrerPolicy="no-referrer">
                <Download size={16} aria-hidden="true" />Baixar imagem
              </a>}
              {!pronta && modo === "auto" && (
                <button type="button" className="btn-secondary" aria-label={`Gerar ${rotulo}`}
                  disabled={!podeGerar || ocupado !== null} onClick={() => void atualizar(imagem, "auto", rotulo)}>
                  {ocupado === imagem ? "Gerando…" : previa ? "Gerar outra imagem" : "Gerar imagem"}
                </button>
              )}
            </div>
          );
        })}
      </div>
    </fieldset>
  );
}
