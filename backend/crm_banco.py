from __future__ import annotations

import sqlite3

_TABELAS = (
    """CREATE TABLE IF NOT EXISTS perfil_fixado (
        pessoa_id TEXT NOT NULL REFERENCES people(id) ON DELETE CASCADE,
        perfil_id TEXT NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
        fixado INTEGER NOT NULL, PRIMARY KEY (pessoa_id, perfil_id)
    )""",
    """CREATE TABLE IF NOT EXISTS anexos_cloud (
        artifact_id TEXT PRIMARY KEY REFERENCES artifacts(id) ON DELETE CASCADE,
        pessoa_id TEXT NOT NULL REFERENCES people(id) ON DELETE CASCADE,
        digest TEXT NOT NULL
    )""",
    """CREATE TABLE IF NOT EXISTS cloud_api_tokens (
        pessoa_id TEXT PRIMARY KEY REFERENCES people(id) ON DELETE CASCADE,
        token_hash TEXT NOT NULL UNIQUE
    )""",
    """CREATE TABLE IF NOT EXISTS conta_local_unificada (
        ativa INTEGER PRIMARY KEY CHECK (ativa = 1)
    )""",
    """CREATE TABLE IF NOT EXISTS amizades (
        id TEXT PRIMARY KEY,
        remetente TEXT NOT NULL REFERENCES people(id) ON DELETE CASCADE,
        destinatario TEXT NOT NULL REFERENCES people(id) ON DELETE CASCADE,
        apelido TEXT NOT NULL,
        aceita INTEGER NOT NULL DEFAULT 0,
        CHECK (remetente <> destinatario)
    )""",
    """CREATE UNIQUE INDEX IF NOT EXISTS amizades_par ON amizades (
        min(remetente, destinatario), max(remetente, destinatario)
    )""",
    """CREATE TABLE IF NOT EXISTS convidados_cadastrados (
        pessoa_id TEXT PRIMARY KEY REFERENCES people(id) ON DELETE CASCADE
    )""",
    """CREATE TABLE IF NOT EXISTS permissoes_convite (
        codigo TEXT PRIMARY KEY REFERENCES convites_privilegiados(codigo) ON DELETE CASCADE,
        dados TEXT NOT NULL
    )""",
    """CREATE TABLE IF NOT EXISTS permissoes_usuario (
        pessoa_id TEXT PRIMARY KEY REFERENCES people(id) ON DELETE CASCADE, dados TEXT NOT NULL
    )""",
    """CREATE TABLE IF NOT EXISTS convites_privilegiados (
        email TEXT PRIMARY KEY, nome TEXT NOT NULL, papel TEXT NOT NULL,
        codigo TEXT NOT NULL UNIQUE, criador TEXT NOT NULL
    )""",
    """CREATE TABLE IF NOT EXISTS convites_de_grupo (
        codigo TEXT PRIMARY KEY REFERENCES convites_privilegiados(codigo) ON DELETE CASCADE,
        equipe_id TEXT NOT NULL REFERENCES teams(id) ON DELETE CASCADE
    )""",
    """
    CREATE TABLE IF NOT EXISTS people (
        id TEXT PRIMARY KEY,
        nome TEXT NOT NULL,
        email TEXT NOT NULL UNIQUE,
        papel TEXT NOT NULL DEFAULT 'operador',
        ativo INTEGER NOT NULL DEFAULT 1,
        senha_hash TEXT NOT NULL,
        deve_trocar_senha INTEGER NOT NULL DEFAULT 0,
        criado_em TEXT NOT NULL,
        atualizado_em TEXT NOT NULL,
        ultimo_login_em TEXT
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS sessions (
        id TEXT PRIMARY KEY,
        pessoa_id TEXT NOT NULL REFERENCES people(id) ON DELETE CASCADE,
        token_hash TEXT NOT NULL UNIQUE,
        criado_em TEXT NOT NULL,
        expira_em TEXT NOT NULL,
        ultimo_uso_em TEXT,
        revogada_em TEXT,
        aparelho TEXT
    )
    """,
    "CREATE INDEX IF NOT EXISTS idx_sessions_pessoa ON sessions(pessoa_id)",
    """
    CREATE TABLE IF NOT EXISTS teams (
        id TEXT PRIMARY KEY,
        nome TEXT NOT NULL UNIQUE,
        descricao TEXT,
        criado_em TEXT NOT NULL
    )
    """,
    """CREATE TRIGGER IF NOT EXISTS cancelar_convites_ao_remover_grupo BEFORE DELETE ON teams
        BEGIN
            DELETE FROM convites_privilegiados WHERE codigo IN (
                SELECT codigo FROM convites_de_grupo WHERE equipe_id=OLD.id
            );
        END""",
    """
    CREATE TABLE IF NOT EXISTS team_members (
        equipe_id TEXT NOT NULL REFERENCES teams(id) ON DELETE CASCADE,
        pessoa_id TEXT NOT NULL REFERENCES people(id) ON DELETE CASCADE,
        papel TEXT NOT NULL DEFAULT 'membro',
        criado_em TEXT NOT NULL,
        PRIMARY KEY (equipe_id, pessoa_id)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS team_member_subdivisions (
        equipe_id TEXT NOT NULL, pessoa_id TEXT NOT NULL, subdivisao TEXT NOT NULL,
        PRIMARY KEY (equipe_id, pessoa_id, subdivisao),
        FOREIGN KEY (equipe_id, pessoa_id) REFERENCES team_members(equipe_id, pessoa_id) ON DELETE CASCADE
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS team_layout (
        equipe_id TEXT PRIMARY KEY REFERENCES teams(id) ON DELETE CASCADE,
        subdivisoes TEXT NOT NULL,
        tags TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS folder_tags (
        equipe_id TEXT NOT NULL REFERENCES teams(id) ON DELETE CASCADE,
        subdivisao TEXT NOT NULL,
        tags TEXT NOT NULL,
        PRIMARY KEY (equipe_id, subdivisao)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS personal_tags (
        pessoa_id TEXT PRIMARY KEY,
        tags TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS profile_groups (
        profile_id TEXT PRIMARY KEY REFERENCES profiles(id) ON DELETE CASCADE,
        equipe_id TEXT NOT NULL REFERENCES teams(id) ON DELETE CASCADE,
        subdivisao TEXT
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS group_contacts (
        id TEXT PRIMARY KEY, nome TEXT NOT NULL, email TEXT UNIQUE NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS team_contacts (
        equipe_id TEXT NOT NULL REFERENCES teams(id) ON DELETE CASCADE,
        contato_id TEXT NOT NULL REFERENCES group_contacts(id) ON DELETE CASCADE,
        criado_em TEXT NOT NULL,
        PRIMARY KEY (equipe_id, contato_id)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS tasks (
        id TEXT PRIMARY KEY,
        titulo TEXT NOT NULL,
        descricao TEXT,
        estado TEXT NOT NULL DEFAULT 'a_fazer',
        prioridade TEXT NOT NULL DEFAULT 'media',
        responsavel_id TEXT REFERENCES people(id) ON DELETE SET NULL,
        equipe_id TEXT REFERENCES teams(id) ON DELETE SET NULL,
        criado_por TEXT,
        prazo TEXT,
        concluido_em TEXT,
        sort_order INTEGER NOT NULL DEFAULT 0,
        criado_em TEXT NOT NULL,
        atualizado_em TEXT NOT NULL
    )
    """,
    "CREATE INDEX IF NOT EXISTS idx_tasks_estado ON tasks(estado)",
    "CREATE INDEX IF NOT EXISTS idx_tasks_responsavel ON tasks(responsavel_id)",
    "CREATE INDEX IF NOT EXISTS idx_tasks_equipe ON tasks(equipe_id)",
    "CREATE INDEX IF NOT EXISTS idx_tasks_prazo ON tasks(prazo)",
    """
    CREATE TABLE IF NOT EXISTS task_links (
        id TEXT PRIMARY KEY,
        task_id TEXT NOT NULL REFERENCES tasks(id) ON DELETE CASCADE,
        kind TEXT NOT NULL,
        ref_id TEXT NOT NULL,
        rotulo TEXT,
        criado_em TEXT NOT NULL,
        UNIQUE (task_id, kind, ref_id)
    )
    """,
    "CREATE INDEX IF NOT EXISTS idx_task_links_ref ON task_links(kind, ref_id)",
    """
    CREATE TABLE IF NOT EXISTS task_events (
        id TEXT PRIMARY KEY,
        task_id TEXT NOT NULL REFERENCES tasks(id) ON DELETE CASCADE,
        pessoa_id TEXT,
        alvo_id TEXT REFERENCES people(id) ON DELETE CASCADE,
        tipo TEXT NOT NULL,
        texto TEXT,
        dado TEXT,
        criado_em TEXT NOT NULL
    )
    """,
    "CREATE INDEX IF NOT EXISTS idx_task_events_task ON task_events(task_id, criado_em)",
    "CREATE INDEX IF NOT EXISTS idx_task_events_alvo ON task_events(alvo_id, criado_em)",
    """
    CREATE TABLE IF NOT EXISTS goals (
        id TEXT PRIMARY KEY,
        titulo TEXT NOT NULL,
        metrica TEXT NOT NULL DEFAULT 'manual',
        alvo REAL NOT NULL DEFAULT 0,
        valor_atual REAL NOT NULL DEFAULT 0,
        periodo TEXT NOT NULL DEFAULT 'mes',
        inicio TEXT,
        fim TEXT,
        responsavel_id TEXT REFERENCES people(id) ON DELETE SET NULL,
        equipe_id TEXT REFERENCES teams(id) ON DELETE SET NULL,
        criado_em TEXT NOT NULL,
        atualizado_em TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS goal_snapshots (
        id TEXT PRIMARY KEY,
        goal_id TEXT NOT NULL REFERENCES goals(id) ON DELETE CASCADE,
        valor REAL NOT NULL,
        observacao TEXT,
        pessoa_id TEXT,
        criado_em TEXT NOT NULL
    )
    """,
    "CREATE INDEX IF NOT EXISTS idx_goal_snapshots_goal ON goal_snapshots(goal_id, criado_em)",
    """
    CREATE TABLE IF NOT EXISTS profile_access (
        profile_id TEXT NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
        pessoa_id TEXT NOT NULL REFERENCES people(id) ON DELETE CASCADE,
        nivel TEXT NOT NULL DEFAULT 'ver',
        criado_em TEXT NOT NULL,
        PRIMARY KEY (profile_id, pessoa_id)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS notification_cursors (
        pessoa_id TEXT PRIMARY KEY REFERENCES people(id) ON DELETE CASCADE,
        lida_ate TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS automation_runs (
        nome TEXT NOT NULL,
        alvo_id TEXT NOT NULL,
        dia TEXT NOT NULL,
        PRIMARY KEY (nome, alvo_id, dia)
    )
    """,
)


