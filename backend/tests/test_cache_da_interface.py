from __future__ import annotations

import importlib.util
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
especificacao = importlib.util.spec_from_file_location("app_entry_do_teste_cache", RAIZ / "app_entry.py")
app_entry = importlib.util.module_from_spec(especificacao)
especificacao.loader.exec_module(app_entry)


def test_janela_permite_baixar_arquivos(monkeypatch):
    import sys
    from unittest.mock import Mock

    webview = Mock(settings={'ALLOW_DOWNLOADS': False})
    monkeypatch.setitem(sys.modules, 'webview', webview)
    monkeypatch.setattr(app_entry, '_wait_until_ready', lambda: True)
    monkeypatch.setattr(app_entry, '_load_window_geometry', lambda: {})
    webview.create_window.side_effect = SystemExit
    try:
        app_entry._run_webview(Mock())
    except SystemExit:
        pass
    webview.create_window.assert_called_once()
    assert webview.settings['ALLOW_DOWNLOADS'] is True


def test_recompilar_mesma_versao_troca_url(tmp_path):
    indice = tmp_path / 'index.html'
    indice.write_text('<script src="antigo.js"></script>')
    antes = app_entry._url_da_janela('1.0.2', indice)
    indice.write_text('<script src="atual.js"></script>')
    assert app_entry._url_da_janela('1.0.2', indice) != antes


def test_url_da_janela_muda_com_a_versao():
    assert app_entry._url_da_janela("local-3ee130c") == "http://127.0.0.1:8080/?versao=local-3ee130c"
    assert app_entry._url_da_janela("local-abc") != app_entry._url_da_janela("local-3ee130c")
    assert app_entry._url_da_janela("local com espaço") == "http://127.0.0.1:8080/?versao=local%20com%20espa%C3%A7o"
