export function enderecoDoPortal() {
  const configurado = import.meta.env.VITE_PORTAL_URL;
  if (!configurado) return;
  try {
    const url = new URL(configurado);
    const local = url.protocol === "http:" && ["localhost", "127.0.0.1"].includes(url.hostname);
    if (!local && url.protocol !== "https:") return;
    if (url.username || url.password || url.pathname !== "/" || url.search || url.hash) return;
    return url.origin + "/";
  } catch {
    return;
  }
}