def criar_tabelas_crm(conn: sqlite3.Connection) -> None:
    conn.execute("""CREATE TABLE IF NOT EXISTS personal_profiles (
        profile_id TEXT PRIMARY KEY REFERENCES profiles(id) ON DELETE CASCADE, pessoa_id TEXT NOT NULL
    )""")
    conn.execute("""CREATE TABLE IF NOT EXISTS personal_group_access (
        profile_id TEXT NOT NULL REFERENCES personal_profiles(profile_id) ON DELETE CASCADE,
        equipe_id TEXT NOT NULL REFERENCES teams(id) ON DELETE CASCADE,
        nivel TEXT NOT NULL CHECK(nivel IN ('ver','usar')), PRIMARY KEY(profile_id,equipe_id)
    )""")
    conn.execute("""CREATE TABLE IF NOT EXISTS grupos_padrao_ocultos (
        nome TEXT PRIMARY KEY
    )""")
    for sql in _TABELAS:
        conn.execute(sql)
    if "mostrar_equipe" not in {r[1] for r in conn.execute("PRAGMA table_info(tasks)")}:
        conn.execute("ALTER TABLE tasks ADD COLUMN mostrar_equipe INTEGER NOT NULL DEFAULT 0")
    if "raiz" not in {r[1] for r in conn.execute("PRAGMA table_info(team_members)")}:
        conn.execute("ALTER TABLE team_members ADD COLUMN raiz INTEGER NOT NULL DEFAULT 1")
        conn.execute("""UPDATE team_members SET raiz=0 WHERE EXISTS (
            SELECT 1 FROM team_member_subdivisions s WHERE s.equipe_id=team_members.equipe_id
            AND s.pessoa_id=team_members.pessoa_id)""")
    for tabela in ("team_members", "team_member_subdivisions"):
        if "permissao_perfis" not in {r[1] for r in conn.execute(f"PRAGMA table_info({tabela})")}:
            conn.execute(f"""ALTER TABLE {tabela} ADD COLUMN permissao_perfis TEXT
                CHECK (permissao_perfis IN ('ver', 'usar', 'gerenciar'))""")
    colunas = {linha[1] for linha in conn.execute("PRAGMA table_info(convidados_cadastrados)")}
    if "codigo" not in colunas:
        conn.execute("ALTER TABLE convidados_cadastrados ADD COLUMN codigo TEXT")
    if "criador" not in colunas:
        conn.execute("ALTER TABLE convidados_cadastrados ADD COLUMN criador TEXT REFERENCES people(id) ON DELETE SET NULL")


def garantir_dono_do_perfil(conn: sqlite3.Connection) -> None:
    colunas = {linha[1] for linha in conn.execute("PRAGMA table_info(profiles)").fetchall()}
    if colunas and "owner_person_id" not in colunas:
        conn.execute("ALTER TABLE profiles ADD COLUMN owner_person_id TEXT")
