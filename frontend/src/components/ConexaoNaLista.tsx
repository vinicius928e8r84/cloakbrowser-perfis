import { Globe2 } from "lucide-react";
import type { Profile } from "../lib/api";

const regioes = new Intl.DisplayNames("pt-BR", { type: "region" });
const bandeiras = new Set(["BR", "US", "PT", "GB", "DE", "FR"]);

export function ConexaoNaLista({ perfil, pais, ip, testando, ok, alerta, abrir }: {
  perfil: Profile; pais?: string | null; ip: string; testando: boolean; ok?: boolean; alerta?: string; abrir: () => void;
}) {
  let codigo = "";
  try { codigo = perfil.locale ? new Intl.Locale(perfil.locale.replace("_", "-")).region ?? "" : ""; }
  catch { codigo = ""; }
  const detectado = pais?.toUpperCase();
  if (detectado) codigo = /^[A-Z]{2}$/.test(detectado) ? detectado : "";
  const titulo = (codigo && regioes.of(codigo)) || pais || (perfil.proxy ? "Proxy configurada" : "Conexão direta");
  return <button type="button" className="conexao-perfil" onClick={abrir}
    aria-label={"Testar " + (perfil.proxy ? "proxy" : "conexão direta") + " de " + perfil.name}
    title={(pais ? "Localização detectada" : codigo ? "Região do perfil" : "Conexão") + " · " + titulo + " · " + ip}
    aria-busy={testando} disabled={testando}>
    <span className="flex w-[21px] shrink-0 flex-col items-center gap-[6px]">
      {perfil.proxy && bandeiras.has(codigo) ? <img src={"/bandeiras/" + codigo + ".svg"} alt="" /> : <Globe2 size={16} />}
      <i role="img" aria-label={testando ? "Testando conexão" : ok === undefined ? "Conexão não verificada" : ok ? alerta || "Conexão funcionando" : "Conexão indisponível"}
        className="block size-2 rounded-full" style={{ backgroundColor: testando || ok === undefined ? "#aeb6c2" : ok ? alerta ? "#ad5b04" : "#148654" : "#df3542" }} />
    </span>
    <span>{titulo}<small>{testando ? "Testando…" : ip}</small>{alerta && <span role="status" className="block text-xs text-amber-700">{alerta}</span>}</span>
  </button>;
}
