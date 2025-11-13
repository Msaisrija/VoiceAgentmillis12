

"""Main FastAPI application - imports all route handlers"""

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqltool import SQLMCPServer
from config import (
    MILLIS_PUBLIC_KEY, AGENT_ID, FROM_PHONE,
    FROM_PHONE_US, FROM_PHONE_IN
)
from models import OutboundCallRequest, CallStatusRequest, DatabaseQueryRequest, CallEndedWebhook
from outboundcall import start_outbound_call, terminate_call, get_call_history
from call_endwebhook import handle_call_ended
from chat import chat_with_agent
from database import query_database_endpoint
from prefetch_webhook import router as prefetch_router  # ← Prefetch Router

# Initialize FastAPI app
app = FastAPI()

# Initialize SQL Server (will be initialized on startup)
sql_server = SQLMCPServer()

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ============================================================================
# INCLUDE PREFETCH WEBHOOK ROUTER
# ============================================================================
app.include_router(prefetch_router, prefix="/api")  # → /api/prefetch-webhook

# ============================================================================
# CONFIGURATION ENDPOINT
# ============================================================================

@app.get("/config")
async def get_config():
    """Get configuration for frontend"""
    return {
        "public_key": MILLIS_PUBLIC_KEY,
        "agent_id": AGENT_ID,
        "from_phone": FROM_PHONE,
        "from_phone_us": FROM_PHONE_US,
        "from_phone_in": FROM_PHONE_IN
    }

# ============================================================================
# OUTBOUND CALL ENDPOINTS
# ============================================================================

@app.post("/api/outbound-call")
async def outbound_call_endpoint(request: OutboundCallRequest):
    """Start an outbound call with prefetch data"""
    return await start_outbound_call(request)


@app.post("/api/terminate-call")
async def terminate_call_endpoint(request: CallStatusRequest):
    """Terminate an active call"""
    return await terminate_call(request)


@app.get("/api/call-history")
async def call_history_endpoint():
    """Get call history from Millis"""
    return await get_call_history()


# ============================================================================
# CALL-ENDED WEBHOOK ENDPOINT
# ============================================================================

@app.post("/millis/webhook/call-ended")
async def call_ended_webhook_endpoint(request: Request):
    """
    Webhook endpoint that Millis calls when a call ends
    Configure this URL in your Millis dashboard
    """
    return await handle_call_ended(request)


# ============================================================================
# CHAT ENDPOINT
# ============================================================================

@app.post("/api/chat")
async def chat_endpoint(request: dict):
    """Chat with Millis agent"""
    return await chat_with_agent(request)

# qqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqq
# ============================================================================
# DATABASE QUERY ENDPOINT
# ============================================================================

@app.post("/api/query-database")
async def query_database(request: DatabaseQueryRequest):
    """
    Database query endpoint for Millis function tools
    This endpoint can be used as a webhook in Millis agent function tools
    """
    return await query_database_endpoint(request, sql_server)


# ============================================================================
# STARTUP EVENT
# ============================================================================

@app.on_event("startup")
async def startup_event():
    """Initialize SQL server on startup"""
    try:
        sql_server.initialize()
        print("SQL Tool initialized successfully")
    except Exception as e:
        print(f"SQL Tool initialization failed: {e}")
        print("   Database queries will not be available")


# ============================================================================
# MAIN ENTRY POINT
# ============================================================================

if __name__ == "__main__":
    import uvicorn
    print("\n" + "="*50)
    print("Millis Call System API")
    print("="*50)
    print(f"Agent ID: {AGENT_ID}")
    print(f"From Phone: {FROM_PHONE}")
    print(f"Webhook URL: /millis/webhook/call-ended")
    print(f"Prefetch Webhook: /api/prefetch-webhook")  # ← NEW
    print("="*50 + "\n")
    uvicorn.run(app, host="0.0.0.0", port=8000)