import os
import re
import sys
from dataclasses import dataclass, field, replace
from typing import Optional

from scripts.freios import saida_utf8
from scripts.freios.contexto import carregar_json
from scripts.freios import ci_exigido, quem_registra, registro_estruturado
from scripts.freios.github_api import Cliente, ErroDoGitHub, ler_pr, ponto_de_saida_e_commits
from scripts.freios.registro_texto import (
    SHA_INTEIRO,
    falta_do_head,
    hexas_de,
    igual,
    linhas_do_corpo,
    linhas_que_valem,
    sem_caixa_nem_acento,
    trecho_da_secao,
    valores_de,
)

ATENCOES = ("BAIXA", "MÉDIA", "ALTA")
FRASE = "PROVADO 100% REAL"
SECAO_DA_PROVA = "Prova real"
VEREDITO_LIMPO = "CLEAN"
SEM_ISSUE = "Sem issue"
CAMINHOS_SENSIVEIS = (
    ".github/",
    ".githooks/",
    "scripts/freios/",
    "scripts/porteiro/",
    ".agents/skills/revisar-pr/",
    "AGENTS.md",
    "CLAUDE.md",
    "backend/database.py",
    "backend/models.py",
    "backend/browser_manager.py",
    "backend/artifacts.py",
    "backend/runtime.py",
    "backend/main.py",
    "backend/requirements.txt",
)
MINIMO_DA_PROVA = 40
MODELO = ".github/PULL_REQUEST_TEMPLATE.md"
PUBLICADOR = "scripts.freios.registrar_na_pr"
SKILL_DA_REVISAO = ".agents/skills/revisar-pr"
MARCAS_DE_PROVA_PARCIAL = re.compile(r"\b(nao[\s-]+cobert[oa]s?|bloquead[oa]s?)\b")
LINHA_DE_FECHAMENTO = re.compile(r"^(closes|parte de)\s+(\S.*)$", re.I)
ARQUIVO_DE_CATEGORIAS = "categorias.json"


def uma_linha_de(campo):
    return ", ".join(f'"{campo}: {valor}"' for valor in ATENCOES)


USO = (
    "uso: GITHUB_TOKEN=… GITHUB_REPOSITORY=<dono/repo> PR=<número> HEAD=<SHA inteiro do head> "
    "python -m scripts.freios.registro_da_pr"
)


@dataclass
class Pr:
    corpo: str
    head: str
    registros: list = field(default_factory=list)
    arquivos: list = field(default_factory=list)
    autor: Optional[str] = None
    repositorio: Optional[str] = None
    apagados: list = field(default_factory=list)
    ramo_base: Optional[str] = None
    base: Optional[str] = None
    commits: list = field(default_factory=list)
    descartados: list = field(default_factory=list)
    corridas: list = field(default_factory=list)
    testes_lidos: dict = field(default_factory=dict)
    origens: dict = field(default_factory=dict)


@dataclass
class Quadro:
    do_corpo: Optional[str]
    falta: Optional[str]
    sensiveis: list
    atencao: Optional[str]
    subiu_pelo_revisor: bool
    alta: bool


def atencao_valida(valor):
    return next((atencao for atencao in ATENCOES if igual(atencao, valor)), None)


def maior_atencao(*atencoes):
    indices = [ATENCOES.index(atencao) for atencao in atencoes if atencao]
    return ATENCOES[max(indices)] if indices else None


def marca_de_prova_parcial(texto):
    achada = MARCAS_DE_PROVA_PARCIAL.search(sem_caixa_nem_acento(re.sub(r"[*_`]", "", texto or "")))
    return re.sub(r"[\s-]+", " ", achada.group(1)).upper() if achada else None


def atencao_de(textos):
    ditas = list(dict.fromkeys(atencao_valida(valor) or valor for valor in valores_de(textos, "Atenção")))
    if len(ditas) == 1 and ditas[0] in ATENCOES:
        return ditas[0], None
    if not ditas:
        return None, f"o corpo não tem a linha de atenção (uma linha {uma_linha_de('Atenção')})"
    if len(ditas) > 1:
        return None, f"o corpo diz mais de uma atenção ({' e '.join(ditas)})"
    return None, f"a atenção \"{ditas[0]}\" do corpo não é {' nem '.join(ATENCOES)} (o valor sozinho na linha)"


