import { useAvisoDeCopia } from "../hooks/useAvisoDeCopia";
import { RefreshCw } from "lucide-react";
import { BotaoDeCopia } from "./AcoesDoCampo";
import { useState, type FormEvent } from "react";
import { ApiError, request } from "../lib/api";

const endpoint = "/api/credenciais/evomi/proxies";
const nomes = {
  rp: "Residencial Premium",
  rpc: "Residencial Core",
  mp: "Móvel",
  sdc: "Datacenter",
  "static-residential": "Residencial estático",
};

type Produto = keyof typeof nomes;
type Plano = { produto: Produto; saldo_mb: number | null };

export function ProxiesEvomi({ habilitado }: { habilitado: boolean }) {
  const [planos, setPlanos] = useState<Plano[] | null>(null);
  const [produto, setProduto] = useState<Produto | "">("");
  const [protocolo, setProtocolo] = useState<"http" | "socks5">("http");
  const [quantidade, setQuantidade] = useState("1");
  const [proxies, setProxies] = useState<string[]>([]);
  const [ocupado, setOcupado] = useState(false);
  const [erro, setErro] = useState("");
  const [aviso, setAviso] = useAvisoDeCopia("");

  async function consultar() {
    setOcupado(true);
    setErro("");
    setAviso("");
    setProxies([]);
    setPlanos(null);
    try {
      const lista = await request<Plano[]>(endpoint, { cache: "no-store" });
      setPlanos(lista);
      setProduto((anterior) => lista.some((plano) => plano.produto === anterior) ? anterior : lista[0]?.produto ?? "");
    } catch (falha) {
      setErro(falha instanceof ApiError ? falha.message : "Não consegui consultar os produtos da Evomi.");
    } finally {
      setOcupado(false);
    }
  }

  async function puxar(evento: FormEvent) {
    evento.preventDefault();
    if (!produto) return;
    setOcupado(true);
    setErro("");
    setAviso("");
    setProxies([]);
    try {
      const dados = await request<{ proxies: string[] }>(endpoint, {
        method: "POST",
        body: JSON.stringify({ produto, protocolo, quantidade: produto === "static-residential" ? 1 : Number(quantidade) }),
      });
      setProxies(dados.proxies);
    } catch (falha) {
      setErro(falha instanceof ApiError ? falha.message : "Não consegui puxar os proxies da Evomi.");
    } finally {
      setOcupado(false);
    }
  }

  async function copiar() {
    try {
      await navigator.clipboard.writeText(proxies.join("\n"));
      setErro("");
      setAviso("Proxies copiados.", true);
    } catch {
      setAviso("");
      setErro("Não consegui copiar os proxies. Verifique a permissão de área de transferência.");
    }
  }

  const saldo = planos?.find((plano) => plano.produto === produto)?.saldo_mb;
  return (
    <section aria-label="Proxies da Evomi" className="space-y-3">
      <button type="button" className="btn-secondary flex items-center gap-2" disabled={!habilitado || ocupado}
        onClick={() => void consultar()}>
        <RefreshCw size={14} aria-hidden="true" /> Consultar proxies
      </button>
      {planos?.length === 0 && <p role="status" className="text-xs text-gray-300">A conta não tem produtos de proxy disponíveis.</p>}
      {planos && planos.length > 0 && (
        <form className="space-y-2" onSubmit={puxar}>
          <fieldset className="flex flex-wrap items-end gap-2" disabled={!habilitado || ocupado}>
            <label>
              <span className="label">Produto Evomi</span>
              <select className="input" value={produto} onChange={(evento) => {
                const escolhido = planos.find((plano) => plano.produto === evento.target.value);
                if (escolhido) setProduto(escolhido.produto);
                setProxies([]);
                setAviso("");
              }}>
                {planos.map(({ produto }) => <option key={produto} value={produto}>{nomes[produto]}</option>)}
              </select>
            </label>
            <label>
              <span className="label">Protocolo</span>
              <select className="input" value={protocolo} onChange={(evento) => {
                setProtocolo(evento.target.value === "socks5" ? "socks5" : "http");
                setProxies([]);
                setAviso("");
              }}>
                <option value="http">HTTP</option>
                <option value="socks5">SOCKS5</option>
              </select>
            </label>
            {produto !== "static-residential" && (
              <label className="w-24">
                <span className="label">Quantidade</span>
                <input className="input" type="number" min={1} max={100} required value={quantidade}
                  onChange={(evento) => { setQuantidade(evento.target.value); setProxies([]); setAviso(""); }} />
              </label>
            )}
            <button className="btn-secondary">Puxar proxies</button>
          </fieldset>
          {saldo != null && <p className="text-xs text-gray-300">Saldo de tráfego {saldo.toLocaleString("pt-BR")} MB</p>}
        </form>
      )}
      {proxies.length > 0 && (
        <div className="flex flex-wrap items-center gap-2">
          <span className="text-xs text-gray-300">{proxies.length} {proxies.length === 1 ? "proxy recebido" : "proxies recebidos"}</span>
          <BotaoDeCopia rotulo="Copiar proxies" formato="secundario" disabled={!habilitado || ocupado}
            copiado={Boolean(aviso)} onClick={copiar} />
        </div>
      )}
      {(ocupado || aviso) && <p role="status" className="text-xs text-gray-300">{ocupado ? "Consultando a Evomi…" : aviso}</p>}
      {erro && <p role="alert" className="text-xs text-red-400">{erro}</p>}
    </section>
  );
}
