from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

USO = """Mexe e confere o conteúdo de um perfil de teste aberto pelo Manager, pelo CDP do próprio Manager.

  extensao PASTA       escreve na PASTA a extensão de teste (um contador que sobe a cada abertura do popup)
  semear --cdp URL     no primeiro Mac: cookie com validade, login com cookie de sessão, senha salva,
                       histórico, contador da extensão em 3, três abas abertas; imprime o resultado em JSON
  conferir --cdp URL --antes ARQUIVO
                       no outro Mac: confere tudo o que o semear deixou e a impressão digital igual;
                       imprime OK/FALHOU por item e sai com 1 se algo falhou

A URL do CDP é a que o Manager devolve ao abrir o perfil (http://127.0.0.1:PORTA/api/profiles/ID/cdp),
pelo túnel do SSH até a porta do Manager no Mac. Só sites públicos de teste; nenhuma conta real.
"""

COOKIE = "https://httpbin.org/response-headers?Set-Cookie=teste%3Dviagem%3B%20Max-Age%3D2592000"
COOKIES = "https://httpbin.org/cookies"
LOGIN = "https://the-internet.herokuapp.com/login"
LOGADO = "https://the-internet.herokuapp.com/secure"
USUARIO, SENHA = "tomsmith", "SuperSecretPassword!"
HISTORICO = ("https://example.com/", "https://httpbin.org/html")
ABAS = (COOKIES, LOGADO, "https://example.com/")
NOME_DA_EXTENSAO = "Contador de teste dos dois Macs"

MANIFESTO = {
    "manifest_version": 3,
    "name": NOME_DA_EXTENSAO,
    "version": "1.0",
    "permissions": ["storage"],
    "background": {"service_worker": "sw.js"},
    "action": {"default_popup": "popup.html"},
}
POPUP = '<!doctype html><meta charset="utf-8"><body>Contador: <b id="n">?</b><script src="popup.js"></script></body>\n'
POPUP_JS = (
    "chrome.storage.local.get({n: 0}, (r) => { const n = r.n + 1; "
    "chrome.storage.local.set({n}, () => { document.getElementById('n').textContent = String(n); }); });\n"
)

DIGITAL_JS = """async () => {
  const gl = document.createElement('canvas').getContext('webgl');
  const info = gl && gl.getExtension('WEBGL_debug_renderer_info');
  const c = document.createElement('canvas');
  c.width = 240; c.height = 60;
  const x = c.getContext('2d');
  x.textBaseline = 'top'; x.font = '16px Arial'; x.fillStyle = '#f60'; x.fillRect(10, 10, 100, 30);
  x.fillStyle = '#069'; x.fillText('dois Macs, um perfil', 4, 20);
  const bytes = new TextEncoder().encode(c.toDataURL());
  const hash = Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256', bytes)))
    .map((b) => b.toString(16).padStart(2, '0')).join('');
  return {
    agente: navigator.userAgent,
    plataforma: navigator.platform,
    idiomas: navigator.languages.join(','),
    fuso: Intl.DateTimeFormat().resolvedOptions().timeZone,
    nucleos: navigator.hardwareConcurrency,
    tela: [screen.width, screen.height, devicePixelRatio].join('x'),
    gpu: info ? gl.getParameter(info.UNMASKED_RENDERER_WEBGL) : null,
    canvas: hash,
  };
}"""

TEXTO_PROFUNDO_JS = """(seletor) => {
  const achados = [];
  const andar = (raiz) => {
    raiz.querySelectorAll(seletor).forEach((e) => achados.push((e.shadowRoot || e).textContent));
    raiz.querySelectorAll('*').forEach((e) => { if (e.shadowRoot) andar(e.shadowRoot); });
  };
  andar(document);
  return achados.join(' ');
}"""


def escrever_extensao(pasta: Path) -> None:
    pasta.mkdir(parents=True, exist_ok=True)
    (pasta / "manifest.json").write_text(json.dumps(MANIFESTO, indent=2), encoding="utf-8")
    (pasta / "popup.html").write_text(POPUP, encoding="utf-8")
    (pasta / "popup.js").write_text(POPUP_JS, encoding="utf-8")
    (pasta / "sw.js").write_text("self.addEventListener('install', () => self.skipWaiting());\n", encoding="utf-8")


def id_da_extensao(contexto) -> str | None:
    for trabalhador in contexto.service_workers:
        if trabalhador.url.startswith("chrome-extension://") and trabalhador.url.endswith("/sw.js"):
            return trabalhador.url.split("/")[2]
    try:
        trabalhador = contexto.wait_for_event("serviceworker", timeout=10000)
    except Exception:
        return None
    return trabalhador.url.split("/")[2] if trabalhador.url.startswith("chrome-extension://") else None


def contar(contexto, extensao: str) -> int:
    pagina = contexto.new_page()
    pagina.goto(f"chrome-extension://{extensao}/popup.html")
    pagina.wait_for_function("document.getElementById('n').textContent !== '?'")
    valor = int(pagina.locator("#n").inner_text())
    pagina.close()
    return valor


def texto_profundo(pagina, endereco: str, seletor: str) -> str:
    pagina.goto(endereco)
    pagina.wait_for_timeout(1500)
    return pagina.evaluate(TEXTO_PROFUNDO_JS, seletor)


