"""
Tools available to the Refund agent. `calculate_refund_eligibility` performs
the pre-check logic (already-refunded, non-eligible product, wrong order
status) so obviously-invalid requests are rejected automatically instead of
consuming a human reviewer's time on the approval gate.
"""

from langchain_core.tools import tool

from app.db.database import execute, fetch_one


@tool
def calculate_refund_eligibility(order_id: str, customer_id: str) -> dict:
    """
    Determine whether one of this customer's orders is eligible for refund and, if so, the amount.

    Returns a dict with keys: eligible (bool), amount (float | None),
    reason (str, only present when not eligible).
    """
    order = fetch_one(
        "SELECT * FROM orders WHERE order_id = ? AND customer_id = ?",
        (order_id, customer_id),
    )
    if order is None:
        return {"eligible": False, "amount": None, "reason": f"Order {order_id} not found"}

    if order["status"] == "refunded":
        return {"eligible": False, "amount": None, "reason": "Order was already refunded"}

    if not order["refund_eligible"]:
        return {"eligible": False, "amount": None, "reason": "This product is not eligible for refund"}

    if order["status"] not in ("delivered", "shipped"):
        return {
            "eligible": False,
            "amount": None,
            "reason": f"Order status '{order['status']}' is not refundable",
        }

    return {"eligible": True, "amount": order["amount"], "reason": None}


def process_refund(order_id: str, customer_id: str) -> bool:
    """
    Mark the order as refunded. The WHERE clause re-checks ownership and status
    at write time, so an order can't be refunded twice, even if two tickets for
    it were waiting for approval. Deliberately not a @tool.
    """
    changed = execute(
        "UPDATE orders SET status = 'refunded' "
        "WHERE order_id = ? AND customer_id = ? AND refund_eligible = 1 "
        "AND status IN ('delivered', 'shipped')",
        (order_id, customer_id),
    )
    return changed == 1


ORDER_TOOLS = [calculate_refund_eligibility]
