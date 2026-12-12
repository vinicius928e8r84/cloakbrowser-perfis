import { ArchiveRestore, FolderInput, Trash2 } from "lucide-react";
import { useState } from "react";
import type { Profile } from "../lib/api";
import { general, readGroups, saveGroups } from "../lib/localGroups";
import { tema } from "../lib/temaClocap";
import { ModalDoPainel } from "./ModalDoPainel";

export type AcoesDePerfis = {
  onArchive: (id: string) => Promise<void>;
  onRestore: (id: string) => Promise<void>;
};

export function AcoesDaSelecao({ perfis, acoes, concluir, lixeira }: {
  perfis: Profile[];
  acoes: AcoesDePerfis;
  concluir: () => void;
  lixeira: boolean;
}) {
  const [acao, setAcao] = useState<"Mover" | "Arquivar" | "Restaurar" | null>(null);
  const [grupo, setGrupo] = useState(general);
  const [subdivisao, setSubdivisao] = useState("");
  const [ocupado, setOcupado] = useState(false);
  const [erro, setErro] = useState("");
  const local = readGroups();
  const bloqueado = perfis.some(p => p.trava || (acao === "Arquivar" && p.status === "running"));

  function fechar() {
    setAcao(null);
    setErro("");
  }
  async function executar() {
    if (ocupado || bloqueado || !acao) return;
    setOcupado(true);
    try {
      if (acao === "Mover") {
        const dados = readGroups();
        if (!dados.groups.includes(grupo) || (subdivisao && !dados.subdivisions[grupo]?.includes(subdivisao))) {
          setErro("Escolha novamente o grupo de destino.");
          return;
        }
        for (const { id } of perfis) {
          dados.membership[id] = grupo;
          dados.subdivisionMembership[id] = subdivisao || null;
        }
        saveGroups(dados);
      } else {
        const aplicar = acao === "Restaurar" ? acoes.onRestore : acoes.onArchive;
        for (const { id } of perfis) await aplicar(id);
      }
      fechar();
      concluir();
    } catch {
      setErro("Não foi possível concluir. Confira os perfis antes de tentar novamente.");
    } finally {
      setOcupado(false);
    }
  }
  return <>
    {lixeira ? <button className={tema.botaoSecundario} onClick={() => setAcao("Restaurar")}>
      <ArchiveRestore size={16} /> Restaurar
    </button> : <>
      <button className={tema.botaoSecundario} onClick={() => setAcao("Mover")}>
        <FolderInput size={16} /> Mover
      </button>
      <button className={tema.botaoIcone} aria-label="Mover para a lixeira" onClick={() => setAcao("Arquivar")}>
        <Trash2 size={16} className="text-red-400" />
      </button>
    </>}
    {acao && <ModalDoPainel title={acao + " perfis"} onClose={() => { if (!ocupado) fechar(); }}>
      <div className="grid gap-4 p-5 text-sm">
        <p>{perfis.map(p => p.name).join(", ")}</p>
        {acao === "Mover" && <>
          <label className={tema.rotulo}>Grupo
            <select className="input mt-1" value={grupo} onChange={e => { setGrupo(e.target.value); setSubdivisao(""); }}>
              {local.groups.map(item => <option key={item}>{item}</option>)}
            </select>
          </label>
          <label className={tema.rotulo}>Subdivisão
            <select className="input mt-1" value={subdivisao} onChange={e => setSubdivisao(e.target.value)}>
              <option value="">Sem subdivisão</option>
              {local.subdivisions[grupo]?.map(item => <option key={item}>{item}</option>)}
            </select>
          </label>
        </>}
        {acao === "Arquivar" && <p>Você poderá restaurar os perfis na lixeira.</p>}
        {bloqueado && <p role="alert">Feche os perfis em uso antes de continuar.</p>}
        {erro && <p role="alert" className="text-red-400">{erro}</p>}
        <div className="flex justify-end gap-2">
          <button disabled={ocupado} className={tema.botaoSecundario} onClick={fechar}>Cancelar</button>
          <button disabled={ocupado || bloqueado} className={tema.botaoPrimario} onClick={() => void executar()}>{acao}</button>
        </div>
      </div>
    </ModalDoPainel>}
  </>;
}
