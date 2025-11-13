"""Database query endpoint for Millis function tools"""

from fastapi.responses import JSONResponse
from typing import Optional
from sqltool import SQLMCPServer
from models import DatabaseQueryRequest


def format_user_details(validated_user: dict, request_phone: Optional[str] = None) -> str:
    """Format validated user data into a consistent string"""
    customer_data = validated_user.get("data", {})
    name = customer_data.get("name") or customer_data.get("full_name") or customer_data.get("customer_name") or ""
    email = customer_data.get("email") or customer_data.get("customer_email") or ""
    phone = customer_data.get("phone") or customer_data.get("mobile") or validated_user.get("normalized_phone") or request_phone or ""
    
    details = []
    if name:
        details.append(f"Name: {name}")
    if email:
        details.append(f"Email: {email}")
    if phone:
        details.append(f"Phone: {phone}")
    
    return ", ".join(details) if details else "Account verified successfully."


async def query_database_endpoint(request: DatabaseQueryRequest, sql_server: SQLMCPServer):
    """
    Database query endpoint for Millis function tools.
    This endpoint can be used as a webhook in Millis agent function tools.
    
    Session handling:
    - If session_id is provided and valid, use existing session
    - If session_id is invalid/placeholder and phone is provided, create/find session using phone
    - If session exists, phone is optional for subsequent queries
    """
    try:
        conv_id = request.session_id or ""
        
        # Clean up session_id - handle placeholders like "current_session_id"
        invalid_session_ids = ["", "current_session_id", "session_id", "null", "undefined"]
        if conv_id.lower() in invalid_session_ids:
            conv_id = ""
        
        print(
            "[QueryDatabase] Incoming request",
            {
                "session_id": conv_id or "(empty)",
                "phone": request.phone,
                "query": request.query,
            },
        )
        
        # Helper function to normalize phone and generate session_id
        def normalize_phone(phone: str) -> str:
            """Normalize phone number for consistent session_id generation"""
            if not phone:
                return ""
            # Remove all non-digit characters except +
            import re
            digits = re.sub(r'[^\d+]', '', phone)
            # Remove leading + if present, keep last 10 digits
            digits = digits.replace('+', '')
            if len(digits) > 10:
                digits = digits[-10:]
            return digits
        
        def generate_session_id_from_phone(phone: str) -> str:
            """Generate consistent session_id from phone number"""
            normalized = normalize_phone(phone)
            return f"chat_{normalized}" if normalized else ""
        
        # Try to find session by session_id first
        session = None
        if conv_id:
            session = sql_server.session_manager.get_session(conv_id)
            if session:
                print(f"[QueryDatabase] Found existing session by session_id: {conv_id}")
        
        # If no session found and phone is provided, try to find session by phone
        if not session and request.phone:
            phone_session_id = generate_session_id_from_phone(request.phone)
            if phone_session_id:
                session = sql_server.session_manager.get_session(phone_session_id)
                if session:
                    print(f"[QueryDatabase] Found existing session by phone: {phone_session_id}")
                    conv_id = phone_session_id  # Use phone-based session_id
        
        # If still no session, try to extract phone from query or find from recent sessions
        phone_to_use = request.phone
        if not session:
            # Try to extract phone from query text if not provided
            if not phone_to_use and request.query:
                import re
                # Try to extract phone number from query text
                phone_pattern = r'(\+?\d{10,15})'
                phone_matches = re.findall(phone_pattern, request.query)
                if phone_matches:
                    phone_to_use = phone_matches[0]
                    print(f"[QueryDatabase] Extracted phone from query: {phone_to_use}")
            
            # If still no phone, check all sessions to find one that might match
            # This is a fallback for when Millis doesn't pass phone but we have recent sessions
            if not phone_to_use:
                # Try to find any recent session (this is a workaround for missing phone)
                # Note: This is not ideal but handles cases where Millis doesn't pass phone
                all_sessions = sql_server.session_manager.sessions
                if all_sessions:
                    # Try all sessions to find one with phone (most recent first)
                    for session_id_key in reversed(list(all_sessions.keys())):
                        recent_session = all_sessions[session_id_key]
                        session_phone = (
                            recent_session.get('data', {}).get('phone') or
                            recent_session.get('data', {}).get('mobile') or
                            recent_session.get('normalized_phone')
                        )
                        if session_phone:
                            # Try to find session by this phone
                            phone_session_id = generate_session_id_from_phone(session_phone)
                            if phone_session_id:
                                found_session = sql_server.session_manager.get_session(phone_session_id)
                                if found_session:
                                    session = found_session
                                    conv_id = phone_session_id
                                    phone_to_use = session_phone
                                    print(f"[QueryDatabase] Found session using phone from recent session: {conv_id}")
                                    break
        
        # If we still don't have a session, create a new one
        if not session:
            if not phone_to_use:
                return JSONResponse(
                    status_code=400,
                    content={
                        "success": False,
                        "status": "error",
                        "answer": "Please provide your phone number to continue."
                    }
                )
            
            # Validate using phone number
            print(f"[QueryDatabase] Validating user with phone: {phone_to_use}")
            user = sql_server.validator.validate_user('phone', phone_to_use)
            if not user:
                return JSONResponse(
                    status_code=400,
                    content={
                        "success": False,
                        "status": "error",
                        "answer": "Invalid phone number. Please try again."
                    }
                )
            
            # Generate session_id from phone (always use phone-based session_id for consistency)
            phone_session_id = generate_session_id_from_phone(phone_to_use)
            if phone_session_id:
                conv_id = phone_session_id
                print(f"[QueryDatabase] Generated session_id from phone: {conv_id}")
            else:
                # Fallback: use provided session_id or generate random one
                if not conv_id:
                    import uuid
                    conv_id = f"chat_{uuid.uuid4().hex[:8]}"
                    print(f"[QueryDatabase] Generated random session_id: {conv_id}")
            
            # Create session with validated user
            sql_server.session_manager.create_session(conv_id, user)
            # Set validated user for query processing
            sql_server.validator.validated_user = user
            session = user
            print(f"[QueryDatabase] Created session: {conv_id}")
        else:
            # Restore validated user from existing session
            sql_server.validator.validated_user = session
            print(f"[QueryDatabase] Using existing session: {conv_id}")
            
            # If phone is provided and different from session, update session
            if request.phone:
                session_phone = (
                    session.get('data', {}).get('phone') or 
                    session.get('data', {}).get('mobile') or
                    session.get('normalized_phone')
                )
                if session_phone:
                    normalized_request = normalize_phone(request.phone)
                    normalized_session = normalize_phone(session_phone)
                    if normalized_request and normalized_session and normalized_request != normalized_session:
                        # Validate new phone and update session
                        user = sql_server.validator.validate_user('phone', request.phone)
                        if user:
                            # Update session with new phone-based session_id
                            new_conv_id = generate_session_id_from_phone(request.phone)
                            if new_conv_id:
                                conv_id = new_conv_id
                            sql_server.session_manager.create_session(conv_id, user)
                            sql_server.validator.validated_user = user
                            session = user
                            print(f"[QueryDatabase] Updated session with new phone: {request.phone}")
        
        # Get validated user data for formatting customer details
        validated_user = sql_server.validator.validated_user or session
        
        # Process the query (validation is done, session exists)
        # If query is empty or just whitespace, return error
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

        # Detect verification queries - return full customer details directly
        normalized_query = query_text.lower()
        is_verification_query = any(keyword in normalized_query for keyword in [
            "verify", "verification", "customer_phone", "account details", 
            "lookup account", "get my details", "my information"
        ])
        
        if is_verification_query and validated_user:
            # Return full customer details instead of running SQL query
            answer = format_user_details(validated_user, request.phone)
            
            print(
                "[QueryDatabase] Verification query - returning customer details",
                {
                    "session_id": conv_id,
                    "answer": answer,
                },
            )
            return JSONResponse(
                status_code=200,
                content={
                    "success": True,
                    "status": "success",
                    "answer": answer,
                    "count": 1,
                    "sql": None
                }
            )

        if normalized_query.startswith(("update", "insert", "delete", "alter", "drop")):
            print("[QueryDatabase] Write operation detected; legacy endpoint is read-only.")

        response = sql_server.handle_query(query_text)
        print(
            "[QueryDatabase] Response",
            {
                "session_id": conv_id,
                "answer": response.get("answer"),
                "message": response.get("message"),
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
            # Write operation completed but no rows were affected - no matching records
            success = False
            print("[QueryDatabase] Write operation with 0 rows affected - setting success=False")
        
        answer = response.get('answer', response.get('message', 'Error'))
        
        # Check if answer is just phone number and we have customer details
        if success and validated_user and "phone number is" in answer.lower():
            answer = format_user_details(validated_user, request.phone)
        
        return JSONResponse(
            status_code=200,
            content={
                "success": success,
                "status": "error" if not success and response.get("status") == "success" else response.get("status", "error"),
                "answer": answer,
                "count": count,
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

