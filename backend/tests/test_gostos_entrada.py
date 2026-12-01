from __future__ import annotations

import pytest

from backend import gostos_entrada

LINHAS_QUE_NAO_PODEM_IR = [
    "pw: Abc12345",
    "PW = tigre",
    "pass: tigre",
    "passcode 4812",
    "senha: abacaxi",
    "minha senha é abacaxi",
    "login: ana.silva senha: abacaxi",
    "login ana",
    "usuário ana",
    "user: ana",
    "ana.silva / Abacaxi9",
    "ana123 | tigre",
    "ana:abacaxi",
    "ana@exemplo.com : abacaxi",
    "ana@exemplo.com",
    "contato ana@exemplo.com",
    "4111 1111 1111 1111",
    "cartão final 4111-1111-1111-1111",
    "4111111111111111",
    "cartao 378282246310005 vence 12/30",
    "cpf 123.456.789-09",
    "12345678000195",
    "token9f8a7b6c5d4e3f2a1b0c9d8e",
    "chave abcdefghijklmnopqrstuvwxyz",
    "abcdefghijklmnopqrstuvwxyz0123",
    "Tigre#2026",
    "Abc12345",
    "https://painel.exemplo.com/entrar?u=ana@exemplo.com",
    "pix 11999998888",
]

LINHAS_QUE_PODEM_IR = {
    "Gosta de futebol e de receitas.": "Gosta de futebol e de receitas.",
    "Cidade: Campinas": "Cidade: Campinas",
    "esportes / futebol": "esportes / futebol",
    "Torce pelo Flamengo desde 2010": "Torce pelo Flamengo desde 2010",
    "Veja https://www.ge.globo.com/futebol/times?x=1 ontem": "Veja ge.globo.com ontem",
    "Lê g1.globo.com todo dia": "Lê g1.globo.com todo dia",
}


@pytest.mark.parametrize("linha", LINHAS_QUE_NAO_PODEM_IR)
def test_linha_suspeita_nao_vai_nem_um_pedaco(linha: str):
    saida = gostos_entrada.limpar(f"Gosta de futebol.\n{linha}\nMora em Campinas.", 1000)

    assert saida == "Gosta de futebol. Mora em Campinas."


@pytest.mark.parametrize(("linha", "esperado"), list(LINHAS_QUE_PODEM_IR.items()))
def test_linha_comum_continua_indo(linha: str, esperado: str):
    assert gostos_entrada.limpar(linha, 1000) == esperado


def test_titulo_ou_nome_suspeito_some_inteiro():
    assert gostos_entrada.limpar("Conta de ana@exemplo.com - Painel", 100) == ""
    assert gostos_entrada.limpar("Flamengo - notícias do time", 100) == "Flamengo - notícias do time"
