from datetime import date
from app.pg_database import get_pg_connection, release_pg_connection


def check_return_eligibility(order_id: str, sku: str) -> dict:
    if not order_id or not order_id.strip():
        return {"is_eligible": False, "days_remaining": 0,
                "reason": "No order ID provided."}
    if not sku or not sku.strip():
        return {"is_eligible": False, "days_remaining": 0,
                "reason": "No SKU provided."}

    order_id = order_id.strip().upper()
    sku      = sku.strip().upper()

    RETURN_WINDOW_DAYS = 30

    conn = None
    try:
        conn   = get_pg_connection()
        cursor = conn.cursor()

        # 1. Check order exists
        cursor.execute(
            "SELECT order_date FROM orders WHERE order_id = %s",
            (order_id,)
        )
        order = cursor.fetchone()

        if order is None:
            return {
                "is_eligible":    False,
                "days_remaining": 0,
                "reason":         "Order not found.",
            }

        # 2. Check SKU exists in order
        cursor.execute(
            """
            SELECT line_item_id FROM order_items
            WHERE  order_id = %s AND sku = %s
            """,
            (order_id, sku)
        )
        item = cursor.fetchone()

        if item is None:
            return {
                "is_eligible":    False,
                "days_remaining": 0,
                "reason":         f"SKU {sku} was not found in order {order_id}.",
            }

        # 3. Check no duplicate return exists
        cursor.execute(
            """
            SELECT rma_number FROM returns
            WHERE  order_id = %s AND sku = %s
            """,
            (order_id, sku)
        )
        existing_return = cursor.fetchone()

        if existing_return is not None:
            return {
                "is_eligible":    False,
                "days_remaining": 0,
                "reason":         f"A return request already exists for SKU {sku} "
                                  f"on order {order_id} "
                                  f"(RMA: {existing_return['rma_number']}).",
            }

        # 4. Calculate days remaining
        order_date     = order["order_date"]
        today          = date.today()
        days_since     = (today - order_date).days
        days_remaining = RETURN_WINDOW_DAYS - days_since

        if days_remaining > 0:
            return {
                "is_eligible":    True,
                "days_remaining": days_remaining,
                "reason":         f"Item is within the 30-day return window. "
                                  f"You have {days_remaining} day(s) remaining.",
            }
        else:
            return {
                "is_eligible":    False,
                "days_remaining": 0,
                "reason":         f"The 30-day return window has expired. "
                                  f"This order was placed {days_since} days ago.",
            }

    except Exception as e:
        return {
            "is_eligible":    False,
            "days_remaining": 0,
            "reason":         f"System error: {str(e)}",
        }

    finally:
        if conn:
            release_pg_connection(conn)