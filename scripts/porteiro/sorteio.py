import hashlib


def _ordem(semente, nome):
    return hashlib.sha256(f"{semente}\n{nome}".encode()).hexdigest()


def embaralhar(itens, semente, nome=lambda item: item.nome):
    return sorted(itens, key=lambda item: (_ordem(semente, nome(item)), nome(item)))


def sortear(itens, teto, semente, nome=lambda item: item.nome):
    return sorted(embaralhar(itens, semente, nome)[:teto], key=nome)
