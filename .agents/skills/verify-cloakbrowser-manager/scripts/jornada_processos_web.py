from playwright.sync_api import expect


def contador_usuario(j):
    p = j.pagina
    abas = p.get_by_role("navigation", name="Seções do perfil")
    processos = p.get_by_role("region", name="Processos", exact=True)
    for ssn, ein, quantidade in [
        ("ficticio-ssn", "", 1),
        ("ficticio-ssn", "ficticio-ein", 2),
        ("", "ficticio-ein", 1),
        ("  ", "", 0),
    ]:
        abas.get_by_role("button", name="Usuário", exact=True).click()
        p.get_by_label("SSN", exact=True).fill(ssn)
        p.get_by_label("EIN", exact=True).fill(ein)
        abas.get_by_role("button", name="Processos", exact=True).click()
        expect(processos.get_by_label(f"Processos de Usuário: {quantidade} de 2 concluídos")).to_be_visible()
        check = processos.get_by_role("img", name="Processos de Usuário concluídos", exact=True)
        expect(check).to_have_count(1 if quantidade == 2 else 0)
        j.conferir(f"o contador acompanha {quantidade} dado(s) preenchido(s)", True)
        if quantidade == 2:
            j.fotografar("contador-completo-check-verde")
            processos.get_by_text("Usuário", exact=True).click()
            for documento in ["SSN", "EIN"]:
                processos.get_by_role("button", name=f"Detalhes de {documento}", exact=True).click()
                dialogo = p.get_by_role("dialog", name=f"Detalhes de {documento}", exact=True)
                expect(dialogo.get_by_text(f"{documento} encontrado", exact=True)).to_be_visible()
                dialogo.get_by_role("button", name=f"Procurar {documento}", exact=True).click()
                expect(dialogo.get_by_text(f"{documento} encontrado", exact=True)).to_be_visible()
                expect(dialogo.get_by_role("checkbox", name=f"{documento} já foi procurado", exact=True)).to_have_count(0)
                j.fotografar(f"{documento.lower()}-encontrado")
                dialogo.get_by_role("button", name="Fechar", exact=True).click()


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
    expect(processos.locator("summary")).to_have_text(["Perfil", "Logins", "Usuário0/2", "Loja"])
    expect(processos.get_by_label("Processos de Usuário: 0 de 2 concluídos")).to_be_visible()
    j.ver("a aba Processos mostra quatro seções recolhíveis", processos)
    j.fotografar("processos-recolhidos")
    for nome in ["Perfil", "Logins", "Usuário", "Loja"]:
        titulo = processos.get_by_text(nome, exact=True)
        secao = titulo.locator("xpath=ancestor::details")
        expect(secao).not_to_have_attribute("open", "")
        titulo.click()
        expect(secao).to_have_attribute("open", "")
        if nome == "Usuário":
            expect(secao.get_by_role("button")).to_have_text(["Detalhes", "Detalhes"])
            for documento in ["SSN", "EIN"]:
                expect(secao.get_by_text(documento, exact=True)).to_be_visible()
                expect(secao.get_by_role("img", name=f"{documento} não informado", exact=True)).to_be_visible()
                secao.get_by_role("button", name=f"Detalhes de {documento}", exact=True).click()
                dialogo = p.get_by_role("dialog", name=f"Detalhes de {documento}", exact=True)
                expect(dialogo).to_be_visible()
                expect(dialogo.get_by_text(f"{documento} ainda não procurado", exact=True)).to_be_visible()
                expect(dialogo.get_by_role("checkbox")).to_have_count(0)
                dialogo.get_by_role("button", name=f"Procurar {documento}", exact=True).click()
                expect(dialogo.get_by_text(f"{documento} não encontrado", exact=True)).to_be_visible()
                j.fotografar(f"{documento.lower()}-nao-encontrado")
                expect(dialogo.get_by_role("button", name=f"Procurar {documento}", exact=True)).to_be_enabled()
                j.fotografar(f"detalhes-{documento.lower()}")
                dialogo.get_by_role("button", name="Fechar", exact=True).click()
                expect(dialogo).to_have_count(0)
            j.fotografar("usuario-ssn-ein")
        else:
            expect(secao.locator("div")).to_be_empty()
        titulo.click()
        expect(secao).not_to_have_attribute("open", "")
        j.conferir(f"{nome} abre e recolhe com os itens esperados", True)
    processos.get_by_text("Perfil", exact=True).locator("xpath=ancestor::summary").focus()
    p.keyboard.press("Enter")
    expect(processos.get_by_text("Perfil", exact=True).locator("xpath=ancestor::details")).to_have_attribute("open", "")
    j.conferir("as seções também abrem pelo teclado", True)
    j.fotografar("processos-expandido")
    contador_usuario(j)
    abas.get_by_role("button", name="Contestação", exact=True).click()
    j.ver("a aba Contestação continua acessível", p.get_by_role("heading", name="Nenhuma contestação", exact=True))
    p.get_by_role("button", name="Cancelar", exact=True).click()
