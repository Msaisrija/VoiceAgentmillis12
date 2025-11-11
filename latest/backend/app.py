# # from fastapi import FastAPI, HTTPException
# # from fastapi.middleware.cors import CORSMiddleware
# # from pydantic import BaseModel
# # import httpx
# # import os
# # from dotenv import load_dotenv
# # from fastapi.responses import JSONResponse

# # load_dotenv()

# # app = FastAPI()

# # app.add_middleware(
# #     CORSMiddleware,
# #     allow_origins=["http://localhost:3000"],
# #     allow_credentials=True,
# #     allow_methods=["*"],
# #     allow_headers=["*"],
# # )

# # MILLIS_API_URL = "https://api-west.millis.ai:8080"
# # MILLIS_PRIVATE_KEY = os.getenv("MILLIS_PRIVATE_KEY")
# # MILLIS_PUBLIC_KEY = os.getenv("MILLIS_PUBLIC_KEY")
# # AGENT_ID = os.getenv("AGENT_ID")
# # FROM_PHONE = os.getenv("FROM_PHONE")

# # class OutboundCallRequest(BaseModel):
# #     to_phone: str
# #     agent_id: str = None

# # class CallStatusRequest(BaseModel):
# #     call_id: str

# # @app.get("/config")
# # async def get_config():
# #     return {
# #         "public_key": MILLIS_PUBLIC_KEY,
# #         "agent_id": AGENT_ID,
# #         "from_phone": FROM_PHONE
# #     }

# # @app.post("/api/outbound-call")
# # async def start_outbound_call(request: OutboundCallRequest):
# #     try:
# #         agent_id = request.agent_id or AGENT_ID
# #         url = f"{MILLIS_API_URL}/start_outbound_call"
# #         headers = {
# #             "Content-Type": "application/json",
# #             "Authorization": MILLIS_PRIVATE_KEY
# #         }
# #         payload = {
# #             "from_phone": FROM_PHONE,
# #             "to_phone": request.to_phone,
# #             "agent_id": agent_id
# #         }
# #         async with httpx.AsyncClient(timeout=30.0) as client:
# #             response = await client.post(url, json=payload, headers=headers)
# #             if response.status_code == 200:
# #                 data = response.json()
# #                 return {
# #                     "success": True,
# #                     "message": f"Call initiated to {request.to_phone}",
# #                     "call_id": data.get("call_id"),
# #                     "data": data
# #                 }
# #             else:
# #                 return {
# #                     "success": False,
# #                     "error": f"API returned status {response.status_code}",
# #                     "details": response.text
# #                 }
# #     except Exception as e:
# #         raise HTTPException(status_code=500, detail=str(e))

# # @app.post("/api/terminate-call")
# # async def terminate_call(request: CallStatusRequest):
# #     try:
# #         url = f"{MILLIS_API_URL}/terminate_call_session"
# #         headers = {
# #             "Content-Type": "application/json",
# #             "Authorization": MILLIS_PRIVATE_KEY
# #         }
# #         payload = {
# #             "call_id": request.call_id
# #         }
# #         async with httpx.AsyncClient(timeout=30.0) as client:
# #             response = await client.post(url, json=payload, headers=headers)
# #             if response.status_code == 200:
# #                 return {
# #                     "success": True,
# #                     "message": "Call terminated",
# #                     "data": response.json()
# #                 }
# #             else:
# #                 return {
# #                     "success": False,
# #                     "error": "Failed to terminate call",
# #                     "details": response.text
# #                 }
# #     except Exception as e:
# #         raise HTTPException(status_code=500, detail=str(e))

