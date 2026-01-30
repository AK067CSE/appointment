"""
Session Manager for Single Agent Pipeline

"""
import json
from pathlib import Path
from datetime import datetime
from typing import Dict, List, Any, Optional

class SessionManager:
    
    
    def __init__(self, session_file: Optional[str] = None):
        """Initialize session manager with optional persistent storage"""
        self.session_file = Path(session_file) if session_file else Path(__file__).parent / "session_data.json"
        self.context = self._load_session()
    
    def _load_session(self) -> Dict:
        
        if self.session_file.exists():
            try:
                return json.loads(self.session_file.read_text())
            except Exception as e:
                print(f"⚠️ Warning: Could not load session file: {e}")
        
        # Default session structure
        return {
            "user_id": "ce145d29-7908-47ab-99c6-5ee136bb5a52",
            "conversation_history": [],
            "active_booking": None,
            "appointments": [],
            "preferences": {
                "preferred_times": ["09:00", "14:00"],
                "preferred_days": ["Tuesday", "Thursday"],
                "communication_channels": ["email", "sms"]
            },
            "last_interaction": None
        }
    
    def _save_session(self):
        
        try:
            self.session_file.write_text(json.dumps(self.context, indent=2, default=str))
        except Exception as e:
            print(f"⚠️ Warning: Could not save session: {e}")
    
    def update_context(self, user_query: str, agent_response: str, tool_calls: Optional[List[Dict]] = None):
        """Wander.txt Pattern: Maintain full context for tool orchestration"""
        # Update last interaction timestamp
        self.context["last_interaction"] = datetime.now().isoformat()
        
        # Add to conversation history
        self.context["conversation_history"].append({
            "timestamp": datetime.now().isoformat(),
            "user_query": user_query,
            "agent_response": agent_response,
            "tool_calls": tool_calls or []
        })
        
        # Trim history to last 10 exchanges
        if len(self.context["conversation_history"]) > 10:
            self.context["conversation_history"] = self.context["conversation_history"][-10:]
        
        self._save_session()
    
    def _generate_session_id(self) -> str:
        """Generate unique session ID based on timestamp"""
        return f"SES-{datetime.now().strftime('%Y%m%d-%H%M%S')}"
    
    def get_booking_context(self) -> Dict[str, Any]:
        """Wander.txt Pattern: Provide context for tool decisions"""
        return {
            "user_id": self.context["user_id"],
            "recent_queries": [h["user_query"] for h in self.context["conversation_history"][-3:]],
            "active_booking": self.context["active_booking"],
            "appointments": self.context["appointments"],
            "preferences": self.context["preferences"],
            "last_interaction": self.context["last_interaction"]
        }
    
    def add_appointment(self, appointment_data: Dict[str, Any]) -> str:
        """Add appointment to session and return appointment_id"""
        appointment_id = appointment_data.get('id') or f"test-{datetime.now().strftime('%Y%m%d%H%M%S')}"
        
        appointment_record = {
            "id": appointment_id,
            "created_at": datetime.now().isoformat(),
            "data": appointment_data,
            "guest_name": appointment_data.get('guest_name', 'Unknown'),
            "guest_email": appointment_data.get('guest_email', ''),
            "start_time": appointment_data.get('start_time', ''),
            "end_time": appointment_data.get('end_time', ''),
            "status": "active"
        }
        
        self.context["appointments"].append(appointment_record)
        self._save_session()
        
        print(f"✅ Added appointment {appointment_id} to session")
        return appointment_id
    
    def get_appointment_by_id(self, appointment_id: str) -> Optional[Dict[str, Any]]:
        """Get appointment details by ID"""
        for apt in self.context["appointments"]:
            if apt.get('id') == appointment_id:
                return apt
        return None
    
    def update_appointment_status(self, appointment_id: str, status: str):
        """Update appointment status"""
        for apt in self.context["appointments"]:
            if apt.get('id') == appointment_id:
                apt['status'] = status
                apt['updated_at'] = datetime.now().isoformat()
                self._save_session()
                print(f"✅ Updated appointment {appointment_id} status to {status}")
                return True
        return False
    
    def get_all_appointments(self) -> List[Dict[str, Any]]:
        """Get all appointments in session"""
        return self.context["appointments"]
    
    def set_pending_booking(self, booking_details: Dict):
        """Store pending booking details for confirmation"""
        self.context["pending_booking"] = booking_details
        self._save_session()
    
    def get_pending_booking(self) -> Optional[Dict]:
        """Retrieve pending booking details"""
        return self.context.get("pending_booking")
    
    def clear_pending_booking(self):
        """Clear pending booking after confirmation or cancellation"""
        self.context["pending_booking"] = None
        self._save_session()
    
    def clear_session(self):
        """Clear session data (for testing/debugging)"""
        self.context = self._load_session()  # Reset to default
        self._save_session()
        print("✅ Session cleared")