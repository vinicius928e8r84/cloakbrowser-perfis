import type { PermissaoDePerfis } from "../lib/localGroups";
import { tema } from "../lib/temaClocap";

export const rotulosDasPermissoes: Record<PermissaoDePerfis, string> = {
  ver: "Visualizar perfis",
  usar: "Visualizar e abrir perfis",
  gerenciar: "Gerenciar perfis existentes",
};

export function PermissaoDosPerfis({ valor, mudar, papel, pasta }: {
  valor: PermissaoDePerfis;
  mudar: (valor: PermissaoDePerfis) => void;
  papel?: string;
  pasta: boolean;
}) {
  const leitor = papel === "leitor";
  const pro = papel === "admin" || papel === "fundador";
  return <fieldset className="space-y-2">
    <label className={tema.rotulo}>Permissão para os perfis
      <select className={tema.campo} value={pro ? "gerenciar" : leitor ? "ver" : valor}
        disabled={leitor || pro} onChange={e => mudar(e.target.value as PermissaoDePerfis)}>
        {Object.entries(rotulosDasPermissoes).map(([nivel, rotulo]) => <option key={nivel} value={nivel}>{rotulo}</option>)}
      </select>
    </label>
    <p className="ui-contexto-ajuste">
      {pro ? "Usuário Pro já tem acesso administrativo aos perfis."
        : leitor ? "A conta Leitor pode visualizar os perfis."
        : pasta ? "Vale para os perfis desta pasta e tem prioridade sobre o acesso pelo grupo."
        : "Vale para o grupo inteiro, inclusive nas pastas que seguirem a permissão do grupo."}
    </p>
    {!pro && !leitor && valor === "gerenciar" && <p className="ui-contexto-ajuste">
      Permite abrir, editar, redefinir sessões e enviar perfis existentes para a lixeira, com acesso às ações da lixeira.
    </p>}
  </fieldset>;
}
