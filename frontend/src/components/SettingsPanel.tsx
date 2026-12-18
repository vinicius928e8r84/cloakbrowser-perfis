import { Amigos } from "./Amigos";
import { ModalDoPainel } from "./ModalDoPainel";
import { useConfirmacao } from "./useConfirmacao";
import { usePaginaAtual } from "../hooks/usePaginaAtual";
import { useEffect, useState, type ReactNode } from "react";
import { BrainCircuit, CreditCard, Flame, Folders, KeyRound, Loader2, LogOut, Package, UsersRound, UserRound } from "lucide-react";
import { api, type ManagerSettings, type SystemStatus } from "../lib/api";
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
  permiteTailscale?: boolean;
  demonstraSoftwareAdmin?: boolean;
  inline?: boolean;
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
  { id: "software", label: "Software", Icon: Package },
  { id: "faturamento", label: "Faturamento", Icon: CreditCard },
  { id: "grupos", label: "Grupos", Icon: Folders },
  { id: "amigos", label: "Amigos", Icon: UsersRound },
  { id: "apis", label: "APIs", Icon: KeyRound },
  { id: "modelos", label: "Modelos", Icon: BrainCircuit },
  { id: "aquecimento", label: "Aquecimento", Icon: Flame },
] as const;
type Section = typeof SECTIONS[number]["id"];

const MAC_NAME_MAX = 60;

