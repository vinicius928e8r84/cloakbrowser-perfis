import json
import sqlite3
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

from playwright.sync_api import TimeoutError as Demorou
from playwright.sync_api import expect, sync_playwright
from jornada_shopify_2fa import shopify_2fa
from jornada_expiracao_usuario import expiracao_usuario
from jornada_processos_web import processos_web
from jornada_permissoes_de_membros import permissoes_de_membros
from jornada_software import cartao_de_atualizacao
from jornada_modelo_agente import modelo_agente

ABRIR_PERFIL_MS = 180_000
TELA_MS = 15_000
NOME_DO_MAC = "Mac de verificação"


class Corrida:
    def __init__(self, pasta, instancia, nome_dos_dados):
        self.pasta = pasta
        self.porta = instancia["porta"]
        self.pid = instancia["pid"]
        self.motor = instancia["motor"]
        self.url = f"http://127.0.0.1:{self.porta}/"
        self.dados = pasta / nome_dos_dados
        self.nome_do_perfil = f"Verificação {pasta.name}"
        self.linhas = []
        self.falhou = 0

    def api(self, metodo, caminho, corpo=None):
        dados = None if corpo is None else json.dumps(corpo).encode()
        pedido = urllib.request.Request(f"http://127.0.0.1:{self.porta}{caminho}", data=dados, method=metodo)
        if dados is not None:
            pedido.add_header("Content-Type", "application/json")
        try:
            with urllib.request.urlopen(pedido, timeout=10) as resposta:
                return resposta.status, json.loads(resposta.read() or b"null")
        except urllib.error.HTTPError as erro:
            return erro.code, None
        except (urllib.error.URLError, OSError, ValueError):
            return None, None

    def perfil(self):
        _, perfis = self.api("GET", "/api/profiles")
        return next((p for p in perfis or [] if p["name"] == self.nome_do_perfil), None)


class Jornada:
    def __init__(self, corrida, nome, pagina):
        self.corrida = corrida
        self.nome = nome
        self.pagina = pagina
        self.pasta = corrida.pasta / "evidencias" / nome
        self.passo = 0
        self.efeitos = {}

    def anotar(self, tipo, rotulo, extra=""):
        linha = f"{tipo:<6} {self.nome}: {rotulo}" + (f" ({extra})" if extra else "")
        self.corrida.linhas.append(linha)
        sys.stdout.write(linha + "\n")
        sys.stdout.flush()

    def conferir(self, rotulo, ok, extra=""):
        self.anotar("OK" if ok else "FALHOU", rotulo, "" if ok else extra)
        if not ok:
            self.corrida.falhou += 1
        return ok

    def ver(self, rotulo, localizador, tempo=TELA_MS):
        try:
            expect(localizador).to_be_visible(timeout=tempo)
            return self.conferir(rotulo, True)
        except AssertionError as erro:
            return self.conferir(rotulo, False, str(erro).splitlines()[0])

    def fotografar(self, rotulo):
        self.passo += 1
        base = self.pasta / f"{self.passo:02d}-{rotulo}"
        self.pagina.screenshot(path=str(base) + ".png", full_page=True)
        (Path(str(base) + ".aria.yml")).write_text(self.pagina.locator("body").aria_snapshot(), encoding="utf-8")

    def efeito(self, chave, valor):
        self.efeitos[chave] = valor


def barra(pagina):
    return pagina.get_by_label("Profile sidebar")


