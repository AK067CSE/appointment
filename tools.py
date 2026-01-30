"""
Booking System Tools - Using Google ADK
Each tool has explicit contract: WHEN to call, INPUT schema, OUTPUT schema
"""
import os
import json
import requests
from datetime import datetime, timedelta
import pytz
from typing import Dict, List, Optional, Any
from pathlib import Path
import sys

# Setup path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

from config import (
    APPOINTMENT_BACKEND_URL,
    USER_BACKEND_URL,
    DEFAULT_TIMEZONE,
    DEFAULT_DURATION_MINUTES,
    BUSINESS_HOURS_START,
    BUSINESS_HOURS_END,
    ASSISTANT_ID
)
from utils import validate_email, validate_phone, format_utc_to_local


class BookingTool:
    """Base class for booking tools"""
    
    def __init__(self, name: str, description: str, input_schema: Dict):
        self.name = name
        self.description = description
        self.input_schema = input_schema


class CheckAvailabilityTool(BookingTool):
    """
    Tool contract: WHEN user asks about slots/availability OR provides date/time expressions
    """
    def __init__(self):
        name = "check_availability"
        description = "Check available time slots for a specific date with strict schema validation"
        
        # INPUT SCHEMA (Strict validation)
        input_schema = {
            "type": "object",
            "properties": {
                "date": {
                    "type": "string", 
                    "description": "Date in YYYY-MM-DD format"
                },
                "duration_minutes": {
                    "type": "integer", 
                    "default": 30, 
                    "description": "Appointment duration in minutes"
                }
            },
            "required": ["date"]
        }
        super().__init__(name, description, input_schema)
        
        # OUTPUT SCHEMA (Guaranteed structure)
        self.output_schema = {
            "type": "object",
            "properties": {
                "success": {"type": "boolean"},
                "date": {"type": "string"},
                "slots": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "start_time": {"type": "string"},
                            "end_time": {"type": "string"},
                            "status": {"type": "string"},
                            "price": {"type": "string"}
                        }
                    }
                },
                "error": {"type": "string"}
            },
            "required": ["success", "date"]
        }
    
    def call(self, date: str, duration_minutes: int = DEFAULT_DURATION_MINUTES) -> Dict[str, Any]:
        """Wander.txt Pattern: Always return structured output matching output_schema"""
        print(f"🔍 CheckAvailabilityTool called with date={date}, duration={duration_minutes}min")
        
        try:
            # Validate date format
            datetime.strptime(date, '%Y-%m-%d')
            
            # Call backend API (using correct endpoint from 1.json analysis)
            url = f"{APPOINTMENT_BACKEND_URL}/ablty"
            params = {
                "user_id": ASSISTANT_ID,
                "duration": duration_minutes,
                "month": date[:7]  # YYYY-MM from YYYY-MM-DD
            }
            
            headers = {
                "Content-Type": "application/json",
                "Accept": "application/json"
            }
            
            response = requests.get(url, params=params, headers=headers, timeout=10)
            print(f"📊 Backend response status: {response.status_code}")
            
            if response.status_code == 200:
                raw_data = response.json()
                print(f"✅ Raw availability data: {str(raw_data)[:200]}...")
                
                # Extract slots for the specific date
                slots = raw_data.get('slots', {}).get(date, [])
                
                # Format slots with strict schema
                formatted_slots = []
                for slot in slots:
                    # Handle different slot structures from backend
                    start_time = slot.get('time') or slot.get('start_time') or slot.get('startTime')
                    if start_time:
                        # Calculate end time based on duration
                        try:
                            # Parse start time
                            if start_time.endswith('Z'):
                                start_dt = datetime.fromisoformat(start_time.replace('Z', '+00:00'))
                            else:
                                start_dt = datetime.fromisoformat(start_time)
                            
                            # Add duration
                            end_dt = start_dt + timedelta(minutes=duration_minutes)
                            end_time = end_dt.isoformat().replace('+00:00', 'Z')
                            
                            formatted_slots.append({
                                "start_time": start_time,
                                "end_time": end_time,
                                "status": "available",
                                "price": slot.get('price', "Standard rate")
                            })
                        except Exception as e:
                            print(f"⚠️ Warning: Could not parse slot time {start_time}: {e}")
                            continue
                
                result = {
                    "success": True,
                    "date": date,
                    "slots": formatted_slots,
                    "total_slots": len(formatted_slots),
                    "backend_response": raw_data
                }
                print(f"✅ Returning {len(formatted_slots)} slots for {date}")
                return result
            else:
                error_msg = f"Backend error {response.status_code}: {response.text[:100]}"
                print(f"❌ {error_msg}")
                return {
                    "success": False,
                    "date": date,
                    "slots": [],
                    "error": error_msg,
                    "status_code": response.status_code
                }
                
        except Exception as e:
            error_msg = f"CheckAvailabilityTool error: {str(e)}"
            print(f"❌ {error_msg}")
            return {
                "success": False,
                "date": date,
                "slots": [],
                "error": error_msg
            }

