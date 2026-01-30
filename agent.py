

"""
AI Booking Assistant Agent
Implements Google ADK LlmAgent  pattern
Single agent orchestrating multiple booking tools
"""

import os
import json
import asyncio
from pathlib import Path
from typing import Dict, Any
from datetime import datetime, timedelta
from dateutil import parser, relativedelta
import sys
sys.path.insert(0, str(Path(__file__).parent.parent))

from google.adk.agents import LlmAgent
from google.adk.tools import ToolContext, FunctionTool
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types as genai_types

from tools import (
    check_availability_tool,
    book_appointment_tool,
    cancel_appointment_tool,
    reschedule_appointment_tool,
    list_appointments_tool
)
from prompt import BOOKING_ASSISTANT_PROMPT
from config import DEFAULT_MODEL, DEFAULT_TEMPERATURE, GOOGLE_API_KEY
from session_manager import SessionManager

# Initialize session manager
session_manager = SessionManager()

# ============================================================================
# ASYNC TOOL FUNCTIONS - Wander.txt Pattern with Google ADK
# ============================================================================

def _normalize_date(date_input: str) -> str:
    """
    Convert complex natural-language date expressions to YYYY-MM-DD.
    Handles: today, tomorrow, yesterday, day names, 'Saturday 4th', 'next month', '2 weeks from now', etc.
    Always interprets relative to the current date.
    If parsing fails, returns the original string.
    """
    today = datetime.now()
    lowered = date_input.strip().lower()
    try:
        # Explicit common keywords
        if lowered == "today":
            return today.strftime("%Y-%m-%d")
        if lowered == "tomorrow":
            return (today + timedelta(days=1)).strftime("%Y-%m-%d")
        if lowered == "yesterday":
            return (today - timedelta(days=1)).strftime("%Y-%m-%d")
        # Day names
        days = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]
        if lowered in days:
            target_day = days.index(lowered)
            current_day = today.weekday()
            days_ahead = (target_day - current_day + 7) % 7
            if days_ahead == 0:
                days_ahead = 7  # next week if today is that day
            return (today + timedelta(days=days_ahead)).strftime("%Y-%m-%d")
        # next <day>
        if lowered.startswith("next "):
            day_name = lowered.replace("next ", "")
            if day_name in days:
                target_day = days.index(day_name)
                current_day = today.weekday()
                days_ahead = (target_day - current_day + 7) % 7 + 7
                return (today + timedelta(days=days_ahead)).strftime("%Y-%m-%d")
        # Fallback to dateutil for complex expressions
        parsed = parser.parse(date_input, fuzzy=True, default=today)
        return parsed.strftime("%Y-%m-%d")
    except Exception:
        # If all fails, return original string; let the backend/tool handle it
        return date_input


async def check_availability_fn(
    date: str,
    duration_minutes: int = 30
) -> str:
    """
    🔍 Check available time slots
    Wander.txt Contract: Input date, duration → Return list of available slots
    """
    try:
        print(f"[DEBUG] Raw date input to tool: {date}")
        normalized = _normalize_date(date)
        print(f"[DEBUG] Normalized date: {normalized}")
        result = check_availability_tool.call(
            date=normalized,
            duration_minutes=duration_minutes
        )
        return json.dumps(result)
    except Exception as e:
        return json.dumps({
            "error": str(e),
            "status": "failed",
            "action": "check_availability"
        })


