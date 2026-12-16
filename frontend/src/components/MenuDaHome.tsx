import { rotuloDoPapel } from "../lib/papeisDaConta";
import { usePlano } from "../lib/planoDaConta";
import {
  KeyRound, UserRound, LayoutGrid, ChevronRight, ChevronsUpDown, LogOut, Power,
  Plug, Workflow, Wallet, RefreshCw, Megaphone, Package, GitCompareArrows, GitBranch,
  ShoppingCart, CodeXml, Mail, MessageSquare, PanelsTopLeft,
  Settings2, Cloud, ExternalLink,
  SquareCheckBig,
  Store,
  Scan, Target,
  Users,
} from "lucide-react";
import { useState, useEffect } from "react";
import { AlterarSenha, EntrarNaConta } from "./EntrarNaConta";
import { ModalDoPainel } from "./ModalDoPainel";
import { crmApi } from "../lib/crmApi";
import { iniciais, tema } from "../lib/temaClocap";

const grupos = [
  {
    nome: "Equipe",
    itens: [
      { name: "Tarefas", rotulo: "Tarefas", Icon: SquareCheckBig },
      { name: "Metas", rotulo: "Metas", Icon: Target },
      { name: "Pessoas", rotulo: "Membros", Icon: Users },
    ],
  },
  {
    nome: "Lojas",
    itens: [
      { name: "Conexões", rotulo: "Conexões", Icon: Plug },
      { name: "Operações", rotulo: "Operações", Icon: Workflow },
      { name: "Financeiro", rotulo: "Financeiro", Icon: Wallet },
    ],
  },
] as const;

export const itensSync = [
  { name: "Produtos", Icon: Package },
  { name: "Sincronização", Icon: RefreshCw },
  { name: "Mapeamento", Icon: GitBranch },
  { name: "Comparação", Icon: GitCompareArrows },
  { name: "Checkout Pool", Icon: ShoppingCart },
  { name: "Script", Icon: CodeXml },
] as const;

export const itensMarketing = [
  { name: "Clientes", Icon: Users },
  { name: "Pop-up", Icon: PanelsTopLeft },
  { name: "Fluxos", Icon: Workflow },
  { name: "E-mail", Icon: Mail },
  { name: "SMS", Icon: MessageSquare },
] as const;

export type SecaoDaHome = "Pixel" | "Lojas" | "Store Factory" | "Documentos" | (typeof itensSync)[number]["name"] | (typeof itensMarketing)[number]["name"] | "Guia visual" | "Componentes" | "Overview" | (typeof grupos)[number]["itens"][number]["name"];

interface Props {
  section: SecaoDaHome;
  onSelect: (section: SecaoDaHome) => void;
  onSettings: () => void;
  recolhida?: boolean;
  lixeira?: { aberta: boolean };
  tarefasEmAberto?: number;
  ajustes?: boolean;
  onQuit?: () => void;
  onLogout?: () => Promise<void>;
  conta?: { id?: string; senhaTemporaria?: boolean; nome: string; papel: string };
}

export function acessivelNoEssencial(secao: SecaoDaHome) {
  return secao === "Overview" || secao === "Tarefas" || secao === "Metas";
}

function enderecoDoPortal() {
  const configurado = import.meta.env.VITE_PORTAL_URL;
  if (!configurado) return;
  try {
    const url = new URL(configurado);
    const local = url.protocol === "http:" && ["localhost", "127.0.0.1"].includes(url.hostname);
    if (!local && url.protocol !== "https:") return;
    if (url.username || url.password || url.pathname !== "/" || url.search || url.hash) return;
    return url.origin + "/";
  } catch {
    return;
  }
}

