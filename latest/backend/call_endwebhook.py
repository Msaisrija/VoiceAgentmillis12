"""Call-ended webhook handler with action extraction and execution"""

import json
import pymysql
from pymysql import cursors
from fastapi import Request
from fastapi.responses import JSONResponse
from typing import Dict, Any, List
from openai import OpenAI
from config import (
    DB_HOST, DB_PORT, DB_NAME, DB_USER, DB_PASSWORD, OPENAI_API_KEY
)

# Initialize OpenAI client
openai_client = OpenAI(api_key=OPENAI_API_KEY)


def get_db_connection():
    """Get database connection for action execution"""
    return pymysql.connect(
        host=DB_HOST,
        port=int(DB_PORT),
        user=DB_USER,
        password=DB_PASSWORD,
        database=DB_NAME,
        charset='utf8mb4',
        cursorclass=cursors.DictCursor
    )


def extract_action_items_from_transcription(transcription: str, phone: str) -> List[Dict[str, Any]]:
    """
    Use LLM to extract action items from call transcription
    Returns list of actions to execute
    """
    # COMMENTED: Verbose action extraction logging - keep only status
    # print("\n" + "="*80)
    # print("POST-CALL: EXTRACTING ACTION ITEMS")
    # print("="*80)
    print(f"[POST-CALL] Extracting action items from transcription ({len(transcription)} chars)...")
    
    prompt = f"""You are an AI assistant that extracts action items from call transcriptions.

CALL TRANSCRIPTION:
{transcription}

CUSTOMER PHONE: {phone}

TASK:
Extract all action items that need to be executed in the database. Focus on:
1. Email updates
2. Phone number updates
3. Address changes
4. Appointment cancellations
5. Order modifications
6. Any other data updates requested by the customer

CRITICAL RULES:
1. Return ONLY a JSON array of action objects
2. Each action must have: "type", "description", and relevant fields
3. Only include actions that were CONFIRMED by both agent and customer
4. Do NOT include questions or clarifications - only confirmed actions
5. Return empty array [] if no actions need to be executed

ACTION TYPES:
- "update_email": {{"type": "update_email", "new_email": "user@email.com", "description": "Update user email"}}
- "update_phone": {{"type": "update_phone", "new_phone": "1234567890", "description": "Update phone number"}}
- "cancel_appointment": {{"type": "cancel_appointment", "appointment_id": "123", "description": "Cancel appointment"}}
- "update_address": {{"type": "update_address", "new_address": "123 Main St", "description": "Update address"}}

EXAMPLES:

Transcription: "Agent: Can I update your email? User: Yes, change it to john@email.com. Agent: Done, I've updated it."
Output: [{{"type": "update_email", "new_email": "john@email.com", "description": "Update user email to john@email.com"}}]

Transcription: "Agent: Would you like to cancel your appointment? User: Yes please. Agent: I'll cancel that for you."
Output: [{{"type": "cancel_appointment", "description": "Cancel user appointment"}}]

Transcription: "Agent: How can I help? User: Just checking my balance. Agent: Your balance is $100."
Output: []

Return ONLY the JSON array, no explanation, no markdown, no code blocks.

JSON OUTPUT:"""
    
    try:
        response = openai_client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[{"role": "user", "content": prompt}],
            temperature=0
        )
        
        result_text = response.choices[0].message.content.strip()
        result_text = result_text.replace('```json', '').replace('```', '').strip()
        
        actions = json.loads(result_text)
        
        # COMMENTED: Detailed action items logging - keep only summary
        if actions:
            print(f"[POST-CALL] ✅ Extracted {len(actions)} action item(s): {', '.join([a.get('type', 'unknown') for a in actions])}")
        else:
            print(f"[POST-CALL] ✅ No action items to execute")
        # COMMENTED: Detailed action items listing
        # print(f"[POST-CALL] ✅ Extracted {len(actions)} action items:")
        # for i, action in enumerate(actions, 1):
        #     print(f"[POST-CALL]   {i}. {action.get('type')}: {action.get('description')}")
        # print("="*80 + "\n")
        
        return actions
        
    except Exception as e:
        print(f"[POST-CALL] ❌ Error extracting actions: {str(e)}")
        # COMMENTED: Verbose error logging
        # print("="*80 + "\n")
        return []