def falta_da_issue(linhas, repositorio):
    puros = [linha.texto for linha in linhas if linha.puro]
    dono_repo = re.escape(repositorio) if repositorio else r"[\w.-]+/[\w.-]+"
    url = re.compile(rf"^https://github\.com/{dono_repo}/issues/\d+$", re.I)
    citadas = [achado for achado in map(LINHA_DE_FECHAMENTO.match, puros) if achado]
    sem_url = [achado.group(0) for achado in citadas if not url.match(achado.group(2))]
    if sem_url:
        return (
            f"a linha \"{sem_url[0]}\" não tem a URL completa da issue "
            f"(https://github.com/{repositorio or '<dono>/<repo>'}/issues/<N>; o número solto e a issue de outro repositório não valem)"
        )
    if citadas or any(igual(texto, SEM_ISSUE) for texto in puros):
        return None
    return (
        "o corpo não diz a issue: uma linha \"Closes <URL completa da issue>\" por issue, "
        f"\"Parte de <URL completa da issue>\" para um passo de uma série, ou \"{SEM_ISSUE}\" sozinho na linha"
    )


def falta_da_categoria(textos):
    validas = carregar_json(ARQUIVO_DE_CATEGORIAS)
    ditas = valores_de(textos, "Categoria")
    lista = ", ".join(validas)
    if not ditas:
        return f"o corpo não tem a linha \"Categoria: <valor>\" (um de: {lista})"
    if len(ditas) > 1:
        return f"o corpo diz mais de uma categoria ({' e '.join(ditas)}); uma linha só (um de: {lista})"
    if not any(igual(ditas[0], valida) for valida in validas):
        return f"a categoria \"{ditas[0]}\" não é uma de: {lista}"
    return None


def falta_do_registro(textos, autor_da_pr):
    autor, revisor = (valores_de(textos, campo)[:1] for campo in ("Autor", "Revisor"))
    if not autor or not revisor:
        return "o registro de revisão não diz quem é o autor e quem é o revisor (linhas \"Autor:\" e \"Revisor:\")"
    if igual(autor[0], revisor[0]):
        return f"o revisor do registro é o próprio autor ({autor[0]})"
    if autor_da_pr and igual(revisor[0], autor_da_pr):
        return f"o revisor do registro ({revisor[0]}) é quem abriu a PR"
    riscos = valores_de(textos, "Risco")
    if len(riscos) != 1 or not atencao_valida(riscos[0]):
        return f"o registro de revisão não diz o risco que o revisor viu (uma linha {uma_linha_de('Risco')})"
    return None


def textos_do_registro(registro):
    return [linha.texto for linha in linhas_que_valem(registro)]


def com_veredito(registros):
    todos = map(textos_do_registro, registros)
    return [textos for textos in todos if valores_de(textos, "Veredito")]


def do_head_de(todos, head):
    return [textos for textos in todos if not falta_do_head(textos, head, "")]


def risco_do_revisor(registros, head):
    riscos = [valor for textos in do_head_de(com_veredito(registros), head) for valor in valores_de(textos, "Risco")]
    validos = [atencao_valida(risco) for risco in riscos if atencao_valida(risco)]
    return maior_atencao(*validos)


def veredito_que_reprova(todos, head):
    citam = [textos for textos in todos if head in hexas_de(valores_de(textos, "Head"))]
    vereditos = [veredito for textos in citam for veredito in valores_de(textos, "Veredito")]
    return next((veredito for veredito in vereditos if veredito != VEREDITO_LIMPO), None)


def falta_sem_registro_do_head(todos, head):
    if not todos:
        return (
            "nenhum comentário ou revisão da PR é o registro de revisão independente "
            "(linhas \"Veredito: CLEAN\", \"Head: <SHA>\", \"Autor:\", \"Revisor:\" e \"Risco:\")"
        )
    return falta_do_head(todos[-1], head, "o registro de revisão mais recente")


def falta_da_revisao(registros, head, autor_da_pr):
    todos = com_veredito(registros)
    do_head = do_head_de(todos, head)
    if not do_head:
        return falta_sem_registro_do_head(todos, head)
    reprovado = veredito_que_reprova(todos, head)
    if reprovado:
        return (
            f"um registro de revisão deste head tem o veredito {reprovado}, não {VEREDITO_LIMPO}; "
            "um veredito que não é CLEAN no head não se desfaz com outro comentário: corrija e faça um commit novo"
        )
    faltas = [falta_do_registro(textos, autor_da_pr) for textos in do_head]
    return None if None in faltas else faltas[-1]


def e_da_casa(autor):
    return autor in registro_estruturado.limites()["da_casa"]


def fatos_de(pr):
    minima = "ALTA" if caminhos_sensiveis(pr.arquivos) else "BAIXA"
    maximo = registro_estruturado.limites()["sobreviventes_justificados_no_maximo"]
    return registro_estruturado.Fatos(pr.head, pr.base, minima, pr.arquivos, pr.apagados, pr.commits, maximo)


def reconferidos(pr):
    do_head = [registro for registro in pr.registros if do_head_de(com_veredito([registro]), pr.head)]
    regras = registro_estruturado.carregar_regras()
    return [(registro, registro_estruturado.faltas(registro, fatos_de(pr), regras)) for registro in do_head]


