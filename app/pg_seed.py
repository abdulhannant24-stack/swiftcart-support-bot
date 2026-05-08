from datetime import date, timedelta
from app.pg_database import get_pg_connection, create_pg_schema


def seed_pg_data():
    """Inserts mock data into Supabase PostgreSQL. Safe to run multiple times."""
    conn   = get_pg_connection()
    cursor = conn.cursor()

    today      = date.today()
    recent     = (today - timedelta(days=10)).isoformat()
    borderline = (today - timedelta(days=28)).isoformat()
    expired    = (today - timedelta(days=45)).isoformat()
    old        = (today - timedelta(days=90)).isoformat()

    # ------------------------------------------------------------------ #
    #  ORDERS
    # ------------------------------------------------------------------ #
    orders = [
        ("ORD-101", "alice@example.com", recent,     199.99, "Delivered"),
        ("ORD-102", "bob@example.com",   borderline, 349.50, "Delivered"),
        ("ORD-103", "carol@example.com", expired,     89.00, "Delivered"),
        ("ORD-104", "alice@example.com", recent,     499.00, "Shipped"),
        ("ORD-105", "dave@example.com",  old,        129.99, "Delivered"),
        ("ORD-106", "eve@example.com",   recent,     259.00, "Pending"),
        ("ORD-107", "bob@example.com",   recent,      74.99, "Delivered"),
        ("ORD-108", "carol@example.com", recent,     319.00, "Delivered"),
    ]

    for order in orders:
        cursor.execute("""
            INSERT INTO orders (order_id, email, order_date, total_amount, status)
            VALUES (%s, %s, %s, %s, %s)
            ON CONFLICT (order_id) DO NOTHING
        """, order)

    # ------------------------------------------------------------------ #
    #  ORDER ITEMS
    # ------------------------------------------------------------------ #
    order_items = [
        ("LI-001", "ORD-101", "SKU-BT500", "NoiseShield Pro Headphones",  199.99),
        ("LI-002", "ORD-102", "SKU-KB200", "MechType Wireless Keyboard",  129.50),
        ("LI-003", "ORD-102", "SKU-MS100", "SwiftScroll Ergonomic Mouse",  89.00),
        ("LI-004", "ORD-103", "SKU-CB300", "ChargePad Ultra",              89.00),
        ("LI-005", "ORD-104", "SKU-TV650", "CrystalView 4K Monitor",     499.00),
        ("LI-006", "ORD-105", "SKU-SP400", "SoundPod Portable Speaker",  129.99),
        ("LI-007", "ORD-106", "SKU-WC150", "SwiftCam Webcam HD",         129.00),
        ("LI-008", "ORD-106", "SKU-USB350","USB-C Hub Pro",               130.00),
        ("LI-009", "ORD-107", "SKU-CB300", "ChargePad Ultra",             74.99),
        ("LI-010", "ORD-108", "SKU-BT500", "NoiseShield Pro Headphones", 199.99),
        ("LI-011", "ORD-108", "SKU-KB200", "MechType Wireless Keyboard",  119.01),
    ]

    for item in order_items:
        cursor.execute("""
            INSERT INTO order_items
                (line_item_id, order_id, sku, product_name, price)
            VALUES (%s, %s, %s, %s, %s)
            ON CONFLICT (line_item_id) DO NOTHING
        """, item)

    conn.commit()
    conn.close()
    print("✅ Mock data seeded into Supabase successfully.")


def verify_pg_seed():
    """Prints a summary of what was seeded."""
    conn   = get_pg_connection()
    cursor = conn.cursor()

    cursor.execute("SELECT order_id, email, order_date, status FROM orders ORDER BY order_id")
    orders = cursor.fetchall()
    print("\n--- ORDERS ---")
    for row in orders:
        print(f"  {row['order_id']} | {row['email']} | {row['order_date']} | {row['status']}")

    cursor.execute("SELECT line_item_id, order_id, sku, product_name FROM order_items ORDER BY line_item_id")
    items = cursor.fetchall()
    print("\n--- ORDER ITEMS ---")
    for row in items:
        print(f"  {row['line_item_id']} | {row['order_id']} | {row['sku']} | {row['product_name']}")

    cursor.execute("SELECT COUNT(*) as cnt FROM returns")
    returns_count = cursor.fetchone()
    print(f"\n--- RETURNS --- ({returns_count['cnt']} rows)")

    conn.close()


if __name__ == "__main__":
    create_pg_schema()
    seed_pg_data()
    verify_pg_seed()