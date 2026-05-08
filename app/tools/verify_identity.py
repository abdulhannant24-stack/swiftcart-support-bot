from app.pg_database import get_pg_connection, release_pg_connection


def verify_customer_identity(order_id: str, email: str) -> dict:
    if not order_id or not order_id.strip():
        return {"verified": False, "reason": "No order ID provided."}
    if not email or not email.strip():
        return {"verified": False, "reason": "No email address provided."}

    order_id = order_id.strip().upper()
    email    = email.strip().lower()

    conn = None
    try:
        conn   = get_pg_connection()
        cursor = conn.cursor()

        cursor.execute(
            "SELECT email FROM orders WHERE order_id = %s",
            (order_id,)
        )
        row = cursor.fetchone()

        if row is None:
            return {"verified": False, "reason": "Order not found."}

        if row["email"].lower() == email:
            return {"verified": True}

        return {
            "verified": False,
            "reason":   "The details provided do not match our records.",
        }

    except Exception as e:
        return {"verified": False, "reason": f"System error: {str(e)}"}

    finally:
        if conn:
            release_pg_connection(conn)