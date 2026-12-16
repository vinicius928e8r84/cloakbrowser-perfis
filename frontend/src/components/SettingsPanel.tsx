import { Amigos } from "./Amigos";
import { ModalDoPainel } from "./ModalDoPainel";
import { useConfirmacao } from "./useConfirmacao";
import { useEffect, useState, type ReactNode } from "react";
import { BrainCircuit, Check, CreditCard, Flame, Folder, FolderInput, Folders, HardDrive, KeyRound, Laptop, Loader2, LogOut, Power, Share2, ShieldCheck, ShieldAlert, UsersRound, UserRound, X } from "lucide-react";
import { api, type ManagerSettings, type SystemStatus } from "../lib/api";
import { VERSAO_DO_MANAGER } from "../lib/versao";
import { PastaDeDados } from "./PastaDeDados";
import { Compartilhamento } from "./Compartilhamento";
import { CredenciaisDasApis } from "./CredenciaisDasApis";
import { GestaoDeUsuarios } from "./GestaoDeUsuarios";
import { ModelosDaIa } from "./ModelosDaIa";
import { ListasDeAquecimento } from "./ListasDeAquecimento";
import { tema } from "../lib/temaClocap";
import { Faturamento } from "./Faturamento";
import { usePlano } from "../lib/planoDaConta";

export interface SettingsPanelProps {
  gerenciaSistema?: boolean;
  inline?: boolean;
  onMinhaConta?: () => void;
  grupos?: ReactNode;
  status?: SystemStatus | null;
  totalPerfis?: number;
  onQuit?: () => void;
  onLogout?: () => Promise<void>;
  onClose: () => void;
  onSaved: (status: SystemStatus) => void;
}

const SECTIONS = [
  { id: "usuario", label: "Usuário", Icon: UserRound },
  { id: "faturamento", label: "Faturamento", Icon: CreditCard },
  { id: "este-mac", label: "Este Mac", Icon: Laptop },
  { id: "grupos", label: "Grupos", Icon: Folders },
  { id: "amigos", label: "Amigos", Icon: UsersRound },
  { id: "apis", label: "APIs", Icon: KeyRound },
  { id: "modelos", label: "Modelos", Icon: BrainCircuit },
  { id: "compartilhamento", label: "Compartilhamento", Icon: Share2 },
  { id: "aquecimento", label: "Aquecimento", Icon: Flame },
] as const;
type Section = typeof SECTIONS[number]["id"];

const MAC_NAME_MAX = 60;