async def book_appointment_fn(
    start_time: str,
    end_time: str,
    guest_name: str,
    email: str,
    mobile_number: str
) -> str:
    """
    📅 Book appointment
    Wander.txt Contract: REQUIRES explicit user confirmation before execution
    """
    print(f"[DEBUG] book_appointment_fn called with: {start_time}, {end_time}, {guest_name}, {email}, {mobile_number}")
    try:
        # Convert local times to UTC if they don't already contain 'Z'
        import pytz
        from datetime import datetime
        local_tz = pytz.timezone('Asia/Kolkata')
        
        def to_utc_if_needed(time_str: str) -> str:
            if time_str.endswith('Z'):
                return time_str  # Already UTC
            # Parse as local time and convert to UTC
            try:
                # Try parsing with timezone info first
                if '+' in time_str or 'T' in time_str:
                    dt = datetime.fromisoformat(time_str.replace('Z', '+00:00'))
                else:
                    # Handle both "HH:MM" and "YYYY-MM-DD HH:MM" formats
                    if ' ' in time_str:
                        # Format: "2026-02-03 14:00"
                        dt = datetime.strptime(time_str, '%Y-%m-%d %H:%M')
                    else:
                        # Format: "14:00" - use today's date
                        today = datetime.now().date()
                        dt = datetime.combine(today, datetime.strptime(time_str, '%H:%M').time())
                    # Localize to Asia/Kolkata
                    dt = local_tz.localize(dt)
                # Convert to UTC
                utc_dt = dt.astimezone(pytz.UTC)
                return utc_dt.strftime('%Y-%m-%dT%H:%M:%S.000Z')
            except Exception as e:
                print(f"[DEBUG] Time conversion error: {e}, using original: {time_str}")
                return time_str
        
        utc_start = to_utc_if_needed(start_time)
        utc_end = to_utc_if_needed(end_time)
        print(f"[DEBUG] Converted times to UTC: {utc_start}, {utc_end}")
        
        result = book_appointment_tool.call(
            start_time=utc_start,
            end_time=utc_end,
            guest_name=guest_name,
            email=email,
            mobile_number=mobile_number
        )
        print(f"[DEBUG] book_appointment_tool result: {result}")
        return json.dumps(result)
    except Exception as e:
        print(f"[DEBUG] book_appointment_fn error: {e}")
        return json.dumps({
            "error": str(e),
            "status": "failed",
            "action": "book_appointment"
        })


async def cancel_appointment_fn(appointment_id: str) -> str:
    """
    ❌ Cancel appointment
    Wander.txt Contract: REQUIRES explicit user confirmation before execution
    """
    try:
        result = cancel_appointment_tool.call(
            appointment_id=appointment_id
        )
        return json.dumps(result)
    except Exception as e:
        return json.dumps({
            "error": str(e),
            "status": "failed",
            "action": "cancel_appointment"
        })


async def reschedule_appointment_fn(
    appointment_id: str,
    new_start_time: str,
    new_end_time: str
) -> str:
    """
    🔄 Reschedule appointment
    Wander.txt Contract: REQUIRES explicit user confirmation before execution
    """
    try:
        result = reschedule_appointment_tool.call(
            appointment_id=appointment_id,
            new_start_time=new_start_time,
            new_end_time=new_end_time
        )
        return json.dumps(result)
    except Exception as e:
        return json.dumps({
            "error": str(e),
            "status": "failed",
            "action": "reschedule_appointment"
        })


async def list_appointments_fn(
    user_id: str = None,
    date: str = None
) -> str:
    """
    📋 List user appointments
    Wander.txt Contract: Input user_id/date → Return appointments list
    """
    try:
        from config import ASSISTANT_ID
        result = list_appointments_tool.call(
            user_id=user_id or ASSISTANT_ID,
            date=date
        )
        return json.dumps(result)
    except Exception as e:
        return json.dumps({
            "error": str(e),
            "status": "failed",
            "action": "list_appointments"
        })


# ============================================================================
# BOOKING AGENT - Google ADK LlmAgent Pattern
# ============================================================================

root_agent = LlmAgent(
    name="ai_booking_assistant",
    model=DEFAULT_MODEL,
    instruction=BOOKING_ASSISTANT_PROMPT,
    tools=[
        FunctionTool(check_availability_fn, require_confirmation=False),
        FunctionTool(book_appointment_fn, require_confirmation=False),  # Temporarily disabled for testing
        FunctionTool(cancel_appointment_fn, require_confirmation=True),
        FunctionTool(reschedule_appointment_fn, require_confirmation=True),
        FunctionTool(list_appointments_fn, require_confirmation=False),
    ],
)

_session_service = InMemorySessionService()
_runner = Runner(
    app_name="ai_booking_assistant",
    agent=root_agent,
    session_service=_session_service,
)


# ============================================================================
# ASYNC QUERY PROCESSOR
# ============================================================================

