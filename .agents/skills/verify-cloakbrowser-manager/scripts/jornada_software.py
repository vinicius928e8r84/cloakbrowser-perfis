from playwright.sync_api import expect

from previa_compartilhamento import conta_do_sistema


def cartao_de_atualizacao(j):
    pagina, url = j.pagina, j.corrida.url
    conta = conta_do_sistema()
    login = pagina.request.post(url + "api/sessao", data={"email": conta["email"], "senha": conta["senha"]})
    if not j.conferir("login da conta de teste", login.ok):
        return
    sessao = pagina.request.get(url + "api/sessao").json()["pessoa"]
    if not j.conferir("conta de teste Pro", (sessao["nome"], sessao["papel"]) == (conta["nome"], "admin")):
        return

    pagina.set_viewport_size({"width": 1300, "height": 800})
    pagina.goto(url)
    ajustes = pagina.get_by_role("button", name=f"Configurações, {conta['nome']}", exact=True)
    expect(ajustes).to_contain_text("Usuário Pro")
    ajustes.click()
    pagina.get_by_role("button", name="Software", exact=True).click()
    cartao = pagina.get_by_role("region", name="Atualização automática", exact=True)
    expect(cartao.get_by_text("Simulação na prévia web")).to_be_visible()

    controle = cartao.get_by_role("switch", name="Atualização automática")
    expect(controle).not_to_be_checked()
    controle.focus()
    pagina.keyboard.press("Space")
    expect(controle).to_be_checked()
    botao = cartao.get_by_role("button", name="Baixar e reinstalar")
    expect(botao).to_be_visible()
    cartao.scroll_into_view_if_needed()
    j.fotografar("sistema-escuro")

    pagina.get_by_role("button", name="Ativar tema claro").click()
    expect(pagina.locator("html")).to_have_attribute("data-tema", "light")
    j.fotografar("sistema-claro")

    pagina.set_viewport_size({"width": 390, "height": 844})
    cartao.scroll_into_view_if_needed()
    medidas = cartao.evaluate("""cartao => ({
      recuo: parseFloat(getComputedStyle(cartao).paddingInlineStart),
      espaco: parseFloat(getComputedStyle(cartao).rowGap),
      bordasInternas: [...cartao.children].filter(el => parseFloat(getComputedStyle(el).borderTopWidth) > 0).length,
      cabeNaTela: cartao.getBoundingClientRect().right <= innerWidth && cartao.scrollWidth <= cartao.clientWidth,
    })""")
    j.efeito("cartao-no-celular", medidas)
    j.conferir("recuo de 16 px e cartão sem divisórias internas no celular",
               medidas == {"recuo": 16, "espaco": 16, "bordasInternas": 0, "cabeNaTela": True})
    j.fotografar("sistema-celular")

    botao.click()
    expect(cartao.get_by_role("status")).to_have_text("Atualização simulada concluída.", timeout=10000)
    j.conferir("controle responde ao teclado e a atualização simulada termina", True)
