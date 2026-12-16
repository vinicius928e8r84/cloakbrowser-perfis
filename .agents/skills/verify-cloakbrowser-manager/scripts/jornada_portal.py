import json
import platform
import os
from pathlib import Path
import sys
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright, expect


def rodar():
    assert platform.system() == "Darwin"
    url = os.environ["NUVEM_ORIGEM"]
    assert urlsplit(url).hostname in {"localhost", "127.0.0.1"}
    a = json.loads(Path("~/.config/clocap/testes/contas.json").expanduser().read_text())["macOS"]
    assert a["nome"] == "Teste-MacBook"
    provas = Path(os.environ["NUVEM_PROVAS"])
    provas.mkdir(parents=True, mode=0o700, exist_ok=False)
    with sync_playwright() as pw:
        navegador = pw.chromium.launch()
        p = navegador.new_context(viewport={"width": 1440, "height": 900}).new_page()
        p.set_default_timeout(5500)
        def botao(nome):
            return p.get_by_role("button", name=nome, exact=True)
        def verificar(pagina):
            expect(pagina.locator("aside").get_by_text("Teste-MacBook", exact=True)).to_be_visible()
            expect(pagina.locator("aside").get_by_text("Usuário Pro", exact=True)).to_be_visible()
            for proibido in ("Admin", "Infraestrutura", "Administração", "Contas e assinaturas"):
                expect(pagina.get_by_text(proibido, exact=True)).to_have_count(0)
        def prova(nome):
            p.screenshot(path=str(provas/(nome+".png")),full_page=True)
            (provas/(nome+".aria.yml")).write_text(p.locator("body").aria_snapshot())
        def salvar():
            botao("Salvar e sincronizar").click()
            expect(p.get_by_role("dialog")).to_have_count(0)
        p.goto(url)
        p.get_by_label("E-mail").fill(a["email"])
        p.get_by_label("Senha").fill(a["senha"])
        p.get_by_label("Manter conectado").check()
        botao("Entrar").click()
        verificar(p)
        p.reload()
        verificar(p)
        expect(botao("Novo perfil")).to_be_visible()
        if not p.get_by_text("Estúdio Norte", exact=True).count():
            botao("Grupos").click()
            if not p.get_by_text("Equipe de teste", exact=True).count():
                botao("Novo grupo").click()
                p.get_by_label("Nome do grupo").fill("Equipe de teste")
                botao("Salvar").click()
                expect(p.get_by_role("dialog")).to_have_count(0)
            botao("Sincronização").click()
            for nome, tag in [("Catálogo", "Demonstração"), ("Loja piloto", "Revisão"), ("Estúdio Norte", "Projeto piloto")]:
                if botao("Editar "+nome).count():
                    continue
                botao("Novo perfil").click()
                p.get_by_label("Nome do perfil").fill(nome)
                p.get_by_label("Etiquetas").fill(tag)
                if nome != "Catálogo":
                    p.get_by_role("combobox").select_option(label="Equipe de teste")
                salvar()
                expect(botao("Editar "+nome)).to_be_visible()
        botao("Editar Estúdio Norte").click()
        expect(p.get_by_label("Notas")).to_be_visible()
        outra = p.context.new_page()
        outra.goto(url)
        verificar(outra)
        expect(outra.get_by_role("button",name="Editar Estúdio Norte")).to_be_disabled()
        outra.close()
        p.get_by_label("Notas").fill("Revisão da equipe")
        prova("edicao")
        salvar()
        botao("Histórico de Estúdio Norte").click()
        p.get_by_role("button", name="Restaurar").first.click()
        botao("Confirmar").click()
        expect(p.get_by_role("dialog")).to_have_count(0)
        botao("Dispositivos").click()
        expect(p.get_by_text("Este dispositivo")).to_be_visible()
        botao("Assinatura").click()
        expect(p.get_by_text("Sem vencimento",exact=True)).to_be_visible()
        botao("Sincronização").click()
        p.get_by_role("switch").click()
        expect(p.get_by_text("Sincronização manual")).to_be_visible()
        botao("Sincronizar agora").click()
        expect(p.get_by_text("Dados atualizados.")).to_be_visible()
        p.get_by_role("switch").click()
        p.reload()
        verificar(p)
        expect(botao("Editar Estúdio Norte")).to_be_enabled()
        prova("portal")
        botao("Meu perfil").click()
        expect(p.get_by_text("Servidor em uso")).to_be_visible()
        prova("conexao")
        destino = os.environ.get("NUVEM_OUTRA")
        if destino:
            assert urlsplit(destino).hostname in {"localhost", "127.0.0.1"}
            verificacao = destino+"/v1/conexao/verificar"
            p.route(verificacao, lambda rota: rota.abort())
            p.get_by_role("radio", name="Tailscale").check()
            botao("Usar Tailscale").click()
            expect(p.get_by_text("Você continua no servidor.", exact=False)).to_be_visible()
            expect(p.get_by_text("Servidor em uso")).to_be_visible()
            verificar(p)
            prova("indisponivel")
            p.unroute(verificacao)
            for nome, host in [("Tailscale", destino), ("Servidor", url)]:
                p.get_by_role("radio", name=nome).check()
                botao("Usar "+nome).click()
                p.wait_for_url(host+"/#meu-perfil")
                verificar(p)
                expect(p.get_by_text(nome+" em uso")).to_be_visible()
                p.reload()
                verificar(p)
                expect(p.get_by_role("radio", name=nome)).to_be_checked()
                expect(p.get_by_text("Preferência da conta · "+nome)).to_be_visible()
                expect(botao("Meu perfil")).to_have_attribute("aria-current","page")
                prova(nome.lower())
                botao("Perfis").click()
                expect(botao("Editar Estúdio Norte")).to_be_enabled()
                botao("Meu perfil").click()
        for tema, fundo in [("light","rgb(246, 247, 250)"),("dark","rgb(16, 18, 22)")]:
            p.emulate_media(color_scheme=tema)
            expect(p.locator("html")).to_have_css("background-color", fundo)
            for largura in (1440, 820, 320, 390):
                p.set_viewport_size({"width":largura,"height":844})
                verificar(p)
                expect(p.get_by_text("Servidor em uso")).to_be_visible()
                assert p.locator("body").evaluate("(el) => el.scrollWidth <= innerWidth")
                assert p.locator("nav").evaluate("(el) => el.scrollWidth <= el.clientWidth")
                if destino:
                    radio = p.get_by_role("radio", name="Servidor")
                    radio.focus()
                    radio.press("ArrowRight")
                    expect(p.get_by_role("radio", name="Tailscale")).to_be_focused()
                    p.keyboard.press("ArrowLeft")
                    expect(radio).to_be_checked()
                prova(f"perfil-{tema}-{largura}")
                botao("Perfis").click()
                expect(botao("Editar Estúdio Norte")).to_be_enabled()
                assert p.locator(".registro").evaluate_all("(itens) => itens.every(el => el.offsetHeight >= 80)")
                if largura == 1440:
                    expect(p.locator(".cab")).to_have_css("height","36px")
                    expect(p.locator(".cab")).to_have_css("font-size","13px")
                campo = p.get_by_role("searchbox", name="Buscar perfis")
                campo.fill("Estúdio")
                expect(botao("Editar Estúdio Norte")).to_be_visible()
                botao("Limpar busca").click()
                expect(campo).to_be_focused()
                campo.fill("Loja piloto")
                campo.press("Escape")
                expect(campo).to_have_value("")
                assert p.locator("body").evaluate("(el) => el.scrollWidth <= innerWidth")
                novo = botao("Novo perfil")
                novo.focus()
                novo.press("Enter")
                caixa = p.get_by_role("dialog", name="Novo perfil")
                expect(caixa).to_have_css("width",str(min(largura-32,540))+"px")
                expect(p.get_by_label("Nome do perfil")).to_be_focused()
                p.get_by_label("Nome do perfil").fill("Projeto de homologação " * 5)
                assert caixa.evaluate("(el) => el.scrollWidth <= el.clientWidth")
                if largura == 1440:
                    p.keyboard.press("Escape")
                else:
                    botao("Cancelar").click()
                expect(caixa).to_have_count(0)
                expect(novo).to_be_focused()
                botao("Grupos").click()
                botao("Novo grupo").click()
                expect(p.get_by_role("dialog")).to_have_css("width",str(min(largura-32,440))+"px")
                botao("Fechar").click()
                expect(p.get_by_role("dialog")).to_have_count(0)
                botao("Meu perfil").click()
        prova("conexao-movel")
        assert p.locator("body").evaluate("(el) => el.scrollWidth <= innerWidth")
        botao("Sincronização").click()
        p.set_viewport_size({"width":390,"height":844})
        prova("movel")
        assert p.locator("body").evaluate("(el) => el.scrollWidth <= innerWidth")
        p.get_by_title("Sair da conta").click()
        expect(botao("Entrar")).to_be_visible()
        navegador.close()
        (provas/"resultado.txt").write_text("OK · login, recarga, perfis, grupos, trava, edição, restauração, dispositivos, plano, sincronização, conexão, temas, teclado, celular e logout")
        sys.stdout.write("Jornada do portal concluída.\n")


if __name__ == "__main__":
    rodar()