def salvar_senha(contexto) -> None:
    pagina = contexto.new_page()
    pagina.goto("chrome://password-manager/passwords")
    pagina.locator("#addPasswordButton").click()
    pagina.locator("#websiteInput input").fill(LOGIN)
    pagina.locator("#usernameInput input").fill(USUARIO)
    pagina.locator("#passwordInput input").fill(SENHA)
    pagina.locator("add-password-dialog #addButton").click()
    pagina.wait_for_timeout(1000)
    pagina.close()


def senha_salva(contexto) -> bool:
    pagina = contexto.new_page()
    achou = "the-internet.herokuapp.com" in texto_profundo(pagina, "chrome://password-manager/passwords", "password-list-item")
    pagina.close()
    return achou


def no_historico(contexto) -> dict[str, bool]:
    pagina = contexto.new_page()
    texto = texto_profundo(pagina, "chrome://history", "history-item")
    pagina.close()
    return {endereco: endereco.split("/")[2] in texto for endereco in HISTORICO}


def digital(contexto) -> dict:
    pagina = contexto.new_page()
    pagina.goto("https://example.com/")
    resultado = pagina.evaluate(DIGITAL_JS)
    pagina.close()
    return resultado


def cookie_de_viagem(contexto) -> bool:
    return any(c["name"] == "teste" and c["value"] == "viagem" and c["expires"] > 0 for c in contexto.cookies("https://httpbin.org"))


def semear(contexto) -> dict:
    extensao = id_da_extensao(contexto)
    if extensao is None:
        raise RuntimeError(f"A extensão '{NOME_DA_EXTENSAO}' não está carregada no perfil.")
    pagina = contexto.pages[0] if contexto.pages else contexto.new_page()
    pagina.goto(COOKIE)
    for endereco in HISTORICO:
        pagina.goto(endereco)
    pagina.goto(LOGIN)
    pagina.fill("#username", USUARIO)
    pagina.fill("#password", SENHA)
    pagina.click("button[type=submit]")
    pagina.wait_for_url(LOGADO)
    salvar_senha(contexto)
    contador = 0
    for _ in range(3):
        contador = contar(contexto, extensao)
    for sobra in contexto.pages[1:]:
        sobra.close()
    pagina.goto(ABAS[0])
    for endereco in ABAS[1:]:
        contexto.new_page().goto(endereco)
    return {
        "extensao": extensao,
        "contador": contador,
        "cookie": cookie_de_viagem(contexto),
        "senha": senha_salva(contexto),
        "historico": all(no_historico(contexto).values()),
        "digital": digital(contexto),
    }


def conferir(contexto, antes: dict) -> list[tuple[str, bool, str]]:
    abertas = [p.url for p in contexto.pages]
    itens = [("três abas voltaram", all(a in abertas for a in ABAS), ", ".join(abertas))]
    itens.append(("cookie com validade chegou", cookie_de_viagem(contexto), ""))
    pagina = contexto.new_page()
    pagina.goto(LOGADO)
    itens.append(("login só com cookie de sessão continua", pagina.url.startswith(LOGADO), pagina.url))
    pagina.close()
    itens.append(("senha salva aparece", senha_salva(contexto), ""))
    historico = no_historico(contexto)
    itens.append(("histórico chegou", all(historico.values()), json.dumps(historico)))
    extensao = id_da_extensao(contexto)
    contador = contar(contexto, extensao) if extensao else None
    itens.append(("extensão chegou e o contador continua", contador == antes["contador"] + 1, f"contador {contador}"))
    agora = digital(contexto)
    diferentes = sorted(k for k in antes["digital"] if antes["digital"][k] != agora.get(k))
    itens.append(("impressão digital igual", not diferentes, "diferem: " + ", ".join(diferentes) if diferentes else ""))
    return itens


def com_contexto(cdp: str, funcao):
    from playwright.sync_api import sync_playwright

    with sync_playwright() as p:
        navegador = p.chromium.connect_over_cdp(cdp)
        return funcao(navegador.contexts[0])


def principal(argv: list[str] | None = None) -> int:
    analisador = argparse.ArgumentParser(description=USO, formatter_class=argparse.RawDescriptionHelpFormatter)
    analisador.add_argument("comando", choices=("extensao", "semear", "conferir"))
    analisador.add_argument("pasta", nargs="?", type=Path)
    analisador.add_argument("--cdp")
    analisador.add_argument("--antes", type=Path)
    pedido = analisador.parse_args(argv)
    if pedido.comando == "extensao":
        if pedido.pasta is None:
            analisador.error("extensao precisa da PASTA")
        escrever_extensao(pedido.pasta)
        return 0
    if not pedido.cdp:
        analisador.error("falta --cdp")
    if pedido.comando == "semear":
        resultado = com_contexto(pedido.cdp, semear)
        sys.stdout.write(json.dumps(resultado, ensure_ascii=False, indent=2) + "\n")
        return 0 if resultado["cookie"] and resultado["senha"] and resultado["historico"] and resultado["contador"] == 3 else 1
    if pedido.antes is None:
        analisador.error("conferir precisa de --antes (o JSON que o semear imprimiu)")
    antes = json.loads(pedido.antes.read_text(encoding="utf-8"))
    itens = com_contexto(pedido.cdp, lambda contexto: conferir(contexto, antes))
    for rotulo, ok, extra in itens:
        sys.stdout.write(f"{'OK    ' if ok else 'FALHOU'} {rotulo}{' (' + extra + ')' if extra else ''}\n")
    return 0 if all(ok for _, ok, _ in itens) else 1


if __name__ == "__main__":
    sys.exit(principal())