async def process_user_query_async(query: str) -> str:
    """
    🎯 Process user query through agent orchestration
    Follows Wander.txt pattern:
    1. Understand user intent (📍 Understanding)
    2. Execute appropriate tools (🤖 Tools)
    3. Format results (✅ Result)
    4. Suggest next steps (➡️ Next)
    """
    try:
        # Get session context
        context = session_manager.get_booking_context()
        pending_booking = session_manager.get_pending_booking()
        
        # Build user prompt with context
        user_prompt = f"""🎯 USER REQUEST: {query}

📊 SESSION CONTEXT:
- User ID: {context.get('user_id')}
- Recent queries: {json.dumps(context.get('recent_queries', [])[:3])}
- Active booking: {context.get('active_booking')}
- Preferences: {json.dumps(context.get('preferences', {}))}
- Pending booking details: {json.dumps(pending_booking) if pending_booking else 'None'}

⚡ WANDER.TXT INSTRUCTIONS:
1. FIRST: Show 📍 understanding of their request
2. For confirmations: If user says "YES" and there is a pending booking, IMMEDIATELY call book_appointment_fn with the pending booking details. Use these exact parameters:
   - start_time: pending_booking['start_time']
   - end_time: pending_booking['end_time']
   - guest_name: pending_booking['guest_name']
   - email: pending_booking['email']
   - mobile_number: pending_booking['mobile_number']
3. For errors: Show ⚠️ warning with helpful suggestions
4. Always format with emoji hierarchy
5. Only proceed with destructive ops (cancel/reschedule) after confirmation

🛠️ AVAILABLE TOOLS (call as needed):
- check_availability_fn(date, duration_minutes=30)
- book_appointment_fn(start_time, end_time, guest_name, email, mobile_number)
- cancel_appointment_fn(appointment_id)
- reschedule_appointment_fn(appointment_id, new_start_time, new_end_time)
- list_appointments_fn(user_id=None, date=None)

✨ Response format example:
📍 **What I understand**: [Brief summary of their request]
🤖 **What I will do**: [Ask missing questions OR state which tool/action is needed]
✅ **Result**: [Outcome]
➡️ **Next steps**: [Suggestions]
"""
        print(f"[DEBUG] Prompt to agent:\n{user_prompt}")
        
        # Generate response via ADK Runner (streams Events)
        user_id = context.get('user_id') or "user"
        session_id = "default"

        # Ensure session exists (InMemorySessionService requires explicit creation)
        existing_session = await _session_service.get_session(
            app_name="ai_booking_assistant",
            user_id=user_id,
            session_id=session_id,
        )
        if existing_session is None:
            await _session_service.create_session(
                app_name="ai_booking_assistant",
                user_id=user_id,
                session_id=session_id,
            )

        new_message = genai_types.Content(
            role="user",
            parts=[genai_types.Part(text=user_prompt)],
        )

        response_text = None
        tool_called = False
        final_response_found = False
        async for event in _runner.run_async(
            user_id=user_id,
            session_id=session_id,
            new_message=new_message,
        ):
            print(f"[DEBUG] Event author: {getattr(event, 'author', None)}, is_final: {event.is_final_response()}")
            # Debug: print full event structure for tool calls
            if hasattr(event, 'actions'):
                print(f"[DEBUG] Event actions: {event.actions}")
            if hasattr(event, 'content'):
                print(f"[DEBUG] Event content parts: {[getattr(p, 'text', str(p)) for p in getattr(event.content, 'parts', [])]}")
            # Detect tool invocation
            if hasattr(event, 'actions') and event.actions and hasattr(event.actions, 'tool_calls'):
                tool_called = True
                print(f"[DEBUG] Tool calls detected: {event.actions.tool_calls}")
            # Capture final text response after tool execution
            if getattr(event, 'author', None) == root_agent.name and event.is_final_response():
                # Try to extract response; if empty and tool was called, continue waiting
                candidate = _extract_response_text(event)
                if candidate and candidate.strip():
                    response_text = candidate
                    final_response_found = True
                    print(f"[DEBUG] Extracted response: {response_text}")
                    # If we got a response after a tool call, clear pending booking
                    if tool_called and response_text and "YES" in query.upper():
                        session_manager.clear_pending_booking()
                elif tool_called:
                    print("[DEBUG] Tool called but no response yet; continuing...")
                    continue
                else:
                    response_text = candidate
                    final_response_found = True
            if final_response_found:
                break

        if not response_text:
            print("[DEBUG] No response_text extracted; fallback")
            response_text = "📍 I understood your request, but couldn't generate a response. Please try again."
        
        # Update session
        session_manager.update_context(
            user_query=query,
            agent_response=response_text,
            tool_calls=[]
        )
        return response_text
        
    except Exception as e:
        error_msg = str(e)
        print(f"❌ Error in process_user_query_async: {error_msg}")
        
        # Return Wander.txt formatted error
        error_response = f"""⚠️ **Error Processing Your Request**

📍 **What happened**: {error_msg[:200]}

❌ **Why this can happen**:
- The model/API timed out or you hit a quota/rate limit
- The request couldn’t be processed due to an upstream error
- A transient network/server issue occurred

💡 **Try this**:
1. Rephrase your request in one short sentence
2. Include key details (date, time, name, email, phone)
3. Try again in 10–20 seconds

📞 If this keeps happening, check your `GOOGLE_API_KEY` and backend URLs.
"""
        session_manager.update_context(
            user_query=query,
            agent_response=error_response,
            tool_calls=[]
        )
        return error_response