export function MenuDaHome({ section, onSelect, onSettings, recolhida = false, lixeira, tarefasEmAberto, conta, ajustes, onQuit, onLogout }: Props) {
  const essencial = usePlano().plano === "essencial";
  const [aberta, setAberta] = useState(false);
  const portal = aberta && enderecoDoPortal();
  const [senha, alterarSenha] = useState(false);
  const [entrar, pedirConta] = useState(false);
  const [saindo, iniciarSaida] = useState(false);
  const [erro, avisar] = useState("");
  async function sair() {
    if (!onLogout || saindo) return;
    iniciarSaida(true);
    avisar("");
    try {
      await onLogout();
    } catch {
      avisar("Não foi possível encerrar a sessão. Confira a conexão e tente novamente.");
      iniciarSaida(false);
    }
  }
  const [pessoas, setPessoas] = useState<number>();
  useEffect(() => {
    if (!aberta) return;
    let ativo = true;
    crmApi.listarPessoas().then(({ itens }) => { if (ativo) setPessoas(itens.length); }).catch(() => {});
    return () => { ativo = false; };
  }, [aberta]);
  function executar(acao: () => void) {
    setAberta(false);
    acao();
  }
  function item(nome: SecaoDaHome, rotulo: string, Icon: typeof PanelsTopLeft, contador?: number) {
    const ativo = nome === section && !ajustes && !lixeira?.aberta;
    const bloqueado = essencial && !acessivelNoEssencial(nome);
    return (
      <button
        key={nome}
        type="button"
        aria-label={rotulo}
        aria-current={ativo ? "page" : undefined}
        title={bloqueado ? "Disponível a partir do plano Plus" : nome === "Pixel" ? "Tracking · Pixel" : rotulo}
        disabled={bloqueado}
        onClick={() => onSelect(nome)}
        className={`flex h-[41px] w-full items-center gap-3 rounded-[10px] px-3 text-sm transition-colors focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#0672ea] ${
          ativo ? "bg-[#e2eeff] font-semibold text-[#086ce1]" : "font-medium text-[#414856] hover:bg-[#eff1f5]"
        } ${bloqueado ? "cursor-not-allowed opacity-55 line-through" : ""} ${recolhida ? "justify-center px-0" : ""}`}
      >
        <Icon size={18} aria-hidden="true" className="shrink-0" />
        {!recolhida && <span className="truncate">{rotulo}</span>}
        {!recolhida && contador !== undefined && contador > 0 && (
          <span className="ml-auto rounded-[7px] bg-[#e9ebf0] px-1.5 py-0.5 text-[12px] font-medium text-[#687080]">{contador}</span>
        )}
      </button>
    );
  }

  return (
    <>
      <aside
        aria-label="Navegação lateral"
        className={`flex shrink-0 flex-col border-r border-[#e4e7ed] bg-[#f6f7fa] ${recolhida ? "hidden" : "w-[236px]"}`}
      >
        <div className={`flex h-[78px] items-center gap-3 px-[14px] ${recolhida ? "justify-center px-0" : ""}`}>
          <img src="/clocap.svg" width="34" height="34" alt="" />
          {!recolhida && <span className="text-[17px] font-semibold tracking-tight text-[#191d26]">Clocap Browser</span>}
        </div>

        <nav aria-label="Seções do painel" className="ui-navegacao [&>*]:shrink-0 flex min-h-0 flex-1 flex-col gap-1 overflow-y-auto px-[14px] pb-2">
          {item("Overview", "Perfis", PanelsTopLeft)}
          {grupos.map(({ nome, itens }) => {
            if (nome === "Lojas" && essencial) return <button key={nome} type="button" disabled aria-label="Lojas"
              title="Disponível a partir do plano Plus" className="mt-4 flex h-[41px] w-full cursor-not-allowed items-center gap-3 rounded-[10px] px-3 text-sm font-semibold text-[#414856] opacity-55 line-through">
              <Store size={18} aria-hidden="true" />Lojas<ChevronRight size={15} className="ml-auto" aria-hidden="true" />
            </button>;
            const conteudo = <>
              {itens.map(({ name, rotulo, Icon }) => item(name, rotulo, Icon, name === "Tarefas" ? tarefasEmAberto : undefined))}
              {nome === "Lojas" && <>
                {([
                  ["Sync", RefreshCw, itensSync],
                  ["Marketing", Megaphone, itensMarketing],
                ] as const).map(([titulo, Icone, opcoes]) =>
                  <details key={titulo}>
                    <summary className="flex items-center gap-3 px-3 text-sm font-medium">
                      <Icone size={18} aria-hidden="true" />{titulo}
                    </summary>
                    <div className="subsecoes">
                      {opcoes.map(({ name, Icon }) => item(name, name, Icon))}
                    </div>
                  </details>)}
                {item("Pixel", "Pixel", Scan)}
              </>}
            </>;
            return <details key={nome} open>
              <summary>{nome}</summary>
              <div>{conteudo}</div>
            </details>;
          })}
        </nav>

        <div className="mt-auto space-y-1 border-t border-[#e4e7ed] px-[14px] pb-3 pt-3">
          {conta && <div className={recolhida ? "rodape-conta compacta" : "rodape-conta"}>
            <button type="button" onClick={onSettings} aria-label={"Configurações, " + conta.nome}
              title="Abrir configurações" className="atalho-ajustes">
              <span className="avatar-painel">{iniciais(conta.nome)}</span>
              {!recolhida && <span className="min-w-0 flex-1">
                <span className="block truncate text-[13px] font-semibold">{conta.nome}</span>
                <span className="block truncate text-xs text-[#717885]">{rotuloDoPapel(conta.papel)}</span>
              </span>}
            </button>
            {!recolhida && <button type="button" className={tema.botaoIcone} aria-label="Opções da conta"
              title="Opções da conta" aria-haspopup="dialog" onClick={() => setAberta(true)}>
              <ChevronsUpDown size={16} aria-hidden="true" />
            </button>}
          </div>}
        </div>
      </aside>
      {(senha || conta?.senhaTemporaria) && <AlterarSenha fechar={conta?.senhaTemporaria ? sair : () => alterarSenha(false)} obrigatoria={!!conta?.senhaTemporaria} />}
      {entrar && <EntrarNaConta primeira={pessoas === 0} trocar={!!conta?.id} fechar={() => pedirConta(false)} />}
      {aberta && conta && <ModalDoPainel title="Opções da conta" onClose={() => setAberta(false)}>
        <div className="corpo-modal">
          <div className="linha-painel">
            <span className="avatar-painel">{iniciais(conta.nome)}</span>
            <span>{conta.nome}<small>{rotuloDoPapel(conta.papel)}</small></span>
          </div>
          <button className="linha-painel" onClick={() => executar(() => pedirConta(true))}>
            <span className="icone-tile"><UserRound size={19} /></span>
            <span>{conta.id ? "Trocar de conta" : pessoas === 0 ? "Criar primeira conta Admin" : "Entrar com e-mail"}</span>
            <ChevronRight size={16} />
          </button>
          {conta.id && <button className="linha-painel" onClick={() => executar(() => alterarSenha(true))}>
            <span className="icone-tile"><KeyRound size={19} /></span>
            <span>Alterar senha</span><ChevronRight size={16} />
          </button>}
          {erro && <p role="alert" className="text-sm text-red-700">{erro}</p>}
          {!essencial && <button className="linha-painel" onClick={() => executar(() => onSelect("Pessoas"))}>
            <span className="icone-tile"><Users size={19} /></span>
            <span>Minha equipe<small>{pessoas == null ? "Membros" : pessoas === 1 ? "1 membro" : pessoas + " membros"}</small></span>
            <ChevronRight size={16} />
          </button>}
          {portal && <a href={portal} target="_blank" rel="noopener noreferrer" className="linha-painel hover:text-(--ui-link)">
            <span className="icone-tile"><Cloud size={19} aria-hidden="true" /></span>
            <span>Portal da nuvem<small>Abre em outra aba com acesso próprio</small></span>
            <ExternalLink size={16} className="ml-auto mr-2 shrink-0" aria-hidden="true" />
          </a>}
          {!essencial && <button className="linha-painel" onClick={() => executar(() => onSelect("Guia visual"))}>
            <span className="icone-tile" data-cor="1"><LayoutGrid size={19} /></span>
            <span>Índice de telas<small>Guia visual e componentes</small></span>
            <ChevronRight size={16} />
          </button>}
          <button className="linha-painel" onClick={() => executar(onSettings)}>
            <span className="icone-tile" data-cor="5"><Settings2 size={19} /></span>
            <span>Configurações<small>Este Mac</small></span>
            <ChevronRight size={16} />
          </button>
        </div>
        {(onQuit || onLogout) && <footer className="rodape-modal">
          {onQuit && <button className={tema.botaoSecundario + " mr-auto"} title="Sair do Manager (para o servidor)" onClick={() => executar(onQuit)}><Power size={16} />Encerrar aplicativo</button>}
          {onLogout && <button className={tema.botaoSecundario} disabled={saindo} onClick={sair}><LogOut size={16} />Sair da conta</button>}
        </footer>}
      </ModalDoPainel>}
    </>
  );
}
