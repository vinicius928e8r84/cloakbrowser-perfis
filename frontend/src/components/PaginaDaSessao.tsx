import { Archive, ArrowLeft, LockKeyhole, Maximize2, Minimize2, Monitor, Eye } from "lucide-react";
import { useState, type ReactNode } from "react";
import type { Profile } from "../lib/api";
import { readGroups } from "../lib/localGroups";
import { tema } from "../lib/temaClocap";
import { Etiqueta } from "./LinhaDaHome";
import { UsoDoPerfil } from "./UsoDoPerfil";
import { ProgressoAgente } from './ProgressoAgente';
import { ArchivedProfileDetail } from "./ArchivedProfile";

interface Props {
  perfil: Profile;
  voltar: () => void;
  editar: () => void;
  acoes: ReactNode;
  children: ReactNode;
}

export function PaginaDaSessao({ perfil, voltar, editar, acoes, children }: Props) {
  const [ampliado, ampliar] = useState(false);
  const grupos = readGroups();
  const grupo = [grupos.membership[perfil.id], grupos.subdivisionMembership[perfil.id]].filter(Boolean).join(" / ") || "Sem grupo";
  const lixeira = Boolean(perfil.archived_at);
  const travado = Boolean(perfil.trava);
  const aberto = perfil.status === "running";
  const Icon = lixeira ? Archive : travado ? LockKeyhole : Monitor;
  const fase = perfil.modo_agente === 'manual' ? 'Controle temporário' : perfil.modo_agente === 'aguardando' ? 'Aguardando você' : 'Sessão do agente';
  const estado = lixeira ? "Arquivado" : travado ? "Somente leitura" : perfil.agente_interno ? fase : aberto ? "Aberto" : "Fechado";
  const Ampliar = ampliado ? Minimize2 : Maximize2;
  return <div className="pagina-painel sessao-painel">
    <header className="titulo-painel">
      <div className="acoes-painel">
        <button type="button" aria-label="Voltar" className={tema.botaoIcone} onClick={voltar}><ArrowLeft size={18} /></button>
        <h1>{perfil.name}</h1>
        <span className="estado-loja" data-etapa={aberto && !travado ? "ready" : ""}>{estado}</span>
      </div>
      <div className="acoes-painel">
        {!lixeira && !travado && <button className={tema.botaoSecundario} onClick={editar}><Eye size={16} />Ver perfil</button>}
        {acoes}
      </div>
    </header>
    <div className={ampliado ? "" : "divisao-painel"}>
      <div className="min-w-0">
        <section className="janela-perfil">
          <div className="cabecalho-janela">
            <span aria-hidden="true" />
            <div><LockKeyhole size={13} /><span className="truncate">{perfil.name}</span></div>
            <button type="button" className={tema.botaoIcone} aria-label={ampliado ? "Reduzir visualização" : "Ampliar visualização"}
              onClick={() => ampliar(!ampliado)}><Ampliar size={16} /></button>
          </div>
          <div className="conteudo-janela">
            {!lixeira && !travado && aberto ? children : <div className="estado-janela">
              <Icon size={34} strokeWidth={1.5} />
              <h2>{lixeira ? "Perfil na lixeira" : travado ? "Perfil em uso" : "Perfil fechado"}</h2>
              <p>{lixeira ? "Restaure o perfil para voltar a usá-lo." : travado
                ? "O perfil está aberto em outro dispositivo. Você pode consultar as informações enquanto ele estiver em uso."
                : "Use o botão Abrir perfil para iniciar o perfil."}</p>
            </div>}
          </div>
        </section>
        {lixeira ? <ArchivedProfileDetail profile={perfil} /> :
          <div className="uso-sessao"><UsoDoPerfil profileId={perfil.id} status={perfil.status} /></div>}
      </div>
      {!ampliado && <aside className="space-y-[18px]">
        <section className="bloco-painel">
          <h2>Perfil</h2>
          {!!perfil.tags.length && <div className="acoes-painel mt-4">{perfil.tags.map(tag =>
            <Etiqueta {...tag} key={tag.tag} />)}</div>}
          <div className="linha-painel"><span>Conexão<small>{perfil.proxy ? "Proxy configurada" : "Conexão direta"}</small></span></div>
          <div className="linha-painel"><span>Grupo<small>{grupo}</small></span></div>
          <div className="linha-painel"><span>Descrição<small>{perfil.notes?.trim() || "Sem descrição"}</small></span></div>
        </section>
        {!lixeira && !travado && <section className="bloco-painel">
          <h2>Sessão</h2>
          {perfil.agente_interno ? <p className="mt-4">Interagir pausa o agente. Use “Liberar para o agente” para permitir a reconexão. “Abrir perfil” encerra a sessão interna.</p> : <div role="group" aria-label="Visualização" className="segmentos ui-segmentado mt-4">
            <span aria-current={perfil.viewer_mode !== "vnc"}>Neste Mac</span>
            <span aria-current={perfil.viewer_mode === "vnc"}>Remota</span>
          </div>}
          <div className="linha-painel justify-between">Salvar prévia<span>{perfil.agente_interno ? 'Não nesta sessão' : perfil.capture_preview ? 'Sim' : 'Não'}</span></div>
          <div className="linha-painel justify-between">Restaurar sessão<span>{perfil.restore_session ? "Sim" : "Não"}</span></div>
        </section>}
        {perfil.agente_interno && !travado && !lixeira && <ProgressoAgente key={perfil.id} id={perfil.id} />}
      </aside>}
    </div>
  </div>;
}
