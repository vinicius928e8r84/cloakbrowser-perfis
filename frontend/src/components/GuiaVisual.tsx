import { Segmentado } from "./Segmentado";
import { CampoBusca } from "./CampoBusca";
import { CampoData } from "./CampoData";
import { MenuDeAcoes } from "./MenuDeAcoes";
import { useState } from "react";
import { ArrowRight, Check, Download, FileText, Flame, Folder, LayoutGrid, Info, Palette, Play, Plus, Power, Store, X } from "lucide-react";
import { tema } from "../lib/temaClocap";
import { Etiqueta } from "./LinhaDaHome";
import type { SecaoDaHome } from "./MenuDaHome";
import { ModalDoPainel } from "./ModalDoPainel";

const fontes = [
  ["Perfis", "Título da página", 30, 600], ["Editar perfil", "Título do diálogo", 20, 600],
  ["Identificação", "Título da seção", 17, 600], ["Aurora Studio", "Destaque na lista", 14, 600],
  ["Configurações", "Navegação", 14, 500], ["Novo perfil", "Botão principal", 14, 600],
  ["Cancelar", "Botão secundário", 14, 500], ["Nome", "Rótulo de campo", 13, 500],
  ["Último uso", "Texto auxiliar", 12, 400],
] as const;
const medidas = [
  ["Entre ações", "espaco-acao", "8"], ["Entre campos", "espaco-campo", "16"],
  ["Linha de lista", "altura-linha", "48"], ["Cabeçalho de tabela", "altura-coluna", "36"],
  ["Dentro dos cartões", "recuo", "20 / 16"], ["Entre seções", "espaco-secao", "24 / 20"],
  ["Botão de ícone", "tamanho-icone", "32"], ["Campo e botão", "altura", "40"],
] as const;
const cores = [
  ["Texto", "texto", "#191D26", "#F1F3F6"], ["Secundário", "auxiliar", "#687080", "#ADB6C4"],
  ["Ação", "acao", "#0672EA", "#0672EA"], ["Seleção", "selecao", "#EAF3FF", "#1B3552"],
  ["Fundo", "fundo", "#F6F7FA", "#101216"], ["Divisória", "borda", "#E4E7ED", "#353B46"],
  ["Sucesso", "sucesso", "#08794C", "#74DCA9"], ["Alerta", "alerta", "#975510", "#FFC379"],
  ["Exclusão", "perigo", "#CF3039", "#CF3039"],
] as const;
const paginas: [string, SecaoDaHome][] = [
  ["Perfis", "Overview"], ["Tarefas", "Tarefas"], ["Metas", "Metas"], ["Membros", "Pessoas"],
  ["Lojas", "Lojas"], ["Store Factory", "Store Factory"], ["Documentos", "Documentos"],
  ["Guia visual", "Guia visual"], ["Componentes", "Componentes"],
];

