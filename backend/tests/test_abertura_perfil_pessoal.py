from unittest.mock import Mock

import pytest

from backend import atualizacao, database, profile_os, versao_combinada
from backend.tests.apoio_crm import criar_primeiro_admin


@pytest.mark.asyncio
async def test_perfil_pessoal_abre_sem_consultar_a_versao_do_servidor(app_client, monkeypatch):
    admin = criar_primeiro_admin(app_client)
    pessoal = database.create_profile("Pessoal", titular_pessoal=admin["id"])
    compartilhado = database.create_profile("Compartilhado")
    monkeypatch.setattr(versao_combinada, "ligado", lambda *_: True)
    consultar = Mock(return_value={
        "estado": "difere",
        "mensagem": "Versão diferente",
        "pecas": [{"peca": "manager"}],
    })
    monkeypatch.setattr(versao_combinada, "conferir", consultar)
    sistema = profile_os.stored_os(pessoal, "macos")

    await profile_os.pode_abrir(pessoal, sistema)
    consultar.assert_not_called()

    with pytest.raises(versao_combinada.VersaoDiferente, match="Versão diferente"):
        await profile_os.pode_abrir(compartilhado, sistema)
    consultar.assert_called_once()

    monkeypatch.setattr(atualizacao, "reiniciando", lambda: True)
    with pytest.raises(versao_combinada.VersaoDiferente):
        await profile_os.pode_abrir(pessoal, sistema)
