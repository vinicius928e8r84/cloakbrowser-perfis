INFORMATIVO = "informativo"
REPROVA = "reprova"
PASSOU = "PASSOU"
REPROVADO = "REPROVADO"
SO_AVISA = "PASSOU (os pisos ainda só avisam; valendo, esta PR ficaria REPROVADA)"
MAXIMO_NA_LISTA = 40


def _porcento(parte, todo):
    return round(100 * parte / todo, 1)


def pisos(resultado, limites):
    achados = []
    cobertura = resultado.get("cobertura")
    if cobertura and cobertura["linhas"]:
        valor = _porcento(cobertura["cobertas"], cobertura["linhas"])
        achados.append({
            "nome": "cobertura das linhas novas", "valor": valor, "piso": limites["cobertura_das_linhas_novas"],
            "conta": f"{cobertura['cobertas']} de {cobertura['linhas']} linhas", "passou": valor >= limites["cobertura_das_linhas_novas"],
        })
    mutacao = resultado.get("mutacao")
    if mutacao and mutacao["mortos"] + mutacao["vivos"]:
        valor = _porcento(mutacao["mortos"], mutacao["mortos"] + mutacao["vivos"])
        achados.append({
            "nome": "mutantes mortos nas linhas novas", "valor": valor, "piso": limites["mutantes_mortos"],
            "conta": f"{mutacao['mortos']} de {mutacao['mortos'] + mutacao['vivos']} mutantes", "passou": valor >= limites["mutantes_mortos"],
        })
    return achados


def veredito(pisos_, modo):
    if all(piso["passou"] for piso in pisos_):
        return PASSOU
    return REPROVADO if modo == REPROVA else SO_AVISA


def _lista(itens):
    itens = list(itens)
    linhas = [f"- {item}" for item in itens[:MAXIMO_NA_LISTA]]
    if len(itens) > MAXIMO_NA_LISTA:
        linhas.append(f"- e mais {len(itens) - MAXIMO_NA_LISTA}")
    return linhas


def _dos_pedidos(pedidos):
    if not pedidos:
        return ["Nenhum teste da main sumiu, foi pulado ou enfraqueceu."]
    linhas = ["**Precisa da aprovação do dono neste head:**", ""]
    return linhas + _lista(f"{p.motivo}: `{p.arquivo}`" + (f" ({p.detalhe})" if p.detalhe else "") for p in pedidos)


def _dos_pisos(pisos_):
    if not pisos_:
        return ["Nenhuma linha nova de código de produto para medir."]
    linhas = ["| Piso | Medido | Mínimo | |", "|---|---|---|---|"]
    for piso in pisos_:
        marca = "passou" if piso["passou"] else "**abaixo**"
        linhas.append(f"| {piso['nome']} | {piso['valor']}% ({piso['conta']}) | {piso['piso']}% | {marca} |")
    return linhas


def _da_cobertura(resultado):
    faltam = (resultado.get("cobertura") or {}).get("faltam") or {}
    if not faltam:
        return []
    return ["", "Linhas novas que nenhum teste executa:", ""] + _lista(
        f"`{arquivo}`: {', '.join(str(linha) for linha in linhas)}" for arquivo, linhas in sorted(faltam.items())
    )


def _da_mutacao(resultado):
    mutacao = resultado.get("mutacao")
    if not mutacao:
        return []
    linhas = ["", f"Mutantes: {mutacao['achados']} nas linhas novas, {mutacao['julgados']} sorteados pelo head, "
              f"{mutacao['mortos']} mortos, {mutacao['vivos']} vivos, {mutacao['fora_da_conta']} fora da conta."]
    if mutacao["sobreviventes"]:
        linhas += ["", "Sobreviventes:", ""] + _lista(f"`{s['mutante']}` ({s['estado']})" for s in mutacao["sobreviventes"])
    if mutacao["erros"]:
        linhas += ["", "O arnês não conseguiu julgar:", ""] + _lista(f"`{nome}`" for nome in mutacao["erros"])
    return linhas


def _do_resto(resultado):
    linhas = []
    completa = resultado.get("corrida_da_pr")
    if completa and completa["falharam"]:
        linhas += ["", "Testes que falham na PR, e por isso não contam como matadores:", ""] + _lista(f"`{c}`" for c in completa["falharam"])
    fraco = resultado.get("enfraquecimento")
    if fraco:
        linhas += ["", f"Testes alterados: {fraco['sorteados']} mutantes sorteados no código que eles cobrem e a PR não mexeu; "
                   f"a versão da main matava {fraco['a_main_matava']}; a versão da PR deixa viver {fraco['a_pr_deixa_viver']}."]
    da_main = resultado.get("testes_da_main") or {}
    if da_main.get("falham_tambem_na_pr"):
        linhas += ["", "Testes alterados que falham nas duas versões (a da main e a da PR); quem reprova isso é o check dos testes:", ""]
        linhas += _lista(f"`{c}`" for c in da_main["falham_tambem_na_pr"])
    return linhas


def em_markdown(parte, resultado, pisos_, modo):
    linhas = [f"## Qualidade dos testes: {parte}", ""]
    if resultado.get("nada_a_conferir") and not resultado["pedidos"]:
        return "\n".join(linhas + ["Esta PR não mexe nesta parte: nada a conferir.", ""])
    linhas += [f"Veredito dos pisos: **{veredito(pisos_, modo)}**", ""]
    linhas += _dos_pisos(pisos_) + _da_cobertura(resultado) + _da_mutacao(resultado) + _do_resto(resultado)
    linhas += ["", *_dos_pedidos(resultado["pedidos"]), ""]
    return "\n".join(linhas)