def registro_que_vale(pr):
    if e_da_casa(pr.autor):
        return None
    sem_falta = [registro for registro, faltas in reconferidos(pr) if not faltas]
    return registro_estruturado.extrair(sem_falta[-1]) if sem_falta else None


def falta_do_registro_reconferido(pr):
    todos = [] if e_da_casa(pr.autor) else reconferidos(pr)
    if not todos:
        return None
    validos = [registro for registro, faltas in todos if not faltas]
    if not validos:
        return (
            "esta PR não é do dono, e a revisão dela só vale com o registro estruturado que o check reconfere "
            f"(skill {SKILL_DA_REVISAO}): " + "; ".join(todos[-1][1])
        )
    do_texto = [falta_do_registro(textos_do_registro(registro), pr.autor) for registro in validos]
    if None in do_texto:
        return None
    return (
        "esta PR não é do dono: a revisão de texto que vale e o registro estruturado que vale são comentários "
        "diferentes, e o mesmo comentário tem de ter os dois (as linhas \"Autor:\", \"Revisor:\" e \"Risco:\" "
        f"e o bloco estruturado); o registro estruturado mais recente tem esta falta no texto: {do_texto[-1]}"
    )


def falta_do_bloco_da_casa(comentario, pr):
    if not e_da_casa(pr.autor):
        return None
    registro = registro_estruturado.extrair(comentario) or {}
    achados = registro.get("achados")
    achados = achados if isinstance(achados, list) else []
    resolvidos = [str(a.get("resolvido_em") or "").strip().lower() for a in achados if isinstance(a, dict)]
    fatos = replace(fatos_de(pr), base=str(registro.get("base") or "").strip().lower(), commits=resolvidos)
    achadas = registro_estruturado.faltas(comentario, fatos, registro_estruturado.carregar_regras())
    if not achadas:
        return None
    return "o bloco estruturado do registro se contradiz ou está incompleto: " + "; ".join(achadas)


def ler_os_testes(cliente, pr):
    registro = registro_que_vale(pr) if pr.registros else None
    citados = [*ci_exigido.arquivos_de_teste_citados(registro), *ci_exigido.arquivos_de_produto_citados(registro)]
    pr.testes_lidos = {arquivo: cliente.texto_do_arquivo(arquivo, pr.head) for arquivo in dict.fromkeys(citados)}


def completar_com_o_ci(cliente, pr):
    pr.corridas = cliente.corridas_do_commit(pr.head)
    suites = ci_exigido.suites_a_conferir(pr.corridas, pr.arquivos, pr.head)
    pr.origens = {suite: cliente.rodadas_da_suite(suite) for suite in suites}
    ler_os_testes(cliente, pr)
    return pr


def faltas_do_ci(pr):
    registro = registro_que_vale(pr)
    faltas = ci_exigido.faltas_das_corridas(pr.corridas, pr.arquivos, pr.head, pr.origens)
    faltas.append(ci_exigido.falta_da_prova_do_usuario(registro, pr.arquivos))
    faltas += ci_exigido.faltas_dos_testes_citados(registro, pr.testes_lidos) if registro else []
    return [falta for falta in faltas if falta]


def falta_da_prova(corpo, head):
    trecho = trecho_da_secao(linhas_do_corpo(corpo), SECAO_DA_PROVA)
    if trecho is None:
        return f"atenção ALTA: o corpo não tem a seção \"{SECAO_DA_PROVA}\""
    parcial = marca_de_prova_parcial("\n".join(linha.crua for linha in trecho))
    if parcial:
        return (
            f"atenção ALTA: a seção \"{SECAO_DA_PROVA}\" diz {parcial}: prova parcial não vale como {FRASE}; "
            "prove o que falta e escreva a nota sem NÃO COBERTO nem BLOQUEADA"
        )
    return falta_do_texto_da_prova([linha.texto for linha in trecho if linha.vale], head)


def falta_do_texto_da_prova(prova, head):
    if FRASE not in prova:
        return f"atenção ALTA: a seção \"{SECAO_DA_PROVA}\" não tem a linha {FRASE} (a frase sozinha na linha)"
    sem_head = falta_do_head(prova, head, f"a seção \"{SECAO_DA_PROVA}\"")
    if sem_head:
        return f"atenção ALTA: {sem_head}"
    explicacao = " ".join(t for t in prova if t and not igual(t, FRASE) and not igual(t.split(":")[0], "Head"))
    if len(explicacao) >= MINIMO_DA_PROVA:
        return None
    return (
        f"atenção ALTA: a seção \"{SECAO_DA_PROVA}\" não explica o que foi provado "
        f"(escreva ao menos {MINIMO_DA_PROVA} caracteres sobre o que rodou e o que apareceu)"
    )


