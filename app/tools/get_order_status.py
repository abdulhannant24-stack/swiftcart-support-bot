from app.pg_database import get_pg_connection, release_pg_connection


def get_order_status(order_id: str, email: str) -> dict:
    if not order_id or not order_id.strip():
        return {"error": "No order ID provided."}
    if not email or not email.strip():
        return {"error": "No email address provided."}

    order_id = order_id.strip().upper()
    email    = email.strip().lower()

    conn = None
    try:
        conn   = get_pg_connection()
        cursor = conn.cursor()

        cursor.execute(
            """
            SELECT order_id, email, order_date, total_amount, status
            FROM   orders
            WHERE  order_id = %s
            """,
            (order_id,)
        )
        order = cursor.fetchone()

        if order is None:
            return {"error": "Order not found."}

        if order["email"].lower() != email:
            return {"error": "The details provided do not match our records."}

        cursor.execute(
            """
            SELECT product_name, sku, price
            FROM   order_items
            WHERE  order_id = %s
            """,
            (order_id,)
        )
        items_rows = cursor.fetchall()

        items = [
            {
                "product_name": row["product_name"],
                "sku":          row["sku"],
                "price":        float(row["price"]),
            }
            for row in items_rows
        ]

        return {
            "status":       order["status"],
            "order_date":   str(order["order_date"]),
            "total_amount": float(order["total_amount"]),
            "items":        items,
        }

    except Exception as e:
        return {"error": f"System error: {str(e)}"}

    finally:
        if conn:
            release_pg_connection(conn)