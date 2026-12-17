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
        progresso = processos.get_by_role("progressbar", name="Documentos informados")
        expect(progresso).to_have_attribute("value", str(quantidade))
        expect(progresso).to_have_attribute("aria-valuetext", f"{quantidade} de 2 concluídos")
        for chave, valor in [("SSN", ssn), ("EIN", ein)]:
            linha = processos.get_by_role("button", name=f"Detalhes de {chave}")
            expect(linha).to_have_accessible_description("Informado" if valor.strip() else "Não encontrado")
            if valor.strip():
                expect(processos).not_to_contain_text(valor)
        j.conferir(f"o contador acompanha {quantidade} dado(s) preenchido(s)", True)
        if quantidade == 2:
            j.fotografar("contador-completo")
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
    expect(processos.locator("details")).to_have_count(0)
    progresso = processos.get_by_role("progressbar", name="Documentos informados")
    expect(progresso).to_have_attribute("value", "0")
    expect(progresso).to_have_attribute("max", "2")
    j.ver("a aba exibe as etapas diretamente", processos)
    j.fotografar("processos-iniciais")
    lista = processos.get_by_role("list", name="Documentos do usuário", exact=True)
    expect(lista).to_be_visible()
    recolher = processos.get_by_role("button", name="Recolher documentos do usuário", exact=True)
    expect(recolher).to_have_attribute("aria-expanded", "true")
    expect(recolher.locator("svg.lucide-chevron-down")).to_have_count(1)
    recolher.click()
    mostrar = processos.get_by_role("button", name="Mostrar documentos do usuário", exact=True)
    expect(mostrar).to_have_attribute("aria-expanded", "false")
    expect(mostrar.locator("svg.lucide-chevron-right")).to_have_count(1)
    expect(lista).to_be_hidden()
    expect(progresso).to_be_visible()
    j.ver("a seta ao lado do andamento recolhe a lista de documentos", processos)
    j.fotografar("processos-recolhidos")
    mostrar.click()
    expect(lista).to_be_visible()
    expect(recolher).to_have_attribute("aria-expanded", "true")
    j.conferir("a seta vira para a direita ao recolher e reabre a lista", True)
    for documento in ["SSN", "EIN"]:
        linha = processos.get_by_role("button", name=f"Detalhes de {documento}", exact=True)
        expect(linha).to_be_visible()
        expect(linha).to_have_accessible_description("Pendente")
        linha.press("Enter")
        dialogo = p.get_by_role("dialog", name=f"Detalhes de {documento}", exact=True)
        expect(dialogo).to_be_visible()
        expect(dialogo.get_by_text(f"{documento} ainda não procurado", exact=True)).to_be_visible()
        expect(dialogo.get_by_role("checkbox")).to_have_count(0)
        j.fotografar(f"detalhes-{documento.lower()}")
        procurar = dialogo.get_by_role("button", name=f"Procurar {documento}", exact=True)
        procurar.click()
        expect(dialogo.get_by_text(f"{documento} não encontrado", exact=True)).to_be_visible()
        expect(procurar).to_be_enabled()
        j.fotografar(f"{documento.lower()}-nao-encontrado")
        dialogo.get_by_role("button", name="Fechar", exact=True).click()
        expect(dialogo).to_have_count(0)
        expect(linha).to_have_accessible_description("Não encontrado")
        expect(linha).to_be_focused()
        j.conferir(f"{documento} abre pelo teclado e mostra o resultado na lista", True)
    j.fotografar("usuario-ssn-ein")
    contador_usuario(j)
    abas.get_by_role("button", name="Contestação", exact=True).click()
    j.ver("a aba Contestação continua acessível", p.get_by_role("heading", name="Nenhuma contestação", exact=True))
    p.get_by_role("button", name="Cancelar", exact=True).click()
