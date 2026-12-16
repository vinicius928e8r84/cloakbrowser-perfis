import { Check, Copy, Eye, EyeOff } from "lucide-react";
import { tema } from "../lib/temaClocap";

const classes = {
  icone: tema.botaoIcone,
  primario: tema.botaoPrimario,
  secundario: tema.botaoSecundario,
};

export function BotaoDeCopia({ rotulo, copiado, onClick, disabled, formato = "icone", confirmacao = "Copiado" }: {
  rotulo: string;
  copiado: boolean;
  onClick: () => void;
  disabled?: boolean;
  formato?: keyof typeof classes;
  confirmacao?: string;
}) {
  const Icone = copiado ? Check : Copy;
  return (
    <button type="button" className={classes[formato]} onClick={onClick} disabled={disabled}
      aria-label={rotulo} title={copiado ? confirmacao : rotulo}>
      <Icone aria-hidden="true" size={16} className={copiado && formato !== "primario" ? "text-(--ui-sucesso)" : undefined} />
      {formato !== "icone" && rotulo}
    </button>
  );
}

export function BotaoDeVisibilidade({ campo, rotulo, visivel, onClick }: {
  campo: string;
  rotulo: string;
  visivel: boolean;
  onClick: () => void;
}) {
  const Icone = visivel ? EyeOff : Eye;
  const acao = `${visivel ? "Ocultar" : "Mostrar"} ${rotulo}`;
  return (
    <button type="button" className={tema.botaoIcone} aria-label={acao} title={acao}
      aria-controls={campo} onClick={onClick}>
      <Icone aria-hidden="true" size={16} className={visivel ? "text-(--ui-link)" : undefined} />
    </button>
  );
}
