import { useState, type FormEvent } from "react";
import type { Profile } from "../lib/api";
import { tema } from "../lib/temaClocap";
import { ModalDoPainel } from "./ModalDoPainel";

export function DuplicateProfileDialog({ duplicateProfile, onDuplicate, onCopied, onClose, onRename }: {
  duplicateProfile: Profile;
  onDuplicate: (id: string, includeBrowserState: boolean) => Promise<Profile | undefined>;
  onCopied: (copy: Profile) => void;
  onRename: (id: string, dados: { name: string }) => Promise<Profile | undefined>;
  onClose: () => void;
}) {
  const [nome, setNome] = useState(duplicateProfile.name + " · Cópia");
  const [sessao, setSessao] = useState(false);
  const [salvando, setSalvando] = useState(false);
  const [copia, setCopia] = useState<Profile>();
  const [erro, setErro] = useState("");
  const fechado = duplicateProfile.status === "stopped";

  async function duplicar(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const name = nome.trim();
    if (!name || salvando || duplicateProfile.trava) return;
    setSalvando(true);
    setErro("");
    let atual = copia;
    try {
      if (!atual) {
        atual = await onDuplicate(duplicateProfile.id, sessao && fechado);
        if (!atual) { setErro("Não foi possível duplicar o perfil."); return; }
        setCopia(atual);
        onCopied(atual);
      }
      if (atual.name !== name && !await onRename(atual.id, { name })) {
        setErro("A cópia foi criada como “" + atual.name + "”. Escolha outro nome ou mantenha o atual.");
        return;
      }
      onClose();
    } catch {
      setErro(atual ? "Cópia criada. Não foi possível mudar o nome." : "Não foi possível duplicar o perfil.");
    } finally { setSalvando(false); }
  }

  return <ModalDoPainel title="Duplicar perfil" onClose={() => { if (!salvando) onClose(); }}>
    <form onSubmit={duplicar}>
      <div className="corpo-modal campos-modal">
        <label><span className="label">Nome da cópia</span>
          <input className="input" required value={nome} disabled={salvando} onChange={event => setNome(event.target.value)} />
        </label>
        <label className="linha-painel">
          <span className="flex-1">Incluir dados da sessão<small>{fechado ? "Cookies e histórico do navegador." : "Feche o perfil para incluir os dados da sessão."}</small></span>
          <input className="chave-membro" type="checkbox" role="switch" checked={sessao && fechado}
            disabled={!!copia || salvando || !fechado} onChange={event => setSessao(event.target.checked)} />
        </label>
        {erro && <p role="alert" className="text-red-700">{erro}</p>}
      </div>
      <footer className="rodape-modal">
        <button className={tema.botaoSecundario} type="button" disabled={salvando} onClick={onClose}>{copia ? "Manter nome atual" : "Cancelar"}</button>
        <button type="submit" className={tema.botaoPrimario} disabled={salvando || !nome.trim() || !!duplicateProfile.trava}>{copia ? "Salvar nome" : "Duplicar"}</button>
      </footer>
    </form>
  </ModalDoPainel>;
}
