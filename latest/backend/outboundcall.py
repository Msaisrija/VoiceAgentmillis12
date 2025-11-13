

"""Outbound call functionality with prefetch support (webhook-based)"""

import httpx
import json
import pymysql
from pymysql import cursors
from fastapi import HTTPException
from typing import Dict, Any
from config import (
    MILLIS_API_URL, MILLIS_PRIVATE_KEY, AGENT_ID,
    FROM_PHONE, FROM_PHONE_US, FROM_PHONE_IN,
    DB_HOST, DB_PORT, DB_NAME, DB_USER, DB_PASSWORD
)
from models import OutboundCallRequest, CallStatusRequest


def get_db_connection():
    return pymysql.connect(
        host=DB_HOST,
        port=int(DB_PORT),
        user=DB_USER,
        password=DB_PASSWORD,
        database=DB_NAME,
        charset='utf8mb4',
        cursorclass=cursors.DictCursor
    )


def fetch_user_prefetch_data(phone: str) -> Dict[str, Any]:
    print("\n" + "="*80)
    print("PREFETCH: LOADING USER DATA (FOR WEBHOOK)")
    print("="*80)
    print(f"Phone: {phone}")
    
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        query = """
            SELECT * FROM users 
            WHERE phone = %s OR phone = %s OR phone = %s
            LIMIT 1
        """
        phone_variants = [phone, phone.replace('+', ''), phone[-10:] if len(phone) > 10 else phone]
        cursor.execute(query, phone_variants)
        user = cursor.fetchone()
        
        if not user:
            print("[PREFETCH] User not found")
            print("="*80 + "\n")
            cursor.close()
            conn.close()
            return {}
        
        user_id = user.get('user_id') or user.get('id')
        prefetch_data = {
            "user_name": user.get('name') or user.get('full_name') or "Customer",
            "user_email": user.get('email') or "",
            "user_phone": phone,
            "user_id": user_id
        }
        
        try:
            cursor.execute("SELECT * FROM orders WHERE user_id = %s ORDER BY order_date DESC LIMIT 1", (user_id,))
            last_order = cursor.fetchone()
            if last_order:
                prefetch_data.update({
                    "last_order_product": last_order.get('product_name'),
                    "last_order_date": str(last_order.get('order_date'))
                })
        except: pass
        
        try:
            cursor.execute("SELECT * FROM payments WHERE user_id = %s ORDER BY payment_date DESC LIMIT 1", (user_id,))
            last_payment = cursor.fetchone()
            if last_payment:
                prefetch_data.update({
                    "last_payment_amount": str(last_payment.get('amount')),
                    "last_payment_status": last_payment.get('status')
                })
        except: pass
        
        print(f"[PREFETCH] Prefetch data prepared: {json.dumps(prefetch_data, indent=2)}")
        print("="*80 + "\n")
        cursor.close()
        conn.close()
        return prefetch_data
        
    except Exception as e:
        print(f"[PREFETCH] Error: {str(e)}")
        return {}


async def start_outbound_call(request: OutboundCallRequest):
    try:
        agent_id = request.agent_id or AGENT_ID
        from_country = (request.from_country or "us").lower()
        from_phone = FROM_PHONE_IN if from_country == "in" else FROM_PHONE_US or FROM_PHONE
        
        print(f"\n{'='*60}")
        print(f"OUTBOUND CALL REQUEST:")
        print(f"   From: {from_phone}")
        print(f"   To: {request.to_phone}")
        print(f"   Agent ID: {agent_id}")
        print(f"{'='*60}\n")
        
        if not from_phone:
            return {"success": False, "error": "FROM_PHONE not configured"}
        
        # Load data for webhook (NOT sent)
        fetch_user_prefetch_data(request.to_phone)
        print("[PREFETCH] Data ready for webhook (not in payload)")
# qqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqq
        # CLEAN PAYLOAD — NO prefetch
        payload = {
            "from_phone": from_phone,
            "to_phone": request.to_phone,
            "agent_id": agent_id
        }

        print(f"Sending to Millis:")
        print(f"   Payload: {json.dumps(payload, indent=2)}")
        print(f"   Prefetch: HANDLED BY WEBHOOK")

        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(
                f"{MILLIS_API_URL}/start_outbound_call",
                json=payload,
                headers={"Authorization": MILLIS_PRIVATE_KEY, "Content-Type": "application/json"}
            )
            
            print(f"Millis Response: {response.status_code}")
            print(f"   {response.text}\n")

            if response.status_code == 200:
                data = response.json()
                return {
                    "success": True,
                    "call_id": data.get("call_id"),
                    "session_id": data.get("session_id"),
                    "message": "Call initiated"
                }
            else:
                return {"success": False, "error": response.text}
                
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# terminate_call, get_call_history — unchanged
async def terminate_call(request: CallStatusRequest):
    async with httpx.AsyncClient() as client:
        resp = await client.post(
            f"{MILLIS_API_URL}/terminate_call_session",
            json={"call_id": request.call_id},
            headers={"Authorization": MILLIS_PRIVATE_KEY}
        )
        return {"success": resp.status_code == 200, "data": resp.json()}

async def get_call_history():
    async with httpx.AsyncClient() as client:
        resp = await client.get(f"{MILLIS_API_URL}/call_histories", headers={"Authorization": MILLIS_PRIVATE_KEY})
        return {"success": resp.status_code == 200, "data": resp.json()}