def abrir_app(j):
    c, p = j.corrida, j.pagina
    p.goto(c.url)
    j.ver("a barra de perfis aparece", barra(p))
    j.ver("o botão New Profile aparece", p.get_by_role("button", name="New Profile"))
    j.ver("o botão Configurações aparece", p.get_by_title("Configurações"))
    j.ver("o botão de sair aparece", p.get_by_title("Sair do Manager (para o servidor)"))
    _, status = c.api("GET", "/api/status")
    sem_chave = (status or {}).get("license_tier", "none") == "none"
    if (status or {}).get("profiles_total", 0) == 0:
        j.ver("a lista vazia diz No profiles yet", barra(p).get_by_text("No profiles yet"))
    texto = "No license key set" if sem_chave else "Select a profile or create a new one"
    j.ver(f"a vista vazia diz '{texto}' (licença: {(status or {}).get('license_tier')})", p.get_by_text(texto, exact=True))
    j.fotografar("tela-inicial")
    _, ajustes = c.api("GET", "/api/settings")
    dados = Path((ajustes or {}).get("data_dir", "")).resolve()
    j.conferir("o Manager usa a pasta de dados da corrida", dados == c.dados.resolve(), str(dados))
    j.conferir("o banco nasceu na pasta de dados", (c.dados / "profiles.db").exists())
    j.conferir("modo nativo, janela própria", (status or {}).get("runtime_mode") == "native" and (status or {}).get("viewer_mode") == "native-window",
               json.dumps(status))
    j.efeito("status", {k: (status or {}).get(k) for k in ("host_os", "runtime_mode", "viewer_mode", "license_tier", "binary_version", "profiles_total")})


def criar_pela_tela(j):
    c, p = j.corrida, j.pagina
    p.get_by_role("button", name="New Profile").click()
    j.ver("o formulário New Profile abre", p.get_by_role("heading", name="New Profile"))
    p.get_by_placeholder("e.g. Amazon Seller #1").fill(c.nome_do_perfil)
    j.fotografar("formulario-preenchido")
    p.get_by_role("button", name="Create", exact=True).click()
    j.ver("o perfil aparece na barra", barra(p).get_by_text(c.nome_do_perfil, exact=True))
    j.ver("a tela passa a Edit Profile", p.get_by_role("heading", name="Edit Profile"))


def criar_perfil(j):
    c, p = j.corrida, j.pagina
    p.goto(c.url)
    expect(barra(p)).to_be_visible(timeout=TELA_MS)
    antes = len(c.api("GET", "/api/profiles")[1] or [])
    criar_pela_tela(j)
    j.ver(f"o filtro Todos conta {antes + 1}", barra(p).get_by_role("button", name=f"Todos {antes + 1}"))
    j.fotografar("perfil-criado")
    perfil = c.perfil()
    j.conferir("a API devolve o perfil novo", perfil is not None)
    if perfil is None:
        return
    with sqlite3.connect(c.dados / "profiles.db") as banco:
        linha = banco.execute("select name, user_data_dir from profiles where id = ?", (perfil["id"],)).fetchone()
    j.conferir("a linha está no banco da corrida", linha is not None and linha[0] == c.nome_do_perfil)
    pasta = Path(linha[1]) if linha else None
    j.conferir("a pasta do perfil fica dentro da pasta de dados", pasta is not None and c.dados.resolve() in pasta.resolve().parents, str(pasta))
    j.efeito("perfil", {"id": perfil["id"], "nome": perfil["name"], "pasta": str(pasta)})


