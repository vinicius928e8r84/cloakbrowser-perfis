import re

from playwright.sync_api import expect


def shopify_2fa(j):
    c, p = j.corrida, j.pagina
    c.nome_do_perfil += " Shopify 2FA"
    chave = "GEZDGNBVGY3TQOJQGEZDGNBVGY3TQOJQ"
    codigos = "AAAA-BBBB-CCCC\nDDDD-EEEE-FFFF"
    rotulo = "Código de 6 dígitos da Shopify"
    p.goto(c.url)
    p.get_by_role("button", name="Novo perfil", exact=True).click()
    p.get_by_role("button", name="Manual", exact=True).click()
    p.get_by_label("Nome do perfil", exact=True).fill(c.nome_do_perfil)
    p.get_by_role("button", name="Logins", exact=True).click()
    p.clock.set_fixed_time(59)
    p.get_by_label("Chave 2FA da Shopify", exact=True).fill(chave)
    p.get_by_label("Códigos de recuperação da Shopify", exact=True).fill(codigos)
    expect(p.get_by_label(rotulo, exact=True)).to_have_value("287082")
    j.conferir("o código de seis dígitos segue o vetor público RFC", True)
    j.ver("mostra o tempo restante", p.get_by_text("Atualiza em 1s", exact=True))
    j.fotografar("codigo-e-recuperacao")
    p.context.grant_permissions(["clipboard-read", "clipboard-write"])
    p.get_by_role("button", name=f"Copiar {rotulo}", exact=True).click()
    expect(p.get_by_text("Copiado.", exact=True)).to_be_visible()
    j.conferir("copia apenas os seis dígitos", p.evaluate("navigator.clipboard.readText()") == "287082")
    p.clock.set_fixed_time(60)
    expect(p.get_by_label(rotulo, exact=True)).not_to_have_value("287082")
    expect(p.get_by_label(rotulo, exact=True)).to_have_value(re.compile(r"^\d{6}$"))
    j.ver("renova o código e a contagem", p.get_by_text("Atualiza em 30s", exact=True))
    p.get_by_role("button", name="Mostrar Códigos de recuperação da Shopify", exact=True).click()
    j.fotografar("codigo-renovado-recuperacao-revelada")
    p.get_by_role("button", name="Criar perfil", exact=True).click()
    expect(p.get_by_role("heading", name="Perfil", exact=True)).to_be_visible()
    perfil = c.perfil()
    if not j.conferir("o perfil foi criado pela tela", perfil is not None):
        return
    _, info = c.api("GET", f"/api/profiles/{perfil['id']}/user-info")
    salvo = (info or {}).get("logins", {}).get("shopify", {})
    j.conferir("salva chave e recuperação no armazenamento de credenciais", salvo.get("two_factor") == chave and salvo.get("recovery_codes") == codigos)
    p.get_by_role("button", name="Cancelar", exact=True).click()
    p.get_by_role("button", name=c.nome_do_perfil, exact=True).click()
    p.get_by_role("button", name="Logins", exact=True).click()
    expect(p.get_by_label("Chave 2FA da Shopify", exact=True)).to_have_value(chave)
    expect(p.get_by_label("Códigos de recuperação da Shopify", exact=True)).to_have_value(codigos)
    j.conferir("reabre o perfil com a chave e os códigos guardados", True)
    p.get_by_role("button", name="Outlook", exact=True).click()
    expect(p.get_by_label(rotulo, exact=True)).to_have_count(0)
    j.conferir("o gerador pertence somente à Shopify", True)
    p.get_by_role("button", name="Shopify", exact=True).click()
    p.get_by_label("Chave 2FA da Shopify", exact=True).fill("INVALIDO!")
    expect(p.get_by_role("alert")).to_contain_text("Confira a chave 2FA")
    expect(p.get_by_label(rotulo, exact=True)).to_have_value("")
    j.conferir("chave inválida não mantém o código anterior", True)
    p.get_by_label("Chave 2FA da Shopify", exact=True).fill(chave)
    expect(p.get_by_label(rotulo, exact=True)).to_have_value(re.compile(r"^\d{6}$"))
    j.fotografar("perfil-reaberto")
    j.efeito("perfil", {"id": perfil["id"], "dados_ficticios": True, "chave_e_recuperacao_persistidas": True})
