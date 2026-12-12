import { Plus, X } from "lucide-react";
import { useId, type ReactNode } from "react";
import { storeBrandingColors, storeBrandingGroups, type CampoGeravelBranding, type StoreBranding } from "../lib/api";
import { PainelSeletorLoja } from "./SeletorLoja";

const hexadecimal = /^#[0-9a-f]{6}$/i;

function luminancia(cor: string) {
  const canais = [1, 3, 5].map((inicio) => {
    const valor = Number.parseInt(cor.slice(inicio, inicio + 2), 16) / 255;
    return valor <= 0.04045 ? valor / 12.92 : ((valor + 0.055) / 1.055) ** 2.4;
  });
  const [vermelho = 0, verde = 0, azul = 0] = canais;
  return 0.2126 * vermelho + 0.7152 * verde + 0.0722 * azul;
}

interface CorProps {
  rotulo: string;
  valor: string;
  automatico: boolean;
  onChange: (valor: string) => void;
}

function CampoCor({ rotulo, valor, automatico, onChange }: CorProps) {
  const campoId = useId();
  return (
    <div className="min-w-0 flex-1">
      <label className="label" htmlFor={campoId}>{rotulo}</label>
      <div className="flex items-center gap-2">
        <input type="color" aria-label={`Seletor de cor: ${rotulo}`}
          className="h-9 w-9 shrink-0 cursor-pointer rounded border border-slate-700 bg-surface-2"
          disabled={automatico} value={hexadecimal.test(valor) ? valor : "#000000"} onChange={(evento) => onChange(evento.target.value)} />
        <input id={campoId} className={automatico ? "input min-w-0 text-gray-400" : "input min-w-0"}
          placeholder={automatico ? "A gerar" : "#RRGGBB"} disabled={automatico}
          maxLength={7} pattern="#[0-9a-fA-F]{6}" value={valor} onChange={(evento) => onChange(evento.target.value)} />
      </div>
    </div>
  );
}

interface Props {
  dados?: StoreBranding | null;
  children: ReactNode;
  disabled: boolean;
  manuais: readonly CampoGeravelBranding[];
  onModo: (manuais: CampoGeravelBranding[]) => void;
  onChange: (dados: StoreBranding) => void;
}

