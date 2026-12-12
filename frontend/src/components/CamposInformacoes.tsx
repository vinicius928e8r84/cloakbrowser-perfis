import { CampoComAcoes } from "./CampoComAcoes";
import { userInfoFields, type DadosUsuario } from "../lib/api";
import { camposEndereco, paisEndereco, paisesEndereco, separarEndereco } from "../lib/endereco";

interface Props {
  userInfo: DadosUsuario;
  disabled: boolean;
  onChange: (dados: DadosUsuario) => void;
}

export function CamposInformacoes({ userInfo, disabled, onChange }: Props) {
  const pais = paisEndereco(userInfo.address_country);
  const { regioes } = camposEndereco(pais);
  const regioesDisponiveis = Object.entries(regioes);
  const regiaoSalva = userInfo.address_region ?? "";
  const atualizarCampoUsuario = (field: typeof userInfoFields[number][0], value: string) => {
    onChange({ [field]: value, ...(field === "address_country" && { address_region: "" }) });
  };

  return (
    <div className="mt-3 grid gap-3 sm:grid-cols-2">
      {userInfoFields.map(([field, label, type]) => (
        <CampoComAcoes key={field} rotulo={label} protegido={type === "password"}
          valor={userInfo[field] ?? ""}>
          {(id, revelar) => field === "address_country" ? (
            <select
              id={id}
              className="input"
              disabled={disabled}
              value={userInfo.address_country ?? ""}
              onChange={(event) => atualizarCampoUsuario(field, event.target.value)}
            >
              <option value="">Select</option>
              {paisesEndereco.map(({ codigo, nome }) => (
                <option key={codigo} value={codigo}>{nome}</option>
              ))}
            </select>
          ) : field === "address_region" && regioesDisponiveis.length > 0 ? (
            <select
              id={id}
              className="input"
              disabled={disabled}
              value={userInfo.address_region ?? ""}
              onChange={(event) => atualizarCampoUsuario(field, event.target.value)}
            >
              <option value="">Select</option>
              {regiaoSalva && !Object.hasOwn(regioes, regiaoSalva) && (
                <option value={regiaoSalva}>{regiaoSalva}</option>
              )}
              {regioesDisponiveis.map(([sigla, nome]) => (
                <option key={sigla} value={sigla}>{nome === sigla ? nome : `${nome} (${sigla})`}</option>
              ))}
            </select>
          ) : (
            <input
              id={id}
              className="input"
              type={type === "password" && revelar ? "text" : type}
              autoComplete="off"
              disabled={disabled}
              value={userInfo[field] ?? ""}
              onChange={(event) => atualizarCampoUsuario(field, event.target.value)}
              onPaste={field === "address" ? (event) => {
                const endereco = separarEndereco(event.clipboardData.getData("text/plain"), pais);
                if (!endereco) return;
                event.preventDefault();
                onChange(endereco);
              } : undefined}
            />
          )}
        </CampoComAcoes>
      ))}
    </div>
  );
}
