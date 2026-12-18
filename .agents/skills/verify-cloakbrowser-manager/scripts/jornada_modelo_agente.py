import json
import sys
from pathlib import Path

from playwright.sync_api import expect


def modelo_agente(j):
    p = j.pagina
    sistema, nome = {"darwin": ("macOS", "Teste-MacBook"), "linux": ("Linux", "Teste-Linux"),
                     "win32": ("Windows", "Teste-Windowns")}[sys.platform]
    conta = json.loads((Path.home() / ".config/clocap/testes/contas.json").read_text())[sistema]
    assert conta["nome"] == nome
    p.goto(j.corrida.url)
    p.get_by_label("E-mail", exact=True).fill(conta["email"])
    p.get_by_label("Senha", exact=True).fill(conta["senha"])
    p.get_by_role("button", name="Entrar", exact=True).click()
    ajustes = p.get_by_role("button", name="Configurações, " + nome, exact=True)
    expect(ajustes).to_contain_text("Usuário Pro")
    ajustes.click()
    p.get_by_role("button", name="Modelos", exact=True).click()
    seletores = p.locator(".ui-modelo .gatilho-seletor")
    nomes = ["Cérebro", "Aquecimento", "Copys", "Imagem", "Vídeo", "Arquivos"]
    expect(seletores).to_have_count(len(nomes))
    for posicao, rotulo in enumerate(nomes):
        expect(seletores.nth(posicao)).to_have_attribute("aria-label", rotulo + ": " + seletores.nth(posicao).inner_text())
    expect(p.get_by_text("Interesses e cidade do perfil")).to_have_count(0)
    expect(seletores.last).to_be_enabled()
    seletores.last.click()
    documentos = p.get_by_role("group", name="Opções de Arquivos")
    expect(documentos.get_by_role("button", name="OpenAI", exact=True)).to_be_visible()
    seletores.last.click()
    agente = seletores.first
    expect(agente).to_have_text("Escolher modelo")
    j.fotografar("agente-disponivel")
    agente.click()
    painel = p.get_by_role("group", name="Opções de Cérebro")
    painel.get_by_role("button", name="OpenAI", exact=True).click()
    painel.get_by_role("button", name="GPT-5.4", exact=True).click()
    expect(p.get_by_role("status").filter(has_text="Modelo salvo para Cérebro.")).to_be_visible()
    p.get_by_role("button", name="Usuário", exact=True).click()
    p.get_by_role("button", name="Modelos", exact=True).click()
    expect(agente).to_have_text("GPT-5.4")
    gravado = json.loads((j.corrida.dados / "settings.json").read_text())["modelos_ia"]["agente"]
    j.conferir("a escolha do Agente persiste na tela e no disco", gravado == "gpt-5.4")
    j.efeito("modelo_agente", gravado)
    j.fotografar("modelo-salvo")
    for tema in ("light", "dark"):
        p.get_by_role("button", name="Ativar tema " + ("claro" if tema == "light" else "escuro"), exact=True).click()
        expect(p.locator("html")).to_have_attribute("data-tema", tema)
        for largura in (1310, 390):
            p.set_viewport_size({"width": largura, "height": 850})
            j.ver("Agente acessível em " + tema + " " + str(largura), agente)
            j.fotografar(tema + "-" + str(largura))
    p.set_viewport_size({"width": 1310, "height": 850})
    agente.click()
    painel.get_by_role("button", name="Escolher modelo", exact=True).click()
    expect(p.get_by_role("status").filter(has_text="Modelo salvo para Cérebro.")).to_be_visible()
    p.reload()
    ajustes.click()
    p.get_by_role("button", name="Modelos", exact=True).click()
    expect(agente).to_have_text("Escolher modelo")
    j.conferir("a escolha pode ser limpa", True)
