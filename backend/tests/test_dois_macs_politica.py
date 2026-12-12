from __future__ import annotations

import json
import re

import pytest

from scripts.dois_macs import politica

CONFIG = "DONO=dono@exemplo.com\nSOCIO=socio@exemplo.com\nIP_VPS=192.0.2.10\nIP_OUTRO_APARELHO=192.0.2.20\n"


def configuracao():
    return politica.ler_configuracao(CONFIG)


def sem_comentarios(texto):
    return re.sub(r"//[^\n]*", "", texto)


def regras(texto):
    limpo = re.sub(r",(\s*[}\]])", r"\1", sem_comentarios(texto))
    return json.loads(limpo)


@pytest.mark.parametrize("fase", politica.FASES)
def test_gera_json_valido_sem_marcador_nem_sobra(fase):
    texto = politica.gerar(fase, configuracao())

    assert "{{" not in texto and "@@" not in texto
    assert regras(texto)["tagOwners"]["tag:perfis"] == ["dono@exemplo.com"]


def test_so_a_fase_do_teste_deixa_a_vps_alcancar_o_mac_do_socio():
    def da_vps(fase):
        return [g for g in regras(politica.gerar(fase, configuracao()))["grants"] if g["src"] == ["vps-do-chief"]]

    assert da_vps("teste") == [{"src": ["vps-do-chief"], "dst": ["socio@exemplo.com", "tag:socio-mac"], "ip": ["tcp:22"]}]
    assert da_vps("depois") == []


@pytest.mark.parametrize("fase", politica.FASES)
def test_o_socio_so_alcanca_a_22_do_servidor_dos_perfis(fase):
    grants = regras(politica.gerar(fase, configuracao()))["grants"]

    do_socio = [g for g in grants if "socio@exemplo.com" in g["src"] or "tag:socio-mac" in g["src"]]
    assert do_socio == [{"src": ["socio@exemplo.com", "tag:socio-mac"], "dst": ["tag:perfis"], "ip": ["tcp:22"]}]
    assert all("*" not in g["dst"] for g in grants)
    assert not [g for g in grants if "tag:perfis" in g["src"]]


@pytest.mark.parametrize(
    "troca, aviso",
    [
        ("SOCIO=socio@exemplo.com", "SOCIO precisa"),
        ("IP_VPS=192.0.2.10", "IP_VPS precisa"),
        ("IP_OUTRO_APARELHO=192.0.2.20", "outro aparelho"),
    ],
)
def test_configuracao_invalida_para(troca, aviso):
    errado = {"SOCIO=socio@exemplo.com": "SOCIO=socio", "IP_VPS=192.0.2.10": "IP_VPS=10.0.0"}.get(troca, "IP_OUTRO_APARELHO=192.0.2.10")
    with pytest.raises(politica.ErroDePolitica, match=aviso):
        politica.ler_configuracao(CONFIG.replace(troca, errado))


def test_falta_campo_na_configuracao():
    with pytest.raises(politica.ErroDePolitica, match="IP_VPS"):
        politica.ler_configuracao("DONO=dono@exemplo.com\nSOCIO=socio@exemplo.com\n")


def test_marcador_desconhecido_para():
    with pytest.raises(politica.ErroDePolitica, match="Marcador"):
        politica.filtrar_fase("// @@OUTRA-INICIO@@\n", "teste")


def test_sobra_no_modelo_para():
    with pytest.raises(politica.ErroDePolitica, match="NOVO"):
        politica.gerar("teste", configuracao(), "{{NOVO}}\n")


class ApiFalsa:
    def __init__(self, recusar=lambda texto: False, de_hoje=("// antiga\n{}", "etag-1")):
        self.validadas, self.gravadas = [], []
        self._recusar = recusar
        self._de_hoje = de_hoje

    def validar(self, texto):
        self.validadas.append(texto)
        return (False, "test(s) failed") if self._recusar(texto) else (True, "")

    def politica_de_hoje(self):
        return self._de_hoje

    def gravar(self, texto, etag):
        self.gravadas.append((texto, etag))


