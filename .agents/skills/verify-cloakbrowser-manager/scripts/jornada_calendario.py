from playwright.sync_api import expect


def preencher_data(campo, iso):
    campo.fill("/".join(reversed(iso.split("-"))))


def conferir_calendarios(j):
    p = j.pagina
    for rotulo in ["Nascimento", "Expiração"]:
        campo = p.get_by_label(rotulo, exact=True)
        gatilho = p.get_by_role("button", name=f"Calendário de {rotulo}", exact=True)
        gatilho.click()
        dialogo = p.get_by_role("dialog", name=f"Calendário de {rotulo}", exact=True)
        expect(dialogo).to_be_visible()
        dialogo.get_by_label("Ano", exact=True).fill("2032")
        dialogo.get_by_label("Mês", exact=True).click()
        p.get_by_role("listbox", name="Mês", exact=True).get_by_role("option", name="Fevereiro", exact=True).click()
        for tema in ["light", "dark"]:
            p.evaluate("tema => document.documentElement.dataset.tema = tema", tema)
            j.fotografar(f"calendario-{rotulo.lower()}-{tema}")
        dialogo.get_by_role("button", name="29 de fevereiro de 2032", exact=True).click()
        expect(campo).to_have_value("29/02/2032")
        expect(dialogo).to_have_count(0)
        expect(gatilho).to_be_focused()
        gatilho.click()
        expect(dialogo.get_by_role("button", name="29 de fevereiro de 2032", exact=True)).to_have_attribute("aria-pressed", "true")
        p.keyboard.press("ArrowLeft")
        p.keyboard.press("Enter")
        expect(campo).to_have_value("28/02/2032")
        gatilho.click()
        p.keyboard.press("Escape")
        expect(dialogo).to_have_count(0)
        expect(gatilho).to_be_focused()
        p.get_by_role("button", name=f"Limpar {rotulo}", exact=True).click()
        expect(campo).to_have_value("")
        gatilho.click()
        dialogo.get_by_role("button", name="Hoje", exact=True).click()
        expect(campo).not_to_have_value("")
        gatilho.click()
        dialogo.get_by_role("button", name="Limpar data", exact=True).click()
        expect(campo).to_have_value("")
        campo.fill("29/02/2031")
        expect(campo).to_have_attribute("aria-invalid", "true")
        assert not campo.evaluate("campo => campo.checkValidity()")
        preencher_data(campo, "2032-02-29")
        assert campo.evaluate("campo => campo.checkValidity()")
        campo.fill("")
        expect(campo).to_have_value("")
        j.conferir(f"{rotulo}: calendário, teclado, ano bissexto, Hoje e limpeza pelos dois botões", True)
    p.evaluate("document.documentElement.dataset.tema = 'light'")
