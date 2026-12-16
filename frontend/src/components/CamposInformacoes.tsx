import { SeletorComSeta } from "./SeletorComSeta";
import { CampoComAcoes, EntradaComAcoes } from "./CampoComAcoes";
import { userInfoFields, type DadosUsuario } from "../lib/api";
import { camposEndereco, paisEndereco, paisesEndereco, separarEndereco } from "../lib/endereco";
import { TagValidade } from "./TagValidade";
import { CampoData } from "./CampoData";

interface Props {
  userInfo: DadosUsuario;
  disabled: boolean;
  driveLink?: string;
  onChange: (dados: DadosUsuario) => void;
}

const secoes = [
  { titulo: "Dados pessoais", campos: [
    ["first_name", "Nome"], ["last_name", "Sobrenome"], ["birth", "Nascimento"],
    ["ssn", "SSN"], ["number", "Telefone"], ["email", "E-mail"],
    ["expiration", "Expiração"],
  ] },
  { titulo: "Endereço", campos: [
    ["address_country", "País"], ["address_region", "Estado"], ["city", "Cidade"],
    ["address", "Endereço"], ["address_complement", "Complemento"], ["postal_code", "CEP"],
  ] },
  { titulo: "Empresa e arquivos", campos: [["company_name", "Nome da empresa"], ["ein", "EIN"]] },
] as const;

const tipos = new Map(userInfoFields.map(([campo, , tipo]) => [campo, tipo]));

export function CamposInformacoes({ userInfo, disabled, onChange, driveLink }: Props) {
  const pais = paisEndereco(userInfo.address_country);
  const { regioes } = camposEndereco(pais);
  const regioesDisponiveis = Object.entries(regioes);
  const regiaoSalva = userInfo.address_region ?? "";
  const atualizarCampoUsuario = (field: typeof userInfoFields[number][0], value: string) => {
    onChange({ [field]: value, ...(field === "address_country" && { address_region: "" }) });
  };

  function campo(field: typeof userInfoFields[number][0], label: string) {
    const type = tipos.get(field);
    return (
      <CampoComAcoes key={field} rotulo={label} protegido={type === "password"}
        valor={userInfo[field] ?? ""}>
        {(id, revelar) => field === "address_country" ? (
          <SeletorComSeta
            id={id}
            disabled={disabled}
            value={userInfo.address_country ?? ""}
            onChange={(event) => atualizarCampoUsuario(field, event.target.value)}
          >
            <option value="">Selecionar</option>
            {paisesEndereco.map(({ codigo, nome }) => (
              <option key={codigo} value={codigo}>{nome}</option>
            ))}
          </SeletorComSeta>
        ) : field === "address_region" && regioesDisponiveis.length > 0 ? (
          <SeletorComSeta
            id={id}
            disabled={disabled}
            value={userInfo.address_region ?? ""}
            onChange={(event) => atualizarCampoUsuario(field, event.target.value)}
          >
            <option value="">Selecionar</option>
            {regiaoSalva && !Object.hasOwn(regioes, regiaoSalva) && (
              <option value={regiaoSalva}>{regiaoSalva}</option>
            )}
            {regioesDisponiveis.map(([sigla, nome]) => (
              <option key={sigla} value={sigla}>{nome === sigla ? nome : `${nome} (${sigla})`}</option>
            ))}
          </SeletorComSeta>
        ) : type === "date" ? (
          <CampoData id={id} rotulo={label} valor={userInfo[field] ?? ""} disabled={disabled}
            onChange={value => atualizarCampoUsuario(field, value)} />
        ) : (
          <input
            id={id}
            className="input"
            type={type === "password" && revelar ? "text" : type}
            autoComplete="off"
            placeholder={field === "address_complement" ? "Opcional" : field === "address" ? "Rua e número" : "Não informado"}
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
    );
  }

  if (driveLink === undefined) {
    return <div className="mt-3 grid gap-3 sm:grid-cols-2">
      {userInfoFields.map(([id, label]) => campo(id, label))}
    </div>;
  }
  const podeAbrir = /^https?:\/\//i.test(driveLink) && URL.canParse(driveLink);
  return (
    <div className="grid min-w-0 gap-4">
      {secoes.map(({ titulo, campos }) => (
        <section className="cartao-form" key={titulo}>
          <h3 className="flex items-center gap-2">{titulo}
            {titulo === "Dados pessoais" && <TagValidade expiracao={userInfo.expiration} />}
          </h3>
          <div className="grade-usuario">
            {campos.map(([id, label]) => campo(id, label))}
            {titulo === "Empresa e arquivos" && (
              <div className="flex min-w-0 items-end gap-1">
                <div className="min-w-0 flex-1">
                  <EntradaComAcoes rotulo="Link do Drive" className="input" type="url" autoComplete="off"
                    placeholder="https://" disabled={disabled} value={userInfo.drive_link ?? ""}
                    onChange={e => onChange({ drive_link: e.target.value })} />
                </div>
                {podeAbrir && <a className="btn-secondary inline-flex items-center" href={driveLink}
                  target="_blank" rel="noopener noreferrer">Abrir</a>}
              </div>
            )}
          </div>
        </section>
      ))}
    </div>
  );
}
