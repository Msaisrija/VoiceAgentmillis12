"""Database query endpoint for Millis function tools"""

from fastapi.responses import JSONResponse
from sqltool import SQLMCPServer
from models import DatabaseQueryRequest


async def query_database_endpoint(request: DatabaseQueryRequest, sql_server: SQLMCPServer):
    """
    Database query endpoint for Millis function tools.
    Uses functions from sqltool.py directly.
    """
    try:
        print(
            "[QueryDatabase] Incoming request",
            {
                "session_id": request.session_id or "(empty)",
                "phone": request.phone,
                "query": request.query,
            },
        )
        # qqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqq
        # Step 1: Validate user if phone is provided (using sqltool.py function)
        if request.phone:
            print(f"[QueryDatabase] Validating user with phone: {request.phone}")
            user_result = sql_server.validate_user('phone', request.phone)
            
            if not user_result or user_result.get('status') != 'validated':
                return JSONResponse(
                    status_code=400,
                    content={
                        "success": False,
                        "status": "error",
                        "answer": user_result.get('message', 'Invalid phone number. Please try again.') if user_result else "Invalid phone number. Please try again."
                    }
                )
            
            print(f"[QueryDatabase] ✅ User validated: {user_result.get('user_id')}")
        
        # Step 2: Process query (using sqltool.py function)
        query_text = (request.query or "").strip()
        if not query_text:
            if request.phone:
                query_text = f"Lookup account details for phone {request.phone}"
            else:
                return JSONResponse(
                    status_code=400,
                    content={
                        "success": False,
                        "status": "error",
                        "answer": "Please provide a query."
                    }
                )
        
        # Execute query using sqltool.py handle_query function
        response = sql_server.handle_query(query_text)
        
        print(
            "[QueryDatabase] Response",
            {
                "answer": response.get("answer"),
                "status": response.get("status"),
                "count": response.get("count"),
            },
        )
        
        # Check if this was a write operation with 0 rows affected
        sql_query = response.get("sql", "").upper().strip() if response.get("sql") else ""
        is_write_operation = any(keyword in sql_query for keyword in ["UPDATE", "INSERT", "DELETE"])
        count = response.get("count", 0)
        
        # If write operation affected 0 rows, treat as failure (no records were updated)
        success = response.get("status") == "success"
        if is_write_operation and count == 0 and success:
            success = False
            print("[QueryDatabase] Write operation with 0 rows affected - setting success=False")
        
        answer = response.get('answer', response.get('message', 'Error'))
        
        return JSONResponse(
            status_code=200,
            content={
                "success": success,
                "status": response.get("status", "error"),
                "answer": answer,
                "count": count,
                "sql": response.get("sql")
            }
        )
    except Exception as e:
        print("[QueryDatabase] Error", {"session_id": request.session_id, "error": str(e)})
        import traceback
        print(traceback.format_exc())
        return JSONResponse(
            status_code=500,
            content={
                "success": False,
                "status": "error",
                "answer": f"Error processing query: {str(e)}"
            }
        )