def abrir_perfil(j):
    c, p = j.corrida, j.pagina
    p.goto(c.url)
    expect(barra(p)).to_be_visible(timeout=TELA_MS)
    if c.perfil() is None:
        j.anotar("OK", "pré-condição: não havia perfil da corrida, criado pela tela")
        criar_pela_tela(j)
    perfil = c.perfil()
    if not j.conferir("há o perfil da corrida", perfil is not None):
        return
    barra(p).get_by_text(c.nome_do_perfil, exact=True).click()
    p.get_by_role("button", name="Launch", exact=True).click()
    j.fotografar("abrindo")
    aberto = p.get_by_role("heading", name="Opened in a native window")
    erro = p.locator(".bg-red-500\\/10, .bg-red-600\\/15")
    inicio = time.monotonic()
    try:
        expect(aberto.or_(erro.first)).to_be_visible(timeout=ABRIR_PERFIL_MS)
    except AssertionError:
        pass
    j.efeito("segundos_para_abrir", round(time.monotonic() - inicio, 1))
    if not j.ver("a tela diz Opened in a native window", aberto, tempo=1000):
        if erro.count():
            j.anotar("FALHOU", "o Manager mostrou erro ao abrir", erro.first.inner_text().strip()[:300])
        j.fotografar("erro-ao-abrir")
        return
    j.ver("o botão vira Stop", p.get_by_role("button", name="Stop", exact=True))
    j.fotografar("perfil-aberto")
    _, estado = c.api("GET", f"/api/profiles/{perfil['id']}/status")
    j.conferir("a API diz running", (estado or {}).get("status") == "running", json.dumps(estado))
    codigo, versao = c.api("GET", f"/api/profiles/{perfil['id']}/cdp/json/version")
    j.conferir("o navegador do perfil responde pelo CDP do Manager", codigo == 200 and bool((versao or {}).get("Browser")), str(codigo))
    pasta = Path(perfil.get("user_data_dir") or "")
    if not pasta.is_absolute():
        with sqlite3.connect(c.dados / "profiles.db") as banco:
            pasta = Path(banco.execute("select user_data_dir from profiles where id = ?", (perfil["id"],)).fetchone()[0])
    j.conferir("o navegador escreveu na pasta do perfil (Local State)", (pasta / "Local State").exists(), str(pasta))
    j.efeito("navegador", (versao or {}).get("Browser"))
    p.get_by_role("button", name="Stop", exact=True).click()
    j.ver("o botão volta a Launch", p.get_by_role("button", name="Launch", exact=True), tempo=60_000)
    j.fotografar("perfil-parado")
    _, estado = c.api("GET", f"/api/profiles/{perfil['id']}/status")
    j.conferir("a API diz stopped", (estado or {}).get("status") == "stopped", json.dumps(estado))
    codigo, _ = c.api("GET", f"/api/profiles/{perfil['id']}/cdp/json/version")
    j.conferir("o CDP do perfil não responde mais", codigo != 200, str(codigo))


def configuracoes(j):
    c, p = j.corrida, j.pagina
    p.goto(c.url)
    expect(barra(p)).to_be_visible(timeout=TELA_MS)
    p.get_by_title("Configurações").click()
    janela = p.get_by_role("dialog", name="Configurações")
    j.ver("a janela Configurações abre", janela)
    janela.get_by_role("button", name="Software", exact=True).click()
    j.ver("a seção Este Mac mostra o nome", janela.get_by_label("Nome do computador"))
    j.ver("a seção Este Mac mostra o campo da chave", janela.get_by_label("Licença do CloakBrowser"))
    j.ver("a pasta de dados mostrada é a da corrida", janela.get_by_text(str(c.dados), exact=True))
    j.fotografar("este-mac")
    janela.get_by_label("Nome do computador").fill(NOME_DO_MAC)
    janela.get_by_role("button", name="Salvar", exact=True).click()
    try:
        expect(janela).to_be_hidden(timeout=TELA_MS)
        j.conferir("Salvar fecha a janela", True)
    except AssertionError:
        j.conferir("Salvar fecha a janela", False, "a janela continuou aberta")
    _, ajustes = c.api("GET", "/api/settings")
    j.conferir("a API devolve o nome novo", (ajustes or {}).get("mac_name") == NOME_DO_MAC, str((ajustes or {}).get("mac_name")))
    gravado = json.loads((c.dados / "settings.json").read_text(encoding="utf-8")) if (c.dados / "settings.json").exists() else {}
    j.conferir("settings.json da corrida guarda o nome", gravado.get("mac_name") == NOME_DO_MAC)
    p.get_by_title("Configurações").click()
    secoes = janela.get_by_label("Seções das configurações")
    janela.get_by_role("button", name="Software", exact=True).click()
    j.ver("ao reabrir, o nome salvo aparece", janela.get_by_label("Nome do computador"))
    try:
        expect(janela.get_by_label("Nome do computador")).to_have_value(NOME_DO_MAC, timeout=TELA_MS)
        j.conferir("o campo traz o nome salvo", True)
    except AssertionError:
        j.conferir("o campo traz o nome salvo", False, janela.get_by_label("Nome do computador").input_value())
    secoes.get_by_role("button", name="Software").click()
    j.ver("a seção Sistema abre em Software", janela.get_by_role("heading", name="Sistema", exact=True))
    j.ver("a versão do aplicativo aparece", janela.get_by_role("region", name="Sistema").get_by_text("Clocap Browser", exact=True))
    j.fotografar("compartilhamento")
    secoes.get_by_role("button", name="Aquecimento").click()
    j.ver("a seção Aquecimento mostra a Chave da IA", janela.get_by_role("heading", name="Chave da IA"))
    j.ver("a seção Aquecimento mostra as listas", janela.get_by_role("heading", name="Aquecimento"))
    j.fotografar("aquecimento")
    janela.get_by_title("Fechar").click()
    try:
        expect(janela).to_be_hidden(timeout=TELA_MS)
        j.conferir("Fechar fecha a janela", True)
    except AssertionError:
        j.conferir("Fechar fecha a janela", False)
    j.efeito("mac_name", (ajustes or {}).get("mac_name"))


