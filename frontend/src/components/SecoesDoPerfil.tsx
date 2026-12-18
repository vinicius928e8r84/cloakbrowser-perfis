import { Folder, KeyRound, ListChecks, MessageSquare, Monitor, Store, User } from "lucide-react";

const icones = {
  Perfil: Monitor,
  Logins: KeyRound,
  Usuário: User,
  Loja: Store,
  Contestação: MessageSquare,
  Processos: ListChecks,
  Arquivos: Folder,
};

export type SecaoDoPerfil = keyof typeof icones;
export const secoes = Object.keys(icones) as SecaoDoPerfil[];

interface Props {
  atual: SecaoDoPerfil;
  essencial: boolean;
  selecionar: (secao: SecaoDoPerfil) => void;
}

export function SecoesDoPerfil({ atual, essencial, selecionar }: Props) {
  const visiveis = secoes.filter(nome => !essencial || nome === "Perfil" || nome === "Logins");
  const Icone = icones[atual];

  function abrir(nome: SecaoDoPerfil, controle: HTMLElement) {
    const painel = controle.closest("main");
    if (painel && nome !== atual) painel.scrollTop = 0;
    selecionar(nome);
  }

  return (
    <nav aria-label="Seções do perfil" className="secoes-perfil">
      {visiveis.map(nome => (
        <button key={nome} type="button" aria-pressed={atual === nome}
          onClick={evento => abrir(nome, evento.currentTarget)}>{nome}</button>
      ))}
      <div className="secao-perfil-compacta">
        <Icone size={17} aria-hidden="true" />
        <select className="input" aria-label="Seção do perfil" value={atual}
          onChange={evento => {
            const destino = visiveis.find(nome => nome === evento.currentTarget.value);
            if (destino) abrir(destino, evento.currentTarget);
          }}>
          {visiveis.map(nome => <option value={nome} key={nome}>{nome}</option>)}
        </select>
      </div>
    </nav>
  );
}
