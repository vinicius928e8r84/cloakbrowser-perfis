import { ArrowLeft, Plus } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { api, categoriasContingencia, type CategoriaContingencia, type Profile, type ProfileCreateData } from "../lib/api";
import type { DraftAttachment } from "../lib/anexosDoPerfil";
import { lerLoteDePerfis, redeDoPerfil, type PerfilImportado } from "../lib/importarPerfis";
import { ProfileFilesDraft } from "./ProfileFiles";

type CriarPerfil = (dados: ProfileCreateData) => Promise<Profile | undefined>;
type Importacao = PerfilImportado & { id?: string; pastaUser?: string; userSalvo: boolean };

export function NovoPerfilAutomatico({ onCreate, onImport, onBack, nativePicker, erroDaCriacao }: {
  erroDaCriacao: string | null;
  onCreate: (dados: ProfileCreateData, concluir: (id: string) => Promise<boolean>) => Promise<boolean>;
  onImport: (executar: (criar: CriarPerfil) => Promise<{ concluidos: string[]; completo: boolean }>) => Promise<void>;
  onBack: () => void;
  nativePicker: boolean;
}) {
  const [categoria, setCategoria] = useState<CategoriaContingencia | "">("");
  const [anexos, setAnexos] = useState<DraftAttachment[]>([]);
  const [preparando, setPreparando] = useState(false);
  const [salvando, setSalvando] = useState(false);
  const [criado, setCriado] = useState(false);
  const [erro, setErro] = useState("");
  const [analise, setAnalise] = useState<{ anexos: DraftAttachment[]; perfis: PerfilImportado[]; avulsos: number; erro?: string }>();
  const importacao = useRef<Importacao[] | null>(null);
  const lendo = anexos.length > 0 && analise?.anexos !== anexos;
  const resultado = analise?.anexos === anexos ? analise : undefined;
  const perfis = resultado?.perfis ?? [];

  useEffect(() => {
    if (!anexos.length) return;
    let atual = true;
    void lerLoteDePerfis(anexos).then((lote) => {
      if (atual) setAnalise({ anexos, ...lote });
    }).catch((falha: unknown) => {
      const erro = falha instanceof Error ? falha.message : "Não foi possível ler os anexos.";
      if (atual) setAnalise({ anexos, perfis: [], avulsos: 0, erro });
    });
    return () => { atual = false; };
  }, [anexos]);

  async function importar(categoria: CategoriaContingencia) {
    const fila = importacao.current ?? perfis.map((perfil): Importacao => ({
      ...perfil, anexos: [...perfil.anexos], userSalvo: false,
    }));
    importacao.current = fila;
    await onImport(async (criarPerfil) => {
      const concluidos = [];
      const falhas = [];
      for (const item of fila) {
        let etapa = "configurar o SOCKS5 na Evomi";
        try {
          if (!item.id) {
            const rede = await redeDoPerfil(item.user);
            etapa = "criar o perfil";
            const perfil = await criarPerfil({ ...item.perfil, ...rede, name: "", contingencia_categoria: categoria });
            if (!perfil) throw new Error();
            item.id = perfil.id;
            setCriado(true);
          }
          if (!item.userSalvo) {
            etapa = "salvar os dados de User e Logins";
            await api.saveUserInfo(item.id, item.user);
            item.userSalvo = true;
          }
          etapa = "salvar os anexos";
          for (const anexo of [...item.anexos]) {
            if (anexo.destino === "user") {
              if (!item.pastaUser) {
                const pastas = await api.listProfileFiles(item.id, true);
                const destino = pastas.find((pasta) => pasta.kind === "folder" && pasta.name.toLowerCase() === "user");
                if (!destino) throw new Error("Pasta User indisponível.");
                item.pastaUser = destino.id;
              }
              await api.uploadProfileFile(item.id, anexo.file, anexo.kind, { folderId: item.pastaUser, path: "" });
            } else {
              await api.uploadProfileFile(item.id, anexo.file, anexo.kind);
            }
            item.anexos.shift();
          }
          concluidos.push(item.id);
        } catch {
          falhas.push(`${item.origem} — não foi possível ${etapa}.`);
        }
      }
      setErro(falhas.join("\n"));
      if (!concluidos.length && !fila.some((item) => item.id)) importacao.current = null;
      return { concluidos, completo: falhas.length === 0 };
    });
  }

  async function criar() {
    if (!categoria || preparando || salvando || lendo || resultado?.erro) return;
    setSalvando(true);
    setErro("");
    try {
      if (perfis.length || importacao.current) {
        await importar(categoria);
        return;
      }
      await onCreate({ name: "", contingencia_categoria: categoria }, async (id) => {
        setCriado(true);
        const pendentes = [];
        for (const anexo of anexos) {
          try {
            await api.uploadProfileFile(id, anexo.file, anexo.kind);
            setAnexos((anteriores) => anteriores.filter((item) => item !== anexo));
          } catch {
            pendentes.push(anexo.file.name);
          }
        }
        if (pendentes.length) setErro(`Perfil criado. Ainda falta anexar ${pendentes.join(", ")}.`);
        return pendentes.length === 0;
      });
    } finally {
      setSalvando(false);
    }
  }

  return (
    <form onSubmit={(event) => { event.preventDefault(); void criar(); }}>
      <div className="corpo-modal campos-modal">
        {erroDaCriacao && <p role="alert" className="text-sm text-red-300">{erroDaCriacao}</p>}
        <label className="block">
          <span className="label">Tipo de contingência</span>
          <select className="input" required disabled={salvando || criado} value={categoria} onChange={(event) => {
            setCategoria(categoriasContingencia.find(([id]) => id === event.target.value)?.[0] ?? "");
          }}>
            <option value="">Selecionar contingência</option>
            {categoriasContingencia.map(([id, nome]) => <option key={id} value={id}>{nome}</option>)}
          </select>
        </label>
        <ProfileFilesDraft profileName="Arquivos e pastas" attachments={anexos} onChange={setAnexos}
          preparing={preparando} onPreparing={setPreparando} disabled={salvando || (criado && perfis.length > 0)} nativePicker={nativePicker} />
        {!anexos.length && <p className="text-sm text-gray-400">Cada user.txt encontrado cria um perfil.</p>}
        {lendo && <p role="status" className="text-sm text-gray-400">Procurando user.txt…</p>}
        {resultado?.erro && <p role="alert" className="text-sm text-red-300">{resultado.erro}</p>}
        {perfis.length > 0 && (
          <ul aria-label="Perfis para importar" className="list-disc space-y-1 pl-5 text-sm text-gray-300">
            {perfis.map(({ user, origem }, i) => (
              <li key={i}>
                {[user.first_name, user.last_name].filter(Boolean).join(" ") || origem}
                {[user.city, user.address_region, user.address_country].some(Boolean)
                  && ` · ${[user.city, user.address_region, user.address_country].filter(Boolean).join(", ")}`}
              </li>
            ))}
          </ul>
        )}
        {Boolean(resultado?.avulsos) && (
          <p className="text-sm text-amber-300">Há anexos sem perfil associado. Coloque-os na pasta do user.txt correspondente para importá-los.</p>
        )}
        {erro && <p role="alert" className="whitespace-pre-line text-sm text-red-300">{erro}</p>}
      </div>
      <footer className="rodape-modal">
        <button type="button" className="btn-secondary inline-flex items-center gap-2" disabled={salvando || criado}
          onClick={onBack}><ArrowLeft size={16} aria-hidden="true" /> Voltar</button>
        <button type="submit" className="btn-primary inline-flex items-center gap-2"
          disabled={!categoria || preparando || salvando || lendo || Boolean(resultado?.erro)}>
          <Plus size={16} aria-hidden="true" />
          {salvando ? "Salvando…" : criado ? "Tentar novamente" : perfis.length > 1 ? `Criar ${perfis.length} perfis` : "Criar perfil"}
        </button>
      </footer>
    </form>
  );
}
