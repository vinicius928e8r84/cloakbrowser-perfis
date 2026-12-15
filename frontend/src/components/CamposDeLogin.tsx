import { Camera, CreditCard, Globe, Inbox, KeyRound, Mail, Music2, ShoppingBag } from "lucide-react";
import { useState } from "react";
import { loginFields, loginServices, shopifyApps, shopifyAppFields, type UserInfo } from "../lib/api";
import { EntradaComAcoes } from "./CampoComAcoes";
import { usePlano } from "../lib/planoDaConta";
import { CodigoShopify } from "./CodigoShopify";
import { RecuperacaoShopify } from "./RecuperacaoShopify";
import { DadosDoRedirect } from "./DadosDoRedirect";

export type Servico = typeof loginServices[number][0];
type Aplicativo = typeof shopifyApps[number][0];

const icones = {
  shopify: ShoppingBag, gmail: Mail, outlook: Inbox, stripe: CreditCard,
  facebook: Globe, instagram: Camera, tiktok: Music2,
};
const servicos = [...loginServices].sort(([a], [b]) => Number(b === "shopify") - Number(a === "shopify"));
const rotulos: Partial<Record<typeof loginFields[number][0], string>> = {
  recovery_number: "Telefone de recuperação", two_factor: "Verificação em duas etapas",
};
const sugestoes = {
  email: "Não informado", password: "Não informada", recovery_email: "Opcional",
  recovery_number: "Opcional", two_factor: "Não configurada",
};

interface Props {
  servico: Servico;
  abrirLojaOnline?: boolean;
  selecionar: (servico: Servico) => void;
  logins: UserInfo["logins"];
  disabled: boolean;
  onChange: (dados: UserInfo) => void;
}

export function CamposDeLogin({ servico, selecionar, logins, disabled, onChange, abrirLojaOnline = false }: Props) {
  const [apps, mostrarApps] = useState(abrirLojaOnline);
  const [aplicativo, selecionarApp] = useState<Aplicativo>("online_store");
  const shopify = logins?.shopify;
  const { plano } = usePlano();
  const loja = servico === "shopify" && plano !== "essencial";
  const nome = servicos.find(([id]) => id === servico)?.[1];
  function trocarServico(id: Servico) {
    mostrarApps(false);
    selecionar(id);
  }
  return (
    <div className="area-logins">
      <div className="cartao-form">
        <h3>{nome}</h3>
        {loja && <div role="group" aria-label="Dados da Shopify" className="alternar-login">
          <button type="button" aria-pressed={!apps} onClick={() => mostrarApps(false)}>Acesso</button>
          <button type="button" aria-pressed={apps} onClick={() => mostrarApps(true)}>Aplicativos</button>
        </div>}
        {loja && apps ? (
          <div className="grade-login">
            <label className="label">Aplicativo
              <select className="input mt-1.5" disabled={disabled} value={aplicativo}
                onChange={e => selecionarApp(e.target.value as Aplicativo)}>
                {shopifyApps.map(([id, titulo]) => <option key={id} value={id}>{titulo}</option>)}
              </select>
            </label>
            {shopifyAppFields.filter(([campo]) => campo !== "access_token" || aplicativo === "online_store").map(([campo, rotulo, tipo]) => (
              <EntradaComAcoes key={aplicativo + campo} rotulo={rotulo} className="input" type={tipo}
                autoComplete={tipo === "password" ? "new-password" : "off"} disabled={disabled}
                placeholder={campo === "domain" ? "loja.myshopify.com" : "Não informado"}
                value={shopify?.apps?.[aplicativo]?.[campo] ?? ""}
                onChange={e => onChange({ logins: { ...logins, shopify: { ...shopify, apps: {
                  ...shopify?.apps,
                  [aplicativo]: { ...shopify?.apps?.[aplicativo], [campo]: e.target.value },
                } } } })} />
            ))}
            {aplicativo === "online_store" && <p className="text-sm sm:col-span-2">
              Informe o domínio e o token. Com Client ID e Client Secret, o sistema solicita o token à Shopify automaticamente.
            </p>}
            {aplicativo === "redirect" && <DadosDoRedirect />}
          </div>
        ) : (
          <div key={servico} className="grade-login">
            {loginFields.map(([campo, rotulo, tipo]) => (
              <EntradaComAcoes key={campo} rotulo={servico === "shopify" && campo === "two_factor" ? "Chave 2FA da Shopify" : rotulos[campo] ?? rotulo}
                className="input" type={tipo} autoComplete={tipo === "password" ? "new-password" : "off"} disabled={disabled}
                placeholder={sugestoes[campo]}
                value={logins?.[servico]?.[campo] ?? ""}
                onChange={e => onChange({ logins: { ...logins, [servico]: {
                  ...logins?.[servico], [campo]: e.target.value,
                } } })} />
            ))}
            {servico === "shopify" && <CodigoShopify chave={shopify?.two_factor ?? ""} />}
            {servico === "shopify" && <RecuperacaoShopify disabled={disabled} valor={shopify?.recovery_codes ?? ""}
              onChange={recovery_codes => onChange({ logins: { ...logins, shopify: {
                ...shopify, recovery_codes,
              } } })} />}
          </div>
        )}
        <div className="aviso-chaveiro">
          <KeyRound size={17} aria-hidden="true" />
          <p>Os dados de acesso são guardados no Chaveiro do Mac quando você salva o perfil.</p>
        </div>
      </div>
      <aside className="cartao-form servicos-login" aria-label="Serviços de login">
        <label className="label servico-compacto">Serviço
          <select className="input mt-1.5" value={servico} onChange={e => trocarServico(e.target.value as Servico)}>
            {servicos.map(([id, titulo]) => <option key={id} value={id}>{titulo}</option>)}
          </select>
        </label>
        <h3>Serviços</h3>
        <div>
          {servicos.map(([id, titulo]) => {
            const Icone = icones[id];
            return <button key={id} type="button" aria-pressed={servico === id}
              onClick={() => trocarServico(id)}>
              <Icone size={17} aria-hidden="true" />{titulo}
            </button>;
          })}
        </div>
      </aside>
    </div>
  );
}
