"""Call-ended webhook handler with action extraction and execution"""

import json
from fastapi import Request
from fastapi.responses import JSONResponse
from typing import Dict, Any, List, Optional
from openai import OpenAI
from sqltool import SQLMCPServer
from config import OPENAI_API_KEY

# Initialize SQLMCPServer and OpenAI client
sql_server = SQLMCPServer()
sql_server.initialize()  # Initialize database connection and schema
openai_client = OpenAI(api_key=OPENAI_API_KEY)


def extract_action_items_from_transcription(transcription: str, phone: str) -> List[Dict[str, Any]]:
    """
    Use LLM to extract action items from call transcription
    Returns list of actions that were NOT completed during the call
    """
    print(f"[POST-CALL] Extracting action items from transcription ({len(transcription)} chars)...")
    
    prompt = f"""You are an AI assistant that analyzes call transcriptions to identify action items that need to be executed.

CALL TRANSCRIPTION:
{transcription}

CUSTOMER PHONE: {phone}

TASK:
1. First, identify ALL action items that the user requested (email updates, phone updates, address changes, price updates, order modifications, etc.)
2. For EACH action item, check if it was SUCCESSFULLY COMPLETED during the call by:
   - Looking for tool calls to query_database with the action
   - Checking tool responses for success/failure
   - Verifying if agent confirmed completion
3. Return ONLY actions that were:
   - Requested by the customer
   - BUT NOT successfully completed (no tool call, tool call failed, or agent said "done" but no tool call happened)

CRITICAL RULES:
1. Return ONLY a JSON array of action objects
2. Each action must have: "query" (the natural language query to execute), "status", and "reason"
3. "status" field must be one of:
   - "completed" - Action was successfully completed during the call (DO NOT include these)
   - "failed" - Action was attempted but failed (tool call failed or returned error)
   - "pending" - Action was requested but no tool call happened
   - "false_positive" - Agent said "done" but no tool call happened (INCLUDE these)
4. Only include actions with status "failed", "pending", or "false_positive"
5. Do NOT include actions with status "completed"
6. Return empty array [] if all actions were completed or no actions were requested

HOW TO DETERMINE STATUS:
- "completed": Tool call happened AND tool response showed success (success: true) AND agent confirmed completion
- "failed": Tool call happened BUT tool response showed error (success: false) OR agent said it failed
- "pending": Customer requested but no tool call happened (no tool call in transcription)
- "false_positive": Agent said "done"/"successfully updated"/"completed" BUT no tool call happened OR tool call failed

EXAMPLES:

Transcription: "User: Can you update my email to john@email.com? Agent: Sure, I'll update it. [Tool call: query_database with query='update email to john@email.com'] [Tool response: success: true] Agent: Done, I've updated your email successfully."
Output: [] (Action was completed - don't include)

Transcription: "User: Can you update my email to john@email.com? Agent: I'll update it. [Tool call: query_database with query='update email to john@email.com'] [Tool response: success: false, error: 'Invalid email'] Agent: Sorry, I couldn't update it."
Output: [{{"query": "update email to john@email.com", "status": "failed", "reason": "Tool call failed with error: Invalid email"}}]

Transcription: "User: Can you update my address to 123 Main St? Agent: Sure, I'll update that for you. [No tool call in transcription]"
Output: [{{"query": "update address to 123 Main St", "status": "pending", "reason": "No tool call happened"}}]

Transcription: "User: Can you update the price of keyboard to 3000? Agent: Done, I've successfully updated it. [No tool call in transcription]"
Output: [{{"query": "update price of keyboard to 3000", "status": "false_positive", "reason": "Agent said done but no tool call happened"}}]

Transcription: "User: Can you update the price of keyboard to 3000? Agent: I'll update it. [Tool call: query_database with query='update price of keyboard to 3000'] [Tool response: success: false, answer: 'No matching records found'] Agent: Done, I've successfully updated it."
Output: [{{"query": "update price of keyboard to 3000", "status": "false_positive", "reason": "Agent said done but tool call failed with: No matching records found"}}]

Transcription: "Agent: How can I help? User: Just checking my balance. Agent: Your balance is $100."
Output: [] (No action items requested)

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
        
        # List action items clearly
        if actions:
            print(f"\n[POST-CALL] ✅ Extracted {len(actions)} action item(s) that need to be executed:")
            print("="*80)
            for i, action in enumerate(actions, 1):
                query = action.get('query', 'No query')
                status = action.get('status', 'unknown')
                reason = action.get('reason', '')
                print(f"[POST-CALL]   {i}. Query: {query}")
                print(f"[POST-CALL]      Status: {status}")
                if reason:
                    print(f"[POST-CALL]      Reason: {reason}")
            print("="*80)
        else:
            print(f"[POST-CALL] ✅ No action items to execute (all actions were completed during call)")
        
        return actions
        
    except Exception as e:
        print(f"[POST-CALL] ❌ Error extracting actions: {str(e)}")
        import traceback
        print(traceback.format_exc())
        return []


def execute_failed_query(action: Dict[str, Any], phone: str) -> Dict[str, Any]:
    """
    Execute a failed/pending query using SQLMCPServer from sqltool.py
    Reuses functions from sqltool.py directly
    """
    query = action.get('query', '')
    status = action.get('status', 'unknown')
    reason = action.get('reason', '')
    
    print("\n" + "="*80)
    print("POST-CALL: EXECUTING FAILED/PENDING QUERY")
    print("="*80)
    print(f"Query: {query}")
    print(f"Phone: {phone}")
    print(f"Previous Status: {status}")
    if reason:
        print(f"Reason: {reason}")
    
    if not query:
        print("[POST-CALL] ❌ No query provided")
        print("="*80 + "\n")
        return {
            "success": False,
            "error": "No query provided"
        }
    
    if not phone:
        print("[POST-CALL] ❌ No phone provided")
        print("="*80 + "\n")
        return {
            "success": False,
            "error": "No phone provided"
        }
    
    try:
        # Step 1: Validate user using sqltool.py function
        print(f"[POST-CALL] Validating user with phone: {phone}")
        user_result = sql_server.validate_user('phone', phone)
        
        if not user_result or user_result.get('status') != 'validated':
            print(f"[POST-CALL] ❌ User validation failed: {user_result.get('message', 'User not found')}")
            print("="*80 + "\n")
            return {
                "success": False,
                "query": query,
                "error": user_result.get('message', 'User not found') if user_result else "User validation failed"
            }
        
        print(f"[POST-CALL] ✅ User validated: {user_result.get('user_id')}")
        
        # Step 2: Execute query using sqltool.py handle_query function
        print(f"[POST-CALL] Executing query: {query}")
        result = sql_server.handle_query(query)
        
        # Check result
        if result.get('status') == 'success':
            answer = result.get('answer', '')
            sql = result.get('sql', '')
            count = result.get('count', 0)
            
            print(f"[POST-CALL] ✅ Query executed successfully")
            print(f"[POST-CALL] Answer: {answer[:100]}...")
            print(f"[POST-CALL] SQL: {sql}")
            print(f"[POST-CALL] Rows affected: {count}")
            print("="*80 + "\n")
            
            return {
                "success": True,
                "query": query,
                "answer": answer,
                "sql": sql,
                "count": count,
                "details": f"Query executed successfully: {answer[:50]}..."
            }
        else:
            error_message = result.get('message', 'Query execution failed')
            print(f"[POST-CALL] ❌ Query execution failed: {error_message}")
            print("="*80 + "\n")
            
            return {
                "success": False,
                "query": query,
                "error": error_message
            }
       # qqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqq     
    except Exception as e:
        print(f"[POST-CALL] ❌ Error executing query: {str(e)}")
        import traceback
        print(traceback.format_exc())
        print("="*80 + "\n")
        return {
            "success": False,
            "query": query,
            "error": str(e)
        }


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
        
        # STEP 1: EXTRACT ACTION ITEMS FROM TRANSCRIPTION USING LLM
        failed_actions = extract_action_items_from_transcription(transcription, phone)
        
        if not failed_actions:
            print("\n[WEBHOOK] ✅ No failed/pending actions to execute (all actions were completed during call)")
            return JSONResponse(
                status_code=200,
                content={
                    "status": "success",
                    "message": "Call processed, no actions needed",
                    "call_id": call_id,
                    "actions_executed": 0
                }
            )
        
        # STEP 2: EXECUTE EACH FAILED/PENDING QUERY USING SQLTOOL.PY
        print(f"\n[WEBHOOK] Executing {len(failed_actions)} failed/pending query(ies)...")
        execution_results = []
        
        for i, action in enumerate(failed_actions, 1):
            print(f"\n[WEBHOOK] Executing query {i}/{len(failed_actions)}...")
            result = execute_failed_query(action, phone)
            execution_results.append({
                "action": action,
                "result": result
            })
        
        # STEP 3: RETURN RESULTS
        successful_actions = sum(1 for r in execution_results if r['result'].get('success'))
        
        print("\n" + "="*80)
        print("WEBHOOK: PROCESSING COMPLETE")
        print("="*80)
        print(f"Total failed/pending queries: {len(failed_actions)}")
        print(f"Successfully executed: {successful_actions}")
        print(f"Still failed: {len(failed_actions) - successful_actions}")
        print("="*80 + "\n")
        
        return JSONResponse(
            status_code=200,
            content={
                "status": "success",
                "message": "Call processed and failed queries retried",
                "call_id": call_id,
                "phone": phone,
                "queries_found": len(failed_actions),
                "queries_executed": successful_actions,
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