# # @app.get("/api/call-history")
# # async def get_call_history():
# #     try:
# #         url = f"{MILLIS_API_URL}/call_histories"
# #         headers = {
# #             "Authorization": MILLIS_PRIVATE_KEY
# #         }
# #         async with httpx.AsyncClient(timeout=30.0) as client:
# #             response = await client.get(url, headers=headers)
# #             if response.status_code == 200:
# #                 return {
# #                     "success": True,
# #                     "data": response.json()
# #                 }
# #             else:
# #                 return {
# #                     "success": False,
# #                     "error": "Failed to fetch call history"
# #                 }
# #     except Exception as e:
# #         raise HTTPException(status_code=500, detail=str(e))

# # # from fastapi.responses import JSONResponse  # Add this import at the top
# # # from fastapi.responses import JSONResponse  # Ensure this is at the top of the file

# # @app.post("/api/chat")
# # async def chat_with_agent(request: dict):
# #     try:
# #         agent_id = request.get("agent_id") or AGENT_ID
# #         user_message = request.get("message")
# #         if not user_message:
# #             return JSONResponse(status_code=400, content={"success": False, "error": "Message is required"})
# #         url = "https://api-west.millis.ai/chat/completions"
# #         headers = {
# #             "Authorization": MILLIS_PRIVATE_KEY,
# #             "Content-Type": "application/json"
# #         }
# #         payload = {
# #             "model": "gpt-4",
# #             "messages": [{"role": "user", "content": user_message}],
# #             "agent": {"agent_id": agent_id, "timeout": 30},
# #             "stream": False
# #         }
# #         async with httpx.AsyncClient(timeout=30.0) as client:
# #             response = await client.post(url, json=payload, headers=headers)
# #             if response.status_code == 200:
# #                 data = response.json()
# #                 message = data.get("choices", [{}])[0].get("message", {}).get("content", "No response")
# #                 return JSONResponse(content={"success": True, "message": message})
# #             else:
# #                 return JSONResponse(
# #                     status_code=response.status_code,
# #                     content={"success": False, "error": f"API returned status {response.status_code}", "details": response.text}
# #                 )
# #     except Exception as e:
# #         return JSONResponse(status_code=500, content={"success": False, "error": str(e)})
# # if __name__ == "__main__":
# #     import uvicorn
# #     print("\n" + "="*50)
# #     print("🚀 Starting Millis Call System API")
# #     print("="*50)
# #     print(f"Agent ID: {AGENT_ID}")
# #     print(f"From Phone: {FROM_PHONE}")
# #     print(f"Public Key: {MILLIS_PUBLIC_KEY[:20]}..." if MILLIS_PUBLIC_KEY else "Public Key: NOT SET")
# #     print("="*50 + "\n")
# #     uvicorn.run(app, host="0.0.0.0", port=8000)
















# from fastapi import FastAPI, HTTPException
# from fastapi.middleware.cors import CORSMiddleware
# from fastapi.responses import JSONResponse
# from pydantic import BaseModel
# import httpx
# import os
# from dotenv import load_dotenv
# import json

# load_dotenv()

# app = FastAPI()

# app.add_middleware(
#     CORSMiddleware,
#     allow_origins=["http://localhost:3000"],
#     allow_credentials=True,
#     allow_methods=["*"],
#     allow_headers=["*"],
# )

# MILLIS_API_URL = "https://api-west.millis.ai:8080"
# MILLIS_PRIVATE_KEY = os.getenv("MILLIS_PRIVATE_KEY")
# MILLIS_PUBLIC_KEY = os.getenv("MILLIS_PUBLIC_KEY")
# AGENT_ID = os.getenv("AGENT_ID")
# FROM_PHONE = os.getenv("FROM_PHONE")

# class OutboundCallRequest(BaseModel):
#     to_phone: str
#     agent_id: str = None

# class CallStatusRequest(BaseModel):
#     call_id: str

# @app.get("/config")
# async def get_config():
#     return {
#         "public_key": MILLIS_PUBLIC_KEY,
#         "agent_id": AGENT_ID,
#         "from_phone": FROM_PHONE
#     }

