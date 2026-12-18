import { useId, useState } from "react";
import type { Pendencia } from "../lib/pendenciasLoja";
import { Dado, PlanoGerado } from "./DadosGerados";
import { storeMarketingFields, type DadosUsuario, type StoreInfo } from "../lib/api";

type DadosMarketing = Pick<StoreInfo, "brand" | "random_brand" | "branding" | "marketing" | "use_store_marketing" | "marketing_channels">;

interface Props {
  pronta?: boolean;
  sociais: boolean;
  imagens?: import("../lib/useLojaGerada").ImagemSocial[];
  perfilId?: string;
  versao?: string;
  pendencias?: Pendencia[] | null;
  posts?: import("../lib/useLojaGerada").Post[];
  dados?: DadosMarketing | null;
  conta: DadosUsuario;
  usarPerfil: boolean;
  onChange: (alteracao: DadosMarketing) => void;
}

const variavel = "nomedamarca";

export function MarketingDaLoja({ imagens, sociais, perfilId, versao, pronta, pendencias, posts, dados, conta, usarPerfil, onChange }: Props) {
  const prefixo = useId();
  const [editandoPrazo, editarPrazo] = useState(false);
  const numeroPerfil = conta.number?.trim() ?? "";
  const endereco = conta.address?.trim() ? [conta.address, conta.address_complement, conta.city,
    conta.address_region, conta.postal_code, conta.address_country].map(parte => parte?.trim()).filter(Boolean).join(", ") : "";
  const usarDadosDaLoja = dados?.use_store_marketing ?? true;
  const nomeMarca = (!dados?.random_brand && dados?.brand?.trim()) || dados?.branding?.generated_brand || "";
  const rotuloMarca = nomeMarca
    .normalize("NFD").replace(/\p{Diacritic}/gu, "").toLowerCase().replace(/[^a-z0-9]/g, "");
  const automatizados = {
    domain: `${variavel}.com`,
    email: `contact@${variavel}.com`,
    whatsapp: numeroPerfil,
    sms: numeroPerfil,
  };

  return <>
    <fieldset className="mt-4 rounded-lg border border-slate-700/70 p-3">
      <legend className="px-1 text-sm font-semibold text-slate-200">{sociais ? "Redes Sociais" : "Contato"}</legend>
      {!sociais && <><label className="mb-3 flex items-center gap-2 text-sm text-slate-200">
        <input type="checkbox" role="switch" checked={usarDadosDaLoja}
          onChange={(evento) => onChange({ use_store_marketing: evento.target.checked })} />
        Dados da loja
      </label>
      <p className="mb-3 text-sm">Os dados comerciais preenchidos aqui têm prioridade sobre os dados {usarPerfil ? "do perfil" : "manuais da conta"}. Campos sem valor não aparecem nas políticas.{conta.company_name?.trim() && ` Razão social: ${conta.company_name.trim()}.`} Confira os dados públicos antes de publicar.</p></>}
      <div className="grid gap-3 sm:grid-cols-2">
        {storeMarketingFields.map(([campo, rotulo, tipo]) => {
          if (sociais !== ["facebook", "instagram", "whatsapp", "tiktok", "twitter"].includes(campo)) return null;
          const padrao = campo === "domain" || campo === "email" || campo === "whatsapp" || campo === "sms"
            ? automatizados[campo] : undefined;
          const bloqueado = !sociais && usarDadosDaLoja && padrao !== undefined;
          const salvo = dados?.marketing_channels?.[campo];
          const herdado = campo === "public_address" ? endereco : campo === "phone" ? numeroPerfil
            : campo === "email" && !usarDadosDaLoja ? conta.email?.trim() || "" : undefined;
          const editavel = campo === "delivery_hours" ? salvo || (editandoPrazo ? "" : "1") : salvo ?? herdado ?? padrao ?? "";
          const prazo = campo === "delivery_hours" ? { onBlur: () => editarPrazo(false) } : {};
          const usaMarca = campo === "domain" || campo === "email";
          const resolver = (valor: string) => usaMarca && rotuloMarca
            ? valor.replaceAll(/nomedamarca/gi, rotuloMarca) : valor;
          const resolvido = resolver(editavel);
          const erro = pendencias?.find(p => p.campo === campo);
          const aviso = `${prefixo}-${campo}`;
          if (pronta || pendencias) return <div key={campo} className="min-w-0">
            <Dado {...prazo} rotulo={rotulo} type={tipo === "number" ? "text" : tipo}
            data-pendencia={campo} aria-invalid={erro ? true : undefined} aria-describedby={erro ? aviso : undefined}
            pattern={campo === "delivery_hours" ? "[1-9][0-9]{0,3}" : undefined}
            valor={bloqueado ? resolver(padrao) : resolvido} placeholder={herdado}
            mudar={valor => {
              if (campo === "delivery_hours") editarPrazo(true);
              onChange({
              ...(bloqueado ? { use_store_marketing: false } : {}),
              marketing_channels: { ...dados?.marketing_channels, ...(bloqueado ? { ...automatizados, whatsapp: dados?.marketing_channels?.whatsapp ?? numeroPerfil } : {}), [campo]: valor },
              });
            }} />
            {erro && <p className="mt-1 text-sm text-red-400" id={aviso}>{erro.dica}</p>}
          </div>;
          return (
            <div key={campo} className="min-w-0">
              <label className="block">
                <span className="label">{rotulo}</span>
                <input className={bloqueado ? "input text-gray-400 opacity-100" : "input text-white"}
                  {...prazo} type={tipo} autoComplete="off" disabled={bloqueado}
                  min={campo === "delivery_hours" ? 1 : undefined} max={campo === "delivery_hours" ? 9999 : undefined}
                  placeholder={herdado || undefined}
                  value={bloqueado ? resolver(padrao) : editavel}
                  onChange={(evento) => {
                    if (campo === "delivery_hours") editarPrazo(true);
                    onChange({ marketing_channels: { ...dados?.marketing_channels, [campo]: evento.target.value } });
                  }} />
              </label>
              {herdado && !salvo?.trim() && <span className="mt-1 block text-xs text-slate-400">
                {usarPerfil ? "Usando dados do perfil" : "Usando dados da conta"}
              </span>}
              {!bloqueado && editavel !== resolvido && (
                <span className="mt-1 block break-all text-xs text-gray-400">{resolvido}</span>
              )}
            </div>
          );
        })}
      </div>
      {!sociais && !usarDadosDaLoja && (
        <p className="mt-3 text-xs text-gray-400">Use <code>{variavel}</code> no domínio ou no e-mail para inserir o nome da marca.</p>
      )}
    </fieldset>
    {posts?.length ? <div hidden={!sociais}>
      <PlanoGerado imagens={imagens} key={`${perfilId}-${versao}`} perfilId={perfilId} versao={versao} posts={posts} salvo={dados?.marketing} alterar={marketing => onChange({ marketing })} />
    </div> : sociais && <p className="text-sm">O plano de redes sociais ficará disponível após a geração da loja.</p>}
  </>;
}