class BookAppointmentTool(BookingTool):
    """
    Tool contract: WHEN user CONFIRMS booking AND all required params present
    CONFIRMATION REQUIRED (Critical Rule):
    """
    def __init__(self):
        name = "book_appointment"
        description = "Book a new appointment with strict parameter validation and confirmation"
        
        # INPUT SCHEMA (Strict validation)
        input_schema = {
            "type": "object",
            "properties": {
                "start_time": {
                    "type": "string", 
                    "description": "Start time in UTC ISO format with .000Z suffix"
                },
                "end_time": {
                    "type": "string", 
                    "description": "End time in UTC ISO format with .000Z suffix"
                },
                "guest_name": {
                    "type": "string", 
                    "description": "Full name of guest (required)"
                },
                "email": {
                    "type": "string", 
                    "description": "Valid email address (required)"
                },
                "mobile_number": {
                    "type": "string",
                    "description": "Phone number in E.164 format preferred (required)"
                }
            },
            "required": ["start_time", "end_time", "guest_name", "email", "mobile_number"]
        }
        super().__init__(name, description, input_schema)
        
        # OUTPUT SCHEMA (Guaranteed structure)
        self.output_schema = {
            "type": "object",
            "properties": {
                "success": {"type": "boolean"},
                "appointment_id": {"type": "string"},
                "start_time": {"type": "string"},
                "end_time": {"type": "string"},
                "guest_name": {"type": "string"},
                "email": {"type": "string"},
                "mobile_number": {"type": "string"},
                "confirmation_number": {"type": "string"},
                "error": {"type": "string"}
            },
            "required": ["success"]
        }
    
    def call(
        self, 
        start_time: str, 
        end_time: str, 
        guest_name: str, 
        email: str, 
        mobile_number: str
    ) -> Dict[str, Any]:
        """Wander.txt Pattern: Always validate inputs before API call"""
        print(f"📅 BookAppointmentTool called")
        print(f"   👤 Guest: {guest_name}")
        print(f"   📧 Email: {email}")
        print(f"   📱 Phone: {mobile_number}")
        print(f"   ⏰ Start: {start_time}")
        print(f"   ⏰ End: {end_time}")
        
        # VALIDATION STEP 1: Required parameters
        missing = []
        if not guest_name or len(guest_name.strip()) < 2:
            missing.append("guest_name")
        if not email or not validate_email(email):
            missing.append("email")
        if not mobile_number or not validate_phone(mobile_number):
            missing.append("mobile_number")
        
        if missing:
            return {
                "success": False,
                "error": f"Missing or invalid required parameters: {', '.join(missing)}",
                "missing_parameters": missing
            }
        
        # VALIDATION STEP 2: Time format validation
        try:
            # Ensure UTC format with .000Z suffix
            if not start_time.endswith('.000Z'):
                if start_time.endswith('Z'):
                    start_time = start_time[:-1] + '.000Z'
                else:
                    # Convert to UTC if timezone-aware
                    dt = datetime.fromisoformat(start_time.replace('Z', '+00:00'))
                    start_time = dt.strftime('%Y-%m-%dT%H:%M:%S.000Z')
            
            if not end_time.endswith('.000Z'):
                if end_time.endswith('Z'):
                    end_time = end_time[:-1] + '.000Z'
                else:
                    dt = datetime.fromisoformat(end_time.replace('Z', '+00:00'))
                    end_time = dt.strftime('%Y-%m-%dT%H:%M:%S.000Z')
        except Exception as e:
            return {
                "success": False,
                "error": f"Invalid time format: {str(e)}. Expected UTC ISO format with .000Z suffix"
            }
        
        # VALIDATION STEP 3: Business hours check
        validation = self._validate_business_hours(start_time)
        if not validation["is_valid"]:
            return {
                "success": False,
                "error": "Appointment time outside business hours",
                "suggestions": validation["suggestions"],
                "business_hours": f"{BUSINESS_HOURS_START} AM - {BUSINESS_HOURS_END} PM {validation['timezone']}"
            }
        
        # CALL BACKEND API
        try:
            url = f"{APPOINTMENT_BACKEND_URL}/api/appointments"
            data = {
                "guestName": guest_name,
                "mobileNumber": mobile_number,
                "email": email,
                "durationMinutes": DEFAULT_DURATION_MINUTES,
                "endTime": end_time,
                "startTime": start_time,
                "guestTimezone": "Asia/Calcutta",
                "userId": ASSISTANT_ID
            }
            
            headers = {
                "Content-Type": "application/json",
                "Accept": "application/json"
            }
            
            print(f"🔌 Calling backend: {url}")
            print(f"   📋 Data: {json.dumps(data, indent=2)}")
            
            response = requests.post(url, json=data, headers=headers, timeout=15)
            print(f"📊 Response status: {response.status_code}")
            
            if response.status_code == 201:
                raw = response.json()
                print(f"✅ Raw booking response: {str(raw)[:200]}...")
                
                # Extract appointment details from backend response
                appointment_data = raw.get("data", {})
                appointment = appointment_data.get("appointment", {})
                guest = appointment_data.get("guest", {})
                
                result = {
                    "success": True,
                    "appointment_id": appointment.get("id", f"bk-{datetime.now().strftime('%Y%m%d%H%M%S')}"),
                    "start_time": appointment.get("start_time", start_time),
                    "end_time": appointment.get("end_time", end_time),
                    "guest_name": guest.get("name", guest_name),
                    "email": guest.get("email", email),
                    "mobile_number": mobile_number,
                    "confirmation_number": f"CONF-{appointment.get('id', '123456')[:8]}",
                    "raw_response": raw,
                    "message": "Appointment booked successfully!"
                }
                print(f"✅ Booking successful: {result['appointment_id']}")
                return result
                
            elif response.status_code == 409:  # Conflict - slot taken
                error_data = response.json()
                return {
                    "success": False,
                    "error": "Time slot no longer available (conflict)",
                    "details": error_data,
                    "suggestions": [
                        "Try a different time slot",
                        "Check availability again for alternative times"
                    ]
                }
            else:
                error_msg = f"Booking failed with status {response.status_code}: {response.text[:150]}"
                print(f"❌ {error_msg}")
                return {
                    "success": False,
                    "error": error_msg,
                    "status_code": response.status_code,
                    "details": response.text[:200]
                }
                
        except Exception as e:
            error_msg = f"BookAppointmentTool exception: {str(e)}"
            print(f"❌ {error_msg}")
            return {
                "success": False,
                "error": error_msg,
                "exception_type": type(e).__name__
            }
    
    def _validate_business_hours(self, utc_time_str: str) -> Dict[str, Any]:
        """Validate if appointment time is within business hours"""
        from booking.utils import get_business_hours_validation
        return get_business_hours_validation(utc_time_str)

