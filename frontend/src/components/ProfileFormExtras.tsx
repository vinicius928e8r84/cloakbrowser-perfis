import { X } from "lucide-react";
import { useState, type Dispatch, type SetStateAction } from "react";
import type { Profile, ProfileCreateData } from "../lib/api";
import { ExtensionsSection } from "./ExtensionsSection";

export function ProfileFormExtras({ form, set, profile, setForm, secao }: {
  secao: string;
  form: ProfileCreateData;
  set: <K extends keyof ProfileCreateData>(key: K, value: ProfileCreateData[K]) => void;
  profile: Profile | null;
  setForm: Dispatch<SetStateAction<ProfileCreateData>>;
}) {
  const [launchArgInput, setLaunchArgInput] = useState("");

  const addLaunchArg = () => {
    const arg = launchArgInput.trim();
    if (!arg) return;
    if ((form.launch_args ?? []).includes(arg)) return;
    set("launch_args", [...(form.launch_args ?? []), arg]);
    setLaunchArgInput("");
  };

  const removeLaunchArg = (idx: number) => {
    set("launch_args", (form.launch_args ?? []).filter((_, i) => i !== idx));
  };

  return <>
    <div hidden={secao !== "Extensões"}>
    <ExtensionsSection
      profile={profile}
      copyFrom={form.extension_copy_from}
      folders={form.extension_folders ?? []}
      onCreateChange={(copyFrom, folders) => setForm((prev) => ({ ...prev, extension_copy_from: copyFrom, extension_folders: folders }))}
    />

    </div>
    <details hidden={secao !== "Preferências"} className="rounded-md border border-border bg-surface-1 p-3">
      <summary className="cursor-pointer text-xs font-semibold text-gray-400 uppercase tracking-wider">
        Argumentos avançados de inicialização
      </summary>
      <p className="text-xs text-gray-500 my-3">
        Os argumentos avançados do Chromium podem substituir as configurações do gerenciador.
      </p>
      {(form.launch_args ?? []).length > 0 && (
        <div className="flex flex-wrap gap-1.5 mb-3">
          {(form.launch_args ?? []).map((arg, index) => (
            <span
              key={`${arg}-${index}`}
              className="inline-flex items-center gap-1 text-xs px-2 py-1 rounded-full bg-surface-3 text-gray-300 font-mono"
            >
              {arg}
              <button type="button" onClick={() => removeLaunchArg(index)} className="hover:opacity-70">
                <X className="h-3 w-3" />
              </button>
            </span>
          ))}
        </div>
      )}
      <div className="flex gap-2">
        <input
          className="input flex-1 font-mono"
          value={launchArgInput}
          onChange={(e) => setLaunchArgInput(e.target.value)}
          onKeyDown={(e) => { if (e.key === "Enter") { e.preventDefault(); addLaunchArg(); } }}
          placeholder="--disable-features=Foo"
        />
        <button type="button" onClick={addLaunchArg} className="btn-secondary text-xs">Adicionar</button>
      </div>
    </details>

  </>;
}
