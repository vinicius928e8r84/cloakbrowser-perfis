import type { Profile, ProfileCreateData, SystemStatus } from "./api";
import type { RascunhoLoja } from "./rascunhoLoja";

export type Destino = { grupo: string; subdivisao: string | null };

export type AbaDoPerfil = "Perfil" | "Loja" | "Arquivos" | "Produtos" | { loja: RascunhoLoja };

export interface EditorDePerfil {
  destinoInicial?: Destino;
  profile: Profile | null;
  erro: string | null;
  salvando: boolean;
  systemStatus: SystemStatus | null;
  aba: AbaDoPerfil;
  onCriar: (dados: ProfileCreateData, concluir?: (id: string) => Promise<boolean>, abrirLoja?: boolean) => Promise<boolean>;
  onSalvar: (dados: ProfileCreateData) => Promise<boolean>;
  onVerSessao?: () => void;
  onFechar: () => void;
}