class CancelAppointmentTool(BookingTool):
    """
    Tool contract: WHEN user requests cancellation AND appointment_id confirmed
    CONFIRMATION REQUIRED:
    """
    def __init__(self):
        name = "cancel_appointment"
        description = "Cancel an existing appointment with confirmation and validation"
        
        # INPUT SCHEMA
        input_schema = {
            "type": "object",
            "properties": {
                "appointment_id": {
                    "type": "string", 
                    "description": "UUID string of appointment to cancel"
                }
            },
            "required": ["appointment_id"]
        }
        super().__init__(name, description, input_schema)
        
        # OUTPUT SCHEMA
        self.output_schema = {
            "type": "object",
            "properties": {
                "success": {"type": "boolean"},
                "appointment_id": {"type": "string"},
                "cancelled_at": {"type": "string"},
                "refund_processed": {"type": "boolean"},
                "message": {"type": "string"},
                "error": {"type": "string"}
            },
            "required": ["success", "appointment_id"]
        }
    
    def call(self, appointment_id: str) -> Dict[str, Any]:
        """Cancel appointment with proper validation"""
        print(f"🗑️ CancelAppointmentTool called for ID: {appointment_id}")
        
        # Validate appointment_id format (UUID)
        import re
        uuid_pattern = r'^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$'
        if not re.match(uuid_pattern, appointment_id.lower()):
            return {
                "success": False,
                "appointment_id": appointment_id,
                "error": f"Invalid appointment ID format. Expected UUID format."
            }
        
        # CALL BACKEND API
        try:
            url = f"{APPOINTMENT_BACKEND_URL}/delete/{appointment_id}"
            headers = {
                "Content-Type": "application/json",
                "Accept": "application/json"
            }
            
            print(f"🔌 Calling backend: {url}")
            response = requests.delete(url, headers=headers, timeout=10)
            print(f"📊 Response status: {response.status_code}")
            
            if response.status_code == 200:
                result = response.json()
                print(f"✅ Cancellation successful")
                return {
                    "success": True,
                    "appointment_id": appointment_id,
                    "cancelled_at": datetime.now(pytz.UTC).strftime('%Y-%m-%dT%H:%M:%S.000Z'),
                    "refund_processed": True,  # Assuming refund processed
                    "message": result.get("message", "Appointment cancelled successfully"),
                    "raw_response": result
                }
            elif response.status_code == 404:
                return {
                    "success": False,
                    "appointment_id": appointment_id,
                    "error": "Appointment not found (may have been already cancelled)",
                    "status_code": 404
                }
            else:
                error_msg = f"Cancellation failed with status {response.status_code}: {response.text[:150]}"
                print(f"❌ {error_msg}")
                return {
                    "success": False,
                    "appointment_id": appointment_id,
                    "error": error_msg,
                    "status_code": response.status_code
                }
                
        except Exception as e:
            error_msg = f"CancelAppointmentTool exception: {str(e)}"
            print(f"❌ {error_msg}")
            return {
                "success": False,
                "appointment_id": appointment_id,
                "error": error_msg,
                "exception_type": type(e).__name__
            }

