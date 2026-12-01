interface VistaVaziaProps {
  semChave: boolean;
  onAbrirConfiguracoes: () => void;
}

export function VistaVazia({ semChave, onAbrirConfiguracoes }: VistaVaziaProps) {
  if (!semChave) {
    return (
      <div className="flex items-center justify-center h-full">
        <div className="text-center">
          <p className="text-gray-500 text-sm">Select a profile or create a new one</p>
        </div>
      </div>
    );
  }
  return (
    <div className="flex items-center justify-center h-full px-6">
      <div className="max-w-sm text-center">
        <p className="text-sm font-medium text-gray-200">No license key set</p>
        <p className="mt-1.5 text-sm text-gray-500">
          Profiles need a key to launch. A free key takes one email and
          runs the latest build.
        </p>
        <div className="mt-5 flex flex-col items-center gap-2">
          <button onClick={onAbrirConfiguracoes} className="btn-primary w-56">
            Enter a key in Settings
          </button>
          <a
            href="https://cloakbrowser.dev/free"
            target="_blank"
            rel="noreferrer"
            className="btn-secondary w-56"
          >
            Get a free key
          </a>
          <a
            href="https://cloakbrowser.dev/#pricing"
            target="_blank"
            rel="noreferrer"
            className="text-xs text-gray-500 hover:text-gray-300"
          >
            See Pro plans &rarr;
          </a>
        </div>
      </div>
    </div>
  );
}