def recusa_estragadas(texto):
    return texto.count('"grants": [\n{') + texto.count('"ssh": [\n{') > 0


@pytest.mark.parametrize("fase, casos", [("teste", 6), ("depois", 7)])
def test_provar_confere_a_boa_e_as_estragadas(fase, casos):
    api, linhas = ApiFalsa(recusa_estragadas), []

    assert politica.provar(api, fase, configuracao(), linhas.append)
    assert len(api.validadas) == casos + 1
    assert all(linha.startswith("OK") for linha in linhas)


def test_provar_falha_se_uma_estragada_passa():
    api, linhas = ApiFalsa(), []

    assert not politica.provar(api, "depois", configuracao(), linhas.append)
    assert any(linha.startswith("FALHOU") for linha in linhas)


def test_aplicar_guarda_backup_e_grava_com_etag(tmp_path):
    api = ApiFalsa()

    politica.aplicar(api, "depois", configuracao(), tmp_path / "backup", lambda _: None)

    backups = list((tmp_path / "backup").iterdir())
    assert [b.read_text(encoding="utf-8") for b in backups] == ["// antiga\n{}"]
    assert api.gravadas == [(politica.gerar("depois", configuracao()), "etag-1")]


def test_aplicar_nao_grava_se_a_politica_nao_passa(tmp_path):
    api = ApiFalsa(lambda texto: True)

    with pytest.raises(politica.ErroDePolitica, match="não passou"):
        politica.aplicar(api, "teste", configuracao(), tmp_path, lambda _: None)
    assert api.gravadas == [] and list(tmp_path.iterdir()) == []


def test_resumo_da_recusa_junta_os_erros():
    corpo = json.dumps({"message": "test(s) failed", "data": [{"errors": ["a", "b"]}]})

    assert politica.resumir_recusa(corpo, 200) == "test(s) failed | a | b"
    assert politica.resumir_recusa("não é json", 500) == "HTTP 500"


def test_a_chave_vem_do_arquivo_e_nao_aparece(tmp_path, capsys):
    (tmp_path / "config.env").write_text(CONFIG, encoding="utf-8")
    (tmp_path / "api.env").write_text("TS_API_KEY=segredo-de-teste\n", encoding="utf-8")
    usadas = []

    def api_de(chave):
        usadas.append(chave)
        return ApiFalsa()

    codigo = politica.principal(
        ["validar", "--fase", "teste", "--config", str(tmp_path / "config.env"), "--chave-api", str(tmp_path / "api.env")],
        api_de,
    )

    saida = capsys.readouterr()
    assert codigo == 0 and usadas == ["segredo-de-teste"]
    assert "segredo-de-teste" not in saida.out + saida.err


def test_aplicar_sem_backup_para(tmp_path, capsys):
    (tmp_path / "config.env").write_text(CONFIG, encoding="utf-8")
    (tmp_path / "api.env").write_text("TS_API_KEY=x\n", encoding="utf-8")

    codigo = politica.principal(
        ["aplicar", "--fase", "teste", "--config", str(tmp_path / "config.env"), "--chave-api", str(tmp_path / "api.env")],
        lambda chave: ApiFalsa(),
    )

    assert codigo == 1 and "Falta --backup" in capsys.readouterr().err


def test_extensao_de_teste_tem_contador_e_trabalhador(tmp_path):
    from scripts.dois_macs import conteudo_do_perfil

    assert conteudo_do_perfil.principal(["extensao", str(tmp_path / "ext")]) == 0

    manifesto = json.loads((tmp_path / "ext" / "manifest.json").read_text(encoding="utf-8"))
    assert manifesto["background"] == {"service_worker": "sw.js"}
    assert {p.name for p in (tmp_path / "ext").iterdir()} == {"manifest.json", "popup.html", "popup.js", "sw.js"}


def test_conteudo_do_perfil_pede_o_cdp():
    from scripts.dois_macs import conteudo_do_perfil

    with pytest.raises(SystemExit):
        conteudo_do_perfil.principal(["semear"])
