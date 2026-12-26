from backend import atualizacao_release


def test_o_manager_se_atualiza_pelo_repositorio_do_login_atual():
    assert atualizacao_release.REPOSITORIO == "itsfromvinicius/cloakbrowser-perfis"
    assert atualizacao_release.API == "https://api.github.com/repos/itsfromvinicius/cloakbrowser-perfis/releases"
