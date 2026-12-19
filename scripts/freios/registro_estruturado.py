import json
import re
from dataclasses import dataclass, field

from scripts.freios.contexto import RAIZ_PADRAO, carregar_json
from scripts.freios.registro_texto import CERCA, fecha_a_cerca, igual, linhas_que_valem, linhas_sem_comentario, valores_de
from scripts.porteiro import inventario

FORMATO = "registro-de-revisao/1"
REGRAS = ".agents/skills/revisar-pr/regras.json"
ATENCOES = ("BAIXA", "MÉDIA", "ALTA")
LIMPO = "CLEAN"
OK, NAO_SE_APLICA = "ok", "nao_se_aplica"
SHA256 = re.compile(r"^[0-9a-f]{64}$")
MINIMO_DA_NOTA = 15
MINIMO_DO_MOTIVO = 30
MAXIMO_DE_FALTAS = 8
CAMPOS_DA_SESSAO = ("autora", "revisora", "agente", "transcricao_sha256")
CAMPOS_DO_TEXTO = (("Veredito", "veredito"), ("Risco", "atencao"))
CAMPOS_DO_TEXTO_DA_SESSAO = (("Autor", "autora"), ("Revisor", "revisora"))


@dataclass
class Fatos:
    head: str
    base: str
    atencao_minima: str
    arquivos: list = field(default_factory=list)
    apagados: list = field(default_factory=list)
    commits: list = field(default_factory=list)
    sobreviventes_no_maximo: int = 0


def limites():
    return carregar_json("limites.json")["revisao"]


def carregar_regras():
    return json.loads((RAIZ_PADRAO / REGRAS).read_text(encoding="utf-8"))["regras"]


def blocos_de_json(markdown):
    blocos, atual, cerca = [], None, None
    for linha in linhas_sem_comentario(markdown):
        abre = CERCA.match(linha)
        if cerca is None and abre:
            cerca = abre.group(1)
            atual = [] if linha.strip()[len(cerca):].strip().lower() == "json" else None
        elif cerca is not None and abre and fecha_a_cerca(abre.group(1), cerca, linha):
            blocos += ["\n".join(atual)] if atual is not None else []
            atual, cerca = None, None
        elif atual is not None:
            atual.append(linha)
    return blocos


def extrair(markdown):
    for bloco in blocos_de_json(markdown):
        try:
            dados = json.loads(bloco)
        except ValueError:
            continue
        if isinstance(dados, dict) and dados.get("formato") == FORMATO:
            return dados
    return None


def em_markdown(registro):
    return "```json\n" + json.dumps(registro, ensure_ascii=False, indent=2).replace("<", "\\u003c") + "\n```"


def _texto(valor):
    return valor.strip() if isinstance(valor, str) else ""


def _lista(registro, campo):
    valor = registro.get(campo, [])
    return [item for item in valor if isinstance(item, dict)] if isinstance(valor, list) else []


def _arquivo_de(onde):
    return re.sub(r":\d+(?:-\d+)?$", "", _texto(onde))


def _ordem(atencao):
    return next((indice for indice, valida in enumerate(ATENCOES) if igual(valida, atencao)), None)


def produto_alterado(fatos):
    vivos = [caminho for caminho in fatos.arquivos if caminho not in fatos.apagados]
    return sorted(c for c in set(vivos) if inventario.e_produto_do_backend(c) or inventario.e_produto_da_tela(c))


def _faltas_dos_shas(registro, fatos):
    faltas = []
    if _texto(registro.get("head")).lower() != fatos.head:
        faltas.append(f"o head do registro não é o head da PR ({fatos.head})")
    if _texto(registro.get("base")).lower() != fatos.base:
        faltas.append(f"a base do registro não é o ponto em que a PR saiu da main ({fatos.base})")
    return faltas


def _faltas_do_texto(registro, textos):
    sessao = registro.get("sessao") if isinstance(registro.get("sessao"), dict) else {}
    pares = [(campo, registro.get(chave)) for campo, chave in CAMPOS_DO_TEXTO]
    pares += [(campo, sessao.get(chave)) for campo, chave in CAMPOS_DO_TEXTO_DA_SESSAO]
    faltas = []
    for campo, do_registro in pares:
        ditos = valores_de(textos, campo)
        if len(ditos) != 1 or not igual(ditos[0], _texto(do_registro)):
            faltas.append(f"a linha \"{campo}:\" do comentário não diz o mesmo que o bloco estruturado")
    return faltas


