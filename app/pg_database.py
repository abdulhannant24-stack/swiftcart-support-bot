import psycopg2
import psycopg2.extras
import psycopg2.pool
from app.config import DATABASE_URL

# ------------------------------------------------------------------ #
#  CONNECTION POOL
#  Initialised once at import time and reused across all requests.
#  minconn=1, maxconn=5 — safe for Supabase free tier (max 15 total).
# ------------------------------------------------------------------ #
_pool = psycopg2.pool.ThreadedConnectionPool(
    minconn=1,
    maxconn=5,
    dsn=DATABASE_URL,
    cursor_factory=psycopg2.extras.RealDictCursor,
)


def get_pg_connection():
    """
    Returns a connection from the pool.
    Caller MUST call release_pg_connection(conn) when done.
    """
    return _pool.getconn()


def release_pg_connection(conn):
    """
    Returns a connection back to the pool.
    Always call this in a finally block.
    """
    _pool.putconn(conn)


def create_pg_schema():
    """
    Creates all 4 tables in Supabase if they don't already exist.
    Safe to run multiple times — uses IF NOT EXISTS.
    """
    conn   = get_pg_connection()
    cursor = conn.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS orders (
            order_id     TEXT PRIMARY KEY,
            email        TEXT NOT NULL,
            order_date   DATE NOT NULL,
            total_amount DECIMAL NOT NULL,
            status       TEXT NOT NULL
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS order_items (
            line_item_id  TEXT PRIMARY KEY,
            order_id      TEXT NOT NULL,
            sku           TEXT NOT NULL,
            product_name  TEXT NOT NULL,
            price         DECIMAL NOT NULL,
            FOREIGN KEY (order_id) REFERENCES orders(order_id)
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS returns (
            rma_number TEXT PRIMARY KEY,
            order_id   TEXT NOT NULL,
            sku        TEXT NOT NULL,
            status     TEXT NOT NULL DEFAULT 'Pending',
            FOREIGN KEY (order_id) REFERENCES orders(order_id)
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS sessions (
            thread_id  TEXT PRIMARY KEY,
            state_json TEXT NOT NULL,
            updated_at TEXT NOT NULL
        )
    """)

    conn.commit()
    release_pg_connection(conn)
    print("✅ PostgreSQL schema created successfully.")


if __name__ == "__main__":
    create_pg_schema()