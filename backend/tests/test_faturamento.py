from backend import conexoes_shopify, database
from backend.tests.apoio_crm import SENHA, amizade_aceita, criar_pessoa, criar_primeiro_admin, entrar


def test_essencial_limita_perfis_proprios_e_bloqueia_areas_plus(app_client):
    c = app_client
    admin = criar_primeiro_admin(c)
    conta = criar_pessoa(c, "Essencial", "essencial@example.test", "essencial")
    amizade_aceita(admin, conta)
    for i in range(25):
        database.create_profile(f"Pessoal {i}", titular_pessoal=conta["id"])
    compartilhado = database.create_profile("Compartilhado", titular_pessoal=admin["id"])
    perfil = compartilhado["id"]
    assert c.post(f"/api/profiles/{perfil}/acesso", json={"pessoa_id": conta["id"], "nivel": "usar"}).is_success
    assert entrar(c, conta["email"]).is_success
    assert c.get("/api/faturamento").json()["plano"] == "essencial"
    assert len(c.get("/api/profiles").json()) == 26
    base = {"name": "Novo", "proxy": "http://127.0.0.1:9000"}
    assert c.post("/api/profiles", json=base).status_code == 409
    assert c.post("/api/profiles", json={**base, "modo_criacao": "automatico"}).status_code == 403
    for rota in ("/api/pessoas", "/api/conexoes/shopify", "/api/operacoes", f"/api/profiles/{perfil}/files",
                 f"/api/profiles/{perfil}/store-generation"):
        assert c.get(rota).status_code == 403
    assert c.get("/api/tarefas").is_success
    assert c.get("/api/metas").is_success
    assert c.post("/api/convidados/privilegiados", json={"papel": "operador"}).status_code == 403


def test_plus_limita_perfis_de_grupo_e_reutiliza_vagas_de_operacoes_e_conexoes(app_client, monkeypatch):
    monkeypatch.setattr(conexoes_shopify, "NOMES_LOCAIS", conexoes_shopify.NOMES_LOCAIS | {"testclient"})
    c = app_client
    admin = criar_primeiro_admin(c)
    conta = criar_pessoa(c, "Plus", "plus@example.test", "plus")
    amizade_aceita(admin, conta)
    assert c.post("/api/grupos", json={"nome": "Grupo Plus", "primeira": "Principal"}).is_success
    assert c.post("/api/grupos/membros", json={"pessoa_id": conta["id"], "grupo": "Grupo Plus", "gerenciar": True}).is_success
    ligado = None
    for i in range(100):
        ligado = database.create_profile(f"Perfil {i}", autor_perfil=conta["id"], grupo="Grupo Plus", subdivisao="Principal")
    assert entrar(c, conta["email"]).is_success
    assert c.get("/api/faturamento").json()["limites"] == {"perfis": 100, "pessoas": 5, "conexoes": 50, "operacoes": 20}
    assert c.post("/api/profiles", json={"name": "Novo perfil", "grupo": "Grupo Plus",
                                        "subdivisao": "Principal", "proxy": "http://127.0.0.1:9000"}).status_code == 409

    def operacao(i, nome="Operação"):
        return c.put(f"/api/operacoes/op-{i}", json={
            "id": f"op-{i}", "nome": nome, "tipo": "Shopify", "checkout": {"id": "demo", "nome": "Checkout"},
        })

    for i in range(20):
        assert operacao(i).is_success
    assert operacao(20).status_code == 409
    assert operacao(0, "Editada").is_success
    assert c.delete("/api/operacoes/op-0").is_success
    assert operacao(20).is_success

    with conexoes_shopify.banco() as conn:
        conn.execute("INSERT INTO conexoes_shopify(pessoa,dominio,formato,perfil) VALUES (?,?,?,?)",
                     (conta["id"], "vinculada.myshopify.com", "vitrine", ligado["id"]))
        conn.executemany("INSERT INTO conexoes_shopify(pessoa,dominio,formato) VALUES (?,?,?)",
                         [(conta["id"], f"loja-{i}.myshopify.com", "checkout") for i in range(49)])
    monkeypatch.setattr(conexoes_shopify, "validar_loja", lambda *args: None)
    monkeypatch.setattr(conexoes_shopify.chaveiro, "gravar_segredo", lambda *args: None)
    nova = {"domain": "nova.myshopify.com", "client_id": "id", "client_secret": "teste",
            "formato": "checkout", "nome": "Nova loja"}
    assert c.post("/api/conexoes/shopify/manual", json=nova).status_code == 409
    assert c.delete(f"/api/conexoes/shopify/perfis/{ligado['id']}").is_success
    assert c.get(f"/api/profiles/{ligado['id']}").is_success
    assert c.post("/api/conexoes/shopify/manual", json=nova).is_success


def test_convite_plus_reserva_vaga_e_aceite_ingressa_no_grupo(app_client):
    c = app_client
    admin = criar_primeiro_admin(c)
    conta = criar_pessoa(c, "Plus", "plus@example.test", "plus")
    amizade_aceita(admin, conta)
    grupo = "Equipe"
    for i in range(4):
        pessoa = criar_pessoa(c, f"Pessoa {i}", f"pessoa{i}@example.test")
        amizade_aceita(conta, pessoa)
    assert c.post("/api/grupos", json={"nome": grupo, "primeira": "Principal"}).is_success
    assert c.post("/api/grupos/membros", json={"pessoa_id": conta["id"], "grupo": grupo, "gerenciar": True}).is_success
    assert entrar(c, conta["email"]).is_success
    assert c.post("/api/convidados/privilegiados", json={"papel": "essencial", "email": "novo@example.test"}).status_code == 403
    assert c.post("/api/convidados/privilegiados", json={
        "papel": "operador", "grupo": grupo, "email": "sem-conta@example.test",
    }).status_code == 422

    def convidar(i):
        return c.post("/api/convidados/privilegiados", json={
            "nome": f"Convidado {i}", "email": f"pessoa{i}@example.test", "papel": "operador",
            "grupo": grupo, "permissoes": {"acessos": []},
        })

    respostas = [convidar(i) for i in range(3)]
    assert all(r.status_code == 201 for r in respostas)
    assert convidar(3).status_code == 409
    codigo = respostas[0].json()["codigo"]
    assert c.post("/api/convidados/privilegiados/aceitar", json={
        "email": "pessoa0@example.test", "codigo": codigo, "senha": SENHA,
    }).status_code == 403
    assert c.post(f"/api/convidados/privilegiados/grupos/{codigo}/aceitar").status_code == 404
    assert entrar(c, "pessoa0@example.test").is_success
    assert c.get("/api/convidados/privilegiados/grupos/recebidos").json()[0]["codigo"] == codigo
    assert c.post(f"/api/convidados/privilegiados/grupos/{codigo}/aceitar").is_success
    assert c.get("/api/sessao").json()["pessoa"]["papel"] == "operador"
    assert entrar(c, conta["email"]).is_success
    assert convidar(3).status_code == 409
    assert c.delete(f"/api/convidados/privilegiados/{respostas[1].json()['codigo']}").is_success
    assert convidar(3).is_success
    assert entrar(c, admin["email"]).is_success
    nomes = {p["email"] for p in c.get("/api/grupos").json()["dados"]["members"][grupo]}
    assert "pessoa0@example.test" in nomes