def _faltas_da_atencao(registro, fatos):
    declarada = _ordem(_texto(registro.get("atencao")))
    if declarada is None:
        return [f"a atenção do registro não é {' nem '.join(ATENCOES)}"]
    if declarada < _ordem(fatos.atencao_minima):
        return [f"a atenção do registro é menor do que a que os caminhos da PR pedem ({fatos.atencao_minima})"]
    return []


def _faltas_da_sessao(registro):
    sessao = registro.get("sessao")
    if not isinstance(sessao, dict):
        return ["o registro não tem o campo sessao"]
    vazios = [campo for campo in CAMPOS_DA_SESSAO if not _texto(sessao.get(campo))]
    if vazios:
        return [f"a sessão do registro não diz: {', '.join(vazios)}"]
    faltas = []
    if igual(sessao["autora"], sessao["revisora"]):
        faltas.append("a sessão que revisou é a mesma que escreveu o código")
    if not SHA256.match(sessao["transcricao_sha256"].strip().lower()):
        faltas.append("transcricao_sha256 não é um SHA-256 (64 caracteres de 0 a f)")
    return faltas


def _falta_da_resposta(regra, resposta, arquivos):
    dita = _texto(resposta.get("resposta"))
    if dita == NAO_SE_APLICA and not regra["pode_nao_se_aplicar"]:
        return f"a regra {regra['id']} não aceita \"{NAO_SE_APLICA}\""
    if dita not in (OK, NAO_SE_APLICA):
        return f"a regra {regra['id']} não está respondida com \"{OK}\"; com o veredito {LIMPO} toda regra tem de estar"
    if len(_texto(resposta.get("nota"))) < MINIMO_DA_NOTA:
        return f"a regra {regra['id']} não tem a nota do que foi conferido (ao menos {MINIMO_DA_NOTA} caracteres)"
    onde = _texto(resposta.get("onde"))
    if (onde or (dita == OK and regra["pede_onde"])) and _arquivo_de(onde) not in arquivos:
        return f"o \"onde\" da regra {regra['id']} tem de ser um arquivo que a PR altera; veio \"{onde}\""
    return None


def _faltas_das_regras(registro, regras, fatos):
    respostas = _lista(registro, "regras")
    ditas = [_texto(resposta.get("id")) for resposta in respostas]
    conhecidas = [regra["id"] for regra in regras]
    faltas = [f"a regra {identidade} não foi respondida" for identidade in conhecidas if identidade not in ditas]
    faltas += [f"a regra {identidade} foi respondida mais de uma vez" for identidade in conhecidas if ditas.count(identidade) > 1]
    faltas += [f"\"{identidade}\" não é uma regra da lista da main" for identidade in dict.fromkeys(ditas) if identidade not in conhecidas]
    por_id = dict(zip(ditas, respostas, strict=True))
    achadas = [_falta_da_resposta(regra, por_id[regra["id"]], fatos.arquivos) for regra in regras if regra["id"] in por_id]
    notas = [_texto(resposta.get("nota")).lower() for resposta in respostas]
    repetida = next((nota for nota in notas if nota and notas.count(nota) > 1), None)
    if repetida:
        achadas.append(f"duas ou mais regras têm a mesma nota (\"{repetida[:50]}\"): cada nota diz o que foi conferido naquela regra")
    return faltas + [falta for falta in achadas if falta]


def _falta_do_achado(achado, fatos):
    gravidade = _ordem(_texto(achado.get("gravidade")))
    if gravidade is None or not _texto(achado.get("texto")):
        return "um achado não diz a gravidade (BAIXA, MÉDIA ou ALTA) e o texto"
    resolvido = _texto(achado.get("resolvido_em")).lower()
    if resolvido and resolvido not in fatos.commits:
        return f"o achado \"{_texto(achado['texto'])[:60]}\" diz que foi resolvido em {resolvido}, que não é um commit desta PR"
    if not resolvido and gravidade >= ATENCOES.index("MÉDIA"):
        return f"o achado \"{_texto(achado['texto'])[:60]}\" é {ATENCOES[gravidade]} e está aberto: com ele o veredito não é {LIMPO}"
    return None


