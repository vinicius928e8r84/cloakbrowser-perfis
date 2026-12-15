from playwright.sync_api import expect


def processos_web(j):
    p = j.pagina
    p.goto(j.corrida.url)
    p.get_by_role("button", name="Novo perfil", exact=True).click()
    p.get_by_role("button", name="Manual", exact=True).click()
    abas = p.get_by_role("navigation", name="Seções do perfil")
    expect(abas.get_by_role("button")).to_have_text([
        "Perfil", "Logins", "Usuário", "Loja", "Contestação", "Processos", "Arquivos",
    ])
    j.conferir("Processos aparece entre Contestação e Arquivos", True)
    j.fotografar("abas-do-perfil")
    abas.get_by_role("button", name="Processos", exact=True).click()
    expect(abas.get_by_role("button", name="Processos", exact=True)).to_have_attribute("aria-pressed", "true")
    processos = p.get_by_role("region", name="Processos", exact=True)
    expect(processos.locator("summary")).to_have_text(["Perfil", "Logins", "Usuário", "Loja"])
    j.ver("a aba Processos mostra quatro seções recolhíveis", processos)
    j.fotografar("processos-recolhidos")
    for nome in ["Perfil", "Logins", "Usuário", "Loja"]:
        titulo = processos.get_by_text(nome, exact=True)
        secao = titulo.locator("..")
        expect(secao).not_to_have_attribute("open", "")
        titulo.click()
        expect(secao).to_have_attribute("open", "")
        expect(secao.locator("div")).to_be_empty()
        titulo.click()
        expect(secao).not_to_have_attribute("open", "")
        j.conferir(f"{nome} abre e recolhe com conteúdo vazio", True)
    processos.get_by_text("Perfil", exact=True).focus()
    p.keyboard.press("Enter")
    expect(processos.get_by_text("Perfil", exact=True).locator("..")).to_have_attribute("open", "")
    j.conferir("as seções também abrem pelo teclado", True)
    j.fotografar("processos-expandido")
    abas.get_by_role("button", name="Contestação", exact=True).click()
    j.ver("a aba Contestação continua acessível", p.get_by_role("heading", name="Nenhuma contestação", exact=True))
    p.get_by_role("button", name="Cancelar", exact=True).click()
