import { useState } from "react";
import { Eye, LockKeyhole, Settings2, Shield, SquarePen } from "lucide-react";
import { tema } from "../lib/temaClocap";
import { ModalDoPainel } from "./ModalDoPainel";

const tipos = [
  { id: "consulta", nome: "Somente consulta", texto: "Vê o perfil e as seções liberadas.", Icon: Eye },
  { id: "operador", nome: "Operador", texto: "Abre o navegador e trabalha nas seções liberadas.", Icon: Settings2 },
  { id: "gerente", nome: "Gerente", texto: "Também edita o perfil e pode criar no espaço autorizado.", Icon: Shield },
  { id: "personalizado", nome: "Personalizado", texto: "Você escolhe as ações e o acesso por seção.", Icon: SquarePen },
] as const;

const secoes = ["Logins", "Usuário", "Loja", "Contestação", "Processos", "Arquivos"];
const acoes = ["Ver perfil", "Abrir e usar navegador", "Editar perfil", "Mover para a lixeira"] as const;
const extras = [
  "Revelar senhas", "Ver dados sensíveis (SSN e EIN)", "Compartilhar com terceiros",
  "Apagar permanentemente", "Usar OpenAI", "Usar Evomi", "Usar DeepSeek", "Usar Cloud",
];
type Tipo = typeof tipos[number]["id"];
type Config = { tipo: Tipo; acoes: string[]; secoes: Record<string, string>; extras: string[]; validade: string };
type Destino = { id: string; nome: string };
const inicial: Config = { tipo: "consulta", acoes: [acoes[0]], secoes: {}, extras: [], validade: "" };

function selecionarTipo(atual: Config, tipo: Tipo): Config {
  if (tipo === "personalizado") return { ...atual, tipo };
  const quantidade = { consulta: 1, operador: 2, gerente: 3 }[tipo];
  const secoes = Object.fromEntries(Object.entries(atual.secoes)
    .map(([secao, acesso]) => [secao, tipo === "consulta" && acesso === "editar" ? "ver" : acesso]));
  return { ...atual, tipo, acoes: acoes.slice(0, quantidade), secoes };
}

function alternar(itens: string[], item: string) {
  return itens.includes(item) ? itens.filter(valor => valor !== item) : [...itens, item];
}

export function PermissoesDoPerfil({ nome, destinos, fechar }: { nome: string; destinos: Destino[]; fechar: () => void }) {
  const [destino, escolher] = useState("");
  const [rascunhos, guardar] = useState<Record<string, Config>>({});
  const [config, configurar] = useState(inicial);
  const [aviso, avisar] = useState("");
  const tipo = tipos.find(item => item.id === config.tipo)!;
  const todasMarcadas = extras.every(extra => config.extras.includes(extra));
  return <ModalDoPainel title="Compartilhar perfil" tamanho="amplo" onClose={fechar}>
    <div className="corpo-modal campos-modal">
      <div>
        <strong>{nome}</strong>
        <p className="text-sm opacity-75">Prévia de teste. As escolhas não concedem acesso real.</p>
      </div>
      <label className="label">Compartilhar com
        <select className="input" aria-label="Compartilhar com" value={destino} onChange={e => {
          escolher(e.target.value);
          configurar(rascunhos[e.target.value] ?? (destino ? inicial : config));
          avisar("");
        }}>
          <option value="">Selecione uma pessoa ou grupo</option>
          {destinos.map(item => <option value={item.id} key={item.id}>{item.nome}</option>)}
        </select>
      </label>
      <fieldset>
        <legend className="label mb-2">Tipo de acesso</legend>
        <div className="grid gap-2 sm:grid-cols-2">
          {tipos.map(({ id, nome, texto, Icon }) => <label key={id} className={`flex cursor-pointer items-start gap-2 rounded-lg border p-3 ${config.tipo === id ? "border-accent" : "border-border"}`}>
            <input type="radio" name="tipo-de-acesso" checked={config.tipo === id}
              onChange={() => configurar(selecionarTipo(config, id))} />
            <Icon size={17} aria-hidden="true" className="mt-0.5 shrink-0" />
            <span><strong className="block text-sm">{nome}</strong><span className="block text-xs opacity-75">{texto}</span></span>
          </label>)}
        </div>
      </fieldset>
      <details className="rounded-lg border border-border p-3">
        <summary className="cursor-pointer font-medium">Ações e seções do perfil</summary>
        <div className="mt-3 grid gap-3">
          {config.tipo === "personalizado" ? acoes.map(acao => <label key={acao} className="flex items-center gap-2">
            <input type="checkbox" checked={config.acoes.includes(acao)}
              onChange={() => configurar({ ...config, acoes: alternar(config.acoes, acao) })} />{acao}
          </label>) : <p className="text-sm opacity-75">{config.acoes.join(" · ")}</p>}
          {config.acoes.includes(acoes[1]) && <p className="text-sm opacity-75">O navegador pode dar acesso a sites que já estejam conectados neste perfil.</p>}
          <div className="grid gap-2 sm:grid-cols-2">
            {secoes.map(secao => <label className="label" key={secao}>{secao}
              <select className="input" aria-label={secao} value={config.secoes[secao] ?? "nenhum"}
                onChange={e => configurar({ ...config, secoes: { ...config.secoes, [secao]: e.target.value } })}>
                <option value="nenhum">Sem acesso</option><option value="ver">Visualizar</option>
                {config.tipo !== "consulta" && <option value="editar">Editar</option>}
              </select>
            </label>)}
          </div>
          <p className="text-sm opacity-75">A criação de perfis é definida na pasta ou grupo de destino.</p>
        </div>
      </details>
      <details className="rounded-lg border border-border p-3">
        <summary className="cursor-pointer font-medium"><LockKeyhole size={15} aria-hidden="true" className="mr-2 inline" />Liberações específicas</summary>
        <div className="mt-3 grid gap-3">
          <button type="button" className={tema.botaoSecundario + " justify-self-start"}
            onClick={() => configurar({ ...config, extras: todasMarcadas ? [] : [...extras] })}>
            {todasMarcadas ? "Desmarcar todas" : "Marcar todas"}
          </button>
          {extras.map(extra => <label className="flex items-center gap-2" key={extra}>
            <input type="checkbox" checked={config.extras.includes(extra)}
              onChange={() => configurar({ ...config, extras: alternar(config.extras, extra) })} />{extra}
          </label>)}
        </div>
      </details>
      <label className="label">Expiração do acesso (opcional)
        <input className="input" type="date" value={config.validade} onChange={e => configurar({ ...config, validade: e.target.value })} />
      </label>
      {aviso && <p role="status">{aviso}</p>}
    </div>
    <footer className="rodape-modal">
      <button type="button" className={tema.botaoSecundario} onClick={fechar}>Fechar prévia</button>
      <button type="button" className={tema.botaoPrimario} disabled={!destino} onClick={() => {
        guardar({ ...rascunhos, [destino]: config });
        avisar(`${tipo.nome} salvo na simulação para ${destinos.find(item => item.id === destino)?.nome}.`);
      }}>Simular compartilhamento</button>
    </footer>
  </ModalDoPainel>;
}