def execute_action_item(action: Dict[str, Any], phone: str) -> Dict[str, Any]:
    """
    Execute a single action item in the database
    Returns execution result
    """
    print("\n" + "="*80)
    print("POST-CALL: EXECUTING ACTION")
    print("="*80)
    print(f"Action Type: {action.get('type')}")
    print(f"Description: {action.get('description')}")
    print(f"Phone: {phone}")
    
    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        # Get user_id from phone
        query = """
            SELECT * FROM users 
            WHERE phone = %s OR phone = %s OR phone = %s
            LIMIT 1
        """
        phone_variants = [
            phone,
            phone.replace('+', ''),
            phone[-10:] if len(phone) > 10 else phone
        ]
        cursor.execute(query, phone_variants)
        user = cursor.fetchone()
        
        if not user:
            print("[POST-CALL] ❌ User not found")
            print("="*80 + "\n")
            return {"success": False, "error": "User not found"}
        
        user_id = user.get('user_id') or user.get('id')
        print(f"[POST-CALL] User ID: {user_id}")
        
        # Execute action based on type
        action_type = action.get('type')
        result = None
        
        if action_type == 'update_email':
            new_email = action.get('new_email')
            if not new_email:
                return {"success": False, "error": "No email provided"}
            
            update_query = "UPDATE users SET email = %s WHERE user_id = %s"
            cursor.execute(update_query, (new_email, user_id))
            conn.commit()
            rows_affected = cursor.rowcount
            
            print(f"[POST-CALL] ✅ Email updated: {new_email}")
            print(f"[POST-CALL] Rows affected: {rows_affected}")
            print("="*80 + "\n")
            
            result = {
                "success": True,
                "action": "update_email",
                "rows_affected": rows_affected,
                "details": f"Email updated to {new_email}"
            }
        
        elif action_type == 'update_phone':
            new_phone = action.get('new_phone')
            if not new_phone:
                return {"success": False, "error": "No phone provided"}
            
            update_query = "UPDATE users SET phone = %s WHERE user_id = %s"
            cursor.execute(update_query, (new_phone, user_id))
            conn.commit()
            rows_affected = cursor.rowcount
            
            print(f"[POST-CALL] ✅ Phone updated: {new_phone}")
            print(f"[POST-CALL] Rows affected: {rows_affected}")
            print("="*80 + "\n")
            
            result = {
                "success": True,
                "action": "update_phone",
                "rows_affected": rows_affected,
                "details": f"Phone updated to {new_phone}"
            }
        
        elif action_type == 'cancel_appointment':
            # Try to cancel appointments - adjust based on your schema
            try:
                update_query = """
                    UPDATE appointments 
                    SET status = 'cancelled' 
                    WHERE user_id = %s 
                    AND status != 'cancelled'
                """
                cursor.execute(update_query, (user_id,))
                conn.commit()
                rows_affected = cursor.rowcount
                
                print(f"[POST-CALL] ✅ Appointments cancelled")
                print(f"[POST-CALL] Rows affected: {rows_affected}")
                print("="*80 + "\n")
                
                result = {
                    "success": True,
                    "action": "cancel_appointment",
                    "rows_affected": rows_affected,
                    "details": f"Cancelled {rows_affected} appointment(s)"
                }
            except Exception as e:
                print(f"[POST-CALL] ⚠️  Appointments table may not exist: {str(e)}")
                result = {
                    "success": False,
                    "error": "Appointments table not found or error cancelling"
                }
        
        elif action_type == 'update_address':
            new_address = action.get('new_address')
            if not new_address:
                return {"success": False, "error": "No address provided"}
            
            # Try to update address - adjust column name based on your schema
            try:
                update_query = "UPDATE users SET address = %s WHERE user_id = %s"
                cursor.execute(update_query, (new_address, user_id))
                conn.commit()
                rows_affected = cursor.rowcount
                
                print(f"[POST-CALL] ✅ Address updated: {new_address}")
                print(f"[POST-CALL] Rows affected: {rows_affected}")
                print("="*80 + "\n")
                
                result = {
                    "success": True,
                    "action": "update_address",
                    "rows_affected": rows_affected,
                    "details": f"Address updated to {new_address}"
                }
            except Exception as e:
                print(f"[POST-CALL] ⚠️  Address column may not exist: {str(e)}")
                result = {
                    "success": False,
                    "error": "Address column not found or error updating"
                }
        
        else:
            print(f"[POST-CALL] ⚠️  Unknown action type: {action_type}")
            print("="*80 + "\n")
            result = {
                "success": False,
                "error": f"Unknown action type: {action_type}"
            }
        
        return result
            
    except Exception as e:
        print(f"[POST-CALL] ❌ Error executing action: {str(e)}")
        print("="*80 + "\n")
        return {
            "success": False,
            "error": str(e)
        }
    finally:
        # Ensure connection is always closed
        if cursor:
            cursor.close()
        if conn:
            conn.close()


