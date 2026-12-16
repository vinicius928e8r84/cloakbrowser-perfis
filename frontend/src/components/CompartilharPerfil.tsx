import { useEffect, useState } from "react";
import { readGroups } from "../lib/localGroups";
import { request } from "../lib/api";
import { crmApi, type PessoaDoCrm } from "../lib/crmApi";
import { tema } from "../lib/temaClocap";
import { ModalDoPainel } from "./ModalDoPainel";
import { PermissoesDoPerfil } from "./PermissoesDoPerfil";

type Grupo = { id: string; nome: string; nivel: string };
type Acesso = { pessoa_id: string; nome: string; nivel: string };
export function CompartilharPerfil({ id, nome, fechar }: { id: string; nome: string; fechar: () => void }) {
  if (import.meta.env.VITE_PREVIA_PERMISSOES === "1") {
    return <PermissoesDoPerfil nome={nome} fechar={fechar} destinos={[
      { id: "pessoa-demo", nome: "Pessoa · Membro de teste" },
      { id: "grupo-demo", nome: "Grupo · Operações de teste" },
    ]} />;
  }
  return <CompartilhamentoAtual id={id} nome={nome} fechar={fechar} />;
}

function CompartilhamentoAtual({ id, nome, fechar }: { id: string; nome: string; fechar: () => void }) {
  const url = "/api/profiles/" + encodeURIComponent(id) + "/acesso";
  const [tipo, setTipo] = useState<"grupo" | "pessoa">("pessoa");
  const [grupos, setGrupos] = useState<Grupo[]>([]);
  const local = readGroups();
  const destinos = local.groups.filter(nome => !local.somenteSubgrupos?.includes(nome));
  const [pessoas, setPessoas] = useState<PessoaDoCrm[]>([]);
  const [acessos, setAcessos] = useState<Acesso[]>([]);
  const [pessoa, escolher] = useState("");
  const [nivel, setNivel] = useState("ver");
  const [ocupado, aguardar] = useState(true);
  const [erro, avisar] = useState("");
  useEffect(() => {
    let ativo = true;
    Promise.all([crmApi.listarPessoas("amigos"), request<{itens: Acesso[]; grupos: Grupo[]}>(url)])
      .then(([usuarios, dados]) => {
        if (!ativo) return;
        setPessoas(usuarios.itens);
        setAcessos(dados.itens); setGrupos(dados.grupos);
      }).catch(e => { if (ativo) avisar(e.message); }).finally(() => { if (ativo) aguardar(false); });
    return () => { ativo = false; };
  }, [url]);
  async function salvar(remover?: string, alvo = tipo) {
    aguardar(true); avisar("");
    try {
      if (alvo === "grupo") {
        const dados = await request<{grupos: Grupo[]}>(url.replace(/acesso$/, "acesso-grupo"), {
          method: "PUT", body: JSON.stringify(remover ? {revogar: true, equipe_id: remover} : {grupo: pessoa, nivel}),
        });
        setGrupos(dados.grupos);
      } else if (remover) {
        await request(url + "/" + encodeURIComponent(remover), { method: "DELETE" });
        setAcessos(atuais => atuais.filter(a => a.pessoa_id !== remover));
      } else {
        const dados = await request<{ itens: Acesso[] }>(url, {
          method: "POST", body: JSON.stringify({ pessoa_id: pessoa, nivel }),
        });
        setAcessos(dados.itens);
      }
      escolher("");
    } catch (e) { avisar(e instanceof Error ? e.message : "Não foi possível salvar o acesso."); }
    finally { aguardar(false); }
  }
  return <ModalDoPainel title="Compartilhar perfil" onClose={fechar}>
    <div className="corpo-modal campos-modal">
      <strong>{nome}</strong>
      {destinos.length > 0 && <label className="label">Compartilhar com<select className="input mt-1" value={tipo}
        onChange={e => { setTipo(e.target.value === "grupo" ? "grupo" : "pessoa"); escolher(""); }}>
        <option value="pessoa">Pessoa</option><option value="grupo">Grupo</option>
      </select></label>}
      <label className="label">{tipo === "pessoa" ? "Pessoa" : "Grupo"}<select className="input mt-1" value={pessoa} onChange={e => escolher(e.target.value)}>
        <option value="">{tipo === "grupo" ? "Selecione um grupo" : "Selecione um amigo"}</option>{tipo === "grupo" ? destinos.map(g => <option key={g}>{g}</option>) : pessoas.map(p => <option key={p.id} value={p.id}>{p.nome}</option>)}
      </select></label>
      {!ocupado && tipo === "pessoa" && !pessoas.length && <p>Adicione amigos em Configurações → Amigos.</p>}
      <label className="label">Permissão<select className="input mt-1" value={nivel} onChange={e => setNivel(e.target.value)}>
        <option value="ver">Ver</option><option value="usar">Usar</option>
      </select></label>
      {acessos.map(a => <div className="flex items-center justify-between gap-3" key={a.pessoa_id}>
        <span>{a.nome} · {a.nivel}</span>
        <button type="button" className={tema.botaoSecundario} disabled={ocupado} onClick={() => void salvar(a.pessoa_id, "pessoa")}>Revogar acesso</button>
      </div>)}
      {grupos.map(g => <div className="flex items-center justify-between gap-3" key={g.id}>
        <span>{g.nome} · {g.nivel}</span>
        <button type="button" className={tema.botaoSecundario} disabled={ocupado} onClick={() => void salvar(g.id, "grupo")}>Revogar acesso</button>
      </div>)}
      {erro && <p role="alert">{erro}</p>}
    </div>
    <footer className="rodape-modal">
      <button type="button" className={tema.botaoSecundario} onClick={fechar}>Cancelar</button>
      <button type="button" className={tema.botaoPrimario} disabled={!pessoa || ocupado} onClick={() => void salvar()}>Compartilhar</button>
    </footer>
  </ModalDoPainel>;
}
