export interface RuntimeConfig {
  sidebar_width: string;
}

export interface ManagerSettings {
  license_key_set: boolean;
  license_key_masked: string | null;
  mac_name: string;
  mac_name_default: string;
  data_dir: string;
}

export interface DataFolder {
  path: string;
  standard_path: string;
  blocked: boolean;
  reason: string | null;
  message: string | null;
  pinned_by_env: boolean;
  next_path: string | null;
  moving: boolean;
}

export interface DataFolderMove {
  from_path: string;
  to_path: string;
  files: number;
  needs_restart: boolean;
  message: string;
}
