import type { Profile, ProfileCreateData, SystemStatus } from "./api";

export type Destino = { grupo: string; subdivisao: string | null };
export type AbaDoPerfil = "Perfil" | "Loja" | "Arquivos";

export interface EditorDePerfil {
  profile: Profile | null;
  erro: string | null;
  salvando: boolean;
  systemStatus: SystemStatus | null;
  aba: AbaDoPerfil;
  onCriar: (dados: ProfileCreateData, concluir?: (id: string) => Promise<boolean>, abrirLoja?: boolean) => Promise<boolean>;
  onSalvar: (dados: ProfileCreateData) => Promise<boolean>;
  onFechar: () => void;
}
