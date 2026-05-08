import sqlite3
from datetime import date, timedelta
from app.database import get_connection, create_schema

def seed_data():
    """Inserts mock data into the database. Safe to run multiple times."""
    conn = get_connection()
    cursor = conn.cursor()

    # ------------------------------------------------------------------ #
    #  ORDERS
    #  We use today's date as reference so return-window logic always works
    # ------------------------------------------------------------------ #
    today = date.today()
    recent       = (today - timedelta(days=10)).isoformat()  # within 30-day window
    borderline   = (today - timedelta(days=28)).isoformat()  # barely inside window
    expired      = (today - timedelta(days=45)).isoformat()  # outside window
    old          = (today - timedelta(days=90)).isoformat()  # well outside window

    orders = [
        # (order_id, email, order_date, total_amount, status)
        ("ORD-101", "alice@example.com",   recent,     199.99, "Delivered"),
        ("ORD-102", "bob@example.com",     borderline, 349.50, "Delivered"),
        ("ORD-103", "carol@example.com",   expired,    89.00,  "Delivered"),
        ("ORD-104", "alice@example.com",   recent,     499.00, "Shipped"),
        ("ORD-105", "dave@example.com",    old,        129.99, "Delivered"),
        ("ORD-106", "eve@example.com",     recent,     259.00, "Pending"),
        ("ORD-107", "bob@example.com",     recent,     74.99,  "Delivered"),
        ("ORD-108", "carol@example.com",   recent,     319.00, "Delivered"),
    ]

    cursor.executemany("""
        INSERT OR IGNORE INTO orders
            (order_id, email, order_date, total_amount, status)
        VALUES (?, ?, ?, ?, ?)
    """, orders)

    # ------------------------------------------------------------------ #
    #  ORDER ITEMS
    # ------------------------------------------------------------------ #
    order_items = [
        # (line_item_id, order_id, sku, product_name, price)

        # ORD-101 — alice, recent, Delivered → eligible for return
        ("LI-001", "ORD-101", "SKU-BT500", "NoiseShield Pro Headphones",  199.99),

        # ORD-102 — bob, borderline → barely eligible
        ("LI-002", "ORD-102", "SKU-KB200", "MechType Wireless Keyboard",  129.50),
        ("LI-003", "ORD-102", "SKU-MS100", "SwiftScroll Ergonomic Mouse",  89.00),

        # ORD-103 — carol, expired → NOT eligible for return
        ("LI-004", "ORD-103", "SKU-CB300", "ChargePad Ultra",              89.00),

        # ORD-104 — alice, recent, Shipped → can check status
        ("LI-005", "ORD-104", "SKU-TV650", "CrystalView 4K Monitor",     499.00),

        # ORD-105 — dave, old → NOT eligible
        ("LI-006", "ORD-105", "SKU-SP400", "SoundPod Portable Speaker",  129.99),

        # ORD-106 — eve, recent, Pending → can check status
        ("LI-007", "ORD-106", "SKU-WC150", "SwiftCam Webcam HD",         129.00),
        ("LI-008", "ORD-106", "SKU-USB350", "USB-C Hub Pro",              130.00),

        # ORD-107 — bob, recent, Delivered → eligible, cheap item
        ("LI-009", "ORD-107", "SKU-CB300", "ChargePad Ultra",             74.99),

        # ORD-108 — carol, recent, Delivered → eligible, multiple items
        ("LI-010", "ORD-108", "SKU-BT500", "NoiseShield Pro Headphones", 199.99),
        ("LI-011", "ORD-108", "SKU-KB200", "MechType Wireless Keyboard",  119.01),
    ]

    cursor.executemany("""
        INSERT OR IGNORE INTO order_items
            (line_item_id, order_id, sku, product_name, price)
        VALUES (?, ?, ?, ?, ?)
    """, order_items)

    conn.commit()
    conn.close()
    print("✅ Mock data seeded successfully.")


def verify_seed():
    """Prints a quick summary so we can visually confirm the data."""
    conn = get_connection()
    cursor = conn.cursor()

    print("\n--- ORDERS ---")
    for row in cursor.execute("SELECT order_id, email, order_date, status FROM orders"):
        print(f"  {row['order_id']} | {row['email']} | {row['order_date']} | {row['status']}")

    print("\n--- ORDER ITEMS ---")
    for row in cursor.execute("SELECT line_item_id, order_id, sku, product_name FROM order_items"):
        print(f"  {row['line_item_id']} | {row['order_id']} | {row['sku']} | {row['product_name']}")

    print("\n--- RETURNS (empty for now) ---")
    for row in cursor.execute("SELECT * FROM returns"):
        print(f"  {row}")

    conn.close()


if __name__ == "__main__":
    create_schema()   # safe to call again — uses IF NOT EXISTS
    seed_data()
    verify_seed()