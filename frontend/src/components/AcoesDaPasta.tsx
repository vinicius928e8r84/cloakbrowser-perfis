import { Pencil, Trash2, UserPlus } from "lucide-react";
import { useEffect, useState } from "react";
import { crmApi, type PessoaDoCrm } from "../lib/crmApi";
import { adicionarPessoaAoGrupo, gerenciarPasta, readGroups, type PermissaoDePerfis } from "../lib/localGroups";
import { tema } from "../lib/temaClocap";
import { MenuDeAcoes } from "./MenuDeAcoes";
import { ModalDoPainel } from "./ModalDoPainel";
import { PermissaoDosPerfis } from "./PermissaoDosPerfis";

type Acao = "editar" | "membros" | "excluir";
type Props = { grupo: string; sub: string | null };

export function AcoesDaPasta({ grupo, sub }: Props) {
  const [acao, abrir] = useState<Acao | null>(null);
  const caminho = [grupo, sub].filter(Boolean).join(" / ");
  return <>
    <MenuDeAcoes rotulo={"Ações de " + caminho} itens={[
      { title: "Editar", icon: Pencil, action: () => abrir("editar") },
      { title: "Adicionar membro", icon: UserPlus, action: () => abrir("membros") },
      { title: "Excluir", icon: Trash2, perigo: true, separador: true, action: () => abrir("excluir") },
    ]} />
    {acao && <DialogoDaPasta grupo={grupo} sub={sub} acao={acao} fechar={() => abrir(null)} />}
  </>;
}