def e_sensivel(caminho):
    for sensivel in CAMINHOS_SENSIVEIS:
        if sensivel.endswith("/") and caminho.startswith(sensivel):
            return True
        if caminho == sensivel:
            return True
    return False


def caminhos_sensiveis(arquivos):
    return [caminho for caminho in arquivos if e_sensivel(caminho)]


def montar_quadro(textos, pr):
    do_corpo, falta = atencao_de(textos)
    do_revisor = risco_do_revisor(pr.registros, pr.head) or do_corpo
    atencao = maior_atencao(do_corpo or do_revisor, do_revisor)
    sensiveis = caminhos_sensiveis(pr.arquivos)
    sobe = do_revisor == "ALTA" and do_corpo != "ALTA"
    return Quadro(do_corpo, falta, sensiveis, atencao, sobe, atencao == "ALTA" or bool(sensiveis))


def falta_do_caminho_sensivel(quadro):
    if not quadro.sensiveis or quadro.do_corpo not in ATENCOES[:-1]:
        return None
    return (
        f"a PR mexe em caminho sensível, e isso conta como ALTA, mas o corpo diz {quadro.do_corpo}: "
        + "; ".join(quadro.sensiveis[:5])
    )


def falta_da_prova_da_pr(pr, quadro):
    falta = quadro.alta and falta_da_prova(pr.corpo, pr.head)
    if not falta or not quadro.subiu_pelo_revisor:
        return falta or None
    return falta.replace(
        "atenção ALTA:",
        f"atenção ALTA (o revisor disse Risco: ALTA, o corpo diz {quadro.do_corpo or 'nada'}):",
        1,
    )


def mensagem_de_falha(pr, faltas):
    return "\n".join(
        [
            f"✗ O registro da PR não vale para o head {pr.head}:",
            *(f"    - {falta}" for falta in faltas),
            f"  Conserto: o formato de cada parte está em {MODELO}. O que está em comentário de HTML, em bloco de código "
            f"ou em citação não conta.",
            f"  Registrar a revisão e a prova com o head lido do GitHub: python -m {PUBLICADOR} --help",
        ]
    )


def conferir(pr):
    linhas = linhas_que_valem(pr.corpo)
    textos = [linha.texto for linha in linhas]
    quadro = montar_quadro(textos, pr)
    da_revisao = [falta_da_revisao(pr.registros, pr.head, pr.autor), falta_do_registro_reconferido(pr)]
    faltas = [
        quadro.falta,
        falta_da_categoria(textos),
        falta_do_caminho_sensivel(quadro),
        falta_da_issue(linhas, pr.repositorio),
        *da_revisao,
        *(pr.descartados if any(da_revisao) else []),
        *faltas_do_ci(pr),
        falta_da_prova_da_pr(pr, quadro),
    ]
    faltas = [falta for falta in faltas if falta]
    if faltas:
        return False, mensagem_de_falha(pr, faltas)
    prova = f", {FRASE}" if quadro.alta else ""
    reconferido = "" if e_da_casa(pr.autor) else " com o registro estruturado reconferido"
    return True, f"registro da PR ok no head {pr.head}: atenção {quadro.atencao}, revisão {VEREDITO_LIMPO}{reconferido}{prova}"


def ler(cliente, numero):
    dados = ler_pr(cliente, numero)
    postados = dados.pop("postados")
    if e_da_casa(dados["autor"]):
        return Pr(repositorio=cliente.repositorio, **dados)
    dados.update(ponto_de_saida_e_commits(cliente, numero, dados["ramo_base"], dados["head"]))
    pr = Pr(repositorio=cliente.repositorio, **dados)
    pr.registros, pr.descartados = quem_registra.separar(postados, pr, registro_estruturado.limites()["da_casa"])
    return pr


def main(env):
    head = str(env.get("HEAD", "")).strip().lower()
    if not env.get("GITHUB_REPOSITORY") or not re.fullmatch(r"\d+", env.get("PR", "")) or not SHA_INTEIRO.match(head):
        print(USO)
        return 2
    cliente = Cliente(env)
    try:
        pr = completar_com_o_ci(cliente, ler(cliente, env["PR"]))
    except ErroDoGitHub as erro:
        print(f"✗ Não consegui ler a PR {env['PR']} no GitHub: {erro}")
        return 2
    if pr.head != head:
        print(f"✗ O head da PR agora é {pr.head}, não {head}: um commit novo chegou durante a execução; rode o check de novo.")
        return 1
    ok, mensagem = conferir(pr)
    print(mensagem)
    return 0 if ok else 1


if __name__ == "__main__":
    saida_utf8.configurar()
    sys.exit(main(dict(os.environ)))
