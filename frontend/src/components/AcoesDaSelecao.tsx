import { MenuDeAcoes } from "./MenuDeAcoes";
import { LojasEmLote, type OperacaoLoja } from "./LojasEmLote";
import { ArchiveRestore, Flame, FolderInput, Store, Tag, Trash2, Upload } from "lucide-react";
import { useState } from "react";
import type { Profile } from "../lib/api";
import { readGroups, saveGroups } from "../lib/localGroups";
import { tema } from "../lib/temaClocap";
import { ModalDoPainel } from "./ModalDoPainel";

export type AcoesDePerfis = {
  apagando: boolean;
  apagarSelecao: () => Promise<void>;
  onArchive: (id: string) => Promise<void>;
  onRestore: (id: string) => Promise<void>;
};

export function AcoesDaSelecao({ perfis, acoes, concluir, lixeira, podeMover = true, aquecer, aplicarTags }: {
  aquecer?: () => void;
  aplicarTags: () => void;
  perfis: Profile[];
  acoes: AcoesDePerfis;
  concluir: () => void;
  lixeira: boolean;
  podeMover?: boolean;
}) {
  const [lojas, setLojas] = useState<OperacaoLoja | null>(null);
  const [acao, setAcao] = useState<"Mover" | "Arquivar" | "Restaurar" | null>(null);
  const [grupo, setGrupo] = useState(() => readGroups().groups[0] ?? "");
  const [subdivisao, setSubdivisao] = useState("");
  const [pessoais, setPessoais] = useState(false);
  const [ocupado, setOcupado] = useState(false);
  const [erro, setErro] = useState("");
  const local = readGroups();
  const bloqueado = perfis.some(p => p.trava || (acao === "Arquivar" && p.status === "running"));

  function fechar() {
    setAcao(null);
    setPessoais(false);
    setErro("");
  }
  async function executar() {
    if (ocupado || bloqueado || !acao) return;
    setOcupado(true);
    try {
      if (acao === "Mover") {
        const dados = readGroups();
        if (!pessoais && (!dados.groups.includes(grupo) || !dados.subdivisions[grupo]?.includes(subdivisao))) {
          setErro("Escolha novamente o grupo de destino.");
          return;
        }
        for (const { id } of perfis) {
          dados.membership[id] = pessoais ? "" : grupo;
          dados.subdivisionMembership[id] = pessoais ? null : subdivisao;
        }
        await saveGroups(dados);
      } else {
        const aplicar = acao === "Restaurar" ? acoes.onRestore : acoes.onArchive;
        for (const { id } of perfis) await aplicar(id);
      }
      fechar();
      concluir();
    } catch (falha) {
      setErro(falha instanceof Error ? falha.message : "Não foi possível concluir. Confira os perfis antes de tentar novamente.");
    } finally {
      setOcupado(false);
    }
  }
  return <>
    {lixeira ? <>
      <button disabled={acoes.apagando} className={tema.botaoSecundario} onClick={() => setAcao("Restaurar")}>
      <ArchiveRestore size={16} /> Restaurar
    </button>
      <button className={tema.botaoSecundario} disabled={acoes.apagando} onClick={() => void acoes.apagarSelecao()}>
        <Trash2 size={16} className="text-red-600" /> {acoes.apagando ? "Apagando…" : "Apagar permanentemente"}
      </button>
    </> : <MenuDeAcoes rotulo="Ações dos perfis selecionados" itens={[
      ...(aquecer ? [{ title: "Aquecer", icon: Flame, action: aquecer }] : []),
      { title: "Gerar loja", icon: Store, action: () => setLojas("Gerar loja") },
      { title: "Publicar loja", icon: Upload, action: () => setLojas("Publicar loja") },
      ...(podeMover ? [{ title: "Mover", icon: FolderInput, action: () => setAcao("Mover") }] : []),
      { title: "Aplicar tags", icon: Tag, action: aplicarTags },
      { title: "Excluir", icon: Trash2, perigo: true, separador: true, action: () => setAcao("Arquivar") },
    ]} />}
    {lojas && !lixeira && <LojasEmLote perfis={perfis} operacao={lojas} fechar={() => setLojas(null)} />}
    {acao && <ModalDoPainel title={acao + " perfis"} tamanho={acao === "Mover" ? "padrao" : "compacto"} onClose={() => { if (!ocupado) fechar(); }}>
      <div className="corpo-modal campos-modal">
        <p>{perfis.map(p => p.name).join(", ")}</p>
        {acao === "Mover" && <>
          <label className="flex items-center gap-2 text-sm">
            <input type="checkbox" checked={pessoais} disabled={ocupado}
              onChange={e => { setPessoais(e.target.checked); setErro(""); }} />
            Mover para meus perfis pessoais
          </label>
          {!pessoais && <>
          <label className={tema.rotulo}>Grupo
            <select className="input mt-1" value={grupo} onChange={e => { setGrupo(e.target.value); setSubdivisao(""); }}>
              {local.groups.map(item => <option key={item}>{item}</option>)}
            </select>
          </label>
          <label className={tema.rotulo}>Pasta
            <select className="input mt-1" value={subdivisao} onChange={e => setSubdivisao(e.target.value)}>
              <option value="">Selecione uma pasta</option>
              {local.subdivisions[grupo]?.map(item => <option key={item}>{item}</option>)}
            </select>
          </label>
          </>}
        </>}
        {acao === "Arquivar" && <p>Você poderá restaurar os perfis na lixeira.</p>}
        {bloqueado && <p role="alert">Feche os perfis em uso antes de continuar.</p>}
        {erro && <p role="alert" className="text-red-400">{erro}</p>}
      </div>
      <footer className="rodape-modal">
        <button type="button" disabled={ocupado} className={tema.botaoSecundario} onClick={fechar}>Cancelar</button>
        <button type="button" disabled={ocupado || bloqueado || (acao === "Mover" && !pessoais && !subdivisao)}
          className={tema.botaoPrimario} onClick={() => void executar()}>{acao}</button>
      </footer>
    </ModalDoPainel>}
  </>;
}