def _faltas_dos_achados(registro, fatos):
    if not isinstance(registro.get("achados"), list):
        return ["o registro não tem a lista de achados (vazia, se não houve nenhum)"]
    if len(_lista(registro, "achados")) != len(registro["achados"]):
        return ["a lista de achados tem um item que não é um objeto"]
    faltas = [_falta_do_achado(achado, fatos) for achado in registro["achados"]]
    return [falta for falta in faltas if falta]


def _mesma_parte(arquivo, teste):
    do_backend = inventario.e_produto_do_backend(arquivo)
    return inventario.e_arquivo_de_casos(teste) and teste.endswith(".py") == do_backend


def _falta_do_mutante(mutante, produto):
    arquivo, de, para = _texto(mutante.get("arquivo")), mutante.get("de"), mutante.get("para")
    teste = _texto(mutante.get("teste")).split("::", 1)[0]
    if arquivo not in produto:
        return f"o mutante de \"{arquivo}\" não é de um arquivo de produto que a PR altera"
    linha = mutante.get("linha")
    if not isinstance(linha, int) or isinstance(linha, bool) or linha < 1:
        return f"o mutante de {arquivo} não diz a linha"
    if not isinstance(de, str) or not isinstance(para, str) or not de.strip() or de == para:
        return f"o mutante de {arquivo}:{linha} não diz a troca (\"de\" e \"para\", diferentes)"
    if not _mesma_parte(arquivo, teste):
        return f"o mutante de {arquivo}:{linha} não cita um arquivo de teste da mesma parte (veio \"{teste}\")"
    return None


def _faltas_dos_mutantes(registro, fatos):
    produto = produto_alterado(fatos)
    mutantes, dispensas = _lista(registro, "mutantes"), _lista(registro, "sem_mutante")
    faltas = [_falta_do_mutante(mutante, produto) for mutante in mutantes]
    cobertos = {_texto(mutante.get("arquivo")) for mutante in mutantes}
    dispensados = {_texto(d.get("arquivo")) for d in dispensas if len(_texto(d.get("porque"))) >= MINIMO_DO_MOTIVO}
    sem_nada = [arquivo for arquivo in produto if arquivo not in cobertos | dispensados]
    if sem_nada:
        faltas.append(
            "arquivo de produto alterado sem mutante e sem motivo em \"sem_mutante\" "
            f"(ao menos {MINIMO_DO_MOTIVO} caracteres em \"porque\"): " + ", ".join(sem_nada[:5])
        )
    if produto and not mutantes:
        faltas.append("a PR altera código de produto e o registro não tem nenhum mutante")
    return [falta for falta in faltas if falta]


def _faltas_dos_sobreviventes(registro, fatos):
    justificados = registro.get("sobreviventes_justificados", [])
    if not isinstance(justificados, list) or len(_lista(registro, "sobreviventes_justificados")) != len(justificados):
        return ["sobreviventes_justificados não é uma lista de objetos"]
    if len(justificados) > fatos.sobreviventes_no_maximo:
        return [f"o registro justifica {len(justificados)} mutantes sobreviventes; o máximo é {fatos.sobreviventes_no_maximo}"]
    incompletos = [j for j in justificados if not _texto(j.get("mutante")) or len(_texto(j.get("porque"))) < MINIMO_DO_MOTIVO]
    if incompletos:
        return [f"sobrevivente justificado sem \"mutante\" ou sem \"porque\" (ao menos {MINIMO_DO_MOTIVO} caracteres)"]
    return []


def faltas(comentario, fatos, regras):
    registro = extrair(comentario)
    if registro is None:
        return [f"o comentário não traz o bloco estruturado (um bloco ```json com \"formato\": \"{FORMATO}\")"]
    if _texto(registro.get("veredito")) != LIMPO:
        return [f"o veredito do bloco estruturado não é {LIMPO}"]
    textos = [linha.texto for linha in linhas_que_valem(comentario)]
    achadas = (
        _faltas_dos_shas(registro, fatos)
        + _faltas_do_texto(registro, textos)
        + _faltas_da_atencao(registro, fatos)
        + _faltas_da_sessao(registro)
        + _faltas_das_regras(registro, regras, fatos)
        + _faltas_dos_achados(registro, fatos)
        + _faltas_dos_mutantes(registro, fatos)
        + _faltas_dos_sobreviventes(registro, fatos)
    )
    resto = len(achadas) - MAXIMO_DE_FALTAS
    return achadas[:MAXIMO_DE_FALTAS] + ([f"e mais {resto}"] if resto > 0 else [])

