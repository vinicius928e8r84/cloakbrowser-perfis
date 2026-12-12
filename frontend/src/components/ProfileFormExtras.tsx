import { X } from "lucide-react";
import { useState, type Dispatch, type SetStateAction } from "react";
import type { Profile, ProfileCreateData } from "../lib/api";
import { ExtensionsSection } from "./ExtensionsSection";

const TAG_COLORS = [
  "#6366f1",
  "#22c55e",
  "#f59e0b",
  "#ef4444",
  "#06b6d4",
  "#a855f7",
  "#f97316",
  "#ec4899",
];

export function ProfileFormExtras({ form, set, profile, setForm }: {
  form: ProfileCreateData;
  set: <K extends keyof ProfileCreateData>(key: K, value: ProfileCreateData[K]) => void;
  profile: Profile | null;
  setForm: Dispatch<SetStateAction<ProfileCreateData>>;
}) {
  const [tagInput, setTagInput] = useState("");
  const [tagColor, setTagColor] = useState<string | null>("#6366f1");
  const [launchArgInput, setLaunchArgInput] = useState("");

  const addTag = () => {
    const tag = tagInput.trim();
    if (!tag) return;
    if (form.tags?.some((t) => t.tag === tag)) return;
    set("tags", [...(form.tags ?? []), { tag, color: tagColor }]);
    setTagInput("");
  };

  const removeTag = (tag: string) => {
    set("tags", (form.tags ?? []).filter((t) => t.tag !== tag));
  };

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
    <section>
      <h3 className="text-xs font-semibold text-gray-400 uppercase tracking-wider mb-3">Tags</h3>
      {(form.tags ?? []).length > 0 && (
        <div className="flex flex-wrap gap-1.5 mb-3">
          {(form.tags ?? []).map((t) => (
            <span
              key={t.tag}
              className="inline-flex items-center gap-1 text-xs px-2 py-1 rounded-full bg-surface-3 text-gray-300"
              style={{ color: "#fff", backgroundColor: t.color ? `${t.color}70` : undefined }}
            >
              {t.tag}
              <button
                type="button"
                onClick={() => removeTag(t.tag)}
                className="hover:opacity-70"
              >
                <X className="h-3 w-3" />
              </button>
            </span>
          ))}
        </div>
      )}
      <div className="flex flex-wrap items-center gap-2">
        <div className="flex flex-wrap gap-1">
          {TAG_COLORS.map((c) => (
            <button
              key={c}
              type="button"
              onClick={() => setTagColor(c)}
              className="w-4 h-4 rounded-full border-2 transition-transform"
              style={{
                backgroundColor: c,
                borderColor: tagColor === c ? "#fff" : "transparent",
                transform: tagColor === c ? "scale(1.2)" : undefined,
              }}
            />
          ))}
        </div>
        <input
          className="input flex-1"
          value={tagInput}
          onChange={(e) => setTagInput(e.target.value)}
          onKeyDown={(e) => { if (e.key === "Enter") { e.preventDefault(); addTag(); } }}
          placeholder="Add tag..."
        />
        <button type="button" onClick={addTag} className="btn-secondary text-xs">
          Add
        </button>
      </div>
    </section>

    <ExtensionsSection
      profile={profile}
      copyFrom={form.extension_copy_from}
      folders={form.extension_folders ?? []}
      onCreateChange={(copyFrom, folders) => setForm((prev) => ({ ...prev, extension_copy_from: copyFrom, extension_folders: folders }))}
    />

    <details className="rounded-md border border-border bg-surface-1 p-3">
      <summary className="cursor-pointer text-xs font-semibold text-gray-400 uppercase tracking-wider">
        Advanced launch arguments
      </summary>
      <p className="text-xs text-gray-500 my-3">
        Unrestricted Chromium flags. Advanced arguments can override Manager-controlled behavior.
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
        <button type="button" onClick={addLaunchArg} className="btn-secondary text-xs">Add</button>
      </div>
    </details>

    <section>
      <h3 className="text-xs font-semibold text-gray-400 uppercase tracking-wider mb-3">Notes</h3>
      <textarea
        className="input min-h-[80px] resize-y"
        value={form.notes ?? ""}
        onChange={(e) => set("notes", e.target.value || null)}
        placeholder="Optional notes about this profile..."
      />
    </section>
  </>;
}
