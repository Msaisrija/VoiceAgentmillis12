
# prefetch_webhook.py
from fastapi import APIRouter, Query
from typing import Optional
from outboundcall import fetch_user_prefetch_data  # ← MUST BE "outboundcall"

router = APIRouter()

@router.get("/prefetch-webhook")  # ← This becomes /api/prefetch-webhook
async def prefetch_webhook(
    session_id: str = Query(...),
    agent_id: str = Query(...),
    to: Optional[str] = Query(None),
    from_phone: Optional[str] = Query(None)
):
    if not to:
        return {"extra_prompt": "", "metadata": {}}

    data = fetch_user_prefetch_data(to)
    if not data:
        return {"extra_prompt": "", "metadata": {}}

    name = data["user_name"]
    product = data.get("last_order_product", "")
    date = data.get("last_order_date", "")
    payment = data.get("last_payment_amount", "")
    status = data.get("last_payment_status", "")
# qqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqq
    prompt = f"Hello {name}! I have your account here."
    if product:
        prompt += f" I see your last order was {product} on {date}."
    if payment:
        prompt += f" Last payment: {payment} ({status})."
    prompt += " How can I assist you today?"

    return {
        "extra_prompt": prompt,
        "metadata": {
            "user_name": name,
            "user_id": data["user_id"]
        }
    }