# @app.post("/api/outbound-call")
# async def start_outbound_call(request: OutboundCallRequest):
#     try:
#         agent_id = request.agent_id or AGENT_ID
#         url = f"{MILLIS_API_URL}/start_outbound_call"
#         headers = {
#             "Content-Type": "application/json",
#             "Authorization": MILLIS_PRIVATE_KEY
#         }
#         payload = {
#             "from_phone": FROM_PHONE,
#             "to_phone": request.to_phone,
#             "agent_id": agent_id
#         }
#         async with httpx.AsyncClient(timeout=30.0) as client:
#             response = await client.post(url, json=payload, headers=headers)
#             if response.status_code == 200:
#                 data = response.json()
#                 return {
#                     "success": True,
#                     "message": f"Call initiated to {request.to_phone}",
#                     "call_id": data.get("call_id"),
#                     "data": data
#                 }
#             else:
#                 return {
#                     "success": False,
#                     "error": f"API returned status {response.status_code}",
#                     "details": response.text
#                 }
#     except Exception as e:
#         raise HTTPException(status_code=500, detail=str(e))

# @app.post("/api/terminate-call")
# async def terminate_call(request: CallStatusRequest):
#     try:
#         url = f"{MILLIS_API_URL}/terminate_call_session"
#         headers = {
#             "Content-Type": "application/json",
#             "Authorization": MILLIS_PRIVATE_KEY
#         }
#         payload = {
#             "call_id": request.call_id
#         }
#         async with httpx.AsyncClient(timeout=30.0) as client:
#             response = await client.post(url, json=payload, headers=headers)
#             if response.status_code == 200:
#                 return {
#                     "success": True,
#                     "message": "Call terminated",
#                     "data": response.json()
#                 }
#             else:
#                 return {
#                     "success": False,
#                     "error": "Failed to terminate call",
#                     "details": response.text
#                 }
#     except Exception as e:
#         raise HTTPException(status_code=500, detail=str(e))

# @app.get("/api/call-history")
# async def get_call_history():
#     try:
#         url = f"{MILLIS_API_URL}/call_histories"
#         headers = {
#             "Authorization": MILLIS_PRIVATE_KEY
#         }
#         async with httpx.AsyncClient(timeout=30.0) as client:
#             response = await client.get(url, headers=headers)
#             if response.status_code == 200:
#                 return {
#                     "success": True,
#                     "data": response.json()
#                 }
#             else:
#                 return {
#                     "success": False,
#                     "error": "Failed to fetch call history"
#                 }
#     except Exception as e:
#         raise HTTPException(status_code=500, detail=str(e))

# @app.post("/api/chat")
# async def chat_with_agent(request: dict):
#     try:
#         agent_id = request.get("agent_id") or AGENT_ID
#         user_message = request.get("message")
#         if not user_message:
#             return JSONResponse(status_code=400, content={"success": False, "error": "Message is required"})
#         url = "https://api-west.millis.ai/chat/completions"
#         headers = {
#             "Authorization": MILLIS_PRIVATE_KEY,
#             "Content-Type": "application/json"
#         }
#         payload = {
#             "model": "gpt-4",
#             "messages": [{"role": "user", "content": user_message}],
#             "agent": {"agent_id": agent_id, "timeout": 30},
#             "stream": False
#         }
#         async with httpx.AsyncClient(timeout=30.0) as client:
#             response = await client.post(url, json=payload, headers=headers)
#             add_log = lambda msg: print(f"DEBUG: {msg}")  # For debugging
#             add_log(f"Millis response status: {response.status_code}")
#             add_log(f"Millis response text preview: {response.text[:200]}...")
#             if response.status_code != 200:
#                 return JSONResponse(
#                     status_code=response.status_code,
#                     content={"success": False, "error": f"Millis API error {response.status_code}", "details": response.text}
#                 )
#             try:
#                 data = response.json()
#                 message = data.get("choices", [{}])[0].get("message", {}).get("content", "No response")
#                 return JSONResponse(content={"success": True, "message": message})
#             except json.JSONDecodeError as je:
#                 return JSONResponse(
#                     status_code=500,
#                     content={"success": False, "error": f"Invalid JSON from Millis: {str(je)}", "details": response.text}
#                 )
#     except Exception as e:
#         return JSONResponse(status_code=500, content={"success": False, "error": str(e)})
# if __name__ == "__main__":
#     import uvicorn
#     print("\n" + "="*50)
#     print("🚀 Starting Millis Call System API")
#     print("="*50)
#     print(f"Agent ID: {AGENT_ID}")
#     print(f"From Phone: {FROM_PHONE}")
#     print(f"Public Key: {MILLIS_PUBLIC_KEY[:20]}..." if MILLIS_PUBLIC_KEY else "Public Key: NOT SET")
#     print("="*50 + "\n")
#     uvicorn.run(app, host="0.0.0.0", port=8000)