export function GuiaVisual({ navegar, componentes }: {
  navegar: (secao: SecaoDaHome) => void; componentes: boolean;
}) {
  const [indice, abrir] = useState(false);
  const atalho = <button className={componentes ? tema.botaoPrimario : tema.botaoSecundario}
    onClick={() => abrir(true)}><LayoutGrid size={16} />Índice</button>;
  return <div className="pagina-painel guia-visual">
    <header className="titulo-painel">
      <div><h1>{componentes ? "Componentes" : "Guia visual"}</h1>
        {!componentes && <p className="mt-2 text-[13px] text-[#687080]">Clocap Browser · Web e aplicativo</p>}
      </div>
      <div className="acoes-painel">
        {componentes ? <><button className={tema.botaoSecundario} onClick={() => navegar("Guia visual")}><Palette size={16} />Guia visual</button>{atalho}</> :
          <>{atalho}<button className={tema.botaoPrimario} onClick={() => navegar("Componentes")}><ArrowRight size={16} />Componentes</button></>}
      </div>
    </header>
    {indice && <ModalDoPainel title="Índice de telas" onClose={() => abrir(false)}>
      <div className="corpo-modal">{paginas.map(([rotulo, id]) =>
        <button key={id} className="linha-painel justify-between" onClick={() => { abrir(false); navegar(id); }}>
          {rotulo}<ArrowRight size={15} /></button>)}</div>
    </ModalDoPainel>}
    {componentes ? <Amostras /> : <div className="divisao-painel">
      <section className="bloco-painel"><h2 className="mb-5">Tipografia · Inter</h2>
        {fontes.map(([nome, uso, tamanho, peso]) => <div className="linha-painel justify-between" key={uso}>
          <span style={{ fontSize: tamanho === 30 ? "var(--ui-texto-titulo)" : tamanho, fontWeight: peso, letterSpacing: tamanho >= 20 ? "-.04em" : undefined }}>{nome}</span>
          <span className="text-right text-[13px]">{uso}<small>{tamanho === 30 ? "30 / 24" : tamanho} px · {peso}</small></span>
        </div>)}
      </section>
      <section className="bloco-painel"><h2 className="mb-4">Paleta</h2>
        {cores.map(([nome, cor, clara, escura]) => <div key={cor} className="flex h-[58px] items-center gap-3">
          <span className="size-10 rounded-[10px]" style={{ backgroundColor: `var(--ui-${cor})` }} />{nome}
          <span className="ml-auto text-xs text-[#687080]">
            <span className="amostra-clara">{clara}</span><span className="amostra-escura">{escura}</span>
          </span>
        </div>)}
      </section>
      <section className="bloco-painel">
        <h2>Espaçamentos e alturas</h2>
        <p className="text-[13px] text-[#687080]">Os pares de medidas indicam computador e celular, nessa ordem.</p>
        <dl className="medidas-guia mt-3">
          {medidas.map(([nome, variavel, valor]) => <div key={variavel}>
            <dt>{nome}</dt><dd><span style={{width: "var(--ui-" + variavel + ")"}} />{valor} px</dd>
          </div>)}
        </dl>
      </section>
    </div>}
  </div>;
}

const exemplos = [
  ["Aurora Studio", "Loja principal", "Aberto"], ["Nord Store", "Operação internacional", "Fechado"],
  ["Casa Flora", "Catálogo e vendas", "Fechado"],
];
function EscolhasDeExemplo() {
  const [selecionadas, marcar] = useState(["Perfis"]);
  const secoes = ["Perfis", "Tarefas"];
  const todas = selecionadas.length === secoes.length;
  return <div className="exemplos-escolhas">
    <fieldset>
      <legend>Interruptores</legend>
      <label>Notificações<input type="checkbox" role="switch" defaultChecked /></label>
      <label>Lembretes<input type="checkbox" role="switch" /></label>
      <label>Sincronização indisponível<input type="checkbox" role="switch" disabled /></label>
    </fieldset>
    <fieldset>
      <legend>Seleção múltipla</legend>
      <label>
        <input type="checkbox" checked={todas}
          ref={campo => { if (campo) campo.indeterminate = !todas && selecionadas.length > 0; }}
          onChange={e => marcar(e.target.checked ? secoes : [])} />
        Selecionar tudo
      </label>
      {secoes.map(secao => <label key={secao}>
        <input type="checkbox" checked={selecionadas.includes(secao)}
          onChange={e => marcar(e.target.checked ? [...selecionadas, secao] : selecionadas.filter(item => item !== secao))} />
        {secao}
      </label>)}
    </fieldset>
    <fieldset>
      <legend>Escolha única</legend>
      {["PDF", "CSV"].map(formato => <label key={formato}>
        <input type="radio" name="formato-exemplo" value={formato} defaultChecked={formato === "PDF"} />
        {formato}
      </label>)}
    </fieldset>
  </div>;
}

