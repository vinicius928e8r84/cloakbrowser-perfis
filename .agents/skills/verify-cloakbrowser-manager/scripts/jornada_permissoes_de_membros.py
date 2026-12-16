import json
import re
import sys
from pathlib import Path

from playwright.sync_api import expect


def permissoes_de_membros(j):
    pagina, url = j.pagina, j.corrida.url
    sistema = {"darwin": "macOS", "linux": "Linux", "win32": "Windows"}[sys.platform]
    arquivo = Path.home() / ".config" / "clocap" / "testes" / "contas.json"
    conta = json.loads(arquivo.read_text(encoding="utf-8"))[sistema]
    login = pagina.request.post(url + "api/sessao", data={"email": conta["email"], "senha": conta["senha"]})
    if not j.conferir("login da conta de teste", login.ok):
        return
    sessao = pagina.request.get(url + "api/sessao").json()["pessoa"]
    if not j.conferir("conta de teste Pro do sistema", (sessao["nome"], sessao["papel"]) == (conta["nome"], "admin")):
        return

    def botao(nome):
        return pagina.get_by_role("button", name=nome, exact=True)

    pagina.goto(url)
    ajustes = botao(f"Configurações, {conta['nome']}")
    expect(ajustes).to_contain_text("Usuário Pro")
    ajustes.click()
    botao("Grupos").click()

    def adicionar(destino, nivel, rotulo):
        botao(f"Ações de {destino}").click()
        botao("Adicionar membro").click()
        modal = pagina.get_by_role("dialog", name="Adicionar membro")
        pessoa = modal.get_by_role("combobox", name="Pessoa")
        opcao = pessoa.get_by_role("option", name=re.compile(r"^Operador de Demonstração"))
        pessoa.select_option(opcao.get_attribute("value"))
        permissao = modal.get_by_role("combobox", name="Permissão para os perfis")
        expect(permissao).to_have_value("ver")
        permissao.select_option(nivel)
        modal.get_by_role("button", name="Adicionar", exact=True).click()
        expect(pessoa).to_have_value("")
        espere = modal.locator("small").filter(has_text=re.compile(f"^{re.escape(rotulo)}$"))
        if j.ver(f"{destino} exibe a permissão salva", espere):
            j.fotografar(f"permissao-{nivel}")
        modal.get_by_role("button", name="Fechar", exact=True).click()

    grupo = "Grupo de demonstração"
    adicionar(grupo, "usar", "Visualizar e abrir perfis")
    botao(grupo).click()
    adicionar(f"{grupo} / Operações", "ver", "Visualizar perfis")
    membros = pagina.request.get(url + "api/grupos").json()["dados"]["members"][grupo]
    membro = next(m for m in membros if m["email"] == "operador@example.test")
    resultado = {"grupo": membro["permissaoPerfis"], "pastas": membro["permissoesDasPastas"]}
    j.conferir("grupo pode abrir e pasta sobrescreve com visualização", resultado == {
        "grupo": "usar", "pastas": {"Operações": "ver"},
    })
    j.efeito("permissoes", resultado)