from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel
import httpx
import json
import os
from dotenv import load_dotenv
from typing import Optional, Dict, Any

load_dotenv()

# Import SQL Tool functionality
from sqltool import SQLMCPServer

app = FastAPI()

# Initialize SQL Server (will be initialized on startup)
sql_server = SQLMCPServer()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

MILLIS_API_URL = "https://api-west.millis.ai:8080"
MILLIS_PRIVATE_KEY = os.getenv("MILLIS_PRIVATE_KEY")
MILLIS_PUBLIC_KEY = os.getenv("MILLIS_PUBLIC_KEY")
AGENT_ID = os.getenv("AGENT_ID")
FROM_PHONE = os.getenv("FROM_PHONE")  # Default/fallback
FROM_PHONE_US = os.getenv("FROM_PHONE_US")  # US phone number
FROM_PHONE_IN = os.getenv("FROM_PHONE_IN")  # India phone number

class OutboundCallRequest(BaseModel):
    to_phone: str
    from_country: str = "us"  # 'us' or 'in'
    agent_id: str = None

class CallStatusRequest(BaseModel):
    call_id: str

class DatabaseQueryRequest(BaseModel):
    query: Optional[str] = ""
    phone: Optional[str] = None
    session_id: str


def format_user_details(user: Dict[str, Any]) -> str:
    """Generate a consistent customer summary."""
    if not user:
        return "Account verified successfully."

    data = user.get("data", {})
    name = data.get("name") or data.get("full_name") or data.get("customer_name")
    email = data.get("email") or data.get("customer_email")
    phone = data.get("phone") or data.get("mobile") or user.get("normalized_phone")

    parts = []
    if name:
        parts.append(f"Name: {name}")
    if email:
        parts.append(f"Email: {email}")
    if phone:
        parts.append(f"Phone: {phone}")

    return ", ".join(parts) if parts else "Account verified successfully."

@app.get("/config")
async def get_config():
    return {
        "public_key": MILLIS_PUBLIC_KEY,
        "agent_id": AGENT_ID,
        "from_phone": FROM_PHONE,
        "from_phone_us": FROM_PHONE_US,
        "from_phone_in": FROM_PHONE_IN
    }

