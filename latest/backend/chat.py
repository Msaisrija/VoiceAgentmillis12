"""Chat functionality with Millis API"""

import httpx
import json
from fastapi.responses import JSONResponse
from typing import Dict, Any
from config import MILLIS_PRIVATE_KEY, AGENT_ID


async def chat_with_agent(request: Dict[str, Any]):
    """Chat with Millis agent"""
    try:
        agent_id = request.get("agent_id") or AGENT_ID
        user_message = request.get("message")
        messages_history = request.get("messages", [])
        
        if not user_message:
            return JSONResponse(
                status_code=400,
                content={"success": False, "error": "Message is required"}
            )
        
        # Build messages array with full conversation history
        messages = []
        
        # Add existing conversation history if provided
        if messages_history:
            for msg in messages_history:
                if isinstance(msg, dict) and "role" in msg and "content" in msg:
                    messages.append({
                        "role": msg["role"],
                        "content": msg["content"]
                    })
        
        # Add current user message (avoid duplicates)
        last_message = messages[-1] if messages else None
        if not (last_message and last_message.get("role") == "user" and last_message.get("content") == user_message):
            messages.append({
                "role": "user",
                "content": user_message
            })
        # qqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqq
        # Get end_of_session flag (default False to maintain session)
        end_of_session = request.get("end_of_session", False)
        
        url = "https://api-west.millis.ai/chat/completions"
        headers = {
            "Authorization": MILLIS_PRIVATE_KEY,
            "Content-Type": "application/json"
        }
        payload = {
            "agent": {
                "agent_id": agent_id
            },
            "messages": messages,
            "end_of_session": end_of_session
        }
        
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(url, json=payload, headers=headers)
            
            if response.status_code != 200:
                return JSONResponse(
                    status_code=response.status_code,
                    content={
                        "success": False,
                        "error": f"Millis API error {response.status_code}",
                        "details": response.text
                    }
                )
            
            # Parse streaming response
            full_response = ""
            for line in response.text.split('\n'):
                if line.startswith('data: ') and line != 'data: [DONE]':
                    try:
                        data = json.loads(line[6:])
                        delta = data.get('choices', [{}])[0].get('delta', {})
                        content = delta.get('content')
                        if content:
                            full_response += content
                    except json.JSONDecodeError:
                        continue
            
            if full_response:
                return JSONResponse(content={"success": True, "message": full_response})
            else:
                return JSONResponse(
                    status_code=500,
                    content={
                        "success": False,
                        "error": "No valid response content from Millis API",
                        "details": response.text
                    }
                )
    except Exception as e:
        return JSONResponse(
            status_code=500,
            content={"success": False, "error": str(e)}
        )