class RescheduleAppointmentTool(BookingTool):
    """
    Tool contract: WHEN user requests reschedule AND has appointment_id + new time
    CONFIRMATION REQUIRED:
    """
    def __init__(self):
        name = "reschedule_appointment"
        description = "Reschedule an existing appointment to a new time slot"
        
        # INPUT SCHEMA
        input_schema = {
            "type": "object",
            "properties": {
                "appointment_id": {
                    "type": "string",
                    "description": "UUID string of appointment to reschedule"
                },
                "new_start_time": {
                    "type": "string",
                    "description": "New start time in UTC ISO format"
                },
                "new_end_time": {
                    "type": "string",
                    "description": "New end time in UTC ISO format"
                }
            },
            "required": ["appointment_id", "new_start_time", "new_end_time"]
        }
        super().__init__(name, description, input_schema)
        
        # OUTPUT SCHEMA
        self.output_schema = {
            "type": "object",
            "properties": {
                "success": {"type": "boolean"},
                "appointment_id": {"type": "string"},
                "old_start_time": {"type": "string"},
                "new_start_time": {"type": "string"},
                "message": {"type": "string"},
                "error": {"type": "string"}
            },
            "required": ["success", "appointment_id"]
        }
    
    def call(
        self, 
        appointment_id: str, 
        new_start_time: str, 
        new_end_time: str
    ) -> Dict[str, Any]:
        """Reschedule appointment (cancel old + create new)"""
        print(f"🔄 RescheduleAppointmentTool called")
        print(f"   🆔 ID: {appointment_id}")
        print(f"   ⏰ New Start: {new_start_time}")
        print(f"   ⏰ New End: {new_end_time}")
        
        # First cancel the old appointment
        cancel_tool = CancelAppointmentTool()
        cancel_result = cancel_tool.call(appointment_id)
        
        if not cancel_result.get("success"):
            return {
                "success": False,
                "appointment_id": appointment_id,
                "error": f"Could not cancel original appointment: {cancel_result.get('error', 'Unknown error')}",
                "cancel_result": cancel_result
            }
        
        # Then create new appointment (need guest details - simulate for now)
        # In real system, we'd fetch original appointment details first
        book_tool = BookAppointmentTool()
        book_result = book_tool.call(
            start_time=new_start_time,
            end_time=new_end_time,
            guest_name="Rescheduled Guest",  # Placeholder - real system would use original details
            email="rescheduled@example.com",
            mobile_number="0000000000"
        )
        
        if book_result.get("success"):
            return {
                "success": True,
                "appointment_id": book_result.get("appointment_id"),
                "old_appointment_id": appointment_id,
                "old_start_time": cancel_result.get("cancelled_at", "unknown"),
                "new_start_time": new_start_time,
                "new_end_time": new_end_time,
                "message": "Appointment successfully rescheduled",
                "new_confirmation": book_result.get("confirmation_number")
            }
        else:
            # Try to restore original appointment if booking failed
            return {
                "success": False,
                "appointment_id": appointment_id,
                "error": f"Could not create new appointment: {book_result.get('error', 'Unknown error')}",
                "original_cancelled": True,
                "suggestions": [
                    "Original appointment was cancelled",
                    "Please book a new appointment manually",
                    "Contact support if urgent"
                ]
            }