@app.post("/api/outbound-call")
async def start_outbound_call(request: OutboundCallRequest):
    try:
        agent_id = request.agent_id or AGENT_ID
        
        # Determine FROM_PHONE based on from_country
        from_country_lower = request.from_country.lower() if request.from_country else "us"
        if from_country_lower == "in":
            from_phone = FROM_PHONE_IN or FROM_PHONE
        elif from_country_lower == "us":
            from_phone = FROM_PHONE_US or FROM_PHONE
        else:
            from_phone = FROM_PHONE  # Fallback to default
        
        # Debug logging
        print(f"\n{'='*60}")
        print(f"📞 Outbound Call Request:")
        print(f"   From Country: {from_country_lower}")
        print(f"   FROM_PHONE_US: {FROM_PHONE_US}")
        print(f"   FROM_PHONE_IN: {FROM_PHONE_IN}")
        print(f"   FROM_PHONE (default): {FROM_PHONE}")
        print(f"   Selected FROM_PHONE: {from_phone}")
        print(f"   To Phone: {request.to_phone}")
        print(f"   Agent ID: {agent_id}")
        print(f"{'='*60}\n")
        
        if not from_phone:
            return {
                "success": False,
                "error": f"FROM_PHONE not configured for country: {from_country_lower}. Please set FROM_PHONE_US or FROM_PHONE_IN in environment variables."
            }
        
        url = f"{MILLIS_API_URL}/start_outbound_call"
        headers = {
            "Content-Type": "application/json",
            "Authorization": MILLIS_PRIVATE_KEY
        }
        payload = {
            "from_phone": from_phone,
            "to_phone": request.to_phone,
            "agent_id": agent_id
        }
        
        print(f"📤 Sending request to Millis API:")
        print(f"   URL: {url}")
        print(f"   Payload: {payload}\n")
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(url, json=payload, headers=headers)
            print(f"📥 Millis API Response:")
            print(f"   Status: {response.status_code}")
            print(f"   Response: {response.text}\n")
            
            if response.status_code == 200:
                data = response.json()
                return {
                    "success": True,
                    "message": f"Call initiated to {request.to_phone}",
                    "call_id": data.get("call_id"),
                    "data": data
                }
            else:
                error_details = response.text
                # Try to parse error message for better user feedback
                try:
                    error_json = response.json()
                    error_message = error_json.get("error", error_details)
                except:
                    error_message = error_details
                
                return {
                    "success": False,
                    "error": f"API returned status {response.status_code}",
                    "details": error_message,
                    "from_phone_used": from_phone,
                    "from_country": from_country_lower
                }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/terminate-call")
async def terminate_call(request: CallStatusRequest):
    try:
        url = f"{MILLIS_API_URL}/terminate_call_session"
        headers = {
            "Content-Type": "application/json",
            "Authorization": MILLIS_PRIVATE_KEY
        }
        payload = {
            "call_id": request.call_id
        }
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(url, json=payload, headers=headers)
            if response.status_code == 200:
                return {
                    "success": True,
                    "message": "Call terminated",
                    "data": response.json()
                }
            else:
                return {
                    "success": False,
                    "error": "Failed to terminate call",
                    "details": response.text
                }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/call-history")
async def get_call_history():
    try:
        url = f"{MILLIS_API_URL}/call_histories"
        headers = {
            "Authorization": MILLIS_PRIVATE_KEY
        }
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.get(url, headers=headers)
            if response.status_code == 200:
                return {
                    "success": True,
                    "data": response.json()
                }
            else:
                return {
                    "success": False,
                    "error": "Failed to fetch call history"
                }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/chat")
async def chat_with_agent(request: dict):
    try:
        agent_id = request.get("agent_id") or AGENT_ID
        user_message = request.get("message")
        messages_history = request.get("messages", [])
        
        if not user_message:
            return JSONResponse(status_code=400, content={"success": False, "error": "Message is required"})
        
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
        add_log = lambda msg: print(f"DEBUG: {msg}")  # For debugging
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(url, json=payload, headers=headers)
            add_log(f"Millis response status: {response.status_code}")
            add_log(f"Millis response text preview: {response.text[:200]}...")
            if response.status_code != 200:
                return JSONResponse(
                    status_code=response.status_code,
                    content={"success": False, "error": f"Millis API error {response.status_code}", "details": response.text}
                )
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
                        add_log(f"Failed to parse line: {line}")
                        continue
            if full_response:
                return JSONResponse(content={"success": True, "message": full_response})
            else:
                return JSONResponse(
                    status_code=500,
                    content={"success": False, "error": "No valid response content from Millis API", "details": response.text}
                )
    except Exception as e:
        add_log(f"Chat endpoint error: {str(e)}")
        return JSONResponse(status_code=500, content={"success": False, "error": str(e)})

