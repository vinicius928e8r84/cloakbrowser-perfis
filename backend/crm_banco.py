from __future__ import annotations

import sqlite3

_TABELAS = (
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
    for sql in _TABELAS:
        conn.execute(sql)


def garantir_dono_do_perfil(conn: sqlite3.Connection) -> None:
    colunas = {linha[1] for linha in conn.execute("PRAGMA table_info(profiles)").fetchall()}
    if colunas and "owner_person_id" not in colunas:
        conn.execute("ALTER TABLE profiles ADD COLUMN owner_person_id TEXT")