async def handle_call_ended(request: Request):
    """
    Webhook endpoint that Millis calls when a call ends
    Configure this URL in your Millis dashboard
    
    Accepts any JSON payload from Millis with flexible field names.
    Expected fields (all optional):
    {
        "call_id": "string" or "session_id": "string",
        "phone_number": "string" or "to_phone": "string",
        "transcription": "string" or "transcript": "string",
        "status": "string",
        "duration": int or "duration_seconds": int,
        ... (any other fields)
    }
    """
    # Accept any JSON payload - no validation required
    webhook_data = {}
    try:
        # Try to parse JSON - accept any format
        webhook_data = await request.json()
    except Exception as json_error:
        # If JSON parsing fails, it might be empty or invalid - handle gracefully
        try:
            # Check if request has body
            content_type = request.headers.get("content-type", "")
            if "application/json" in content_type:
                # Try to read body as bytes and parse
                body_bytes = await request.body()
                if body_bytes:
                    webhook_data = json.loads(body_bytes.decode('utf-8'))
                else:
                    print("[WEBHOOK] ⚠️  Empty JSON body - accepting anyway")
                    webhook_data = {}
            else:
                print(f"[WEBHOOK] ⚠️  Content-Type: {content_type} - accepting anyway")
                webhook_data = {}
        except Exception as parse_error:
            print(f"[WEBHOOK] ⚠️  Could not parse JSON: {str(json_error)}")
            print(f"[WEBHOOK] ⚠️  Parse error: {str(parse_error)}")
            # Accept empty/invalid payload - Millis might send empty webhook
            webhook_data = {}
    
    # Process webhook data
    try:
        # COMMENTED: Verbose webhook header logging - keep only status
        print("\n[WEBHOOK] 📞 Call ended webhook received")
        # COMMENTED: Detailed webhook payload logging
        # print("\n" + "="*80)
        # print("🔔 WEBHOOK: CALL ENDED")
        # print("="*80)
        # print(f"Webhook data received:")
        # print(json.dumps(webhook_data, indent=2, default=str))
        # print("="*80 + "\n")
        
        # Extract key information - handle different payload structures
        # Check for nested session data (from session_data_webhook)
        session_data = webhook_data.get('session', {}) or webhook_data
        
        # Extract call_id/session_id
        call_id = (
            webhook_data.get('call_id') or 
            webhook_data.get('session_id') or
            session_data.get('session_id') or
            session_data.get('call_id') or
            webhook_data.get('id')
        )
        
        # Extract phone number from various locations
        phone = (
            webhook_data.get('phone_number') or 
            webhook_data.get('to_phone') or
            session_data.get('phone_number') or
            session_data.get('to_phone') or
            webhook_data.get('phone') or
            session_data.get('phone')
        )
        
        # Extract phone from function_calls if not found (Millis stores phone in function call params)
        if not phone:
            function_calls = webhook_data.get('function_calls', [])
            if function_calls and isinstance(function_calls, list):
                for func_call in function_calls:
                    if isinstance(func_call, dict):
                        params = func_call.get('params', {})
                        if isinstance(params, dict):
                            phone_from_call = params.get('phone') or params.get('phone_number')
                            if phone_from_call:
                                phone = phone_from_call
                                print(f"[WEBHOOK] Extracted phone from function_calls: {phone}")
                                break
        
        # Extract phone from chat messages if still not found (phone might be in tool calls)
        if not phone:
            chat_messages = webhook_data.get('chat', [])
            if chat_messages and isinstance(chat_messages, list):
                # Look for phone in tool calls within chat messages
                for msg in chat_messages:
                    if isinstance(msg, dict):
                        tool_calls = msg.get('tool_calls', [])
                        if tool_calls:
                            for tool_call in tool_calls:
                                if isinstance(tool_call, dict):
                                    func = tool_call.get('function', {})
                                    if isinstance(func, dict):
                                        arguments = func.get('arguments', '')
                                        if arguments:
                                            try:
                                                args = json.loads(arguments) if isinstance(arguments, str) else arguments
                                                if isinstance(args, dict):
                                                    phone_from_tool = args.get('phone') or args.get('phone_number')
                                                    if phone_from_tool:
                                                        phone = phone_from_tool
                                                        print(f"[WEBHOOK] Extracted phone from chat tool_calls: {phone}")
                                                        break
                                            except:
                                                pass
                        if phone:
                            break
        
        # Extract transcription - check direct field first, then chat/messages arrays
        transcription = (
            webhook_data.get('transcription') or 
            webhook_data.get('transcript') or
            session_data.get('transcription') or
            session_data.get('transcript')
        )
        
        # If no direct transcription, try to extract from chat array (Millis uses 'chat' for conversation)
        if not transcription:
            # Check 'chat' array first (this is what Millis uses for conversation)
            chat_messages = webhook_data.get('chat') or session_data.get('chat') or []
            
            # Also check 'messages' array (fallback)
            messages = (
                webhook_data.get('messages') or 
                session_data.get('messages') or
                webhook_data.get('conversation') or
                session_data.get('conversation') or
                []
            )
            
            # Use chat if available, otherwise use messages
            conversation_array = chat_messages if chat_messages else messages
            
            if conversation_array and isinstance(conversation_array, list):
                # Build transcription from conversation messages
                transcription_parts = []
                for msg in conversation_array:
                    if isinstance(msg, dict):
                        role = msg.get('role', '')
                        content = msg.get('content', '') or msg.get('message', '')
                        # Skip tool calls and tool responses in transcription (keep only user/assistant messages)
                        if content and not msg.get('tool_calls') and msg.get('role') != 'tool':
                            transcription_parts.append(f"{role.capitalize()}: {content}")
                    elif isinstance(msg, str):
                        transcription_parts.append(msg)
                
                if transcription_parts:
                    transcription = "\n".join(transcription_parts)
                    print(f"[WEBHOOK] Built transcription from {len(transcription_parts)} messages (from {'chat' if chat_messages else 'messages'} array)")
        
        status = webhook_data.get('status') or webhook_data.get('call_status') or session_data.get('status')
        duration = webhook_data.get('duration') or webhook_data.get('duration_seconds') or session_data.get('duration')
        
        # Log extracted information - concise logging
        print(f"[WEBHOOK] Call ID: {call_id} | Phone: {phone or 'None'} | Status: {status} | Duration: {duration}s")
        print(f"[WEBHOOK] Transcription: {'Present' if transcription else 'Missing'} ({len(transcription) if transcription else 0} chars)")
        
        # COMMENTED: Detailed transcription printing - show only preview
        # print(f"[WEBHOOK] Extracted data:")
        # print(f"  Call ID: {call_id}")
        # print(f"  Phone: {phone}")
        # print(f"  Status: {status}")
        # print(f"  Duration: {duration}")
        # print(f"  Transcription: {'Present' if transcription else 'Missing'} ({len(transcription) if transcription else 0} chars)")
        
        if not transcription:
            print("[WEBHOOK] ⚠️  No transcription found in payload or messages")
            return JSONResponse(
                status_code=200,
                content={
                    "status": "received", 
                    "message": "No transcription to process",
                    "call_id": call_id
                }
            )
        
        # Show transcription preview (first 3-5 messages or first 500 chars)
        if transcription:
            transcription_lines = transcription.split('\n')
            preview_lines = transcription_lines[:5]  # First 5 lines
            preview = '\n'.join(preview_lines)
            if len(transcription_lines) > 5:
                preview += f"\n... ({len(transcription_lines) - 5} more lines)"
            print(f"[WEBHOOK] Transcription preview:\n{preview}\n")
        
        # COMMENTED: Full transcription printing
        # print(f"[WEBHOOK] Full transcription:\n{transcription}\n")
        
        if not phone and transcription:
            # Try to extract phone from transcription using regex
            import re
            phone_pattern = r'(\+?\d{10,15})'
            phone_matches = re.findall(phone_pattern, transcription)
            if phone_matches:
                phone = phone_matches[0]
                print(f"[WEBHOOK] Extracted phone from transcription: {phone}")
        
        if not phone:
            print("[WEBHOOK] ⚠️  No phone number found - cannot process actions without phone")
            return JSONResponse(
                status_code=200,
                content={
                    "status": "received",
                    "message": "No phone number found in payload or transcription",
                    "call_id": call_id
                }
            )
        
        # STEP 1: EXTRACT ACTION ITEMS FROM TRANSCRIPTION
        action_items = extract_action_items_from_transcription(transcription, phone)
        
        if not action_items:
            print("[WEBHOOK] ✅ No action items to execute")
            return JSONResponse(
                status_code=200,
                content={
                    "status": "success",
                    "message": "Call processed, no actions needed",
                    "call_id": call_id,
                    "actions_executed": 0
                }
            )
        
        # STEP 2: EXECUTE EACH ACTION ITEM
        execution_results = []
        
        for i, action in enumerate(action_items, 1):
            print(f"\n[WEBHOOK] Executing action {i}/{len(action_items)}...")
            result = execute_action_item(action, phone)
            execution_results.append({
                "action": action,
                "result": result
            })
        
        # STEP 3: LOG RESULTS (OPTIONAL - STORE IN DB)
        try:
            conn = get_db_connection()
            cursor = conn.cursor()
            
            # Store call summary - create this table if needed
            # CREATE TABLE call_logs (
            #     id INT AUTO_INCREMENT PRIMARY KEY,
            #     call_id VARCHAR(255),
            #     phone VARCHAR(50),
            #     transcription TEXT,
            #     actions_json TEXT,
            #     results_json TEXT,
            #     created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            # )
            
            try:
                cursor.execute("""
                    INSERT INTO call_logs (call_id, phone, transcription, actions_json, results_json)
                    VALUES (%s, %s, %s, %s, %s)
                """, (
                    call_id,
                    phone,
                    transcription,
                    json.dumps(action_items),
                    json.dumps(execution_results)
                ))
                conn.commit()
                print("[WEBHOOK] ✅ Call log saved to database")
            except Exception as e:
                print(f"[WEBHOOK] ⚠️  Could not save call log (table may not exist): {str(e)}")
            
            cursor.close()
            conn.close()
            
        except Exception as e:
            print(f"[WEBHOOK] ⚠️  Error saving call log: {str(e)}")
        
        # STEP 4: RETURN RESULTS
        successful_actions = sum(1 for r in execution_results if r['result'].get('success'))
        
        print("\n" + "="*80)
        print("WEBHOOK: PROCESSING COMPLETE")
        print("="*80)
        print(f"Total actions: {len(action_items)}")
        print(f"Successful: {successful_actions}")
        print(f"Failed: {len(action_items) - successful_actions}")
        print("="*80 + "\n")
        
        return JSONResponse(
            status_code=200,
            content={
                "status": "success",
                "message": "Call processed and actions executed",
                "call_id": call_id,
                "phone": phone,
                "actions_found": len(action_items),
                "actions_executed": successful_actions,
                "results": execution_results
            }
        )
        
    except Exception as e:
        print(f"[WEBHOOK] ❌ Error processing webhook: {str(e)}")
        import traceback
        print(traceback.format_exc())
        return JSONResponse(
            status_code=500,
            content={
                "status": "error",
                "message": str(e)
            }
        )

