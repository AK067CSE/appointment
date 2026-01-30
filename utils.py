"""
Utility functions for Single Agent Pipeline
Formatting, validation, and Streamlit UI helpers following Wander.txt pattern
"""
from datetime import datetime, timedelta
import pytz
import re
from typing import Dict, Any, Optional

def format_utc_to_local(utc_time_str: str, timezone: str = "Asia/Kolkata") -> str:
    """Convert UTC time string to local time with beautiful formatting"""
    try:
        # Handle both ...Z and ...+00:00 formats
        if utc_time_str.endswith('Z'):
            utc_time_str = utc_time_str.replace('Z', '+00:00')
        
        utc_dt = datetime.fromisoformat(utc_time_str)
        local_tz = pytz.timezone(timezone)
        local_dt = utc_dt.astimezone(local_tz)
        
        # Format as "Monday, January 15, 2026 at 03:30 PM IST"
        return local_dt.strftime('%A, %B %d, %Y at %I:%M %p %Z')
    except Exception as e:
        return f"{utc_time_str} (UTC) [Error: {str(e)}]"

def validate_email(email: str) -> bool:
    """Validate email format using RFC 5322 pattern"""
    pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
    return re.match(pattern, email) is not None

def validate_phone(phone: str) -> bool:
    """Validate phone number format (E.164 or common formats)"""
    # Accept E.164 (+1234567890) or common formats (123-456-7890, (123) 456-7890)
    pattern = r'^(\+?\d{1,3}[-.\s]?)?(\(?\d{3}\)?[-.\s]?)?\d{3}[-.\s]?\d{4}$'
    return re.match(pattern, phone) is not None

def extract_datetime_from_query(query: str) -> Optional[Dict[str, Any]]:
    """
    Simple datetime extraction for tool routing decisions
    Returns None if no date/time expression found
    """
    query_lower = query.lower()
    
    # Date/time patterns to detect
    patterns = [
        r'\b(today|tomorrow|yesterday)\b',
        r'\b(next|last|this)\s+(week|month|year|monday|tuesday|wednesday|thursday|friday|saturday|sunday)\b',
        r'\b(in\s+\d+\s+(day|week|month|hour|minute|second)s?)\b',
        r'\b(\d{1,2})(st|nd|rd|th)?\s+(january|february|march|april|may|june|july|august|september|october|november|december)\b',
        r'\b(january|february|march|april|may|june|july|august|september|october|november|december)\s+\d{1,2}(st|nd|rd|th)?\b',
        r'\b(\d{1,2})[/-](\d{1,2})[/-](\d{2,4})\b',
        r'\b(at|@)\s+(\d{1,2})(?::\d{2})?\s*(am|pm|a\.m\.|p\.m\.)\b',
        r'\b(early|late)\s+(morning|afternoon|evening|night)\b',
        r'\b(morning|afternoon|evening|night|noon|midnight)\b',
    ]
    
    for pattern in patterns:
        if re.search(pattern, query_lower):
            return {"detected": True, "query": query}
    
    return None

def format_wander_response(text: str) -> str:
    """
    Enforce Wander.txt emoji-rich formatting for Streamlit
    Ensures perfect visual hierarchy and mobile optimization
    """
    # Ensure proper header formatting
    if not text.startswith("## 🎯"):
        text = f"## 🎯 Assistant Response\n\n{text}"
    
    # Enforce Wander.txt visual hierarchy
    text = text.replace("### ", "### 📍 ")
    text = text.replace("**✅", "**✅ ")
    text = text.replace("**❌", "**❌ ")
    text = text.replace("**⚠️", "**⚠️ ")
    text = text.replace("**💡", "**💡 ")
    
    # Add section separators per Wander.txt pattern
    text = text.replace("\n\n", "\n\n---\n\n")
    
    # Ensure consistent emoji spacing
    emojis = ["📅", "⏰", "👤", "📧", "📞", "🆔", "✅", "❌", "⚠️", "💡", "🔗", "📊", "🔄"]
    for emoji in emojis:
        text = text.replace(f"{emoji}**", f"{emoji} **")
        text = text.replace(f"{emoji}* ", f"{emoji} *")
    
    return text

def get_business_hours_validation(time_str: str, timezone: str = "Asia/Kolkata") -> Dict[str, Any]:
    """
    Validate if time is within business hours
    Returns detailed validation results
    """
    try:
        # Parse time string
        dt = datetime.fromisoformat(time_str.replace('Z', '+00:00'))
        local_tz = pytz.timezone(timezone)
        local_dt = dt.astimezone(local_tz)
        
        # Check business hours (9 AM - 6 PM)
        hour = local_dt.hour
        is_business_hours = BUSINESS_HOURS_START <= hour < BUSINESS_HOURS_END
        
        # Check day of week (Mon-Fri)
        is_weekday = local_dt.weekday() < 5
        
        return {
            "is_valid": is_business_hours and is_weekday,
            "is_business_hours": is_business_hours,
            "is_weekday": is_weekday,
            "hour": hour,
            "day_of_week": local_dt.strftime('%A'),
            "timezone": timezone,
            "local_time": local_dt.strftime('%I:%M %p %Z'),
            "suggestions": [] if (is_business_hours and is_weekday) else [
                "Business hours are Monday-Friday, 9 AM - 6 PM",
                "Please select a time within business hours"
            ]
        }
    except Exception as e:
        return {
            "is_valid": False,
            "error": str(e),
            "suggestions": ["Please provide a valid time in ISO format (YYYY-MM-DDTHH:MM:SSZ)"]
        }

# Constants for UI formatting
WANDER_HEADER = "## 🎯 "
WANDER_SECTION = "### 📍 "
WANDER_SUCCESS = "✅ "
WANDER_ERROR = "❌ "
WANDER_WARNING = "⚠️ "
WANDER_INFO = "💡 "
WANDER_ACTION = "🔗 "

# Business hours constants (from config)
BUSINESS_HOURS_START = 9
BUSINESS_HOURS_END = 18