import { ChevronDown, Save } from "lucide-react";
import { useEffect, useState, type FormEvent } from "react";
import { groupsChanged, readGroups } from "../lib/localGroups";
import { tema } from "../lib/temaClocap";
import { ApiError } from "../lib/api";
import {
  crmApi,
  estados,
  prioridades,
  type EstadoDaTarefa,
  type PessoaDoCrm,
  type Prioridade,
  type Tarefa,
} from "../lib/crmApi";
import { ModalDoPainel } from "./ModalDoPainel";

function mensagemDoErro(err: unknown, padrao: string): string {
  if (err instanceof ApiError && err.message) return err.message;
  return padrao;
}

export function FormularioDeTarefa({
  pessoas,
  edicao,
  perfil,
  perfis = [],
  gruposPermitidos,
  responsavelInicial,
  estadoInicial = "a_fazer",
  onFechar,
  onCriada,
}: {
  edicao?: Tarefa;
  pessoas?: PessoaDoCrm[];
  perfis?: { id: string; name: string }[];
  gruposPermitidos?: string[];
  responsavelInicial?: string;
  perfil?: { id: string; nome: string };
  estadoInicial?: EstadoDaTarefa;
  onFechar: () => void;
  onCriada: (tarefa: Tarefa) => void;
}) {
  const [titulo, setTitulo] = useState(edicao?.titulo ?? "");
  const [descricao, setDescricao] = useState(edicao?.descricao ?? "");
  const [estado, setEstado] = useState<EstadoDaTarefa>(edicao?.estado ?? estadoInicial);
  const [prioridade, setPrioridade] = useState<Prioridade>(edicao?.prioridade ?? "media");
  const [prazo, setPrazo] = useState(edicao?.prazo ?? "");
  const [responsavel, setResponsavel] = useState(edicao?.responsavel?.id ?? responsavelInicial ?? "");
  const [mostrarEquipe, setMostrarEquipe] = useState(!!edicao?.mostrar_equipe);
  const [perfilId, setPerfilId] = useState(perfil?.id ?? "");
  const [grupos, setGrupos] = useState(readGroups);
  const [escolha, setEscolha] = useState(() => gruposPermitidos?.length === 1 ? JSON.stringify([gruposPermitidos[0], null]) : "");
  const salvo = edicao?.links.find(link => link.kind === "grupo");
  const destino = salvo?.ref_id ?? (perfil && grupos.membership[perfil.id]
    ? JSON.stringify([grupos.membership[perfil.id], grupos.subdivisionMembership[perfil.id] ?? null])
    : escolha);
  const [grupo, subgrupo] = destino ? JSON.parse(destino) as [string, string | null] : ["", null];
  const disponiveis = perfis.filter(item => !grupo || (grupos.membership[item.id] === grupo
    && (!subgrupo || grupos.subdivisionMembership[item.id] === subgrupo)));
  const perfilSelecionado = perfil?.id ?? (disponiveis.some(item => item.id === perfilId) ? perfilId : "");
  useEffect(() => {
    const atualizar = () => setGrupos(readGroups());
    window.addEventListener(groupsChanged, atualizar);
    return () => window.removeEventListener(groupsChanged, atualizar);
  }, []);

  const [carregadas, setCarregadas] = useState<PessoaDoCrm[]>([]);
  const lista = pessoas ?? carregadas;
  const [erro, setErro] = useState("");
  const [salvando, setSalvando] = useState(false);

  useEffect(() => {
    if (pessoas) return;
    crmApi.listarPessoas()
      .then((resposta) => setCarregadas(resposta.itens.filter((pessoa) => pessoa.ativo)))
      .catch(() => setCarregadas([]));
  }, [pessoas]);

  async function enviar(evento: FormEvent<HTMLFormElement>) {
    evento.preventDefault();
    const alvo = titulo.trim();
    if (!alvo) { setErro("Informe o título da tarefa."); return; }
    setSalvando(true);
    try {
      const valores = {
        titulo: alvo,
        mostrar_equipe: mostrarEquipe,
        descricao: descricao.trim() || (edicao ? "" : undefined),
        estado,
        prioridade,
        prazo: prazo || null,
        responsavel_id: responsavel || null,
      };
      const tarefa = edicao ? await crmApi.atualizarTarefa(edicao.id, valores) : await crmApi.criarTarefa({
        ...valores,
        destino: grupo ? { grupo, subgrupo } : undefined,
        links: perfilSelecionado ? [{ kind: "perfil", ref_id: perfilSelecionado }] : undefined,
      });
      onCriada(tarefa);
    } catch (err) {
      setErro(mensagemDoErro(err, "Não consegui salvar a tarefa."));
    } finally {
      setSalvando(false);
    }
  }

  return (
    <ModalDoPainel title={edicao ? "Editar tarefa" : perfil ? `Nova tarefa para ${perfil.nome}` : "Nova tarefa"} onClose={() => { if (!salvando) onFechar(); }} className="modal-equipe modal-tarefa">
      <form onSubmit={enviar}>
        <div className="corpo-modal campos-modal">
          {perfil && !edicao && <p className="info-painel">Esta tarefa fica ligada ao perfil <strong>{perfil.nome}</strong>.</p>}
          <label><span className="label">Título</span>
            <input className="input" placeholder="O que deve ser feito?" value={titulo} required maxLength={200} onChange={e => setTitulo(e.target.value)} />
          </label>
          <div className="dupla-campos">
            <label><span className="label">Grupo</span>
              <select className="input" value={destino} disabled={!!perfil || !!edicao} required={!!gruposPermitidos}
                onChange={e => { setEscolha(e.target.value); setPerfilId(""); }}>
                <option value="">{gruposPermitidos ? "Selecione um grupo" : "Todos os grupos"}</option>
                {salvo || perfil ? destino && <option value={destino}>{[grupo, subgrupo].filter(Boolean).join(" / ")}</option>
                  : grupos.groups.filter(nome => !gruposPermitidos || gruposPermitidos.includes(nome)).map(nome => (
                    <optgroup key={nome} label={nome}>
                      {!grupos.somenteSubgrupos?.includes(nome) && <option value={JSON.stringify([nome, null])}>{nome}</option>}
                      {(grupos.subdivisions[nome] ?? []).map(sub => (
                        <option key={sub} value={JSON.stringify([nome, sub])}>{nome} / {sub}</option>
                      ))}
                    </optgroup>
                  ))}
              </select>
            </label>
            <label><span className="label">Perfil</span>
              <select className="input" value={perfilSelecionado} disabled={!!perfil || !!edicao} onChange={e => setPerfilId(e.target.value)}>
                {perfil ? <option value={perfil.id}>{perfil.nome}</option> : <>
                  <option value="">Sem perfil</option>
                  {disponiveis.map(item => <option key={item.id} value={item.id}>{item.name}</option>)}
                </>}
              </select>
            </label>
            <label><span className="label">Prazo</span>
              <input className="input" type="date" value={prazo} onChange={e => setPrazo(e.target.value)} />
            </label>
            <label><span className="label">Etapa</span>
              <select className="input" value={estado} onChange={e => setEstado(e.target.value as EstadoDaTarefa)}>
                {estados.map(item => <option key={item.valor} value={item.valor}>
                  {item.valor === "fazendo" ? "Em andamento" : item.valor === "feito" ? "Concluída" : item.rotulo}
                </option>)}
              </select>
            </label>
          </div>
          <label><span className="label">Responsável</span>
            <select className="input" value={responsavel} onChange={e => setResponsavel(e.target.value)}>
              <option value="">Sem responsável</option>
              {lista.map(p => <option key={p.id} value={p.id}>{p.nome}</option>)}
            </select>
          </label>
          <button type="button" role="switch" aria-checked={mostrarEquipe}
            className="flex w-full items-center justify-between gap-3 rounded-[8px] py-1 text-left text-sm text-[#303643]"
            onClick={() => setMostrarEquipe(!mostrarEquipe)}>
            Mostrar para todos os membros
            <span aria-hidden="true" className={`flex h-6 w-11 items-center rounded-full px-0.5 transition-colors ${mostrarEquipe ? "bg-[#0672ea]" : "bg-[#bbc1ca]"}`}>
              <span className={`size-5 rounded-full bg-white shadow-sm transition-transform ${mostrarEquipe ? "translate-x-5" : ""}`} />
            </span>
          </button>
          <details>
            <summary>Descrição e prioridade<ChevronDown size={16} aria-hidden="true" /></summary>
            <label><span className="label">Descrição</span>
              <textarea className="input min-h-20" value={descricao} maxLength={5000} onChange={e => setDescricao(e.target.value)} />
            </label>
            <label><span className="label mt-3">Prioridade</span>
              <select className="input" value={prioridade} onChange={e => setPrioridade(e.target.value as Prioridade)}>
                {prioridades.map(item => <option key={item.valor} value={item.valor}>{item.rotulo}</option>)}
              </select>
            </label>
          </details>
          {erro && <p role="alert" className="text-[13px] text-[#bf3854]">{erro}</p>}
        </div>
        <footer className="rodape-modal">
          <button type="button" className={tema.botaoSecundario} disabled={salvando} onClick={onFechar}>Cancelar</button>
          <button type="submit" className={tema.botaoPrimario} disabled={salvando}><Save size={16} aria-hidden="true" />Salvar tarefa</button>
        </footer>
      </form>
    </ModalDoPainel>
  );
}
