import uuid
from app.pg_database import get_pg_connection, release_pg_connection
from app.tools.check_return_eligibility import check_return_eligibility


def create_return_request(order_id: str, sku: str, reason: str) -> dict:
    if not order_id or not order_id.strip():
        return {"error": "No order ID provided."}
    if not sku or not sku.strip():
        return {"error": "No SKU provided."}
    if not reason or not reason.strip():
        return {"error": "No return reason provided."}

    order_id = order_id.strip().upper()
    sku      = sku.strip().upper()
    reason   = reason.strip()

    # Re-check eligibility internally — uses its own pooled connection
    eligibility = check_return_eligibility(order_id, sku)

    if not eligibility["is_eligible"]:
        return {"error": f"Cannot create return: {eligibility['reason']}"}

    rma_number = "RMA-" + uuid.uuid4().hex[:8].upper()

    conn = None
    try:
        conn   = get_pg_connection()
        cursor = conn.cursor()

        cursor.execute(
            """
            INSERT INTO returns (rma_number, order_id, sku, status)
            VALUES (%s, %s, %s, 'Pending')
            """,
            (rma_number, order_id, sku)
        )

        conn.commit()

        return {
            "rma_number":   rma_number,
            "label_status": "Generated",
        }

    except Exception as e:
        return {"error": f"System error: {str(e)}"}

    finally:
        if conn:
            release_pg_connection(conn)