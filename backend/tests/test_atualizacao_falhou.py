from __future__ import annotations

from pathlib import Path

import pytest

from backend import atualizacao
from backend import atualizacao_mac as mac
from backend.atualizacao_release import AtualizacaoRecusada


def test_versao_que_nao_abriu_depois_da_troca_nao_e_baixada_de_novo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    app = tmp_path / "Applications" / mac.NOME_DO_APP
    app.mkdir(parents=True)
    Path(f"{mac.app_novo(app, '1.0.2')}.falhou").mkdir(parents=True)
    baixou: list[str] = []
    monkeypatch.setattr(atualizacao.release, "lancamento_da_versao", lambda *a, **k: baixou.append("pediu"))

    with pytest.raises(AtualizacaoRecusada) as recusa:
        atualizacao._preparar("1.0.2", app, lambda *a: None)

    assert recusa.value.definitiva
    assert "não abriu" in recusa.value.mensagem
    assert baixou == []


def test_o_nome_que_o_roteiro_de_troca_da_a_um_app_que_falhou_e_o_que_se_procura():
    assert 'mv "$APP" "$NOVA.falhou"' in mac.TROCAR


def test_versao_mais_nova_apaga_o_registro_da_que_falhou(tmp_path: Path):
    app = tmp_path / "Applications" / mac.NOME_DO_APP
    app.mkdir(parents=True)
    Path(f"{mac.app_novo(app, '1.0.2')}.falhou").mkdir(parents=True)

    mac.limpar_restos(app, manter="1.0.3")

    assert not mac.ja_falhou(app, "1.0.2")
