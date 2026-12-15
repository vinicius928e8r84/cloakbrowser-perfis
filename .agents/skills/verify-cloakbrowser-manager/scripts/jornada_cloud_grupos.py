def conferir_grupos(j, perfil, headers):
    api = j.pagina.request
    grupos = j.corrida.url + "cloud-api/v1/grupos"
    nome = "Grupo " + j.corrida.pasta.name
    criado = api.post(grupos, headers=headers, data={"nome": nome, "primeira": "Principal"})
    if not j.conferir("grupo criado pela API", criado.status == 201):
        return
    gid = criado.json()["id"]
    grupo = grupos + "/" + gid
    j.conferir("divisão criada", api.post(grupo + "/divisoes", headers=headers, data={"nome": "Equipe"}).status == 201)
    acesso = perfil + "/compartilhamentos/grupos"
    j.conferir("perfil compartilhado com o grupo", api.put(acesso, headers=headers, data={"grupo": nome, "nivel": "ver"}).ok)
    j.conferir("acesso revogado", api.delete(acesso + "/" + gid, headers=headers).ok)
    j.conferir("movido para a divisão", api.put(perfil + "/grupo", headers=headers, data={"grupo_id": gid, "divisao": "Equipe"}).ok)
    perfis = api.get(grupo + "/perfis?divisao=Equipe", headers=headers).json()
    j.conferir("perfil visível dentro do grupo", any(p["id"] == perfil.rsplit("/", 1)[1] for p in perfis))
    j.conferir("andamento do aquecimento disponível", "andamento" in api.get(perfil + "/aquecimento", headers=headers).json())
