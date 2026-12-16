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
    botao("Membros").click()
    expect(pagina.get_by_role("heading", name="Membros 0")).to_be_visible()
    j.fotografar("membros-sem-amizade")

    ajustes.click()
    botao("Amigos").click()
    expect(pagina.get_by_role("listitem").filter(has_text="Operador de Demonstração")).to_be_visible()
    botao("Aceitar").click()
    expect(pagina.get_by_text("Amizade aceita.")).to_be_visible()
    j.fotografar("amizade-aceita")

    botao("Membros").click()
    expect(pagina.get_by_role("heading", name="Membros 1")).to_be_visible()
    expect(pagina.get_by_text("Operador de Demonstração", exact=True)).to_be_visible()
    ajustes.click()
    botao("Grupos").click()

    def adicionar(destino, nivel):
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
        menu = modal.get_by_role("button", name="Opções de Operador de Demonstração")
        if j.ver(f"{destino} exibe o membro com menu de ações", menu):
            j.fotografar(f"permissao-{nivel}")
        modal.get_by_role("button", name="Fechar", exact=True).click()

    grupo = "Grupo de demonstração"
    adicionar(grupo, "usar")
    botao(grupo).click()
    adicionar(f"{grupo} / Operações", "ver")
    membros = pagina.request.get(url + "api/grupos").json()["dados"]["members"][grupo]
    membro = next(m for m in membros if m["email"] == "operador@example.test")
    resultado = {"grupo": membro["permissaoPerfis"], "pastas": membro["permissoesDasPastas"]}
    j.conferir("grupo pode abrir e pasta sobrescreve com visualização", resultado == {
        "grupo": "usar", "pastas": {"Operações": "ver"},
    })
    j.efeito("permissoes", resultado)

    botao("Perfis").click()
    botao("Opções de Perfil avulso de demonstração").click()
    botao("Compartilhar perfil").click()
    modal = pagina.get_by_role("dialog", name="Compartilhar perfil")
    amigos = modal.get_by_role("combobox", name="Pessoa")
    expect(amigos.get_by_role("option")).to_have_text(["Selecione um amigo", "Operador de Demonstração"])
    amigos.select_option(label="Operador de Demonstração")
    modal.get_by_role("button", name="Compartilhar", exact=True).click()
    expect(modal.get_by_text("Operador de Demonstração · ver")).to_be_visible()
    j.fotografar("perfil-avulso-compartilhado")
    j.conferir("amizade habilita grupo, pasta e perfil individual", True)