def vivo(pid):
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from verificar import vivo as conferir_vivo

    return conferir_vivo(pid)


def sair(j):
    c, p = j.corrida, j.pagina
    p.goto(c.url)
    expect(barra(p)).to_be_visible(timeout=TELA_MS)
    pergunta = []

    def aceitar(dialogo):
        pergunta.append(dialogo.message)
        dialogo.accept()

    p.once("dialog", aceitar)
    p.get_by_title("Sair do Manager (para o servidor)").click()
    j.ver("a tela diz O CloakBrowser Manager parou", p.get_by_role("heading", name="O CloakBrowser Manager parou"), tempo=60_000)
    j.conferir("o Manager perguntou antes de sair", bool(pergunta))
    j.fotografar("manager-parou")
    limite = time.monotonic() + 30
    while vivo(c.pid) and time.monotonic() < limite:
        time.sleep(0.5)
    j.conferir("o processo do Manager terminou", not vivo(c.pid))
    j.conferir("a porta não responde mais", c.api("GET", "/api/health")[0] is None)
    j.efeito("pergunta", pergunta[0] if pergunta else None)


def cloud_api(j):
    p, url = j.pagina, j.corrida.url
    sistema, nome = {"darwin": ("macOS", "Teste-MacBook"), "linux": ("Linux", "Teste-Linux"),
                     "win32": ("Windows", "Teste-Windowns")}[sys.platform]
    arquivo = Path.home() / ".config/clocap/testes/contas.json"
    conta = json.loads(arquivo.read_text(encoding="utf-8"))[sistema]
    login = p.request.post(url + "api/sessao", data={"email": conta["email"], "senha": conta["senha"]})
    if not j.conferir("login da conta de teste", login.ok):
        return
    sessao = p.request.get(url + "api/sessao").json()["pessoa"]
    if not j.conferir("sessão de teste Pro do sistema", (sessao["nome"], sessao["papel"]) == (nome, "admin")):
        return
    p.goto(url)
    ajustes = p.get_by_role("button", name="Configurações, " + nome)
    expect(ajustes).to_contain_text("Usuário Pro")
    ajustes.click()
    p.get_by_role("button", name="APIs", exact=True).click()
    cloud = p.get_by_role("region", name="Cloud API")
    j.ver("seção Cloud API aparece", cloud)
    j.fotografar("cloud-api")
    cloud.get_by_role("link", name="Ver documentação").click()
    docs = p.get_by_role("main")
    j.ver("a página inicial da documentação abre", docs.get_by_role("heading", name="Documentação da Cloud API"))
    j.ver("a documentação mostra o endereço dos perfis", docs.get_by_text(url + "cloud-api/v1/perfis"))
    j.fotografar("documentacao")
    docs.get_by_role("link", name="Home do Clocap").click()
    ajustes.click()
    p.get_by_role("button", name="APIs", exact=True).click()
    cloud.get_by_role("button", name="Gerar token API").click()
    modal = p.get_by_role("dialog", name="Token da Cloud API")
    token = modal.get_by_label("Token API", exact=True).input_value()
    j.ver("a ação de copiar está disponível", modal.get_by_role("button", name="Copiar token"))
    modal.get_by_role("button", name="Fechar").click()
    resposta = p.request.get(url + "cloud-api/v1/perfis", headers={"Authorization": "Bearer " + token})
    j.conferir("o token autentica a consulta documentada", resposta.ok and isinstance(resposta.json(), list))
    cabecalho = {"Authorization": "Bearer " + token}
    criado = p.request.post(url + "cloud-api/v1/perfis", headers=cabecalho,
                            data={"name": "Perfil Cloud " + j.corrida.pasta.name, "descricao": "Teste de integração"})
    if not j.conferir("perfil criado pela Cloud API", criado.status == 201):
        return
    recurso = url + "cloud-api/v1/perfis/" + criado.json()["id"]
    for secao in ("descricao", "logins", "usuario", "loja", "contestacao", "arquivos"):
        j.conferir("consulta da seção " + secao, p.request.get(recurso + "/" + secao, headers=cabecalho).ok)
    j.conferir("descrição editada", p.request.put(recurso + "/descricao", headers=cabecalho,
                                                  data={"descricao": "Revisado"}).json() == {"descricao": "Revisado"})
    j.conferir("descrição limpa", p.request.delete(recurso + "/descricao", headers=cabecalho).status == 204)
    j.conferir("perfil preservado", p.request.get(recurso, headers=cabecalho).json()["descricao"] is None)
    from jornada_cloud_grupos import conferir_acoes, conferir_grupos
    conferir_acoes(j, recurso, cabecalho)
    conferir_grupos(j, recurso, cabecalho)
    j.conferir("perfil de teste enviado à Lixeira", p.request.delete(recurso, headers=cabecalho).status == 204)
    j.conferir("perfil arquivado sai da consulta", p.request.get(recurso, headers=cabecalho).status == 404)