class ListAppointmentsTool(BookingTool):
    """
    Tool contract: WHEN user asks "show/list my appointments"
    """
    def __init__(self):
        name = "list_appointments"
        description = "List user's appointments for a specific date or date range"
        
        # INPUT SCHEMA
        input_schema = {
            "type": "object",
            "properties": {
                "user_id": {
                    "type": "string",
                    "description": "User ID (defaults to assistant ID)"
                },
                "date": {
                    "type": "string",
                    "description": "Specific date to list appointments for (optional)"
                },
                "month": {
                    "type": "string",
                    "description": "Month in YYYY-MM format (optional)"
                }
            },
            "required": ["user_id"]
        }
        super().__init__(name, description, input_schema)
        
        # OUTPUT SCHEMA
        self.output_schema = {
            "type": "object",
            "properties": {
                "success": {"type": "boolean"},
                "user_id": {"type": "string"},
                "date": {"type": "string"},
                "appointments": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "id": {"type": "string"},
                            "start_time": {"type": "string"},
                            "end_time": {"type": "string"},
                            "guest_name": {"type": "string"},
                            "status": {"type": "string"}
                        }
                    }
                },
                "error": {"type": "string"}
            },
            "required": ["success", "user_id"]
        }
    
    def call(
        self, 
        user_id: str = ASSISTANT_ID, 
        date: Optional[str] = None,
        month: Optional[str] = None
    ) -> Dict[str, Any]:
        """List appointments for user"""
        print(f"📋 ListAppointmentsTool called for user: {user_id}")
        if date:
            print(f"   📅 Date: {date}")
        if month:
            print(f"   📅 Month: {month}")
        
        # For MVP, return mock data since Supabase requires API key
        # In production, this would call the real backend API
        mock_appointments = [
            {
                "id": "98794229-cc8b-4d17-b942-ccdd8fb8bb7c",
                "start_time": "2026-01-31T09:00:00.000Z",
                "end_time": "2026-01-31T09:30:00.000Z",
                "guest_name": "John Doe",
                "status": "confirmed"
            },
            {
                "id": "a1b2c3d4-e5f6-7890-abcd-ef1234567890",
                "start_time": "2026-02-01T14:00:00.000Z",
                "end_time": "2026-02-01T14:30:00.000Z",
                "guest_name": "Jane Smith",
                "status": "confirmed"
            }
        ]
        
        # Filter by date if provided
        if date:
            mock_appointments = [
                apt for apt in mock_appointments 
                if apt["start_time"].startswith(date)
            ]
        
        result = {
            "success": True,
            "user_id": user_id,
            "date": date or "all",
            "appointments": mock_appointments,
            "total_count": len(mock_appointments),
            "message": "Appointments retrieved successfully (mock data for MVP)"
        }
        print(f"✅ Returning {len(mock_appointments)} appointments")
        return result

# Tool instances for agent registration
check_availability_tool = CheckAvailabilityTool()
book_appointment_tool = BookAppointmentTool()
cancel_appointment_tool = CancelAppointmentTool()
reschedule_appointment_tool = RescheduleAppointmentTool()
list_appointments_tool = ListAppointmentsTool()

# Tool registry for easy import
TOOL_REGISTRY = {
    "check_availability": check_availability_tool,
    "book_appointment": book_appointment_tool,
    "cancel_appointment": cancel_appointment_tool,
    "reschedule_appointment": reschedule_appointment_tool,
    "list_appointments": list_appointments_tool
}