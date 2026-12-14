import { useEffect, useState } from "react";
import { Activity, Monitor, Power, Settings } from "lucide-react";
import { api, type ManagerSettings, type SystemStatus } from "../lib/api";
import { tema } from "../lib/temaClocap";
import { ModalDoPainel } from "./ModalDoPainel";

interface Props {
  status: SystemStatus;
  onClose: () => void;
  onSettings: () => void;
  onQuit: () => void;
}

export function StatusDoSistema({ status, onClose, onSettings, onQuit }: Props) {
  const [atual, setAtual] = useState(status);
  const [ajustes, setAjustes] = useState<ManagerSettings>();
  const [erro, setErro] = useState(false);
  useEffect(() => {
    let ativo = true;
    api.getStatus().then(info => { if (ativo) setAtual(info); }).catch(() => { if (ativo) setErro(true); });
    api.getSettings().then(info => { if (ativo) setAjustes(info); }).catch(() => {});
    return () => { ativo = false; };
  }, []);
  return <ModalDoPainel title="Sistema" onClose={onClose}>
    <div className="corpo-modal">
      <div className="linha-painel">
        <span className="icone-tile" data-cor={erro ? 3 : 2}><Activity size={20} /></span>
        <span>{erro ? "Não foi possível atualizar o estado" : "Sistema online"}
          <small>{atual.running_count ?? 0} em execução · {atual.profiles_total ?? 0} perfis</small>
        </span>
      </div>
      <div className="linha-painel">
        <span className="icone-tile"><Monitor size={20} /></span>
        <span>{ajustes?.mac_name || ajustes?.mac_name_default || (atual.host_os === "macos" ? "Este Mac" : "Dispositivo")}
          <small>{atual.viewer_mode === "vnc" ? "Visualização remota" : "Visualização local"}</small>
        </span>
      </div>
      {atual.binary_version && <div className="linha-painel justify-between">Versão do navegador<span>{atual.binary_version}</span></div>}
      {atual.license_tier && <div className="linha-painel justify-between">Licença<span>{atual.license_tier === "none" ? "Sem licença" : atual.license_tier.toUpperCase()}</span></div>}
      {atual.windows_fonts_complete === false && <p className="text-amber-700">Fontes incompletas</p>}
    </div>
    <footer className="rodape-modal">
      <button className={tema.botaoSecundario + " mr-auto"} onClick={() => { onClose(); onQuit(); }}><Power size={16} />Encerrar</button>
      <button className={tema.botaoPrimario} onClick={() => { onClose(); onSettings(); }}><Settings size={16} />Configurações</button>
    </footer>
  </ModalDoPainel>;
}
