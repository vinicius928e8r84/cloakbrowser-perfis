import re

from scripts.freios.contexto import RAIZ_PADRAO

APP_DO_ACTIONS = 15368
ARQUIVO_DA_VERIFICACAO = ".github/workflows/verificacao.yml"
QUALIDADE = "Qualidade dos testes"
TRAVA = "Trava entre Macs (TLA+)"
TESTES_NA_BASE = "Testes falham na base"
VERIFICACAO = "Verificação ({})"
ARQUIVO_DA_QUALIDADE = ".github/workflows/qualidade.yml"
ARQUIVO_DOS_TESTES_NA_BASE = ".github/workflows/testes-na-base.yml"
EVENTO_DO_CHECK = "pull_request"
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
    basicos = [QUALIDADE, TESTES_NA_BASE]
    if not pede_a_verificacao(arquivos, texto):
        return basicos
    return [*basicos, TRAVA, *(VERIFICACAO.format(sistema) for sistema in sistemas_da_verificacao(texto))]


def arquivo_do_workflow(nome):
    if nome == QUALIDADE:
        return ARQUIVO_DA_QUALIDADE
    if nome == TESTES_NA_BASE:
        return ARQUIVO_DOS_TESTES_NA_BASE
    return ARQUIVO_DA_VERIFICACAO


def do_actions_no_head(corridas, nome, head):
    return [
        corrida for corrida in corridas
        if corrida.get("name") == nome
        and (corrida.get("app") or {}).get("id") == APP_DO_ACTIONS
        and corrida.get("head_sha") == head
    ]


def suites_a_conferir(corridas, arquivos, head):
    suites = {
        (corrida.get("check_suite") or {}).get("id")
        for nome in nomes_exigidos(arquivos)
        for corrida in do_actions_no_head(corridas, nome, head)
    }
    return sorted(suite for suite in suites if isinstance(suite, int) and not isinstance(suite, bool))


def vem_do_workflow_certo(corrida, nome, head, origens):
    suite = (corrida.get("check_suite") or {}).get("id")
    return any(
        rodada.get("path") == arquivo_do_workflow(nome)
        and rodada.get("event") == EVENTO_DO_CHECK
        and rodada.get("head_sha") == head
        for rodada in (origens or {}).get(suite) or []
    )


def falta_da_corrida(corridas, nome, head, origens=None):
    do_actions = do_actions_no_head(corridas, nome, head)
    if not do_actions:
        return f"o check \"{nome}\" do GitHub Actions não rodou neste head (só vale o do Actions, no head exato)"
    do_actions = [corrida for corrida in do_actions if vem_do_workflow_certo(corrida, nome, head, origens)]
    if not do_actions:
        return (
            f"o check \"{nome}\" não vem do workflow {arquivo_do_workflow(nome)} rodado por {EVENTO_DO_CHECK} neste head "
            "(um check-run do Actions criado por outro workflow ou outro evento não vale)"
        )
    ultima = max(do_actions, key=lambda corrida: corrida.get("id") or 0)
    if ultima.get("status") != "completed":
        return f"o check \"{nome}\" ainda não terminou neste head"
    if ultima.get("conclusion") != "success":
        return f"o check \"{nome}\" terminou {ultima.get('conclusion')} neste head"
    return None


def faltas_das_corridas(corridas, arquivos, head, origens=None):
    faltas = (falta_da_corrida(corridas, nome, head, origens) for nome in nomes_exigidos(arquivos))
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


def falta_do_mutante_lido(mutante, lidos):
    arquivo, linha, de = str(mutante.get("arquivo", "")), mutante.get("linha"), mutante.get("de")
    texto = lidos.get(arquivo)
    if texto is None:
        return f"o arquivo \"{arquivo}\" do mutante não existe neste head"
    linhas = texto.splitlines()
    if not isinstance(linha, int) or not 1 <= linha <= len(linhas) or not isinstance(de, str) or de not in linhas[linha - 1]:
        return f"a linha {linha} de {arquivo} não tem \"{de}\" neste head: o mutante do registro não é desta versão do código"
    return None


def faltas_dos_testes_citados(registro, lidos):
    faltas = [
        falta_do_mutante_lido(mutante, lidos)
        for mutante in (registro or {}).get("mutantes") or [] if isinstance(mutante, dict)
    ]
    for mutante in (registro or {}).get("mutantes") or []:
        teste = str(mutante.get("teste", "")) if isinstance(mutante, dict) else ""
        arquivo = teste.split("::", 1)[0].strip()
        texto = lidos.get(arquivo)
        if texto is None:
            faltas.append(f"o teste \"{teste}\" citado pelo mutante não existe neste head")
        elif caso_de(teste) and caso_de(teste) not in texto:
            faltas.append(f"o caso \"{caso_de(teste)}\" citado pelo mutante não está em {arquivo} neste head")
    return list(dict.fromkeys(falta for falta in faltas if falta))


def arquivos_de_produto_citados(registro):
    citados = []
    for mutante in (registro or {}).get("mutantes") or []:
        arquivo = str(mutante.get("arquivo", "")).strip() if isinstance(mutante, dict) else ""
        if arquivo and arquivo not in citados:
            citados.append(arquivo)
    return citados


def arquivos_de_teste_citados(registro):
    citados = []
    for mutante in (registro or {}).get("mutantes") or []:
        if isinstance(mutante, dict):
            arquivo = str(mutante.get("teste", "")).split("::", 1)[0].strip()
            if arquivo and arquivo not in citados:
                citados.append(arquivo)
    return citados