function DialogoDaPasta({ grupo, sub, acao, fechar }: Props & { acao: Acao; fechar: () => void }) {
  const [nome, setNome] = useState(sub ?? grupo);
  const [destino, setDestino] = useState("");
  const [pessoa, setPessoa] = useState("");
  const [permissao, setPermissao] = useState<PermissaoDePerfis>("ver");
  const [amigos, setAmigos] = useState<PessoaDoCrm[]>([]);
  const [pessoas, setPessoas] = useState<PessoaDoCrm[]>([]);
  const [ocupado, aguardar] = useState(false);
  const [erro, avisar] = useState("");
  const dados = readGroups();
  const lista = dados.members[grupo] ?? [];
  const membros = lista.filter(m => sub ? m.subgrupos?.includes(sub) || m.raiz !== false : m.raiz !== false);
  const disponiveis = amigos.filter(p => p.ativo && !lista.some(m => m.email.toLowerCase() === p.email.toLowerCase()
    && (sub ? m.subgrupos?.includes(sub) : m.raiz !== false)));
  const papel = disponiveis.find(p => p.id === pessoa)?.papel;
  const titulo = acao === "membros" ? "Adicionar membro" : (acao === "editar" ? "Editar " : "Excluir ") + (sub ? "pasta" : "grupo");
  const temPerfis = Object.entries(dados.membership).some(([id, g]) => g === grupo && (!sub || dados.subdivisionMembership[id] === sub));
  const destinos = dados.groups.flatMap(g =>
    (dados.subdivisions[g] ?? []).filter(s => grupo !== g || (sub && s !== sub)).map(s => [g, s]));
  useEffect(() => {
    if (acao !== "membros") return;
    let ativo = true;
    Promise.all([crmApi.listarPessoas("amigos"), crmApi.listarPessoas("membros")])
      .then(([amizades, vinculados]) => {
        if (!ativo) return;
        setAmigos(amizades.itens);
        setPessoas(vinculados.itens);
      })
      .catch(e => { if (ativo) avisar(e.message); });
    return () => { ativo = false; };
  }, [acao]);
  async function executar(operacao: () => Promise<void>) {
    aguardar(true);
    avisar("");
    try { await operacao(); if (acao !== "membros") fechar(); else { setPessoa(""); setPermissao("ver"); } }
    catch (e) { avisar(e instanceof Error ? e.message : "Não foi possível salvar."); }
    finally { aguardar(false); }
  }
  return <ModalDoPainel title={titulo} tamanho={acao === "membros" ? "padrao" : "compacto"} onClose={() => { if (!ocupado) fechar(); }}>
    <form onSubmit={e => {
      e.preventDefault();
      void executar(() => acao === "membros" ? adicionarPessoaAoGrupo(pessoa, grupo, sub, papel === "leitor" ? "ver" : permissao)
        : gerenciarPasta({ grupo, sub, acao, nome, destino: destino ? JSON.parse(destino) : undefined }));
    }}>
      <div className="corpo-modal grid gap-4">
        {(acao !== "editar" || sub) && <p className="ui-contexto-ajuste">{[grupo, sub].filter(Boolean).join(" / ")}</p>}
        {acao === "editar" && <label className={tema.rotulo}>Nome<input required maxLength={80} className={tema.campo} value={nome} onChange={e => setNome(e.target.value)} /></label>}
        {acao === "excluir" && <>
          <p>{sub ? "Excluir esta pasta e seus vínculos de membros?" : "Excluir este grupo, suas pastas e os vínculos de membros?"}</p>
          {temPerfis && <label className={tema.rotulo}>Mover os perfis para
            <select required className={tema.campo} value={destino} onChange={e => setDestino(e.target.value)}>
              <option value="">{destinos.length ? "Selecione uma pasta" : "Crie outra pasta para receber os perfis"}</option>
              {destinos.map(d => <option key={JSON.stringify(d)} value={JSON.stringify(d)}>{d.join(" / ")}</option>)}
            </select></label>}
        </>}
        {acao === "membros" && <>
          <label className={tema.rotulo}>Pessoa<select required className={tema.campo} value={pessoa} onChange={e => { setPessoa(e.target.value); setPermissao("ver"); }}>
            <option value="">{disponiveis.length ? "Selecione um amigo" : "Nenhum amigo disponível"}</option>
            {disponiveis.map(p => <option key={p.id} value={p.id}>{p.nome} ({p.email})</option>)}
          </select></label>
          {!disponiveis.length && <p className="ui-contexto-ajuste">Adicione amigos em Configurações → Amigos.</p>}
          <PermissaoDosPerfis valor={permissao} mudar={setPermissao} papel={papel} pasta={!!sub} />
          <section className="space-y-2"><h3 className="ui-subtitulo-ajuste">Membros atuais</h3>
            {!membros.length && <p className="ui-contexto-ajuste">Nenhum membro.</p>}
            {!!membros.length && <div className="ui-lista">
              {membros.map(m => {
                const nomeDoMembro = [...pessoas, ...amigos].find(p => p.email === m.email)?.nome || m.email;
                const herdado = sub && m.raiz !== false && !m.subgrupos?.includes(sub);
                return <div key={m.email} className="ui-linha justify-between">
                  <span className="min-w-0 break-all">{nomeDoMembro}</span>
                  {!herdado && (sub || m.role !== "Dono") && <MenuDeAcoes rotulo={"Opções de " + nomeDoMembro} desativado={ocupado} itens={[
                    { title: "Remover", icon: Trash2, perigo: true,
                      action: () => executar(() => gerenciarPasta({ grupo, sub, acao: "remover", email: m.email })) },
                  ]} />}
                </div>;
              })}
            </div>}
          </section>
        </>}
        {erro && <p role="alert" className="text-red-700">{erro}</p>}
      </div>
      <footer className="rodape-modal">
        <button type="button" disabled={ocupado} className={tema.botaoSecundario} onClick={fechar}>Cancelar</button>
        <button type="submit" className={acao === "excluir" ? tema.botaoPerigo : tema.botaoPrimario} disabled={ocupado || (acao === "membros" && !pessoa) || (acao === "editar" && !nome.trim()) || (acao === "excluir" && temPerfis && !destino)}>
          {acao === "membros" ? "Adicionar" : acao === "editar" ? "Salvar" : "Excluir"}
        </button>
      </footer>
    </form>
  </ModalDoPainel>;
}
