import sqlite3
import os
from app.config import DB_PATH, DATA_DIR

def get_connection():
    """Returns a connection to the SQLite database."""
    os.makedirs(DATA_DIR, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row  # lets us access columns by name
    return conn


def create_schema():
    """Creates all tables if they don't already exist."""
    conn = get_connection()
    cursor = conn.cursor()

    # Orders table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS orders (
            order_id     TEXT PRIMARY KEY,
            email        TEXT NOT NULL,
            order_date   DATE NOT NULL,
            total_amount DECIMAL NOT NULL,
            status       TEXT NOT NULL
        )
    """)

    # Order items table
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

    # Returns table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS returns (
            rma_number TEXT PRIMARY KEY,
            order_id   TEXT NOT NULL,
            sku        TEXT NOT NULL,
            status     TEXT NOT NULL DEFAULT 'Pending',
            FOREIGN KEY (order_id) REFERENCES orders(order_id)
        )
    """)

    conn.commit()
    conn.close()
    print("✅ Schema created successfully.")


if __name__ == "__main__":
    create_schema()