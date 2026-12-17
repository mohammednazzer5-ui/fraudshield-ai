import os
import sqlite3
from contextlib import contextmanager
from dotenv import load_dotenv

load_dotenv()
SCHEMA = [
"""CREATE TABLE IF NOT EXISTS companies (id TEXT PRIMARY KEY, name TEXT NOT NULL)""",
"""CREATE TABLE IF NOT EXISTS users (id TEXT PRIMARY KEY, company_id TEXT REFERENCES companies(id), email TEXT UNIQUE NOT NULL, password TEXT NOT NULL, role TEXT NOT NULL CHECK(role IN ('admin','analyst')))""",
"""CREATE TABLE IF NOT EXISTS sessions (token_hash TEXT PRIMARY KEY, user_id TEXT NOT NULL REFERENCES users(id), csrf TEXT NOT NULL, expires BIGINT NOT NULL)""",
"""CREATE TABLE IF NOT EXISTS api_keys (id TEXT PRIMARY KEY, company_id TEXT NOT NULL REFERENCES companies(id), name TEXT NOT NULL, token_hash TEXT UNIQUE NOT NULL, created TEXT NOT NULL, revoked INTEGER NOT NULL DEFAULT 0)""",
"""CREATE TABLE IF NOT EXISTS rules (id TEXT PRIMARY KEY, company_id TEXT NOT NULL REFERENCES companies(id), field TEXT NOT NULL, threshold DOUBLE PRECISION NOT NULL, weight INTEGER NOT NULL, enabled INTEGER NOT NULL, UNIQUE(company_id,field))""",
"""CREATE TABLE IF NOT EXISTS transactions (id TEXT PRIMARY KEY, company_id TEXT NOT NULL REFERENCES companies(id), external_id TEXT NOT NULL, created TEXT NOT NULL, amount_cents BIGINT NOT NULL, currency TEXT NOT NULL, channel TEXT NOT NULL, features TEXT NOT NULL, score INTEGER NOT NULL, ml_score DOUBLE PRECISION NOT NULL, reasons TEXT NOT NULL, decision TEXT NOT NULL, status TEXT NOT NULL, simulated INTEGER NOT NULL, UNIQUE(company_id, external_id))""",
"""CREATE TABLE IF NOT EXISTS audit (id TEXT PRIMARY KEY, company_id TEXT REFERENCES companies(id), actor TEXT NOT NULL, action TEXT NOT NULL, detail TEXT NOT NULL, created TEXT NOT NULL)""",
"CREATE INDEX IF NOT EXISTS tx_company_created ON transactions(company_id, created)",
"CREATE INDEX IF NOT EXISTS audit_company_created ON audit(company_id,created)",
]
class DB:
    def __init__(self, conn, postgres):
        self.conn, self.postgres = conn, postgres
    def execute(self, sql, args=()):
        return self.conn.execute(sql.replace('?', '%s') if self.postgres else sql, args)
    def one(self, sql, args=()):
        return self.execute(sql,args).fetchone()
    def all(self, sql, args=()):
        return self.execute(sql,args).fetchall()

@contextmanager
def db():
    url = os.getenv("DATABASE_URL", "sqlite:///fraudshield.db")
    pg = url.startswith(("postgresql://", "postgres://"))
    if pg:
        import psycopg
        from psycopg.rows import dict_row
        conn = psycopg.connect(url, row_factory=dict_row, connect_timeout=10)
    elif url.startswith("sqlite:///"):
        conn = sqlite3.connect(url[len("sqlite:///"):], timeout=15)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys=ON")
    else:
        raise RuntimeError("Unsupported DATABASE_URL")
    try:
        yield DB(conn, pg)
        conn.commit()
    except BaseException:
        conn.rollback()
        raise
    finally:
        conn.close()

def init_db():
    with db() as d:
        for sql in SCHEMA: d.execute(sql)