@app.on_event("startup")
async def startup_event():
    """Initialize SQL server on startup"""
    try:
        sql_server.initialize()
        print("✅ SQL Tool initialized successfully")
    except Exception as e:
        print(f"⚠️  SQL Tool initialization failed: {e}")
        print("   Database queries will not be available")

@app.post("/api/query-database")
async def query_database_endpoint(request: DatabaseQueryRequest):
    """
    Database query endpoint for Millis function tools.
    This endpoint can be used as a webhook in Millis agent function tools.
    """
    try:
        conv_id = request.session_id
        print(
            "[QueryDatabase] Incoming request",
            {
                "session_id": conv_id,
                "phone": request.phone,
                "query": request.query,
            },
        )
        session = sql_server.session_manager.get_session(conv_id)

        # If no session exists, validate user first
        if not session:
            session_user = None
            if not request.phone:
                return JSONResponse(
                    status_code=400,
                    content={
                        "success": False,
                        "status": "error",
                        "answer": "Please provide your phone number to continue."
                    }
                )
            
            # Validate using phone number
            user = sql_server.validator.validate_user('phone', request.phone)
            if not user:
                return JSONResponse(
                    status_code=400,
                    content={
                        "success": False,
                        "status": "error",
                        "answer": "Invalid phone number. Please try again."
                    }
                )
            
            # Create session with validated user
            sql_server.session_manager.create_session(conv_id, user)
            # Set validated user for query processing
            sql_server.validator.validated_user = user
            session_user = user
        else:
            # Restore validated user from existing session
            sql_server.validator.validated_user = session
            session_user = session
        
        # Process the query (validation is done, session exists)
        # If query is empty or just whitespace, return error
        query_text = (request.query or "").strip()
        if not query_text:
            details = format_user_details(session_user if session_user else {})
            return JSONResponse(
                status_code=200,
                content={
                    "success": True,
                    "status": "success",
                    "answer": details,
                    "count": 1 if details else 0,
                    "sql": None
                }
            )

        normalized_query = query_text.lower()
        if normalized_query.startswith(("update", "insert", "delete", "alter", "drop")):
            print("[QueryDatabase] Write operation detected; legacy endpoint is read-only.")

        response = sql_server.handle_query(query_text)
        print(
            "[QueryDatabase] Response",
            {
                "session_id": conv_id,
                "answer": response.get("answer"),
                "message": response.get("message"),
            },
        )
        success = response.get("status") == "success"
        answer = response.get('answer', response.get('message', 'Error'))

        if success and answer and "phone number is" in answer.lower():
            session_user = sql_server.validator.validated_user
            enriched_answer = format_user_details(session_user if session_user else {})
            if enriched_answer:
                answer = enriched_answer

        return JSONResponse(
            status_code=200,
            content={
                "success": success,
                "status": response.get("status", "error"),
                "answer": answer,
                "count": response.get("count"),
                "sql": response.get("sql")
            }
        )
    except Exception as e:
        print("[QueryDatabase] Error", {"session_id": request.session_id, "error": str(e)})
        return JSONResponse(
            status_code=500,
            content={
                "success": False,
                "status": "error",
                "answer": f"Error processing query: {str(e)}"
            }
        )


if __name__ == "__main__":
    import uvicorn
    print("\n" + "="*50)
    print("🚀 Starting Millis Call System API")
    print("="*50)
    print(f"Agent ID: {AGENT_ID}")
    print(f"From Phone: {FROM_PHONE}")
    print(f"Public Key: {MILLIS_PUBLIC_KEY[:20]}..." if MILLIS_PUBLIC_KEY else "Public Key: NOT SET")
    print("="*50 + "\n")
    uvicorn.run(app, host="0.0.0.0", port=8000)