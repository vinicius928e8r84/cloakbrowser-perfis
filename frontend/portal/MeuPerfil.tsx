import { useEffect, useState } from "react";
import { ArrowRight, Cloud, Loader2, Network, ShieldCheck } from "lucide-react";
import { api, erro, type Conta } from "./api";
import { rotulo } from "./Infra";

type Via = "servidor" | "tailscale";
type Conexao = { ativa: Via; preferida: Via; alternativa: string | null; simulacao: boolean; tailscale: boolean };
const opcoes = {
  servidor: { nome: "Servidor HTTPS", icone: Cloud, texto: "Use sua internet normal, sem instalar o Tailscale." },
  tailscale: { nome: "Tailscale", icone: Network, texto: "Conecte este dispositivo à rede privada autorizada." },
};

async function trocar(destino: string, escolha: Via) {
  const r = await fetch(destino + "/v1/conexao/verificar", {
    cache: "no-store", credentials: "omit", redirect: "error", signal: AbortSignal.timeout(6000),
  }).catch(() => null);
  if (!r?.ok || (await r.json()).via !== escolha) {
    throw new Error(escolha === "tailscale"
      ? "Não foi possível alcançar o Tailscale. Confira a rede privada. Você continua no servidor."
      : "O servidor não respondeu. Você continua no Tailscale.");
  }
  const { codigo } = await api<{ codigo: string }>("/conexao/trocar", "POST");
  const form = document.createElement("form");
  form.method = "post";
  form.action = destino + "/v1/conexao/receber";
  const campo = document.createElement("input");
  campo.type = "hidden";
  campo.name = "codigo";
  campo.value = codigo;
  form.append(campo);
  document.body.append(form);
  form.submit();
  form.remove();
}

export function MeuPerfil({ conta }: { conta: Conta }) {
  const [info, carregar] = useState<Conexao>();
  const [via, escolher] = useState<Via>();
  const [falha, avisar] = useState("");
  const [aguarda, aguardar] = useState(false);
  const [ok, confirmar] = useState("");
  useEffect(() => {
    api<Conexao>("/conexao").then(d => { carregar(d); escolher(d.ativa); }).catch(e => avisar(erro(e)));
  }, []);
  async function aplicar() {
    if (!info || !via || aguarda) return;
    aguardar(true);
    avisar("");
    confirmar("");
    try {
      if (via === info.ativa) {
        await api("/conexao/preferir", "PUT");
        carregar({ ...info, preferida: via });
        confirmar("Preferência salva.");
        aguardar(false);
      } else if (info.alternativa) {
        await trocar(info.alternativa, via);
      }
    } catch (e) { avisar(erro(e)); aguardar(false); }
  }
  return <section className="caixa minha-conexao">
    <div className="par identidade"><span className="avatar">{conta.nome[0]?.toUpperCase()}</span>
      <div><h2>{conta.nome}</h2><p>{rotulo(conta)}</p></div>
    </div>
    {info && <div className="divisao">
      <div className="linha"><h2>Conexão</h2><span className="estado">{opcoes[info.ativa].nome} em uso</span></div>
      {info.tailscale ? <>
      <p>Escolha como acessar seus perfis neste dispositivo. Os dados e as permissões são os mesmos.</p>
      <fieldset aria-label="Conexão" className="vias" disabled={aguarda}>
        {(["servidor", "tailscale"] as const).map(id => {
          const { nome, icone: Icone, texto } = opcoes[id];
          const indisponivel = id !== info.ativa && !info.alternativa;
          return <label className="via" key={id}>
            <span className="linha"><span className="par"><Icone size={19}/><strong>{nome}</strong></span>
              <input type="radio" name="conexao" aria-label={nome} disabled={indisponivel} checked={via === id}
                onChange={() => { escolher(id); avisar(""); confirmar(""); }}/></span>
            <span>{indisponivel ? "O acesso pela rede privada ainda não foi configurado." :
              info.simulacao && id === "tailscale" ? "Simulação local da rede privada para testar a troca de conexão." : texto}</span>
          </label>;
        })}
      </fieldset>
      <div className="linha rodape-via">
        <small className="par"><ShieldCheck size={16}/>Preferência da conta · {opcoes[info.preferida].nome}</small>
        <button className="primario" disabled={aguarda || (via === info.ativa && via === info.preferida)} onClick={aplicar}>
          {aguarda ? <><Loader2 className="girando"/>Verificando conexão…</> :
            via === info.ativa ? "Salvar preferência" : <>Usar {via && opcoes[via].nome}<ArrowRight/></>}
        </button>
      </div>
      </> : <p>Seus perfis ficam na VPS do Clocap e são acessados pelo servidor HTTPS.</p>}
    </div>}
    {falha && <p role="alert">{falha}</p>}{ok && <p role="status">{ok}</p>}
  </section>;
}