def _extract_response_text(response: Any) -> str:
    """
    Safely extract text from various response formats
    Handles finish_reason 12 (blocked) and other edge cases
    """
    try:
        # ADK Event / LlmResponse error path
        if hasattr(response, 'error_message') and response.error_message:
            return f"⚠️ {response.error_message}"
 
        # ADK Event / LlmResponse content path
        if hasattr(response, 'content') and response.content:
            if hasattr(response.content, 'parts') and response.content.parts:
                for part in response.content.parts:
                    if hasattr(part, 'text') and part.text:
                        return part.text
 
        # Try direct text attribute
        if hasattr(response, 'text') and response.text:
            return response.text
        
        # Try candidates structure
        if hasattr(response, 'candidates') and response.candidates:
            for candidate in response.candidates:
                if hasattr(candidate, 'content') and candidate.content:
                    if hasattr(candidate.content, 'parts') and candidate.content.parts:
                        for part in candidate.content.parts:
                            if hasattr(part, 'text') and part.text:
                                return part.text
        
        # Check finish_reason
        if hasattr(response, 'candidates') and response.candidates:
            finish_reason = getattr(response.candidates[0], 'finish_reason', None)
            if finish_reason == 12:  # BLOCKED
                return """⚠️ **Response Blocked**

The model couldn't generate a response due to safety filters or rate limits.

💡 **Try**:
- Rephrase your request
- Remove sensitive information
- Try again in a moment"""
        
        # Fallback
        return "📍 I understood your request, but couldn't generate a response. Please try again."
        
    except Exception as e:
        print(f"Error extracting response: {str(e)}")
        return f"⚠️ Response parsing error: {str(e)[:50]}"


# ============================================================================
# SYNCHRONOUS WRAPPER - For Streamlit Integration
# ============================================================================

def process_user_query(query: str) -> str:
    """
    Synchronous wrapper for async query processing
    Used by Streamlit which has limited async support
    """
    try:
        # Get or create event loop
        try:
            loop = asyncio.get_event_loop()
        except RuntimeError:
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
        
        # Run async function
        if loop.is_running():
            # We're already in async context (shouldn't happen in Streamlit)
            import concurrent.futures
            with concurrent.futures.ThreadPoolExecutor() as executor:
                return executor.submit(
                    asyncio.run,
                    process_user_query_async(query)
                ).result()
        else:
            return loop.run_until_complete(process_user_query_async(query))
            
    except Exception as e:
        print(f"❌ Synchronous wrapper error: {str(e)}")
        return f"""⚠️ **Sync Processing Error**

❌ Error: {str(e)[:80]}

💡 Try again in a moment. If it persists, restart the app.
"""


# ============================================================================
# EXPORT FOR MODULE IMPORTS
# ============================================================================

__all__ = [
    'root_agent',
    'process_user_query',
    'process_user_query_async',
    'check_availability_fn',
    'book_appointment_fn',
    'cancel_appointment_fn',
    'reschedule_appointment_fn',
    'list_appointments_fn',
]