export function SettingsPanel({ onClose, onSaved, onMinhaConta, inline, grupos, status, onQuit, onLogout, totalPerfis, gerenciaSistema = true }: SettingsPanelProps) {
  const { confirmar, dialogo } = useConfirmacao();
  const [novaChave, setNovaChave] = useState("");
  const [licenca, setLicenca] = useState(false);
  const [pasta, setPasta] = useState(false);
  const [secaoSelecionada, setSection] = useState<Section>("usuario");
  const { plano } = usePlano();
  const permitidas = plano === "essencial" ? ["usuario", "faturamento"] : ["usuario", "faturamento", "grupos", "amigos"];
  const section = gerenciaSistema || permitidas.includes(secaoSelecionada) ? secaoSelecionada : "usuario";
  const [compararPlanos, setCompararPlanos] = useState(false);
  const [current, setCurrent] = useState<ManagerSettings | null>(null);
  const [macName, setMacName] = useState("");
  const [licenseKey, setLicenseKey] = useState("");
  const [saving, setSaving] = useState(false);
  const [saindo, setSaindo] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api
      .getSettings()
      .then((s) => {
        setCurrent(s);
        setMacName(s.mac_name);
      })
      .catch((err) =>
        setError(
          err instanceof Error ? err.message : "Não consegui carregar as configurações.",
        ),
      );
  }, []);

  const handleSave = async () => {
    setSaving(true);
    setError(null);
    try {
      // Só manda a licença se a pessoa digitou algo (vazio = deixa a atual) e
      // o nome só se mudou (assim, sem mudar, ele segue o nome do computador).
      const payload: { license_key?: string; mac_name?: string } = {};
      const chave = licenca ? novaChave : licenseKey;
      if (chave.trim()) payload.license_key = chave.trim();
      if (!licenca && current && macName.trim() !== current.mac_name) {
        payload.mac_name = macName.trim();
      }
      const status = await api.updateSettings(payload);
      onSaved(status);
      onClose();
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Não consegui salvar as configurações.",
      );
    } finally {
      setSaving(false);
    }
  };

  const handleClearKey = async () => {
    if (!await confirmar("Remover licença?", "Será necessário configurar outra chave antes de iniciar perfis.", "Remover")) return;
    setSaving(true);
    setError(null);
    try {
      const status = await api.updateSettings({ license_key: "" });
      onSaved(status);
      onClose();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Não consegui remover a chave.");
    } finally {
      setSaving(false);
    }
  };

  async function sair() {
    if (!onLogout || saindo) return;
    if (!await confirmar("Sair da conta?", "Você vai sair da sua conta no Clocap Browser.", "Sair da conta")) return;
    setSaindo(true);
    setError(null);
    try {
      await onLogout();
    } catch {
      setError("Não foi possível encerrar a sessão. Tente novamente.");
    } finally {
      setSaindo(false);
    }
  }

  const ativa = status?.license_tier === "pro" || status?.license_tier === "free";
  const secoes = SECTIONS.filter(item => (gerenciaSistema || permitidas.includes(item.id))
    && (item.id !== "grupos" || grupos));
  function abrirSecao(id: Section) {
    setSection(id);
    setCompararPlanos(false);
  }
  const conteudo = <div className="pagina-painel ajustes-painel">
    <header className="titulo-painel">
      <h1>Configurações</h1>
      <div className="acoes-painel">
        {section === "usuario" && onMinhaConta && <button className={tema.botaoSecundario} onClick={onMinhaConta}><UserRound size={16} />Minha conta</button>}
        {section === "este-mac" && <button onClick={handleSave} disabled={saving || !current} className={tema.botaoPrimario}>
          {saving ? <Loader2 size={16} className="animate-spin" /> : <Check size={17} />}
          {saving ? "Aplicando…" : "Salvar"}
        </button>}
        {!inline && <button className={tema.botaoIcone} title="Fechar" onClick={onClose}><X size={18} /></button>}
      </div>
    </header>
    <div className="grade-ajustes">
      <nav aria-label="Seções das configurações">
        <select className="ui-campo ajuste-compacto" aria-label="Seção das configurações" value={section}
          onChange={event => abrirSecao(event.target.value as Section)}>
          {secoes.map(({ id, label }) => <option key={id} value={id}>{label}</option>)}
        </select>
        {secoes.map(({ id, label, Icon }) => (
          <button key={id} onClick={event => { abrirSecao(id); event.currentTarget.scrollIntoView?.({ block: "nearest", inline: "nearest" }); }} aria-current={section === id ? "page" : undefined}>
            <Icon size={17} />{label}
          </button>
        ))}
        {onLogout && <button type="button" aria-haspopup="dialog" onClick={sair} disabled={saindo}>
          <LogOut size={17} />{saindo ? "Saindo…" : "Sair"}
        </button>}
      </nav>
      <div className="min-w-0 space-y-[18px]">
        {error && <p role="alert" className="text-sm text-red-400">{error}</p>}
        {section === "usuario" && <div className="bloco-painel"><GestaoDeUsuarios /></div>}
        {section === "faturamento" && <Faturamento comparar={compararPlanos} abrir={() => setCompararPlanos(true)} voltar={() => setCompararPlanos(false)} />}
        {section === "grupos" && <section className="bloco-painel ajustes-grupos">{grupos}</section>}
        {section === "amigos" && <Amigos />}
        {section === "apis" && <CredenciaisDasApis />}
        {section === "modelos" && <div className="bloco-painel"><ModelosDaIa /></div>}
        {section === "compartilhamento" && <div className="bloco-painel"><Compartilhamento /></div>}
        {section === "aquecimento" && <div className="bloco-painel"><ListasDeAquecimento /></div>}
        {section === "este-mac" && <>
          <section className="bloco-painel">
            <h2>Este Mac</h2>
            <div className="dupla-campos mt-5">
              <label><span className="label">Nome do computador</span>
                <input className="input" maxLength={MAC_NAME_MAX} autoComplete="off" disabled={!current || saving}
                  value={macName} onChange={e => setMacName(e.target.value)} placeholder={current?.mac_name_default ?? ""} />
              </label>
              <label><span className="label">Licença do CloakBrowser</span>
                <input id="license-key" className="input" type="password" autoComplete="off" spellCheck={false} disabled={!current || saving}
                  value={licenseKey} onChange={e => setLicenseKey(e.target.value)}
                  placeholder={current?.license_key_set ? current.license_key_masked ?? "Chave configurada" : "Informe a chave de licença"} />
              </label>
            </div>
            <div className="linha-painel linha-licenca">
              <span className="icone-tile" data-cor={ativa ? 2 : 3}>
                {ativa ? <ShieldCheck size={19} /> : <ShieldAlert size={19} />}
              </span>
              <span className="flex-1">
                {ativa ? "Licença ativa" : !current ? "Verificando licença…" : current.license_key_set ? "Chave configurada" : "Sem chave configurada"}
                {status && <small>{status.running_count === 1 ? "1 sessão em uso" : status.running_count + " sessões em uso"}</small>}
              </span>
              <button className={tema.botaoSecundario} aria-expanded={licenca} onClick={() => { setNovaChave(""); setLicenca(true); }}>Gerenciar</button>
            </div>
            {licenca && <ModalDoPainel title="Licença do navegador" onClose={() => { if (!saving) setLicenca(false); }}>
              <div className="corpo-modal campos-modal">
                <div className="linha-painel">
                  <KeyRound size={18} />
                  <span>{ativa ? "Licença ativa" : "Licença do navegador"}<small>{status?.running_count ?? 0} sessões em uso</small></span>
                </div>
                <label><span className="label">Substituir licença</span>
                  <input type="password" autoComplete="off" spellCheck={false} className="input" value={novaChave}
                    disabled={saving} onChange={e => setNovaChave(e.target.value)} placeholder="Informe a chave de licença" />
                </label>
                <div className="flex justify-between">
                  <a href="https://cloakbrowser.dev/free" target="_blank" rel="noreferrer" className="text-[#0672ea]">Pegar uma chave grátis</a>
                  {current?.license_key_set && <button type="button" className="text-red-700" onClick={handleClearKey} disabled={saving}>Remover chave</button>}
                </div>
                {error && <p role="alert" className="text-sm text-red-700">{error}</p>}
              </div>
              <footer className="rodape-modal">
                <button className={tema.botaoSecundario} disabled={saving} onClick={() => setLicenca(false)}>Cancelar</button>
                <button className={tema.botaoPrimario} disabled={saving || !novaChave.trim()} onClick={handleSave}>Salvar</button>
              </footer>
            </ModalDoPainel>}
          </section>
          <section className="bloco-painel linhas-ajustes">
            <h2>Armazenamento</h2>
            <div className="linha-painel">
              <span className="icone-tile"><Folder size={20} /></span>
              <span className="flex-1">Pasta de dados<small className="select-all">{current?.data_dir ?? "…"}</small></span>
              <button className={tema.botaoSecundario} aria-expanded={pasta} onClick={() => setPasta(!pasta)}><FolderInput size={16} />Mover pasta</button>
            </div>
            {pasta && <PastaDeDados fechar={() => setPasta(false)} />}
            <div className="linha-painel border-t border-[#ebedf1]">
              <span className="icone-tile" data-cor="1"><HardDrive size={20} /></span>
              <span>Dados locais<small>Perfis e anexos</small></span>
              {totalPerfis !== undefined && <span className="ml-auto">{totalPerfis === 1 ? "1 perfil" : totalPerfis + " perfis"}</span>}
            </div>
          </section>
          <section className="bloco-painel linhas-ajustes">
            <h2>Sistema</h2>
            <div className="linha-painel">
              <img src="/clocap.svg" width="39" height="39" alt="" />
              <span>Clocap Browser<small>Versão <span>{VERSAO_DO_MANAGER}</span></small></span>
              {status && <span className="online-painel ml-auto">Online</span>}
            </div>
            {onQuit && <div className="linha-painel">
              <span className="flex-1">Encerrar o aplicativo<small>Parar o servidor neste Mac.</small></span>
              <button onClick={onQuit} className={tema.botaoSecundario}><Power size={16} />Encerrar</button>
            </div>}
          </section>
        </>}
      </div>
    </div>
    {dialogo}
  </div>;

  if (inline) return conteudo;
  return <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/30 p-4" onClick={onClose}>
    <div role="dialog" aria-modal="true" aria-label="Configurações"
      className="max-h-full w-full max-w-6xl overflow-y-auto rounded-[20px] bg-white shadow-xl" onClick={e => e.stopPropagation()}>
      {conteudo}
    </div>
  </div>;
}