function Amostras() {
  const [filtro, selecionar] = useState("Todos");
  const [aba, abrir] = useState("Perfil");
  const [busca, buscar] = useState("");
  const [data, escolherData] = useState("");
  const [nome, alterar] = useState("Aurora Studio");
  const [estado, mudar] = useState("Aberto");
  const [aviso, informar] = useState("");
  return <div className="grid items-start gap-[18px] lg:grid-cols-2" aria-label="Exemplos interativos sem efeito nos dados">
    <div className="grid gap-[18px]">
      <section className="bloco-painel space-y-4"><h2>Estados em Processos</h2>
        <div className="acoes-painel">{Object.entries({ pendente: "Pendente", aguardando: "Aguardando", em_andamento: "Fazendo", concluido: "Concluído", erro: "Erro" }).map(([id, nome]) =>
          <span key={id} className="status-etapa" data-estado={id}>{nome}</span>)}</div>
      </section>
      <section className="bloco-painel space-y-4"><h2>Ações</h2>
        <div className="acoes-painel">
          <button className={tema.botaoPrimario} onClick={() => { alterar(""); informar("O campo de exemplo foi limpo."); }}><Plus size={16} />Novo perfil</button>
          <button className={tema.botaoSecundario} onClick={() => { alterar("Aurora Studio"); informar("Exemplo importado."); }}><Download size={16} />Importar</button>
          <button className={tema.botaoPerigo} onClick={() => mudar("Arquivado")}>Arquivar</button>
        </div>
        <div className="acoes-painel">
          <button aria-label="Iniciar exemplo" onClick={() => mudar("Aberto")} className="acionar-perfil"><Play size={16} fill="currentColor" /></button>
          <button aria-label="Fechar exemplo" onClick={() => mudar("Fechado")} className="acionar-perfil" data-ativo><Power size={16} /></button>
          <MenuDeAcoes rotulo="Detalhes do exemplo" itens={[
            { title: "Ver detalhes", icon: Info, action: () => informar("As ações deste guia afetam só os exemplos.") },
            { title: "Restaurar", icon: Play, action: () => mudar("Aberto") },
            { title: "Arquivar", icon: Folder, perigo: true, separador: true, action: () => mudar("Arquivado") },
          ]} />
          <button aria-label="Limpar aviso" onClick={() => informar("")} className="grid size-7 place-items-center rounded-full bg-[#eff1f5]"><X size={14} /></button>
          <span role="status" className="text-xs">{aviso}</span>
        </div>
      </section>
      <JanelasDeExemplo />
      <section className="bloco-painel"><h2 className="mb-4">Navegação</h2>
        <div className="mb-5 space-y-3">
          <Segmentado rotulo="Situação dos perfis de exemplo" itens={["Todos", "Abertos", "Fechados"]} valor={filtro} alterar={selecionar} />
          <Segmentado abas rotulo="Seções de exemplo" itens={["Perfil", "Logins", "Usuário", "Loja"]} valor={aba} alterar={abrir} />
        </div>
        <CampoBusca rotulo="Buscar perfis de exemplo" dica="Buscar perfis" valor={busca} alterar={buscar} className="busca-ampla" />
      </section>
      <section className="bloco-painel">
        <h2 className="mb-4">Listas e detalhes</h2>
        <div className="ui-lista">
          <div className="ui-linha"><Check size={17} />Cadastro<span className="ui-resumo">Concluído</span></div>
          <details className="ui-expansivel">
            <summary><Folder size={17} />Arquivos<span className="ui-resumo">1 item</span></summary>
            <div className="ui-linha"><FileText size={17} />Catálogo.pdf</div>
          </details>
        </div>
      </section>
      <section className="bloco-painel corpo-perfil"><h2 className="mb-4">Campos</h2>
        <div className="dupla-campos mb-5">
          <label><span className="label">Nome</span><input className="input" value={nome} onChange={e => alterar(e.target.value)} /></label>
          <label><span className="label">Grupo</span><select className="input"><option>Operações</option><option>Marketing</option><option>Parceiros</option></select></label>
        </div>
        <CampoData rotulo="Prazo" valor={data} onChange={escolherData} />
        <EscolhasDeExemplo />
      </section>
    </div>
    <div className="grid gap-[18px]">
      <section className="bloco-painel"><h2 className="mb-2">Perfis</h2>
        {exemplos.map(([titulo,descricao,status],i) => {
          const situacao = i ? status : estado;
          const rotulo = i ? titulo : nome;
          if ((filtro !== "Todos" && filtro !== situacao + "s") || !rotulo?.toLowerCase().includes(busca.toLowerCase())) return null;
          return <div className="linha-painel justify-between" key={titulo}><span>{rotulo}<small>{descricao}</small></span>
            <span className={situacao === "Aberto" ? "text-xs text-[#08794C]" : "text-xs text-[#687080]"}>● {situacao}</span></div>;
        })}
      </section>
      <section className="bloco-painel space-y-4"><h2>Estados e tags</h2>
        <div className="acoes-painel text-xs"><span className="text-[#08794C]">● Aberto</span><span className="text-[#687080]">● Fechado</span><span className="text-[#ad5b04]">● Aquecendo</span></div>
        <div className="acoes-painel">{["Shopify","Meta","Google","TikTok","Stripe","Social","Loja","Teste"].map(tag => <Etiqueta key={tag} tag={tag} color={null} />)}</div>
      </section>
      <section className="bloco-painel space-y-4"><h2>Ícones e avatares</h2>
        <div className="acoes-painel">{[Folder,Store,FileText,Check,Flame].map((Icon,i) => <span key={i} data-cor={i} className="icone-tile"><Icon size={19} /></span>)}</div>
        <div className="acoes-painel">{["MA","PL","SR","JM","CV"].map((sigla,i) => <span key={sigla} data-cor={i} className="avatar-painel">{sigla}</span>)}</div>
      </section>
    </div>
  </div>;
}

