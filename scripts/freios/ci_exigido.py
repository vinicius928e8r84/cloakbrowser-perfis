import re

from scripts.freios.contexto import RAIZ_PADRAO

APP_DO_ACTIONS = 15368
ARQUIVO_DA_VERIFICACAO = ".github/workflows/verificacao.yml"
QUALIDADE = "Qualidade dos testes"
TRAVA = "Trava entre Macs (TLA+)"
VERIFICACAO = "Verificação ({})"
REGRA_DA_PROVA = "R15"
FILTROS = re.compile(r"pull_request:\s*\n\s+paths:\s*\n((?:\s+-\s+.+\n)+)")
SISTEMAS = re.compile(r"\bos:\s*\[([^\]]+)\]")


def texto_da_verificacao():
    return (RAIZ_PADRAO / ARQUIVO_DA_VERIFICACAO).read_text(encoding="utf-8")


def filtros_da_verificacao(texto):
    achado = FILTROS.search(texto)
    if not achado:
        raise ValueError(f"não achei os caminhos de pull_request em {ARQUIVO_DA_VERIFICACAO}")
    return [item.strip().strip("\"'") for item in re.findall(r"^\s+-\s+(.+)$", achado.group(1), re.M)]


def sistemas_da_verificacao(texto):
    achado = SISTEMAS.search(texto)
    if not achado:
        raise ValueError(f"não achei a lista de sistemas em {ARQUIVO_DA_VERIFICACAO}")
    return [item.strip().strip("\"'") for item in achado.group(1).split(",") if item.strip()]


def casa_filtro(padrao, caminho):
    partes = re.split(r"(\*\*|\*|\?)", padrao)
    troca = {"**": ".*", "*": "[^/]*", "?": "[^/]"}
    regex = "".join(troca.get(parte, re.escape(parte)) for parte in partes)
    return re.fullmatch(regex, caminho) is not None


def pede_a_verificacao(arquivos, texto):
    filtros = filtros_da_verificacao(texto)
    return any(casa_filtro(filtro, caminho) for filtro in filtros for caminho in arquivos)


def nomes_exigidos(arquivos):
    texto = texto_da_verificacao()
    if not pede_a_verificacao(arquivos, texto):
        return [QUALIDADE]
    return [QUALIDADE, TRAVA, *(VERIFICACAO.format(sistema) for sistema in sistemas_da_verificacao(texto))]


def falta_da_corrida(corridas, nome, head):
    do_actions = [
        corrida for corrida in corridas
        if corrida.get("name") == nome
        and (corrida.get("app") or {}).get("id") == APP_DO_ACTIONS
        and corrida.get("head_sha") == head
    ]
    if not do_actions:
        return f"o check \"{nome}\" do GitHub Actions não rodou neste head (só vale o do Actions, no head exato)"
    ultima = max(do_actions, key=lambda corrida: corrida.get("id") or 0)
    if ultima.get("status") != "completed":
        return f"o check \"{nome}\" ainda não terminou neste head"
    if ultima.get("conclusion") != "success":
        return f"o check \"{nome}\" terminou {ultima.get('conclusion')} neste head"
    return None


def faltas_das_corridas(corridas, arquivos, head):
    faltas = (falta_da_corrida(corridas, nome, head) for nome in nomes_exigidos(arquivos))
    return [falta for falta in faltas if falta]


def falta_da_prova_do_usuario(registro, arquivos):
    if not pede_a_verificacao(arquivos, texto_da_verificacao()) or not registro:
        return None
    respostas = [r for r in registro.get("regras") or [] if isinstance(r, dict) and r.get("id") == REGRA_DA_PROVA]
    if respostas and str(respostas[0].get("resposta", "")).strip().lower() == "ok":
        return None
    return (
        f"a PR mexe no que a Verificação cobre e o registro não responde \"ok\" à regra {REGRA_DA_PROVA} "
        "(a prova real como quem usa o app); \"nao_se_aplica\" não vale aqui"
    )


def caso_de(teste):
    return teste.split("::")[-1].split("[")[0].strip() if "::" in teste else ""


def faltas_dos_testes_citados(registro, lidos):
    faltas = []
    for mutante in (registro or {}).get("mutantes") or []:
        teste = str(mutante.get("teste", "")) if isinstance(mutante, dict) else ""
        arquivo = teste.split("::", 1)[0].strip()
        texto = lidos.get(arquivo)
        if texto is None:
            faltas.append(f"o teste \"{teste}\" citado pelo mutante não existe neste head")
        elif caso_de(teste) and caso_de(teste) not in texto:
            faltas.append(f"o caso \"{caso_de(teste)}\" citado pelo mutante não está em {arquivo} neste head")
    return list(dict.fromkeys(faltas))


def arquivos_de_teste_citados(registro):
    citados = []
    for mutante in (registro or {}).get("mutantes") or []:
        if isinstance(mutante, dict):
            arquivo = str(mutante.get("teste", "")).split("::", 1)[0].strip()
            if arquivo and arquivo not in citados:
                citados.append(arquivo)
    return citados
