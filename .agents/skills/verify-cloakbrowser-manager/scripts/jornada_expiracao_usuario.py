import re

from playwright.sync_api import expect


def avancar_dia(p):
    intervalo = p.evaluate("""() => {
        const amanha = new Date();
        amanha.setHours(24,0,0,0);
        return amanha.getTime()-Date.now()+1000;
    }""")
    p.clock.fast_forward(intervalo)


def expiracao_usuario(j):
    p = j.pagina
    nome = "Verificação Expiração " + j.corrida.pasta.name
    p.clock.install(time="2031-12-16T02:00:00Z")
    p.goto(j.corrida.url)
    p.get_by_role("button", name="Novo perfil", exact=True).click()
    p.get_by_role("button", name="Manual", exact=True).click()
    p.get_by_label("Nome do perfil", exact=True).fill(nome)
    p.get_by_role("navigation", name="Seções do perfil").get_by_role("button", name="Usuário", exact=True).click()
    campo = p.get_by_label("Expiração", exact=True)
    expect(campo).to_have_attribute("type", "date")
    expect(campo).to_have_value("")
    tag = p.get_by_role("status", name="Validade dos dados pessoais", exact=True)
    expect(tag).to_have_count(0)
    datas = p.evaluate("""() => {
        const agora = new Date();
        return Object.fromEntries([-1,0,1,15,30,31].map(dias => {
            const data = new Date(agora);
            data.setDate(data.getDate()+dias);
            return [dias, `${data.getFullYear()}-${String(data.getMonth()+1).padStart(2,'0')}-${String(data.getDate()).padStart(2,'0')}`];
        }));
    }""")
    campo.fill(datas["31"])
    expect(tag).to_have_text("Válida")
    expect(tag).to_have_attribute("class", re.compile(r"\btext-emerald-500\b"))
    j.fotografar("tag-valida")
    campo.fill(datas["-1"])
    expect(tag).to_have_text("Expirado")
    expect(tag).to_have_attribute("class", re.compile(r"\btext-red-500\b"))
    j.fotografar("tag-expirada")
    for dias in [30, 15, 1, 0]:
        campo.fill(datas[str(dias)])
        expect(tag).to_have_text(f"Expirando - {dias}D")
        expect(tag).to_have_attribute("class", re.compile(r"\btext-yellow-500\b"))
        j.conferir(f"a tag amarela mostra {dias} dia(s) restante(s)", True)
        if dias == 15:
            j.fotografar("tag-expirando")
    campo.fill(datas["31"])
    expect(tag).to_have_text("Válida")
    avancar_dia(p)
    expect(tag).to_have_text("Expirando - 30D")
    avancar_dia(p)
    expect(tag).to_have_text("Expirando - 29D")
    j.conferir("o aviso começa aos 30 dias e a contagem diminui sozinha diariamente", True)
    hoje = p.evaluate("""() => {
        const data = new Date();
        return `${data.getFullYear()}-${String(data.getMonth()+1).padStart(2,'0')}-${String(data.getDate()).padStart(2,'0')}`;
    }""")
    campo.fill(hoje)
    expect(tag).to_have_text("Expirando - 0D")
    avancar_dia(p)
    expect(tag).to_have_text("Expirado")
    j.conferir("a tag respeita o dia local e muda sozinha após a meia-noite", True)
    campo.fill("2032-02-29")
    expect(tag).to_have_text("Válida")
    j.fotografar("expiracao-preenchida")
    p.get_by_role("button", name="Criar perfil", exact=True).click()
    expect(p.get_by_role("heading", name="Perfil", exact=True)).to_be_visible()
    p.get_by_role("button", name="Cancelar", exact=True).click()
    p.get_by_role("button", name=nome, exact=True).click()
    p.get_by_role("navigation", name="Seções do perfil").get_by_role("button", name="Usuário", exact=True).click()
    expect(p.get_by_label("Expiração", exact=True)).to_have_value("2032-02-29")
    expect(p.get_by_role("status", name="Validade dos dados pessoais", exact=True)).to_have_text("Válida")
    j.conferir("Expiração fica em Dados pessoais e mantém a data após reabrir", True)
    j.fotografar("expiracao-salva")
    perfis = p.request.get(j.corrida.url + "api/profiles").json()
    perfil = next(perfil for perfil in perfis if perfil["name"] == nome)
    info = p.request.get(j.corrida.url + f"api/profiles/{perfil['id']}/user-info").json()
    j.conferir("a data é salva no formato ISO sem horário", info.get("expiration") == "2032-02-29")
    j.efeito("expiracao", {"perfil_id": perfil["id"], "valor": info.get("expiration")})
    p.get_by_label("Expiração", exact=True).fill("")
    p.get_by_role("button", name="Salvar", exact=True).click()
    expect(p.get_by_role("button", name="Salvo", exact=True)).to_be_visible()
    p.get_by_role("button", name="Cancelar", exact=True).click()
    p.get_by_role("button", name=nome, exact=True).click()
    p.get_by_role("navigation", name="Seções do perfil").get_by_role("button", name="Usuário", exact=True).click()
    expect(p.get_by_label("Expiração", exact=True)).to_have_value("")
    expect(p.get_by_role("status", name="Validade dos dados pessoais", exact=True)).to_have_count(0)
    j.conferir("a data opcional pode ser removida e salva vazia", True)
    j.fotografar("expiracao-limpa")
