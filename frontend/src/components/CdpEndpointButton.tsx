import { useState } from "react";
import { BotaoDeCopia } from "./AcoesDoCampo";

interface CdpEndpointButtonProps {
  cdpUrl: string | null;
}

export function CdpEndpointButton({ cdpUrl }: CdpEndpointButtonProps) {
  const [copied, setCopied] = useState(false);

  if (!cdpUrl) return null;

  const copyEndpoint = () => {
    const endpoint = `${window.location.protocol}//${window.location.host}${cdpUrl}`;
    navigator.clipboard?.writeText(endpoint).then(() => {
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    }).catch((error) => console.warn("[cdp] copy failed:", error));
  };

  return (
    <BotaoDeCopia rotulo="Copy CDP endpoint URL" confirmacao="Copied!" copiado={copied} onClick={copyEndpoint} />
  );
}
