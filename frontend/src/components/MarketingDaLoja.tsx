import { storeMarketingFields, type StoreInfo } from "../lib/api";

type DadosMarketing = Pick<StoreInfo, "brand" | "random_brand" | "branding" | "use_store_marketing" | "marketing_channels">;

interface Props {
  dados?: DadosMarketing | null;
  numeroPerfil?: string;
  onChange: (alteracao: DadosMarketing) => void;
}

const variavel = "nomedamarca";

export function MarketingDaLoja({ dados, numeroPerfil = "", onChange }: Props) {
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

  return (
    <fieldset className="mt-4 rounded-lg border border-slate-700/70 p-3">
      <legend className="px-1 text-sm font-semibold text-slate-200">Marketing</legend>
      <label className="mb-3 flex items-center gap-2 text-sm text-slate-200">
        <input type="checkbox" className="h-4 w-4 accent-teal-300" checked={usarDadosDaLoja}
          onChange={(evento) => onChange({ use_store_marketing: evento.target.checked })} />
        Dados da loja
      </label>
      <div className="grid gap-3 sm:grid-cols-2">
        {storeMarketingFields.map(([campo, rotulo, tipo]) => {
          const padrao = campo === "domain" || campo === "email" || campo === "whatsapp" || campo === "sms"
            ? automatizados[campo] : undefined;
          const bloqueado = usarDadosDaLoja && padrao !== undefined;
          const salvo = dados?.marketing_channels?.[campo];
          const editavel = salvo ?? padrao ?? "";
          const usaMarca = campo === "domain" || campo === "email";
          const resolver = (valor: string) => usaMarca && rotuloMarca
            ? valor.replaceAll(/nomedamarca/gi, rotuloMarca) : valor;
          const resolvido = resolver(editavel);
          return (
            <div key={campo} className="min-w-0">
              <label className="block">
                <span className="label">{rotulo}</span>
                <input className={bloqueado ? "input text-gray-400 opacity-100" : "input text-white"}
                  type={tipo} autoComplete="off" disabled={bloqueado}
                  value={bloqueado ? resolver(padrao) : editavel}
                  onChange={(evento) => onChange({
                    marketing_channels: { ...dados?.marketing_channels, [campo]: evento.target.value },
                  })} />
              </label>
              {!bloqueado && editavel !== resolvido && (
                <span className="mt-1 block break-all text-xs text-gray-400">{resolvido}</span>
              )}
            </div>
          );
        })}
      </div>
      {!usarDadosDaLoja && (
        <p className="mt-3 text-xs text-gray-400">Use <code>{variavel}</code> no domínio ou no e-mail para inserir o nome da marca.</p>
      )}
    </fieldset>
  );
}