export function SettingsPanel({ onClose, onSaved, inline, grupos, status, onQuit, onLogout, totalPerfis, gerenciaSistema = true, permiteTailscale = false, demonstraSoftwareAdmin = false }: SettingsPanelProps) {
  const { confirmar, dialogo } = useConfirmacao();
  const [novaChave, setNovaChave] = useState("");
  const [licenca, setLicenca] = useState(false);
  const [pasta, setPasta] = useState(false);
  const [secaoSelecionada, setSection] = usePaginaAtual<Section>("configuracao", demonstraSoftwareAdmin ? "software" : "usuario",
    (v): v is Section => SECTIONS.some(item => item.id === v));
  const { plano } = usePlano();
  const permitidas = plano === "essencial" ? ["usuario", "faturamento", "amigos", "software"] : ["usuario", "faturamento", "grupos", "amigos", "software"];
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
  const salvar = section === "software" && gerenciaSistema && <button type="button" onClick={handleSave} disabled={saving || !current} className={tema.botaoPrimario}>
    {saving && <Loader2 size={16} className="animate-spin" />}
    {saving ? "Aplicando…" : "Salvar"}
  </button>;
  const conteudo = <>
    <div className="grade-ajustes">
      <nav aria-label="Seções das configurações">
        <select className="ui-campo ajuste-compacto" aria-label="Seção das configurações" value={section}
          onChange={event => abrirSecao(event.target.value as Section)}>
          {secoes.map(({ id, label }) => <option key={id} value={id}>{label}</option>)}
        </select>
        {secoes.map(({ id, label, Icon }) => (
          <button key={id} onClick={event => { abrirSecao(id); event.currentTarget.scrollIntoView?.({ block: "nearest", inline: "nearest" }); }} aria-current={section === id ? "page" : undefined}>
            <Icon size={17} aria-hidden="true" />{label}
          </button>
        ))}
        {onLogout && <button type="button" aria-haspopup="dialog" onClick={sair} disabled={saindo}>
          <LogOut size={17} />{saindo ? "Saindo…" : "Sair"}
        </button>}
      </nav>
      <div className="ui-ajustes space-y-5">
        {error && <p role="alert" className="text-sm text-red-400">{error}</p>}
        {section === "usuario" && <GestaoDeUsuarios />}
        {section === "faturamento" && <Faturamento comparar={compararPlanos} abrir={() => setCompararPlanos(true)} voltar={() => setCompararPlanos(false)} />}
        {section === "grupos" && <section className="ajustes-grupos">{grupos}</section>}
        {section === "amigos" && <Amigos />}
        {section === "apis" && <CredenciaisDasApis />}
        {section === "modelos" && <ModelosDaIa />}
        {section === "software" && <>
          {demonstraSoftwareAdmin && <p className="ui-contexto-ajuste">Visão Admin de demonstração · Dados fictícios</p>}
          <Compartilhamento
            permiteTailscale={permiteTailscale}
            demonstracao={demonstraSoftwareAdmin}
            online={!!status}
            onQuit={gerenciaSistema ? onQuit : undefined}
            esteMac={
              <section className="space-y-3" aria-labelledby="software-este-mac">
                <h2 id="software-este-mac" className="ui-titulo-ajuste">Este Mac</h2>
                <div className="ui-lista">
                  <div className="dupla-campos ui-conteudo-ajuste">
                    <label><span className="label">Nome do computador</span>
                      <input className="input" maxLength={MAC_NAME_MAX} autoComplete="off" disabled={!current || saving || !gerenciaSistema}
                        value={macName} onChange={e => setMacName(e.target.value)} placeholder={current?.mac_name_default ?? ""} />
                    </label>
                    <label><span className="label">Licença do CloakBrowser</span>
                      <input id="license-key" className="input" type="password" autoComplete="off" spellCheck={false} disabled={!current || saving || !gerenciaSistema}
                        value={licenseKey} onChange={e => setLicenseKey(e.target.value)}
                        placeholder={current?.license_key_set ? current.license_key_masked ?? "Chave configurada" : "Informe a chave de licença"} />
                    </label>
                  </div>
                  <div className="ui-linha">
                    <span className="flex-1">
                      {ativa ? "Licença ativa" : !current ? "Verificando licença…" : current.license_key_set ? "Chave configurada" : "Sem chave configurada"}
                      {status && <small>{status.running_count === 1 ? "1 sessão em uso" : status.running_count + " sessões em uso"}</small>}
                    </span>
                    {gerenciaSistema && <button className={tema.botaoSecundario} aria-haspopup="dialog" onClick={() => { setNovaChave(""); setLicenca(true); }}>Gerenciar</button>}
                  </div>
                </div>
                {licenca && <ModalDoPainel tamanho="compacto" title="Licença do navegador" onClose={() => { if (!saving) setLicenca(false); }}>
                  <div className="corpo-modal campos-modal">
                    <label><span className="label">Substituir licença</span>
                      <input type="password" autoComplete="off" spellCheck={false} className="input" value={novaChave}
                        disabled={saving} onChange={e => setNovaChave(e.target.value)} placeholder="Informe a chave de licença" />
                    </label>
                    <div className="flex flex-wrap items-center justify-between gap-3">
                      <a href="https://cloakbrowser.dev/free" target="_blank" rel="noreferrer" className="text-(--ui-link)">Pegar uma chave grátis</a>
                      {current?.license_key_set && <button type="button" className="text-(--ui-destrutivo)" onClick={handleClearKey} disabled={saving}>Remover chave</button>}
                    </div>
                    {error && <p role="alert" className="text-sm text-red-700">{error}</p>}
                  </div>
                  <footer className="rodape-modal">
                    <button className={tema.botaoSecundario} disabled={saving} onClick={() => setLicenca(false)}>Cancelar</button>
                    <button className={tema.botaoPrimario} disabled={saving || !novaChave.trim()} onClick={handleSave}>Salvar</button>
                  </footer>
                </ModalDoPainel>}
              </section>
            }
            armazenamento={
              <section className="space-y-3" aria-labelledby="software-armazenamento">
                <h2 id="software-armazenamento" className="ui-titulo-ajuste">Armazenamento</h2>
                <div className="ui-lista">
                  <div className="ui-linha">
                    <span className="flex-1">Pasta de dados<small className="select-all">{current?.data_dir ?? "…"}</small></span>
                    {gerenciaSistema && <button className={tema.botaoSecundario} aria-haspopup="dialog" onClick={() => setPasta(true)}>Mover pasta</button>}
                  </div>
                  <div className="ui-linha">
                    <span>Dados locais<small>Perfis e anexos</small></span>
                    {totalPerfis !== undefined && <span className="ml-auto">{totalPerfis === 1 ? "1 perfil" : totalPerfis + " perfis"}</span>}
                  </div>
                </div>
                {pasta && <PastaDeDados fechar={() => setPasta(false)} />}
              </section>
            }
          />
        </>}
        {section === "aquecimento" && <div className="bloco-painel"><ListasDeAquecimento /></div>}
      </div>
    </div>
    {dialogo}
  </>;

  if (inline) return <div className="pagina-painel ajustes-painel">
    <header className="titulo-painel">
      <h1>Configurações</h1>
      {salvar}
    </header>
    {conteudo}
  </div>;
  return <ModalDoPainel tamanho="amplo" title="Configurações" onClose={onClose}>
    <div className="corpo-modal ajustes-painel">{conteudo}</div>
    {salvar && <footer className="rodape-modal">
      <button type="button" className={tema.botaoSecundario} onClick={onClose} disabled={saving}>Cancelar</button>
      {salvar}
    </footer>}
  </ModalDoPainel>;
}
