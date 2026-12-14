from getpass import getpass

from . import database, pessoas


def main():
    nome = input("Nome do primeiro fundador: ").strip()
    email = input("E-mail: ").strip()
    senha = getpass("Senha (mínimo de 10 caracteres): ")
    if senha != getpass("Repita a senha: "):
        raise SystemExit("As senhas não coincidem.")
    with database.get_db() as conn:
        conn.execute("BEGIN IMMEDIATE")
        if conn.execute("SELECT 1 FROM people WHERE papel = 'fundador'").fetchone():
            raise SystemExit("Já existe fundador. Use o cadastro da equipe.")
        pessoas.criar(conn, nome, email, "fundador", senha)
    print("Fundador cadastrado.")


if __name__ == "__main__":
    main()
