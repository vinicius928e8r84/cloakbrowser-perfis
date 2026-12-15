from urllib.parse import urlsplit


def validar(url: str) -> None:
    try:
        dados = urlsplit(url)
        porta = dados.port
    except ValueError:
        raise ValueError("Invalid proxy URL or port") from None
    if dados.scheme not in ("http", "https", "socks5"):
        conhecidos = {"ftp", "ftps", "socks4", "socks4a", "socks5h", "ws", "wss"}
        detalhe = f" '{dados.scheme}'" if dados.scheme in conhecidos else ""
        raise ValueError(f"Invalid proxy scheme{detalhe}. Must be http, https, or socks5.")
    if not dados.hostname:
        raise ValueError("Proxy URL missing hostname")
    if not porta:
        raise ValueError("Proxy URL missing port")
