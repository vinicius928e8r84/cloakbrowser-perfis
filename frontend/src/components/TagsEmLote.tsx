import { useState } from "react";
import { Tag } from "lucide-react";
import { ModalDoPainel } from "./ModalDoPainel";
import { tema } from "../lib/temaClocap";
import type { Profile } from "../lib/api";

type Props = {
  perfis: Profile[];
  tags: Profile["tags"];
  salvar: (id: string, dados: Pick<Profile, "tags">) => Promise<Profile | undefined>;
  concluir: () => void;
};

export function TagsEmLote({ perfis, tags, salvar, concluir }: Props) {
  const [ids, setIds] = useState<string[]>([]);
  const [erro, setErro] = useState("");
  const [ocupado, setOcupado] = useState(false);
  const alterada = ids.length !== perfis.length || perfis.some(p => !ids.includes(p.id) || p.trava);
  async function aplicar(dados: FormData) {
    const escolhidas = tags.filter(t => dados.getAll("tag").includes(t.tag));
    if (!escolhidas.length) return setErro("Escolha pelo menos uma tag.");
    if (ocupado || alterada) return;
    setOcupado(true);
    try {
      for (const perfil of perfis) {
        const novas = escolhidas.filter(t => !perfil.tags.some(item => item.tag === t.tag));
        if (novas.length && !await salvar(perfil.id, { tags: [...perfil.tags, ...novas] })) throw new Error();
      }
      setIds([]);
      concluir();
    } catch {
      setErro("Alguns perfis ficaram sem atualização. Confira as tags e tente novamente.");
    } finally {
      setOcupado(false);
    }
  }
  return <>
    <button type="button" className={tema.botaoSecundario} onClick={() => { setErro(""); setIds(perfis.map(p => p.id)); }}>
      <Tag size={15} /> Aplicar tags
    </button>
    {!!ids.length && <ModalDoPainel title="Adicionar tags" onClose={() => { if (!ocupado) setIds([]); }}>
      <form onSubmit={e => { e.preventDefault(); void aplicar(new FormData(e.currentTarget)); }}>
        <div className="corpo-modal campos-modal">
          <p>{perfis.map(p => p.name).join(", ")}</p>
          {alterada ? <p role="alert">A seleção mudou ou inclui um perfil bloqueado. Confira os perfis.</p> :
            tags.map(t => <label key={t.tag} className="flex items-center gap-2">
              <input disabled={ocupado} type="checkbox" name="tag" value={t.tag} />{t.tag}
            </label>)}
          {!tags.length && <p>Adicione uma tag à lista atual primeiro.</p>}
          {erro && <p role="alert" className="text-red-400">{erro}</p>}
        </div>
        <footer className="rodape-modal">
          <button type="button" className={tema.botaoSecundario} disabled={ocupado} onClick={() => setIds([])}>Cancelar</button>
          <button type="submit" disabled={ocupado || alterada || !tags.length} className={tema.botaoPrimario}>Aplicar tags</button>
        </footer>
      </form>
    </ModalDoPainel>}
  </>;
}