const janelas = [
  ["compacto", "Compacta · 440 px", "Renomear grupo"],
  ["padrao", "Padrão · 540 px", "Editar grupo"],
  ["amplo", "Ampla · 680 px", "Editar detalhes do grupo"],
] as const;

function JanelasDeExemplo() {
  const [janela, abrir] = useState<typeof janelas[number]>();
  const [grupo, guardar] = useState({ nome: "Estúdio", area: "Catálogo", descricao: "" });
  const fechar = () => abrir(undefined);
  return <section className="bloco-painel space-y-4">
    <h2>Janelas</h2>
    <p className="text-[13px] text-[#687080]">Teste os três tamanhos. As alterações ficam só neste exemplo.</p>
    <div className="acoes-painel">
      {janelas.map(item => <button type="button" key={item[0]} aria-haspopup="dialog"
        className={tema.botaoSecundario} onClick={() => abrir(item)}>{item[1]}</button>)}
    </div>
    <p className="text-sm" role="status">{grupo.nome} · {grupo.area}</p>
    {janela && <ModalDoPainel tamanho={janela[0]} title={janela[2]} onClose={fechar}>
      <form onSubmit={e => {
        e.preventDefault();
        const dados = new FormData(e.currentTarget);
        guardar({
          nome: String(dados.get("nome")).trim() || grupo.nome,
          area: String(dados.get("area") ?? "").trim() || grupo.area,
          descricao: String(dados.get("descricao") ?? grupo.descricao),
        });
        fechar();
      }}>
        <div className="corpo-modal campos-modal">
          <div className={janela[0] === "amplo" ? "dupla-campos" : undefined}>
            <label className={tema.rotulo}>Nome do grupo
              <input required name="nome" className={tema.campo} defaultValue={grupo.nome} maxLength={60} />
            </label>
            {janela[0] === "amplo" && <label className={tema.rotulo}>Pasta
              <input required name="area" className={tema.campo} defaultValue={grupo.area} maxLength={60} />
            </label>}
          </div>
          {janela[0] !== "compacto" && <label className={tema.rotulo}>Descrição
            <textarea name="descricao" className={tema.campo} defaultValue={grupo.descricao} rows={3} />
          </label>}
        </div>
        <footer className="rodape-modal">
          <button type="button" className={tema.botaoSecundario} onClick={fechar}>Cancelar</button>
          <button type="submit" className={tema.botaoPrimario}>Salvar</button>
        </footer>
      </form>
    </ModalDoPainel>}
  </section>;
}
