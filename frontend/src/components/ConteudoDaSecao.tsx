import { PaginaSync } from "./sync/PaginaSync";
import { PaginaDeOperacoes } from "./PaginaDeOperacoes";
import { PaginaDeConexoes } from "./PaginaDeConexoes";
import { PaginaFinanceiro } from "./ResumoOperacao";
import { Scan } from "lucide-react";
import { SecaoEmBreve } from "./SecaoEmBreve";
import { GuiaVisual } from "./GuiaVisual";
import { PaginaDeDocumentos } from "./PaginaDeDocumentos";
import { PaginasDeLoja } from "./PaginasDeLoja";
import type { Profile } from "../lib/api";
import type { AbaDoPerfil } from "../lib/perfilEmEdicao";
import { itensSync, itensMarketing, type SecaoDaHome } from "./MenuDaHome";
import { QuadroDeTarefas } from "./QuadroDeTarefas";
import { PaginaDeMetas } from "./PaginaDeMetas";
import { PaginaDePessoas } from "./PaginaDePessoas";

export function ConteudoDaSecao({ barraDePessoas, grupoMembros, onGrupoMembros, grupoMetas, grupoTarefas, gruposDosPerfis, section, perfis, nativo, onEdit, onNew, onNavigate, usuarioId, onCount, podeCriarTarefa, gruposGerenciados }: {
  grupoMembros: string;
  onGrupoMembros: (grupo: string) => void;
  grupoMetas?: string;
  grupoTarefas?: string;
  gruposDosPerfis?: Record<string, string>;
  barraDePessoas: HTMLDivElement | null;
  section: Exclude<SecaoDaHome, "Overview">;
  perfis: Profile[];
  nativo: boolean;
  onNavigate: (section: SecaoDaHome) => void;
  usuarioId?: string;
  podeCriarTarefa: boolean;
  gruposGerenciados?: string[];
  onCount: (total: number) => void;
  onEdit: (id: string, aba: AbaDoPerfil) => void;
  onNew: () => void;
}) {
  if (section === "Guia visual" || section === "Componentes") return <GuiaVisual navegar={onNavigate} componentes={section === "Componentes"} />;
  if (section === "Metas") return <PaginaDeMetas grupo={grupoMetas} onTarefas={() => onNavigate("Tarefas")} />;
  if (section === "Pessoas") return <PaginaDePessoas barra={barraDePessoas} grupoSelecionado={grupoMembros} onGrupo={onGrupoMembros} perfis={perfis} />;
  if (section === "Tarefas") return <QuadroDeTarefas grupo={grupoTarefas} gruposDosPerfis={gruposDosPerfis} perfis={perfis} usuarioId={usuarioId}
    onCount={onCount} onMetas={() => onNavigate("Metas")} podeCriar={podeCriarTarefa} gruposPermitidos={gruposGerenciados} />;
  if (section === "Documentos") return <PaginaDeDocumentos perfis={perfis} nativo={nativo}
    onEdit={id => onEdit(id, "Arquivos")} onNew={onNew} />;
  if (section === "Conexões") return <PaginaDeConexoes perfis={perfis} onEdit={onEdit} />;
  if (section === "Operações") return <PaginaDeOperacoes barra={barraDePessoas} perfis={perfis} />;
  if (section === "Financeiro") return <PaginaFinanceiro />;
  const sync = itensSync.find(item => item.name === section);
  if (sync) return <PaginaSync secao={sync.name} />;
  const opcao = [...itensMarketing, { name: "Pixel", Icon: Scan }]
    .find(({ name }) => name === section);
  if (opcao) return <div className="pagina-painel"><SecaoEmBreve titulo={section}
    descricao="O conteúdo desta seção será definido em breve." icone={opcao.Icon} /></div>;
  return <PaginasDeLoja perfis={perfis} fabrica={section === "Store Factory"} editar={onEdit}
    novo={onNew} trocar={() => onNavigate(section === "Lojas" ? "Store Factory" : "Lojas")} />;
}
