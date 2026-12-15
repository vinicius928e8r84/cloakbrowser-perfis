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
    j.ver("a aba Processos abre com estado vazio", p.get_by_role("heading", name="Nenhum processo", exact=True))
    j.fotografar("processos-aberto")
    abas.get_by_role("button", name="Contestação", exact=True).click()
    j.ver("a aba Contestação continua acessível", p.get_by_role("heading", name="Nenhuma contestação", exact=True))
    p.get_by_role("button", name="Cancelar", exact=True).click()
