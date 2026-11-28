from sqlalchemy import create_engine, text
from app.config import DATABASE_URL, EMBEDDING_DIM

engine = create_engine(DATABASE_URL, pool_pre_ping=True)


def init_db():
    # create pgvector extension and table for runbook chunks + service status
    with engine.begin() as conn:
        conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector;"))
        conn.execute(text(f"""
            CREATE TABLE IF NOT EXISTS runbook_chunks (
                id SERIAL PRIMARY KEY,
                source_file TEXT NOT NULL,
                section_title TEXT NOT NULL,
                content TEXT NOT NULL,
                embedding vector({EMBEDDING_DIM}),
                fts tsvector GENERATED ALWAYS AS (to_tsvector('english', section_title || ' ' || content)) STORED
            );
        """))
        conn.execute(text("""
            CREATE INDEX IF NOT EXISTS idx_runbook_fts
            ON runbook_chunks USING GIN (fts);
        """))
        conn.execute(text("""
            CREATE TABLE IF NOT EXISTS service_status (
                service_name TEXT PRIMARY KEY,
                status TEXT NOT NULL,
                last_error TEXT,
                updated_at TIMESTAMP DEFAULT NOW()
            );
        """))
        # seed dummy live service states so our agent tool can check them
        conn.execute(text("""
            INSERT INTO service_status (service_name, status, last_error)
            VALUES
                ('auth-service', 'degraded', 'CrashLoopBackOff - exit code 137 (OOMKilled)'),
                ('payment-worker', 'healthy', 'none'),
                ('orders-api', 'degraded', 'FATAL: too many connections on rds-prod-1')
            ON CONFLICT (service_name) DO NOTHING;
        """))