PASSOS = {
    "modelo-agente": modelo_agente,
    "cartao-de-atualizacao": cartao_de_atualizacao,
    "permissoes-de-membros": permissoes_de_membros,
    "expiracao-usuario": expiracao_usuario,
    "processos-web": processos_web,
    "cloud-api": cloud_api,
    "shopify-2fa": shopify_2fa,
    "abrir-app": abrir_app,
    "criar-perfil": criar_perfil,
    "abrir-perfil": abrir_perfil,
    "configuracoes": configuracoes,
    "sair": sair,
}


def rodar(pasta, instancia, nomes, nome_dos_dados):
    corrida = Corrida(pasta, instancia, nome_dos_dados)
    desconhecidas = [n for n in nomes if n not in PASSOS]
    if desconhecidas:
        sys.stdout.write(f"jornada desconhecida: {', '.join(desconhecidas)}; as que existem: {', '.join(PASSOS)}\n")
        return 2
    for nome in nomes:
        destino = pasta / "evidencias" / nome
        if destino.exists() and any(destino.iterdir()):
            sys.stdout.write(f"evidências de '{nome}' já existem em {destino}: rode esta jornada noutra corrida\n")
            return 2
    sys.stdout.write(f"corrida {pasta.name}: motor {corrida.motor}, commit {instancia.get('commit')}\n")
    with sync_playwright() as pw:
        navegador = pw.chromium.launch(headless=True)
        try:
            for nome in nomes:
                destino = pasta / "evidencias" / nome
                destino.mkdir(parents=True, exist_ok=True)
                contexto = navegador.new_context(viewport={"width": 1440, "height": 900}, record_video_dir=str(destino / "video"))
                pagina = contexto.new_page()
                jornada = Jornada(corrida, nome, pagina)
                try:
                    PASSOS[nome](jornada)
                except (Demorou, AssertionError, OSError, KeyError, TypeError) as erro:
                    jornada.conferir("a jornada chegou ao fim", False, f"{type(erro).__name__}: {str(erro).splitlines()[0][:300]}")
                    try:
                        jornada.fotografar("onde-parou")
                    except Exception:
                        pass
                finally:
                    (destino / "efeitos.json").write_text(json.dumps(jornada.efeitos, indent=2, ensure_ascii=False), encoding="utf-8")
                    contexto.close()
        finally:
            navegador.close()
    resultado = "RESULTADO: tudo certo" if not corrida.falhou else f"RESULTADO: FALHOU ({corrida.falhou})"
    corrida.linhas.append(resultado)
    sys.stdout.write(resultado + "\n")
    with open(pasta / "evidencias" / "resultado.txt", "a", encoding="utf-8") as arquivo:
        arquivo.write("\n".join(corrida.linhas) + "\n")
    return 0 if not corrida.falhou else 1