export function BrandingDaLoja({ dados, disabled, manuais, onModo, onChange, children }: Props) {
  const branding = dados ?? {};
  const secundarias = branding.secondary_colors ?? [];
  const fundo = branding.background_color ?? "";
  const texto = branding.text_color ?? "";
  const temContraste = hexadecimal.test(fundo) && hexadecimal.test(texto);
  const luzFundo = temContraste ? luminancia(fundo) : 0;
  const luzTexto = temContraste ? luminancia(texto) : 0;
  const contraste = (Math.max(luzFundo, luzTexto) + 0.05) / (Math.min(luzFundo, luzTexto) + 0.05);
  const preenchido = Object.values(branding).some((valor) => Array.isArray(valor) ? valor.some(Boolean) : Boolean(valor));

  const secundariasAuto = !manuais.includes("secondary_colors");

  function seletorModo(campo: CampoGeravelBranding, rotulo: string) {
    return (
      <select className="input h-8 w-auto shrink-0 py-1 text-xs" aria-label={`Modo de ${rotulo}`}
        value={manuais.includes(campo) ? "manual" : "auto"}
        onChange={(evento) => onModo(evento.target.value === "manual"
          ? [...manuais, campo] : manuais.filter((atual) => atual !== campo))}>
        <option value="auto">Automático</option>
        <option value="manual">Digitar</option>
      </select>
    );
  }

  return (
    <PainelSeletorLoja campo="Branding" resumo={preenchido ? "Ver identidade da marca" : "Configurar identidade da marca"}
      bloqueado={disabled} pesquisavel={false} rolagem={false}>
      {() => (
        <div className="space-y-4 p-2">
          {branding.generated_brand && branding.generated_niche && (
            <p className="text-sm text-slate-200">{branding.generated_brand} · {branding.generated_niche}</p>
          )}
          <fieldset className="rounded-lg border border-slate-700/70 p-3">
            <legend className="px-1 text-sm font-semibold">Paleta de cores</legend>
            <div className="grid gap-3 sm:grid-cols-2">
              {storeBrandingColors.map(([campo, rotulo]) => (
                <div key={campo} className="flex flex-wrap items-end gap-2">
                  <CampoCor rotulo={rotulo} valor={branding[campo] ?? ""} automatico={!manuais.includes(campo)}
                    onChange={(cor) => onChange({ ...branding, [campo]: cor })} />
                  {seletorModo(campo, rotulo)}
                </div>
              ))}
            </div>
            <fieldset className="mt-3 max-w-sm space-y-2">
              <legend className="label">Cores secundárias</legend>
              {seletorModo("secondary_colors", "Cores secundárias")}
              {secundarias.map((cor, indice) => (
                <div key={indice} className="flex items-end gap-2">
                  <CampoCor rotulo={`Secundária ${indice + 1}`} valor={cor} automatico={secundariasAuto}
                    onChange={(valor) => onChange({
                      ...branding, secondary_colors: secundarias.map((atual, i) => i === indice ? valor : atual),
                    })} />
                  {!secundariasAuto && (
                    <button type="button" className="btn-secondary mb-1 shrink-0"
                      aria-label={`Remover cor secundária ${indice + 1}`}
                      onClick={() => onChange({ ...branding, secondary_colors: secundarias.filter((_, i) => i !== indice) })}>
                      <X aria-hidden="true" className="h-4 w-4" />
                    </button>
                  )}
                </div>
              ))}
              {!secundariasAuto && (
                <button type="button" className="btn-secondary flex items-center gap-2"
                  onClick={() => onChange({ ...branding, secondary_colors: [...secundarias, ""] })}>
                  <Plus aria-hidden="true" className="h-4 w-4" />
                  Adicionar cor secundária
                </button>
              )}
              {secundariasAuto && !secundarias.length && <p className="text-sm text-gray-400">A gerar</p>}
            </fieldset>
            {temContraste && (
              <div className="mt-3 flex items-center gap-2 text-slate-300">
                <span aria-hidden="true" className="rounded border border-slate-700 px-2 py-1"
                  style={{ color: texto, backgroundColor: fundo }}>Aa</span>
                <span>Contraste texto/fundo: {contraste.toFixed(2)}:1{contraste < 4.5 ? " (alvo: 4,5:1)" : ""}</span>
              </div>
            )}
          </fieldset>
          {storeBrandingGroups.map(([grupo, campos]) => (
            <fieldset key={grupo} className="grid gap-3 rounded-lg border border-slate-700/70 p-3 sm:grid-cols-2">
              <legend className="px-1 text-sm font-semibold">{grupo}</legend>
              {campos.map(([campo, rotulo, tipo]) => {
                const automatico = !manuais.includes(campo);
                const estilo = automatico ? "input text-gray-400" : "input";
                return (
                  <div key={campo} className={tipo === "textarea" ? "space-y-1.5 sm:col-span-2" : "min-w-0 space-y-1.5"}>
                    {seletorModo(campo, rotulo)}
                    <label className="block">
                      <span className="label">{rotulo}</span>
                      {tipo === "textarea" ? (
                        <textarea className={estilo} rows={2} value={branding[campo] ?? ""} disabled={automatico}
                          placeholder={automatico ? "A gerar" : undefined}
                          onChange={(evento) => onChange({ ...branding, [campo]: evento.target.value })} />
                      ) : (
                        <input className={estilo} type={tipo} value={branding[campo] ?? ""} disabled={automatico}
                          placeholder={automatico ? "A gerar" : undefined}
                          onChange={(evento) => onChange({ ...branding, [campo]: evento.target.value })} />
                      )}
                    </label>
                  </div>
                );
              })}
            </fieldset>
          ))}
          {children}
        </div>
      )}
    </PainelSeletorLoja>
  );
}
